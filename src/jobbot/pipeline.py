"""Discover -> de-dup -> filter -> score -> route -> tailor -> prepare answers -> draft email -> log (Handoff v2 sections 3, 6)."""
from __future__ import annotations
import logging
import os
from dataclasses import asdict, fields
from datetime import datetime, timedelta, timezone
from pathlib import Path
from . import apollo, config, filters, notion, notify, outreach, resume, scoring, sources
from .apply import forms
from .models import Decision, Job, norm
from .state import State

log = logging.getLogger("jobbot")
AUTO_ATS = {"ashby", "greenhouse", "lever"}      # Workday is discovery only; everything else needs a human


class PreflightError(RuntimeError):
    pass


def preflight(phase: int) -> list[str]:
    warns, errs = [], []
    g = config.guardrails()
    if not resume.ENGINE.exists(): errs.append(f"resume engine missing: {resume.ENGINE}")
    for oid in config.bank()["orgs"]:
        if not [b for b in config.bank()["bullets"] if b["org"] == oid and (b.get("approved") or phase == 1)]:
            errs.append(f"facts bank: no approved bullet for {oid} (phases 2-3 only use approved bullets)")
    if phase >= 2:
        from . import llm
        if not g.get("excluded_targets") and not g.get("acknowledge_empty_excluded_targets"):
            errs.append("guardrails.yaml: excluded_targets is empty (your top 10-15 companies). Fill it or set acknowledge_empty_excluded_targets: true")
        if not llm.available(): errs.append("ANTHROPIC_API_KEY missing (scoring + email drafts need it)")
        if not notion.available(): errs.append("NOTION_TOKEN / NOTION_DATABASE_ID missing")
        if not outreach.gmail_available(): errs.append("Gmail OAuth for sb2774@cornell.edu missing")
        else:
            try: outreach.verify_sender()
            except outreach.GmailBlocked as e: errs.append(f"GMAIL BLOCKED, STOP and tell Sandip (no fallback account): {e}")
        if not apollo.available(): warns.append("APOLLO_API_KEY missing: no contacts, so no outreach")
        if not os.environ.get("NOTIFY_EMAIL"): warns.append("NOTIFY_EMAIL missing: active-thread flags cannot be emailed")
    if errs:
        raise PreflightError("\n".join(errs))
    return warns


# ------------------------------------------------------------------ discovery
def _fresh(job: Job, max_h: int) -> bool:
    return bool(job.posted_at) and datetime.now(timezone.utc) - job.posted_at <= timedelta(hours=max_h)


