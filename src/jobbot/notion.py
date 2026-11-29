"""Notion review queue (Handoff v2 section 10). Every decision also goes to out/log.jsonl so nothing is lost if Notion is down."""
from __future__ import annotations
import json
import os
from datetime import datetime, timezone
from . import config, http
from .models import Decision

API = "https://api.notion.com/v1"
VER = "2022-06-28"
STATUSES = ["prepared", "approved", "submitted", "emailed", "replied", "held", "dropped", "skipped", "reserved", "flagged", "failed", "dry_run"]
ROUTES = ["auto", "review", "dropped", "held-active-thread", "reserved", "skipped", "summary"]


def _h():
    return {"Authorization": f"Bearer {os.environ['NOTION_TOKEN']}", "Notion-Version": VER, "Content-Type": "application/json"}


def available() -> bool:
    return bool(os.environ.get("NOTION_TOKEN") and os.environ.get("NOTION_DATABASE_ID"))


def _txt(s) -> dict:
    s = str(s or "")[:1990]
    return {"rich_text": [{"text": {"content": s}}]} if s else {"rich_text": []}


def _sel(s) -> dict:
    return {"select": {"name": str(s)[:90]}} if s else {"select": None}


def run_url() -> str:
    if os.environ.get("GITHUB_RUN_ID"):
        return f"{os.environ.get('GITHUB_SERVER_URL','https://github.com')}/{os.environ.get('GITHUB_REPOSITORY','')}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    return ""


def table_text(matches: list) -> str:
    return "\n".join(f"- {m.get('requirement','')} -> {m.get('evidence','')} | gap: {m.get('gap','')}" for m in matches)


def properties(d: Decision) -> dict:
    j, sd = d.job, d.score_detail
    pay = f"${j.comp_min:,.0f}-${j.comp_max:,.0f}" if j.comp_min and j.comp_max else ""
    now = datetime.now(timezone.utc).isoformat()
    return {
        "Name": {"title": [{"text": {"content": f"{j.company} — {j.title}"[:200]}}]},
        "Company": _txt(j.company), "Role": _txt(j.title), "URL": {"url": j.url or None},
        "Source": _sel(j.source), "ATS": _sel(j.ats), "Posted": {"date": {"start": j.posted_at.isoformat()} if j.posted_at else None},
        "Location": _txt(j.location), "Pay range": _txt(pay), "Sponsorship text": _txt(sd.get("sponsor_text", "")),
        "Score": {"number": d.score}, "Requirement table": _txt(table_text(sd.get("matches", [])) + ("\nAdjustments: " + "; ".join(sd.get("adjustments", [])) if sd.get("adjustments") else "")),
        "Flags": _txt("; ".join(sd.get("flags", []))), "Route": _sel(d.route), "Status": _sel(d.status), "Reason": _txt(d.reason),
        "Resume": _txt(os.path.basename(d.resume_path) + (f"  | run artifacts: {run_url()}" if d.resume_path and run_url() else "")),
        "Form answers": _txt(d.apply_note), "Email draft": _txt(d.email_draft),
        "Recipient": _txt(f"{d.contact.get('name','')} | {d.contact.get('title','')} | {d.contact.get('email','')} [{d.contact.get('kind','')}]" if d.contact else ""),
        "Outreach": _sel(d.outreach_status), "Job key": _txt(j.role_key), "Phase": _sel(config.mode()),
        "Updated": {"date": {"start": now}},
    }


def _jsonl(rec: dict):
    config.OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.OUT_DIR / "log.jsonl", "a", encoding="utf8") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def log(d: Decision) -> str:
    """Create the row. Returns the Notion page id ('' if Notion is not configured)."""
    rec = d.to_dict(); rec["logged_at"] = datetime.now(timezone.utc).isoformat(); rec["phase"] = config.mode()
    _jsonl(rec)
    if not available():
        return ""
    r = http.request("POST", f"{API}/pages", headers=_h(), json={"parent": {"database_id": os.environ["NOTION_DATABASE_ID"]}, "properties": properties(d)})
    if r.status_code != 200:
        print(f"[notion] log failed {r.status_code}: {r.text[:200]}"); return ""
    page_id = r.json()["id"]
    if d.resume_path and os.path.exists(d.resume_path):
        try:
            attach_pdf(page_id, d.resume_path)
        except Exception as e:
            print(f"[notion] resume attach failed (artifact link still in row): {e}")
    return page_id


