import glob
import os
import subprocess
import pytest
from datetime import datetime, timezone
from pathlib import Path
from jobbot import config, notion, outreach, pipeline, resume, state
from jobbot.apply import forms
from conftest import mkjob

FIX = Path(__file__).parent / "fixtures"
ORG_ORDER = ["ARYA HEALTH", "MILLENNIAL LABS", "SPI EDGE", "KUTUNG DESIGN LABS", "GENERAL MOTORS", "STEWARD", "SAMSUNG TV PLUS"]


def pdf_text(p):
    return subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout


def pages(p):
    return int([l for l in subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout.splitlines() if l.startswith("Pages")][0].split()[1])


# ---------------------------------------------------------------- resume (Sandip's own engine)
@pytest.mark.parametrize("family,title", [("pmm", "Senior Product Marketing Manager (Remote)"), ("pm", "Product Manager, AI - NYC"), ("creative", "Creative Strategist")])
@pytest.mark.parametrize("drafts", [True, False])
def test_resume_one_clean_page(tmp_path, family, title, drafts):
    j = mkjob(company="Hinge Corp", title=title, desc="positioning launches pricing experiments creative video roas hubspot sql")
    r = resume.build_resume(j, family, tmp_path, allow_drafts=drafts)
    assert r.pdf.name == f"Sandip_Prakash_Resume_Hinge_Corp_{resume.safe(resume.clean_title(title))}.pdf"
    assert pages(r.pdf) == 1
    txt = pdf_text(r.pdf)
    assert txt.split("SUMMARY")[1].strip().startswith(resume.clean_title(title)[:20])         # summary opens with the target title
    idx = [txt.index(o) for o in ORG_ORDER]
    assert idx == sorted(idx)                                                                    # Arya, Millennial, SPI, Kutung, GM | Steward, Samsung
    assert txt.index("PROFESSIONAL EXPERIENCE") < txt.index("ENTREPRENEURSHIP") < txt.index("EDUCATION") < txt.index("LEADERSHIP") < txt.index("ADDITIONAL")
    for banned in ("20+ brands", "8+ years", "10+ years", "Adobe", "Canva", "30+ GTMs", "6.5M"):
        assert banned not in txt
    if not drafts:
        assert r.draft_ids == []                                                                 # phases 2-3 never use unapproved bullets


def test_unapproved_bullets_flagged_in_phase1(tmp_path):
    r = resume.build_resume(mkjob(title="Creative Strategist", desc="creative video"), "creative", tmp_path, allow_drafts=True)
    assert r.draft_ids and all(not {b["id"]: b for b in config.bank()["bullets"]}[i]["approved"] for i in r.draft_ids)


def test_engine_warning_triggers_shorter_variant_not_font_change(tmp_path):
    b = [x for x in config.bank()["bullets"] if x["id"] == "arya-kit"][0]
    full = b["variants"][0]
    b["variants"][0] = full + " plus several extra descriptive words that push this bullet well beyond two full lines of text on the page, " * 2
    r = resume.build_resume(mkjob(title="Product Marketing Manager", desc="sales kit battlecards first product marketer positioning"), "pmm", tmp_path)
    assert pages(r.pdf) == 1 and any("arya-kit" in n for n in r.notes)


def test_skills_line_uses_only_confirmed_vocab_and_fits_one_line():
    s = resume.skills_line("pmm", "we need positioning, pricing, adobe photoshop and canva experience, sql")
    assert "Positioning" in s and "Adobe" not in s and "Canva" not in s and len(s) <= 125


def test_title_cleanup():
    assert resume.clean_title("Sr. product marketing manager (Remote) - NYC") == "Sr. Product Marketing Manager"
    assert resume.clean_title("Head of Growth, Remote US") == "Head of Growth"


def test_titles_follow_relevant_title_then_official_in_brackets():
    o = config.bank()["orgs"]
    assert o["millennial"]["titles"]["pm"] == "Product & Growth Lead (Head of Business & Marketing Strategy)"
    assert o["spi"]["titles"]["pm"].endswith("(Project Manager, AI Product)")
    assert o["gm"]["titles"]["pmm"] == "Software Engineering (Embedded Systems)"
    assert o["arya"]["dates"] == "Aug 2026 – Nov 2026" and o["kutung"]["dates"] == "Jan 2021 – Dec 2022"