def collect(st: State, limit_sources: int | None = None) -> tuple[list[Job], dict]:
    max_h = config.guardrails()["max_posting_age_hours"]
    new, stats = [], {"sources": 0, "errors": [], "baselined": 0, "seen_before": 0}
    for sid, jobs, err in sources.discover():
        if limit_sources and stats["sources"] >= limit_sources: break
        stats["sources"] += 1
        if err:
            stats["errors"].append(f"{sid}: {err}"); continue
        first = not st.baselined(sid)
        for j in jobs:
            if st.seen(j.posting_key):
                stats["seen_before"] += 1; continue
            if first and not _fresh(j, max_h):
                st.mark_seen(j.posting_key, "baseline"); stats["baselined"] += 1; continue
            new.append(j)
        st.set_baselined(sid)
    new.sort(key=lambda j: j.posted_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return new, stats


# ------------------------------------------------------------------ helpers
def _slug(job: Job) -> str:
    return norm(f"{job.company} {job.title}").replace(" ", "-")[:70]


def job_from_dict(d: dict) -> Job:
    d = dict(d); pa = d.get("posted_at")
    d["posted_at"] = datetime.fromisoformat(pa) if isinstance(pa, str) and pa else None
    return Job(**{k: v for k, v in d.items() if k in {f.name for f in fields(Job)}})


def job_to_dict(j: Job) -> dict:
    d = asdict(j); d["posted_at"] = j.posted_at.isoformat() if j.posted_at else None
    return d


def blocked_for_contact(job: Job) -> str | None:
    """Section 9: never email blocklisted, active-thread or top-target companies."""
    fr = filters.apply_guardrails(job)
    return fr.reason if fr.action in ("reserved", "held_active") else None


def send_outreach(st: State, job: Job, contact: dict, subject: str, body: str) -> str:
    if (why := blocked_for_contact(job)):
        return f"refused: {why}"[:100]
    if contact["email"] in st.d["contacted"]:
        return "skipped_already_contacted"
    if st.emails_today() >= config.guardrails()["daily_emails_cap"]:
        return "queued_daily_cap"
    probs = outreach.validate(body.rsplit("\n\nBest,", 1)[0], subject)
    if probs:
        return f"refused: {probs[0]}"[:100]
    try:
        outreach.send_gmail(contact["email"], subject, body)
    except Exception as e:
        return f"send_failed: {e}"[:100]
    st.add_email(); st.bump("emailed"); st.d["contacted"][contact["email"]] = st.today()
    st.remember_sentences(outreach.sentences(outreach.split_greeting(body.rsplit("\n\nBest,", 1)[0])[1]))
    return "sent"


def prepare_email(d: Decision, job: Job, sc, st: State, phase: int):
    """Apollo contact + warm draft. Drafts never send in phase 1."""
    try:
        contact = apollo.find_contact(job)
    except Exception as e:
        d.outreach_status = f"apollo_error: {e}"[:100]; return None
    if not contact:
        d.outreach_status = "no_contact" if apollo.available() else "no_apollo_key"; return None
    d.contact = contact
    try:
        subject, body, meta = outreach.draft(job, contact, sc.picks, st.d["email_sentences"], allow_drafts=phase == 1)
    except Exception as e:
        d.outreach_status = f"draft_failed: {e}"[:100]; return None
    d.email_draft = f"Subject: {subject}\n\n{body}" + ("\n\n[uses a bullet Sandip has not approved yet]" if meta["draft_bullet"] else "")
    d.outreach_status = "drafted"
    return subject, body


# ------------------------------------------------------------------ one posting
def handle(job: Job, st: State, phase: int) -> Decision | None:
    key = job.posting_key
    ok, _ = filters.is_relevant(job)
    if not ok:
        st.mark_seen(key, "irrelevant"); st.bump("filtered"); return None
    d = Decision(job=job)
    if st.role_done(job.role_key, live=False):
        st.mark_seen(key, "duplicate"); st.bump("filtered")
        d.route, d.status, d.reason = "skipped", "skipped", "already applied / prepared for this company + role"; return d

    fr = filters.apply_guardrails(job)
    d.score_detail = {"sponsor_text": fr.sponsor_text}
    if fr.action == "reserved":
        st.mark_seen(key, "reserved"); st.bump("filtered"); d.route, d.status, d.reason = "reserved", "reserved", fr.reason; return d
    if fr.action == "held_active":
        st.mark_seen(key, "held_active"); st.bump("filtered")
        flag_key = f"{norm(job.company)}|{job.external_id or norm(job.title)}"
        d.route, d.status, d.reason = "held-active-thread", "flagged", notify.flag_message(filters.active_thread(job) or job.company)
        if not st.flag_sent(flag_key):
            try:
                d.outreach_status = f"flag_{notify.send_flag(job.company, job.title, job.url, phase >= 2)}"; st.add_flag(flag_key)
            except Exception as e:
                d.outreach_status = f"flag_failed: {e}"[:120]
        return d
    if fr.action == "skip":
        st.mark_seen(key, "skipped"); st.bump("filtered"); d.route, d.status, d.reason = "skipped", "skipped", f"{fr.reason} :: {fr.detail[:160]}"; return d

    sc = scoring.score_job(job)
    d.score = sc.score
    d.score_detail |= {"family": sc.family, "method": sc.method, "matches": sc.matches, "rationale": sc.rationale, "adjustments": sc.adjustments,
                       "flags": [], "base": sc.base}
    cfg = config.guardrails()
    if sc.drop_reason or sc.score < cfg["score_review"]:
        st.mark_seen(key, "dropped"); st.bump("filtered")
        d.route, d.status, d.reason = "dropped", "dropped", sc.drop_reason or f"score {sc.score} < {cfg['score_review']}"; return d

    flags = list(fr.flags) + list(sc.flags)
    if sc.needs_story: flags.append("application asks for a personal story")
    if job.ats not in AUTO_ATS: flags.append(f"{job.ats} apply flow is not automated")
    if sc.method != "llm": flags.append("heuristic score (no LLM)")
    if (when := st.company_applied_within(norm(job.company), cfg["same_company_days"])):
        flags.append(f"applied to {job.company} on {when}; needs Sandip's approval within {cfg['same_company_days']} days")

    try:
        res = resume.build_resume(job, sc.family, config.OUT_DIR / "resumes" / _slug(job), sc.picks, allow_drafts=phase == 1)
        d.resume_path = str(res.pdf)
        if res.draft_ids and phase == 1:
            d.score_detail["draft_bullets"] = res.draft_ids
    except Exception as e:
        flags.append(f"resume build failed: {e}"[:200]); res = None

    strong = sc.score >= cfg["score_auto"]
    fill = None
    if strong and res and job.ats in AUTO_ATS:       # prepare the real form answers (nothing is submitted here)
        fill = forms.apply(job, res.pdf, submit=False)
        d.apply_note = f"{fill.status}: {fill.note}\n" + "\n".join(fill.filled)
        if fill.status != "dry_run_ok":
            flags.append(f"form not auto-fillable: {fill.note}"[:200])
    d.score_detail["flags"] = flags
    d.route = "auto" if strong and not flags else "review"
    d.status = "prepared" if d.route == "auto" else "held"
    d.reason = "; ".join(flags) if flags else f"score {sc.score}: ready for {'auto-submit' if phase == 3 else 'one-click approval'}"

    package = None
    if strong and res:
        package = prepare_email(d, job, sc, st, phase)
    st.mark_seen(key, "prepared"); st.mark_dry_role(job.role_key); st.bump("prepared"); st.add_top(sc.score, f"{job.company}: {job.title}", job.url)

    if phase == 3 and d.route == "auto" and st.applied_today() < cfg["daily_apps_cap"]:
        r = forms.apply(job, res.pdf, submit=True)
        d.apply_note = f"{r.status}: {r.note}"[:900]
        if r.status == "submitted":
            st.add_applied(); st.bump("submitted"); st.mark_role(job.role_key, "applied"); st.mark_company_applied(norm(job.company)); d.status = "submitted"
            if package and d.contact:
                d.outreach_status = send_outreach(st, job, d.contact, *package)
                if d.outreach_status == "sent": d.status = "emailed"
        elif r.status == "failed":
            d.status, d.reason = "failed", r.note[:300]; st.mark_role(job.role_key, "attempted")   # never retry blindly
        else:
            d.route, d.status, d.reason = "review", "held", f"held by form filler: {r.note}"[:300]
    elif phase == 3 and d.route == "auto":
        d.route, d.status, d.reason = "review", "held", f"daily cap ({cfg['daily_apps_cap']}) reached"

    st.save_package(job.role_key, {"job": job_to_dict(job), "family": sc.family, "picks": sc.picks, "score": sc.score, "route": d.route,
                                   "contact": d.contact, "email": list(package) if package else None})
    return d


# ------------------------------------------------------------------ phase 2: one-click approvals
def process_approvals(st: State, phase: int) -> int:
    """Rows whose Status Sandip set to 'approved' in Notion are submitted now, then emailed."""
    if phase < 2:
        return 0
    n, cfg = 0, config.guardrails()
    for row in notion.approved_rows():
        pkg = st.load_package(row["job_key"])
        if not pkg:
            notion.update(row["page_id"], Status="held", Reason="no prepared package found (re-run or apply by hand)"); continue
        job = job_from_dict(pkg["job"])
        if job.ats not in AUTO_ATS:
            notion.update(row["page_id"], Status="held", Reason=f"{job.ats} is never submitted by the agent"); continue
        fr = filters.apply_guardrails(job)
        if fr.action != "pass":
            notion.update(row["page_id"], Status="held", Reason=f"guardrail now says {fr.action}: {fr.reason}"); continue
        if st.role_done(job.role_key, live=True):
            notion.update(row["page_id"], Status="held", Reason="already applied to this company + role"); continue
        if st.applied_today() >= cfg["daily_apps_cap"]:
            continue                                   # stays approved; retried next cycle after midnight
        try:
            res = resume.build_resume(job, pkg["family"], config.OUT_DIR / "resumes" / _slug(job), pkg.get("picks"), allow_drafts=False)
        except Exception as e:
            notion.update(row["page_id"], Status="held", Reason=f"resume needs approved bullets: {e}"[:300]); continue
        r = forms.apply(job, res.pdf, submit=True)
        if r.status != "submitted":
            notion.update(row["page_id"], Status="failed" if r.status == "failed" else "held", Reason=f"{r.status}: {r.note}"[:300])
            if r.status == "failed": st.mark_role(job.role_key, "attempted")
            continue
        st.add_applied(); st.bump("submitted"); st.mark_role(job.role_key, "applied"); st.mark_company_applied(norm(job.company)); n += 1
        notion.update(row["page_id"], Status="submitted", Reason="submitted after your approval")
        if pkg.get("email") and pkg.get("contact"):
            out = send_outreach(st, job, pkg["contact"], *pkg["email"])
            notion.update(row["page_id"], Outreach=out, **({"Status": "emailed"} if out == "sent" else {}))
    return n


def run(limit_sources: int | None = None, max_jobs: int | None = None) -> dict:
    phase = config.phase()
    warns = preflight(phase)
    st = State()
    approved = process_approvals(st, phase)
    new, stats = collect(st, limit_sources)
    st.bump("found", len(new))
    counts: dict[str, int] = {}
    for job in new[: max_jobs or None]:
        try:
            d = handle(job, st, phase)
        except Exception as e:
            log.exception("job failed"); st.mark_seen(job.posting_key, "error")
            d = Decision(job=job, route="review", status="failed", reason=f"pipeline error: {e}"[:300])
        if d is None:
            counts["prefiltered"] = counts.get("prefiltered", 0) + 1; continue
        pid = notion.log(d)
        counts[d.status] = counts.get(d.status, 0) + 1
    notion.upsert_daily_summary(st)
    st.save()
    summary = {"phase": config.mode(), "new_jobs": len(new), "submitted_after_approval": approved, **stats, "outcomes": counts, "warnings": warns}
    print(summary)
    return summary
