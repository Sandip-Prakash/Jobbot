"""Fit score 0-10 (Handoff v2 section 5): LLM judges fit and extracts facts; the adjustments are applied here, deterministically."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from . import config, llm
from .models import Job, norm

HAVE_MARKETING_YEARS, HAVE_TOTAL_YEARS = 5, 7
BONUS_KEYS = {"ai_product", "consumer_or_creative_tools", "b2b_saas_gtm", "founding_marketer", "sponsorship_available"}


@dataclass
class Score:
    score: float
    family: str                       # pmm | pm | creative
    method: str                       # llm | heuristic
    base: float = 0.0
    matches: list = field(default_factory=list)      # requirement -> evidence -> gap
    picks: dict = field(default_factory=dict)        # org -> [bullet ids]
    rationale: str = ""
    flags: list = field(default_factory=list)        # any flag forces the review queue
    adjustments: list = field(default_factory=list)
    drop_reason: str = ""
    needs_story: bool = False


def family_of(job: Job) -> str:
    t = norm(job.title)
    if any(k in t for k in ("creative", "creator", "forward deployed")):
        return "creative"
    if "product manager" in t or "product management" in t or "product operations" in t or "ai product" in t:
        return "pm"
    return "pmm"


def apply_adjustments(base: float, *, required_years, years_basis: str, domain_gap, mgmt_years, bonus: list, title: str) -> tuple[float, list, list, str]:
    """-> (score, adjustments, flags, drop_reason). Pure; unit-tested."""
    s, adj, flags, drop = base, [], [], ""
    if required_years:
        have = HAVE_MARKETING_YEARS if years_basis == "marketing" else HAVE_TOTAL_YEARS
        if required_years >= 10:
            drop = f"needs {required_years:g}+ years; Sandip has {have} ({years_basis})"
        elif required_years - have > 2:
            s -= 2; adj.append(f"-2: needs {required_years:g} yrs vs {have} {years_basis}")
    if domain_gap:
        s -= 1.5; adj.append(f"-1.5: domain gap ({domain_gap})"); flags.append(f"domain gap: {domain_gap}")
    if mgmt_years and mgmt_years >= 2:
        flags.append(f"needs {mgmt_years:g}+ yrs managing people (Sandip has ~1)")
    if any(b in BONUS_KEYS for b in (bonus or [])):
        s += 1; adj.append("+1: " + ", ".join(b for b in bonus if b in BONUS_KEYS))
    return max(0.0, min(10.0, round(s, 1))), adj, flags, drop


def _years(text: str):
    m = re.findall(r"(\d{1,2})\s*\+?\s*(?:or more\s+)?years", text or "", re.I)
    return max((int(x) for x in m), default=None)


def heuristic(job: Job) -> Score:
    """Fallback without an LLM key. Never trusted for auto-apply; phase 3 requires method == llm."""
    t, jd = norm(job.title), norm(job.description)
    s = 3.0
    if "product marketing" in t or "go to market" in t or "gtm" in t: s += 3
    elif any(k in t for k in ("growth", "lifecycle", "product manager", "marketing manager", "strategy", "creative")): s += 2
    for kw in ("positioning", "messaging", "launch", "pricing", "enablement", "ai", "b2b", "saas", "hubspot", "customer research", "experiment"):
        if kw in jd: s += 0.35
    ry = _years(job.description)
    fam = family_of(job)
    bonus = [k for k, w in (("ai_product", "ai"), ("b2b_saas_gtm", "saas")) if w in jd.split()]
    sc, adj, flags, drop = apply_adjustments(min(s, 8.5), required_years=ry, years_basis="marketing" if fam != "pm" else "total", domain_gap=None, mgmt_years=None, bonus=bonus, title=job.title)
    return Score(score=sc, family=fam, method="heuristic", base=round(s, 1), adjustments=adj, flags=flags, drop_reason=drop, rationale="keyword heuristic (no LLM key)")


SYSTEM = """You assess how well ONE job fits ONE candidate, using only the confirmed facts supplied. Never invent skills, tools, numbers or certifications.
NOT confirmed (treat as gaps if required): Adobe Creative Suite, Canva, hands-on Google Ads / LinkedIn Ads, HubSpot certification, channel management.
Candidate: 5 years marketing/GTM, 7+ years total including GM engineering; ~1 year managing people (28-person team).
Return base_score 0-10 for fit BEFORE adjustments (the caller applies years/domain/bonus adjustments itself).
Fill: required_years (number or null) and years_basis ("marketing" or "total"); domain_gap (short string for a HARD domain requirement such as automotive PMM, digital banking,
infra/security PMM to CIO/CISO buyers, life sciences; else null); people_mgmt_years (years of managing people required, else null);
bonus: any of ai_product, consumer_or_creative_tools, b2b_saas_gtm, founding_marketer, sponsorship_available.
family: pmm | pm | creative. picks: bullet ids per org chosen ONLY from the list. needs_story=true only if the application itself demands a personal story/essay."""


def score_llm(job: Job) -> Score:
    by_id = {b["id"]: b for b in config.bank()["bullets"]}
    facts = "\n".join(f"[{i}] ({b['org']}) {b['variants'][0]}" for i, b in by_id.items())
    user = f"""CANDIDATE FACTS:
{facts}

JOB: {job.title} at {job.company} ({job.location})
{job.description[:12000]}

JSON: {{"base_score": n, "family": "pmm|pm|creative", "required_years": n|null, "years_basis": "marketing|total", "domain_gap": str|null,
"people_mgmt_years": n|null, "bonus": [..], "matches": [{{"requirement": str, "evidence": str, "gap": str}}],
"picks": {{"<org>": [ids]}}, "rationale": str, "needs_story": bool}}"""
    d = llm.complete_json(SYSTEM, user, max_tokens=1800)
    orgs = config.bank()["orgs"]
    picks = {o: [i for i in ids if i in by_id and by_id[i]["org"] == o] for o, ids in (d.get("picks") or {}).items() if o in orgs}
    fam = d.get("family") if d.get("family") in ("pmm", "pm", "creative") else family_of(job)
    base = max(0.0, min(10.0, float(d.get("base_score", 0))))
    sc, adj, flags, drop = apply_adjustments(base, required_years=d.get("required_years"), years_basis=d.get("years_basis") or "marketing",
                                             domain_gap=d.get("domain_gap"), mgmt_years=d.get("people_mgmt_years"), bonus=d.get("bonus") or [], title=job.title)
    return Score(score=sc, base=base, family=fam, method="llm", matches=(d.get("matches") or [])[:8], picks=picks, rationale=str(d.get("rationale", ""))[:600],
                 flags=flags, adjustments=adj, drop_reason=drop, needs_story=bool(d.get("needs_story")))


def score_job(job: Job) -> Score:
    if llm.available():
        try:
            return score_llm(job)
        except Exception as e:
            h = heuristic(job); h.rationale += f" (LLM failed: {e})"[:200]; return h
    return heuristic(job)
