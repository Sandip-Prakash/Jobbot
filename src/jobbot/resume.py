"""Tailored one-page resume, generated with Sandip's own engine (resume_engine/build_cornell.py) from a JSON spec.
Fonts/margins are never touched: when the engine warns or the page spills we swap bullets to shorter variants of the same fact."""
from __future__ import annotations
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from . import config
from .models import Job

ENGINE = config.ROOT / "resume_engine" / "build_cornell.py"
FAMILIES = ("pmm", "pm", "creative")


class ResumeError(RuntimeError):
    pass


def clean_title(raw: str) -> str:
    t = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", raw)
    t = re.split(r"\s+[-–—|@]\s+|,\s*(?:remote|new york|nyc|us\b)", t, maxsplit=1, flags=re.I)[0]
    t = re.sub(r"\s+", " ", t).strip(" -–—,")
    small = {"and", "of", "the", "for", "in", "to", "a", "&"}
    words = [w if (w.isupper() and len(w) <= 4) or "/" in w else (w.lower() if w.lower() in small and i else w[:1].upper() + w[1:])
             for i, w in enumerate(t.split())]
    return " ".join(words)[:70]


def safe(s: str, n: int = 40) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:n] or "X"


def file_name(job: Job) -> str:
    return f"Sandip_Prakash_Resume_{safe(job.company, 30)}_{safe(clean_title(job.title), 40)}.pdf"


def usable(allow_drafts: bool) -> dict:
    return {b["id"]: b for b in config.bank()["bullets"] if b.get("approved") or allow_drafts}


@dataclass
class Result:
    pdf: Path
    spec: dict
    family: str
    draft_ids: list = field(default_factory=list)       # unapproved bullets used (phase 1 only)
    notes: list = field(default_factory=list)


def _rank(b: dict, family: str, jd: str, picks: list[str]) -> float:
    s = b.get("pri", {}).get(family, 0)
    s += sum(1 for t in b["tags"] if t.lower() in jd) * 0.7
    if b["id"] in picks:
        s += 10
    return s


def skills_line(family: str, jd: str) -> str:
    bank = config.bank()
    vocab = bank["skills_vocab"]
    front = []
    for kw, item in vocab.items():
        if kw in jd and item not in front:
            front.append(item)
    items = list(dict.fromkeys(front[:5] + bank["skills_default"][family]))
    out, n = [], 0
    for it in items:
        if n + len(it) + 2 > 118:    # keep the line to ~1 line
            break
        out.append(it); n += len(it) + 2
    return ", ".join(out)


def build_spec(job: Job, family: str, chosen: dict[str, list[str]], vidx: dict[str, int], allow_drafts: bool) -> dict:
    bank = config.bank()
    by_id = usable(allow_drafts)
    spec = {"summary": bank["summaries"][family].format(title=clean_title(job.title)), "jobs": [], "projects": [],
            "leadership": bank["leadership"], "skills": skills_line(family, f"{job.title} {job.description}".lower())}
    for oid, o in bank["orgs"].items():
        bl = [by_id[i]["variants"][min(vidx.get(i, 0), len(by_id[i]["variants"]) - 1)] for i in chosen[oid]]
        spec["jobs" if o["section"] == "jobs" else "projects"].append([o["name"], o["desc"], o["loc"], o["titles"][family], o["dates"], bl])
    return spec


def run_engine(spec: dict, out_pdf: Path) -> tuple[int, list[str]]:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    sp = out_pdf.with_suffix(".json")
    sp.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf8")
    r = subprocess.run([sys.executable, "-I", str(ENGINE), str(sp), str(out_pdf)], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise ResumeError(f"engine failed: {r.stderr[-400:]}")
    warns = [l.strip() for l in r.stdout.splitlines() if l.startswith("  ")]
    pages = int(re.search(r"pages:\s*(\d+)", r.stdout).group(1))
    return pages, warns


def build_resume(job: Job, family: str, out_dir: Path, picks: dict | None = None, allow_drafts: bool = True, max_rounds: int = 25) -> Result:
    if family not in FAMILIES:
        family = "pmm"
    bank = config.bank()
    by_id = usable(allow_drafts)
    jd = f"{job.title} {job.description}".lower()
    flat_picks = [i for ids in (picks or {}).values() for i in ids]
    pools, chosen, vidx = {}, {}, {}
    for oid, o in bank["orgs"].items():
        pools[oid] = sorted((b["id"] for b in by_id.values() if b["org"] == oid), key=lambda i: -_rank(by_id[i], family, jd, flat_picks))
        if len(pools[oid]) < 1:
            raise ResumeError(f"no usable bullets for {oid}")
        chosen[oid] = pools[oid][: o["count"]]
    pdf = out_dir / file_name(job)
    notes: list[str] = []

    for _ in range(max_rounds):
        spec = build_spec(job, family, chosen, vidx, allow_drafts)
        pages, warns = run_engine(spec, pdf)
        if pages == 1 and not warns:
            drafts = sorted({i for ids in chosen.values() for i in ids if not by_id[i].get("approved")})
            return Result(pdf, spec, family, drafts, notes)
        changed = False
        for w in warns:                                   # fix the exact bullet the engine complained about
            frag = w.split(": ", 1)[-1]
            for oid, ids in chosen.items():
                for i in list(ids):
                    cur = by_id[i]["variants"][min(vidx.get(i, 0), len(by_id[i]["variants"]) - 1)]
                    if cur.startswith(frag) or frag.startswith(cur[:50]):
                        if vidx.get(i, 0) + 1 < len(by_id[i]["variants"]):
                            vidx[i] = vidx.get(i, 0) + 1; notes.append(f"{i}: variant {vidx[i]}")
                        else:                             # no variant fits: swap in the next-best bullet from the same org
                            rest = [x for x in pools[oid] if x not in ids]
                            ids.remove(i)
                            if rest: ids.append(rest[0])
                            notes.append(f"{i}: replaced")
                        changed = True
        if pages > 1 and not warns:                       # spill: shorten the longest bullet that still has a shorter variant
            cands = [(len(by_id[i]["variants"][vidx.get(i, 0)]), i) for ids in chosen.values() for i in ids
                     if vidx.get(i, 0) + 1 < len(by_id[i]["variants"])]
            if cands:
                _, i = max(cands); vidx[i] = vidx.get(i, 0) + 1; notes.append(f"{i}: shortened (spill)"); changed = True
            else:                                         # last resort: drop the lowest-priority bullet from the biggest org
                big = max(chosen, key=lambda o: len(chosen[o]))
                if len(chosen[big]) > 1:
                    notes.append(f"{chosen[big].pop()}: dropped (spill)"); changed = True
        if not changed:
            break
    raise ResumeError(f"could not fit one clean page: pages={pages} warnings={warns}")