# ---------------------------------------------------------------- form filler
def _chromium():
    c = glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")
    return os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or (c[0] if c else None)


@pytest.fixture
def browser_env(monkeypatch):
    try:
        import playwright  # noqa
    except ImportError:
        pytest.skip("playwright not installed")
    if _chromium():
        monkeypatch.setenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE", _chromium())


def _fields(page_html):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": _chromium()} if _chromium() else {}))
        pg = b.new_page(); pg.goto(f"file://{FIX / page_html}")
        out = pg.evaluate(forms.JS_FIELDS); b.close()
    return out


def test_plan_fields_on_mock_greenhouse(browser_env):
    acts, held = forms.plan_fields(_fields("gh_form.html"), mkjob())
    assert held == []
    vals = {a["f"]["question"]: a["value"] for a in acts}
    assert vals["Are you legally authorized to work in the United States?"] == "Yes"
    assert vals["Will you now or in the future require sponsorship?"] == "Yes"
    assert vals["First Name"] == "Sandip" and "RESUME" in vals.values()


@pytest.mark.parametrize("fixture,why", [("gh_form_story.html", "story"), ("gh_form_portfolio.html", "portfolio")])
def test_stop_conditions_hold_the_application(browser_env, tmp_path, fixture, why):
    pdf = tmp_path / "r.pdf"; pdf.write_bytes(b"%PDF-1.4")
    res = forms.apply(mkjob(), pdf, submit=True, shots_dir=tmp_path, page_url=f"file://{FIX / fixture}")
    assert res.status == "held" and why in res.note.lower()


def test_login_wall_holds(browser_env, tmp_path):
    pdf = tmp_path / "r.pdf"; pdf.write_bytes(b"%PDF-1.4")
    res = forms.apply(mkjob(), pdf, submit=True, shots_dir=tmp_path, page_url=f"file://{FIX / 'login_wall.html'}")
    assert res.status == "held" and "login" in res.note


def test_prepare_never_submits_and_submit_detects_confirmation(browser_env, tmp_path):
    pdf = tmp_path / "r.pdf"; pdf.write_bytes(b"%PDF-1.4")
    url = f"file://{FIX / 'gh_form.html'}"
    assert forms.apply(mkjob(), pdf, submit=False, shots_dir=tmp_path, page_url=url).status == "dry_run_ok"
    assert forms.apply(mkjob(), pdf, submit=True, shots_dir=tmp_path, page_url=url).status == "submitted"


# ---------------------------------------------------------------- pipeline end to end (offline, all I/O mocked)
class Env:
    def __init__(self, mp, jobs, phase):
        mp.setenv("JOBBOT_PHASE", str(phase)); config.reset_caches()
        if phase == 3: config.guardrails()["phase3_approved_by_sandip"] = True
        self.submits, self.sent, self.logged, self.updates = [], [], [], []
        now = datetime.now(timezone.utc)
        for j in jobs: j.posted_at = now
        mp.setattr(pipeline.sources, "discover", lambda: iter([("ashby:test", jobs, None)]))
        mp.setattr(pipeline.scoring, "score_job", lambda j: pipeline.scoring.Score(
            score={"Weak": 3.0, "Mid": 6.0}.get(j.company, 8.0), family="pmm", method="llm", picks={}))
        def fake_apply(job, pdf, submit, **kw):
            self.submits.append((job.company, submit))
            return forms.ApplyResult("submitted" if submit else "dry_run_ok", "ok", filled=["First Name = Sandip"])
        mp.setattr(pipeline.forms, "apply", fake_apply)
        mp.setattr(pipeline.apollo, "find_contact", lambda j: {"name": "Dana Lee", "first_name": "Dana", "title": "Head of Marketing", "email": f"{j.company.lower()}@x.com", "kind": "hiring_manager"})
        mp.setattr(pipeline.outreach, "draft", lambda *a, **k: ("Your first PMM hire", GOOD_EMAIL + "\n\nBest,\nSandip", {"draft_bullet": False}))
        mp.setattr(pipeline.outreach, "send_gmail", lambda to, s, b: self.sent.append(to) or "id")
        mp.setattr(pipeline.outreach, "gmail_available", lambda: True)
        mp.setattr(pipeline.notion, "log", lambda d: self.logged.append(d) or f"page-{len(self.logged)}")
        mp.setattr(pipeline.notion, "update", lambda pid, **kw: self.updates.append((pid, kw)))
        mp.setattr(pipeline.notion, "approved_rows", lambda: [])
        mp.setattr(pipeline.notion, "upsert_daily_summary", lambda st: None)

    def by(self):
        return {(d.job.company, d.job.external_id): d for d in self.logged}


