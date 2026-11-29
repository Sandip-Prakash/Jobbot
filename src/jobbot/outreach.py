"""Warm, specific 4-sentence outreach (Handoff v2 section 9), sent only from Sandip's Cornell address.
No LLM key => no draft (a template cannot be warm or specific, so we do not fake it)."""
from __future__ import annotations
import base64
import os
import re
from email.message import EmailMessage
from . import config, grounding, http, llm
from .models import Job

EMPHASIS = {  # JD keyword -> lead-number row (Handoff v2 s9 table)
    "founding": ("founding", "first marketer", "first hire", "0 to 1", "0-to-1", "build from scratch", "first product marketer", "zero to one"),
    "sales": ("pipeline", "sales", "revenue", "enablement", "quota"),
    "growth": ("growth", "performance", "lifecycle", "conversion", "acquisition", "roas", "paid", "retention"),
    "research": ("customer insight", "research", "voice of customer", "discovery", "interviews"),
    "ai_technical": ("ai", "llm", "agent", "technical", "engineer", "machine learning", "developer"),
    "creative": ("creative", "content", "video", "brand", "storytell", "ads"),
    "team": ("manage a team", "lead a team", "people manager", "direct reports", "leadership"),
}
FLUFF = re.compile(r"passionate about|i'd love to leverage|i would love to leverage|leverage|synergy|circle back|hope this (?:email )?finds you|reaching out", re.I)


def pick_lead(job: Job, picks: dict, allow_drafts: bool) -> tuple[str, list[dict]]:
    jd = f"{job.title} {job.description}".lower()
    scores = {k: sum(jd.count(w) for w in ws) for k, ws in EMPHASIS.items()}
    order = sorted(scores, key=lambda k: -scores[k]) or ["ai_technical"]
    bullets = [b for b in config.bank()["bullets"] if b.get("pitch") and (b.get("approved") or allow_drafts)]
    flat = {i for ids in picks.values() for i in ids}
    ok = lambda b: 1 <= len(grounding.numbers(b["pitch"])) <= 2
    for k in order:
        c = [b for b in bullets if k in b.get("lead", []) and ok(b)]
        c.sort(key=lambda b: (b["id"] in flat, b.get("approved", False)), reverse=True)
        if c and scores[k] > 0:
            return k, c[:3]
    c = [b for b in bullets if ok(b)]
    return "ai_technical", c[:3]


def words(s: str) -> int:
    return len(re.findall(r"\S+", s))


def split_greeting(body: str) -> tuple[str, str]:
    m = re.match(r"\s*((?:Hi|Hello|Hey)\s+[^,\n]{1,40},)\s*(.*)", body.strip(), re.S)
    return (m.group(1), m.group(2)) if m else ("", body.strip())


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text.strip())) if s.strip()]


def validate(body: str, subject: str = "", previous: list[str] | None = None) -> list[str]:
    greet, rest = split_greeting(body)
    ss = sentences(rest)
    probs = []
    if not greet: probs.append("missing 'Hi <name>,' greeting")
    if len(ss) != 4: probs.append(f"need exactly 4 sentences, got {len(ss)}")
    if words(greet + " " + rest) >= 90: probs.append(f"{words(greet + ' ' + rest)} words (must be under 90)")
    if "—" in body or "—" in subject: probs.append("em-dash")
    if FLUFF.search(body): probs.append("fluff phrase")
    n = len(grounding.numbers(body))
    if not 1 <= n <= 2: probs.append(f"need 1-2 numbers, found {n}")
    probs += grounding.check(body)
    if not re.search(r"I(?:'|’)ve applied", body): probs.append("must say 'I've applied'")
    if not re.search(r"15 min", body): probs.append("must ask for 15 minutes")
    if subject and (words(subject) > 9 or not subject.strip()): probs.append("subject too long/empty")
    if previous:
        norm_s = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower())
        shared = [s for s in ss if norm_s(s) in {norm_s(p) for p in previous}]
        if len(shared) > 1: probs.append(f"shares {len(shared)} sentences with an earlier email")
    return probs


