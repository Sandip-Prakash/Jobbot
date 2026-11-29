"""Never invent a claim, number, tool or certification (Handoff v2 sections 7, 9, 11)."""
from __future__ import annotations
import re
from . import config

_NUM = re.compile(r"(?<![A-Za-z])\d[\d,]*(?:\.\d+)?(?:%|x\b|\+|[MKB]\b)?")
_IDIOMS = re.compile(r"\b0\s?(?:→|->)\s?1\b|\b15[- ]min(?:ute)?s?\b", re.I)   # "0→1" and the "15 minutes" ask are not claims


def numbers(text: str) -> set[str]:
    out = set()
    for m in _NUM.findall(_IDIOMS.sub(" ", text or "")):
        m = m.strip().rstrip("+").replace(",", "")
        if m:
            out.add(m.lower())
    return out


def corpus() -> str:
    b = config.bank()
    parts = [v for x in b["bullets"] for v in x["variants"] + [x.get("pitch", "")]]
    parts += list(b["summaries"].values()) + b["leadership"] + [o["desc"] + o["dates"] for o in b["orgs"].values()]
    parts.append(str(config.profile().get("answers", "")))
    return "\n".join(parts)


def ungrounded_numbers(text: str, extra_allowed: str = "") -> list[str]:
    allowed = numbers(corpus() + "\n" + extra_allowed)
    return sorted(n for n in numbers(text) if n not in allowed)


def _rx(phrase: str) -> re.Pattern:
    tail = r"[a-z]*" if phrase.islower() or phrase.istitle() else ""
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(phrase) + tail + r"(?![A-Za-z0-9])", 0 if phrase.isupper() else re.I)


def banned_hits(text: str) -> list[str]:
    p = config.profile()
    return [x for x in p.get("banned_phrases", []) + p.get("unconfirmed", []) if _rx(x).search(text or "")]


def check(text: str, extra_allowed: str = "") -> list[str]:
    problems = []
    if (h := banned_hits(text)):
        problems.append(f"banned/unconfirmed: {h}")
    if (n := ungrounded_numbers(text, extra_allowed)):
        problems.append(f"numbers not in facts bank: {n}")
    return problems
