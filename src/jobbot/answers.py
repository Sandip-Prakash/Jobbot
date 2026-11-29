"""Form answers (spec section 3). Deterministic where possible; anything unclear returns None -> hold for review."""
from __future__ import annotations
import re
from dataclasses import dataclass
from . import config, grounding, llm
from .models import Job, norm


@dataclass
class Answer:
    value: str | None          # None => cannot answer safely
    hold_reason: str = ""


STORY = re.compile(r"tell us about yourself|about yourself|why (?:do you want|are you interested|us\b|this company|\w+\?)|what (?:excites|draws|attracts|motivates)|tell us (?:about a time|a story)|describe a time|why would you|cover letter|passion|in your own words|what interests you", re.I)


def salary_pick(lo: float | None, hi: float | None) -> int | None:
    """Upper-middle of the posted band."""
    if not lo or not hi:
        return None
    s = config.profile()["answers"]
    step = s.get("salary_round_to", 1000)
    return int(round((lo + (hi - lo) * s.get("salary_percentile", 0.7)) / step) * step)


def needs_story(question: str) -> bool:
    return bool(STORY.search(question or ""))


_EEO = re.compile(r"gender|race|ethnic|veteran|disabilit|sexual orientation|pronoun|hispanic|lgbt|transgender", re.I)


# Work samples / take-homes / portfolio links / video answers / "share a ... thread" tasks always stop the application (Handoff v2 s4).
STOP = re.compile(r"work sample|take[- ]?home|case study exercise|portfolio|video (?:response|introduction|answer)|record (?:a )?video|loom|share (?:a|your) .{0,25}(?:thread|chat|link)|writing sample|assignment|upload .{0,20}(?:sample|deck)|github link", re.I)


def answer(question: str, options: list[str] | None, job: Job, is_required: bool = True) -> Answer:
    q = norm(question)
    A = config.profile()["answers"]
    p = config.profile()
    opt = lambda *keys: next((o for o in (options or []) if any(norm(k) == norm(o) or norm(k) in norm(o) for k in keys)), None)

    if STOP.search(question):
        return Answer(None, f"work-sample / portfolio / video-type request: {question[:70]}")
    if re.search(r"sponsor", q):                             # ALWAYS yes
        return Answer(opt("yes") or A["requires_sponsorship"])
    if re.search(r"(authorized|eligible|legally|right) to work|work authorization|legally permitted", q):
        return Answer(opt("yes") or A["authorized_to_work"])
    if _EEO.search(question):
        return Answer(opt("decline", "prefer not", "i don t wish", "do not wish") or A["eeo"])
    if re.search(r"\bfirst name\b", q): return Answer(p["first_name"])
    if re.search(r"\blast name\b|surname", q): return Answer(p["last_name"])
    if re.search(r"full name|^name$|your name", q): return Answer(p["name"])
    if re.search(r"\bemail\b", q): return Answer(p["email"])
    if re.search(r"phone|mobile", q): return Answer(p["phone"])
    if re.search(r"linkedin", q): return Answer(p["linkedin"])
    if re.search(r"relocat", q): return Answer(opt("yes") or "Yes, open to relocation anywhere in the US")
    if re.search(r"current location|currently (?:located|based)|where are you (?:based|located)|\bcity\b|location", q): return Answer(A["location"])
    if re.search(r"years of (relevant |professional |work |marketing )?experience|how many years", q): return Answer(A["years_experience"])
    if re.search(r"start date|available to start|notice period|when can you start", q): return Answer(A["start_date"])
    if re.search(r"how did you hear|where did you (hear|find)", q):
        return Answer(opt("company website", "careers", "job board", "other", "linkedin") or "Company careers page")
    if re.search(r"salary|compensation|pay expectation|desired (base|pay)|expected (base|pay)", q):
        v = salary_pick(job.comp_min, job.comp_max)
        return Answer(str(v)) if v else Answer(A["salary_no_band"])
    if re.search(r"highest (level of )?education|degree", q): return Answer(A["education_highest"])
    if re.search(r"privacy|consent|acknowledge|i agree|certify|accurate", q) and options is None:
        return Answer("Yes")
    if needs_story(question):
        return Answer(None, "needs a personal story - held for Sandip")
    return Answer(None, f"cannot answer from confirmed facts: {question[:80]}")


def short_answer(question: str, job: Job, max_words: int = 90) -> Answer:
    """Free-text 'short answer' built only from the bank; grounded and checked, otherwise held."""
    if needs_story(question):
        return Answer(None, "needs a personal story - held for Sandip")
    if not llm.available():
        return Answer(None, "free-text answer needs LLM; held")
    bank = "\n".join(f"- {b['variants'][0]}" for b in config.bank()["bullets"] if b.get("approved"))
    sys_ = ("Answer a job-application question in <= %d words, first person, plain and specific. Use ONLY facts in the supplied bullets. "
            "Never mention visas, sponsorship or relocation. Never invent numbers, tools or certifications. If the bullets don't support an honest answer, reply exactly: HOLD." % max_words)
    txt = llm.complete(sys_, f"Facts:\n{bank}\n\nCompany: {job.company}\nRole: {job.title}\nQuestion: {question}", max_tokens=300).strip()
    if txt == "HOLD" or grounding.check(txt):
        return Answer(None, f"could not ground answer: {grounding.check(txt) or 'model held'}")
    return Answer(txt)