GOOD_EMAIL = ("Hi Dana, your launch post framing onboarding as a first-five-minutes problem stuck with me. "
              "I was Arya Health's first product marketer, and the positioning, sales kit and AI agents I built cut GTM production time 80%. "
              "You're building product marketing from scratch, which is the part I enjoy most. "
              "I've applied; would you be open to 15 minutes to learn more?")


def sample_jobs():
    return [
        mkjob(company="Acme", title="Senior Product Marketing Manager", external_id="a1"),
        mkjob(company="Acme", title="Senior Product Marketing Manager", external_id="a2"),           # same company + role
        mkjob(company="Google", title="Product Marketing Manager", external_id="g1"),                 # blocklist
        mkjob(company="McKinsey & Company", title="Product Marketing Manager", external_id="m1"),
        mkjob(company="Chime", title="Product Marketing Manager", external_id="c1"),                  # active thread
        mkjob(company="NoVisa", title="Product Marketing Manager", external_id="n1", desc="We are unable to sponsor."),
        mkjob(company="Staffing", title="Product Marketing Manager (Contract)", external_id="s1"),
        mkjob(company="Backend", title="Staff Backend Engineer", external_id="b1"),                  # silent prefilter
        mkjob(company="Weak", title="Marketing Manager", external_id="w1"),                          # < 5 -> dropped (logged)
        mkjob(company="Mid", title="Marketing Manager", external_id="mid1"),                         # 6 -> review
        mkjob(company="Remo", title="Growth Marketing Manager", external_id="r1", location="Remote - US"),   # remote -> review
        mkjob(company="Wd", title="Product Marketing Manager", external_id="wd1", ats="workday", source="workday"),   # workday -> review
    ]


def test_phase1_prepares_everything_submits_and_sends_nothing(monkeypatch):
    env = Env(monkeypatch, sample_jobs(), 1)
    pipeline.run()
    by = env.by()
    assert all(s is False for _, s in env.submits) and env.sent == []                  # nothing submitted, nothing emailed
    a = by[("Acme", "a1")]
    assert a.route == "auto" and a.status == "prepared" and a.resume_path.endswith(".pdf") and "Acme_Senior_Product_Marketing_Manager" in a.resume_path
    assert a.email_draft.startswith("Subject:") and a.contact["email"] == "acme@x.com" and a.outreach_status == "drafted"
    assert by[("Acme", "a2")].status == "skipped"
    assert by[("Google", "g1")].status == "reserved" and not by[("Google", "g1")].resume_path and not by[("Google", "g1")].email_draft
    assert by[("McKinsey & Company", "m1")].status == "reserved"
    assert by[("Chime", "c1")].status == "flagged" and by[("Chime", "c1")].reason.startswith("New Chime role posted. Held because your")
    assert by[("NoVisa", "n1")].status == "skipped" and by[("Staffing", "s1")].status == "skipped"
    assert ("Backend", "b1") not in by
    assert by[("Weak", "w1")].status == "dropped" and "3.0" in by[("Weak", "w1")].reason        # drops are logged with the reason
    assert by[("Mid", "mid1")].route == "review"
    assert by[("Remo", "r1")].route == "review" and "remote" in by[("Remo", "r1")].reason
    assert by[("Wd", "wd1")].route == "review" and "workday" in by[("Wd", "wd1")].reason
    st = state.State()
    assert st.load_package(by[("Acme", "a1")].job.role_key)["email"]                    # package saved for one-click approval
    env.logged.clear(); pipeline.run()
    assert env.logged == []                                                             # nothing re-processed