def attach_pdf(page_id: str, path: str) -> None:
    """Notion File Upload API: create -> send -> attach to the 'Resume PDF' files property."""
    name = os.path.basename(path)
    r = http.request("POST", f"{API}/file_uploads", headers=_h(), json={"filename": name, "content_type": "application/pdf"})
    r.raise_for_status()
    fid = r.json()["id"]
    h = {k: v for k, v in _h().items() if k != "Content-Type"}
    with open(path, "rb") as f:
        r = http.request("POST", f"{API}/file_uploads/{fid}/send", headers=h, files={"file": (name, f, "application/pdf")})
    r.raise_for_status()
    r = http.request("PATCH", f"{API}/pages/{page_id}", headers=_h(), json={"properties": {"Resume PDF": {"files": [{"type": "file_upload", "file_upload": {"id": fid}, "name": name}]}}})
    r.raise_for_status()


def update(page_id: str, **props) -> None:
    """update(page_id, Status='submitted', Reason='...')"""
    if not (available() and page_id):
        _jsonl({"update": page_id, **props}); return
    body = {}
    for k, v in props.items():
        body[k] = _sel(v) if k in ("Status", "Route", "Outreach") else _txt(v)
    r = http.request("PATCH", f"{API}/pages/{page_id}", headers=_h(), json={"properties": body})
    if r.status_code != 200:
        print(f"[notion] update failed {r.status_code}: {r.text[:200]}")


def approved_rows() -> list[dict]:
    """Rows Sandip set to Status=approved (the one-click approval in phase 2). -> [{page_id, job_key}]"""
    if not available():
        return []
    r = http.request("POST", f"{API}/databases/{os.environ['NOTION_DATABASE_ID']}/query", headers=_h(),
                     json={"filter": {"property": "Status", "select": {"equals": "approved"}}, "page_size": 50})
    if r.status_code != 200:
        print(f"[notion] query failed {r.status_code}: {r.text[:200]}"); return []
    out = []
    for p in r.json().get("results", []):
        jk = "".join(t["plain_text"] for t in p["properties"].get("Job key", {}).get("rich_text", []))
        out.append({"page_id": p["id"], "job_key": jk})
    return out


def upsert_daily_summary(st) -> None:
    """One row per day: postings found / filtered / prepared / submitted / emailed + top 3 to review first."""
    day = st.today(); s = st.day_stats()
    top = "\n".join(f"{i+1}. [{sc}] {lbl} {url}" for i, (sc, lbl, url) in enumerate(s.get("top", [])))
    text = (f"found {s.get('found',0)} | filtered {s.get('filtered',0)} | prepared {s.get('prepared',0)} | "
            f"submitted {s.get('submitted',0)} | emailed {s.get('emailed',0)}")
    props = {"Name": {"title": [{"text": {"content": f"Daily summary {day}"}}]}, "Route": _sel("summary"), "Status": _sel("prepared"),
             "Reason": _txt(text), "Flags": _txt("Top 3 to review first:\n" + top), "Phase": _sel(config.mode()), "Job key": _txt(f"summary|{day}")}
    _jsonl({"summary": day, "text": text, "top": s.get("top", [])})
    if not available():
        return
    pid = st.d["summary_pages"].get(day)
    if pid:
        r = http.request("PATCH", f"{API}/pages/{pid}", headers=_h(), json={"properties": props})
    else:
        r = http.request("POST", f"{API}/pages", headers=_h(), json={"parent": {"database_id": os.environ["NOTION_DATABASE_ID"]}, "properties": props})
        if r.status_code == 200:
            st.d["summary_pages"][day] = r.json()["id"]


def create_database(parent_page_id: str, title: str = "Jobbot Review Queue") -> str:
    sel = lambda opts: {"select": {"options": [{"name": o} for o in opts]}}
    rt = {"rich_text": {}}
    props = {"Name": {"title": {}}, "Company": rt, "Role": rt, "URL": {"url": {}}, "Source": {"select": {}}, "ATS": {"select": {}},
             "Posted": {"date": {}}, "Location": rt, "Pay range": rt, "Sponsorship text": rt, "Score": {"number": {"format": "number"}},
             "Requirement table": rt, "Flags": rt, "Route": sel(ROUTES), "Status": sel(STATUSES), "Reason": rt, "Resume": rt,
             "Resume PDF": {"files": {}}, "Form answers": rt, "Email draft": rt, "Recipient": rt, "Outreach": {"select": {}},
             "Job key": rt, "Phase": {"select": {}}, "Updated": {"date": {}}}
    r = http.request("POST", f"{API}/databases", headers=_h(), json={"parent": {"type": "page_id", "page_id": parent_page_id},
                     "title": [{"type": "text", "text": {"content": title}}], "properties": props})
    r.raise_for_status()
    return r.json()["id"]