SYSTEM = """You write one short, warm, human cold email from Sandip to a hiring contact. It must read like a note from a curious person, not a mass mailing.
EXACTLY four sentences after the greeting "Hi <first name>,", under 90 words in total:
1. A warm, specific opener showing Sandip actually looked: one concrete detail from the role or the company's product (use only what the job description gives; do not invent facts about the person).
2. A line only Sandip could say, with the lead achievement given (use its number; 1-2 numbers in the whole email, no others), told as a story.
3. Why it matters to them: connect that number to the job's main need.
4. "I've applied" then ask: "Would you be open to 15 minutes to learn more?" (or "15 min to learn more?").
Rules: never mention sponsorship, visas, work authorization or relocation. No em-dashes. No "passionate about", "leverage", "synergy" or similar fluff. Plain words.
Do not reuse the wording of the sentences listed under AVOID. Reply JSON: {"subject": "<short specific subject, max 8 words>", "body": "<greeting + 4 sentences>"}"""


def draft(job: Job, contact: dict, picks: dict, previous: list[str], allow_drafts: bool) -> tuple[str, str, dict]:
    """-> (subject, body incl. sign-off, meta). Raises ValueError when no safe draft exists."""
    if not llm.available():
        raise ValueError("no LLM key: outreach drafts need it (a template cannot be warm or specific)")
    kind, leads = pick_lead(job, picks, allow_drafts)
    if not leads:
        raise ValueError("no usable lead achievement")
    last = ""
    for lead in leads:
        for attempt in range(2):
            d = llm.complete_json(SYSTEM, f"Contact first name: {contact.get('first_name') or 'there'}\nContact title: {contact.get('title','')}\n"
                                  f"Role: {job.title} at {job.company}\nJob description excerpt:\n{job.description[:3500]}\n\nLEAD ACHIEVEMENT ({kind}): {lead['pitch']}\n"
                                  f"AVOID these sentences:\n" + "\n".join(previous[-12:]) + (f"\nPrevious attempt failed: {last}" if last else ""), max_tokens=400, temperature=0.8)
            body, subj = (d.get("body") or "").strip(), (d.get("subject") or f"{job.title}").strip()
            probs = validate(body, subj, previous)
            if not probs:
                return subj, body + "\n\nBest,\nSandip", {"lead": lead["id"], "emphasis": kind, "draft_bullet": not lead.get("approved")}
            last = "; ".join(probs)
    raise ValueError("no draft passed validation: " + last)


# ---------------- Gmail (Cornell Workspace account only) ----------------
class GmailBlocked(RuntimeError):
    pass


def gmail_available() -> bool:
    return all(os.environ.get(k) for k in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN"))


def _gmail_token() -> str:
    r = http.request("POST", "https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["GMAIL_CLIENT_ID"], "client_secret": os.environ["GMAIL_CLIENT_SECRET"],
        "refresh_token": os.environ["GMAIL_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise GmailBlocked(f"Google refused the OAuth token ({r.status_code}): {r.text[:200]}. If this is Cornell Workspace policy, STOP and tell Sandip; do not switch accounts.")
    return r.json()["access_token"]


def verify_sender() -> str:
    """Raise unless the authorized mailbox is exactly Sandip's Cornell address. Never silently fall back to another account."""
    want = config.profile()["email"].lower()
    r = http.get("https://gmail.googleapis.com/gmail/v1/users/me/profile", headers={"Authorization": f"Bearer {_gmail_token()}"})
    if r.status_code != 200:
        raise GmailBlocked(f"Gmail API refused ({r.status_code}): {r.text[:200]}")
    got = r.json().get("emailAddress", "").lower()
    if got != want:
        raise GmailBlocked(f"authorized mailbox is {got}, expected {want}")
    return got


def send_gmail(to: str, subject: str, body: str) -> str:
    m = EmailMessage()
    m["To"], m["Subject"], m["From"] = to, subject, config.profile()["email"]
    m.set_content(body)
    raw = base64.urlsafe_b64encode(m.as_bytes()).decode()
    r = http.request("POST", "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                     headers={"Authorization": f"Bearer {_gmail_token()}"}, json={"raw": raw})
    r.raise_for_status()
    return r.json().get("id", "")