def test_phase2_submits_only_after_notion_approval_then_emails(monkeypatch):
    env = Env(monkeypatch, [mkjob(company="Acme", title="Senior Product Marketing Manager", external_id="a1")], 2)
    monkeypatch.setattr(pipeline.outreach, "verify_sender", lambda: "sb2774@cornell.edu")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k"); monkeypatch.setenv("NOTION_TOKEN", "t"); monkeypatch.setenv("NOTION_DATABASE_ID", "d")
    monkeypatch.setattr(pipeline.notion, "available", lambda: True)
    config.guardrails()["acknowledge_empty_excluded_targets"] = True
    pipeline.run()
    assert env.submits == [("Acme", False)] and env.sent == []                          # prepared, awaiting your click
    key = env.logged[0].job.role_key
    monkeypatch.setattr(pipeline.notion, "approved_rows", lambda: [{"page_id": "p1", "job_key": key}])
    pipeline.run()
    assert ("Acme", True) in env.submits and env.sent == ["acme@x.com"]
    assert ("p1", {"Status": "submitted", "Reason": "submitted after your approval"}) in env.updates
    assert any(kw.get("Status") == "emailed" for _, kw in env.updates)
    pipeline.run()
    assert env.submits.count(("Acme", True)) == 1                                       # never twice


def test_phase2_approval_of_workday_or_blocklisted_is_refused(monkeypatch):
    env = Env(monkeypatch, [], 2)
    monkeypatch.setattr(pipeline.outreach, "verify_sender", lambda: "sb2774@cornell.edu")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k"); monkeypatch.setattr(pipeline.notion, "available", lambda: True)
    config.guardrails()["acknowledge_empty_excluded_targets"] = True
    st = state.State()
    for co, ats in (("Wd", "workday"), ("Google", "ashby")):
        j = mkjob(company=co, title="Product Marketing Manager", ats=ats)
        st.save_package(j.role_key, {"job": pipeline.job_to_dict(j), "family": "pmm", "picks": {}, "email": None, "contact": None})
    st.save()
    monkeypatch.setattr(pipeline.notion, "approved_rows", lambda: [{"page_id": "w", "job_key": mkjob(company="Wd", title="Product Marketing Manager").role_key},
                                                                    {"page_id": "g", "job_key": mkjob(company="Google", title="Product Marketing Manager").role_key}])
    pipeline.run()
    assert env.submits == [] and {u[0] for u in env.updates} == {"w", "g"}


def test_phase3_needs_sandip_flag(monkeypatch):
    monkeypatch.setenv("JOBBOT_PHASE", "3"); config.reset_caches()
    with pytest.raises(ValueError):
        config.phase()


def test_phase3_auto_submits_unflagged_only_and_respects_cap(monkeypatch):
    jobs = [mkjob(company=f"Co{i}", title="Product Marketing Manager", external_id=str(i)) for i in range(4)]
    jobs.append(mkjob(company="Remo", title="Growth Marketing Manager", external_id="r", location="Remote - US"))
    env = Env(monkeypatch, jobs, 3)
    config.guardrails()["daily_apps_cap"] = 2
    monkeypatch.setattr(pipeline.outreach, "verify_sender", lambda: "sb2774@cornell.edu")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k"); monkeypatch.setattr(pipeline.notion, "available", lambda: True)
    config.guardrails()["acknowledge_empty_excluded_targets"] = True
    pipeline.run()
    real = [c for c, s in env.submits if s]
    assert len(real) == 2 and "Remo" not in real                                         # cap 2; remote never auto
    assert len(env.sent) == 2


def test_preflight_blocks_phase2_without_safety_rails(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "NOTION_TOKEN"): monkeypatch.delenv(k, raising=False)
    with pytest.raises(pipeline.PreflightError) as e:
        pipeline.preflight(2)
    msg = str(e.value)
    assert "excluded_targets" in msg and "ANTHROPIC" in msg and "NOTION" in msg and "Gmail" in msg


def test_email_blocked_for_reserved_companies(monkeypatch):
    for co in ("Google", "Chime", "McKinsey & Company"):
        assert pipeline.blocked_for_contact(mkjob(company=co))
    assert not pipeline.blocked_for_contact(mkjob(company="Acme"))
