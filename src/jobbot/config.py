"""Config loading. Everything user-editable lives in /config (YAML)."""
from __future__ import annotations
import os
from functools import lru_cache
from pathlib import Path
import yaml

ROOT = Path(os.environ.get("JOBBOT_ROOT", Path(__file__).resolve().parents[2]))
CONFIG_DIR = ROOT / "config"
STATE_DIR = ROOT / "state"
OUT_DIR = ROOT / "out"
HARD_DAILY_CEILING = 20  # spec: 15-20 per day, never more


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf8")) or {}


@lru_cache(maxsize=1)
def profile() -> dict:
    return _load("profile.yaml")


@lru_cache(maxsize=1)
def guardrails() -> dict:
    g = _load("guardrails.yaml")
    g["daily_apps_cap"] = min(int(g.get("daily_apps_cap", 15)), HARD_DAILY_CEILING)
    return g


@lru_cache(maxsize=1)
def companies() -> dict:
    return _load("companies.yaml")


@lru_cache(maxsize=1)
def bank() -> dict:
    return _load("facts_bank.yaml")


def phase() -> int:
    """1 dry run | 2 one-click approval | 3 auto. Phase 3 also needs phase3_approved_by_sandip: true."""
    ph = int(os.environ.get("JOBBOT_PHASE") or guardrails().get("phase_default", 1))
    if ph not in (1, 2, 3):
        raise ValueError(f"JOBBOT_PHASE must be 1, 2 or 3, got {ph}")
    if ph == 3 and not guardrails().get("phase3_approved_by_sandip"):
        raise ValueError("phase 3 (auto mode) needs `phase3_approved_by_sandip: true` in guardrails.yaml, set by Sandip")
    return ph


def mode() -> str:
    return {1: "phase1_dry_run", 2: "phase2_approval", 3: "phase3_auto"}[phase()]


def is_live() -> bool:
    """Anything beyond phase 1 can submit/send (phase 2 only after an explicit approval)."""
    return phase() >= 2


def reset_caches() -> None:
    for f in (profile, guardrails, companies, bank):
        f.cache_clear()
