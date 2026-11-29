"""Persistent state (JSON). In GitHub Actions it lives on the `jobbot-state` branch."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from . import config


class State:
    def __init__(self, path=None):
        self.path = path or (config.STATE_DIR / "state.json")
        self.d = {"jobs": {}, "roles": {}, "applied_by_day": {}, "emails_by_day": {}, "baselined": [],
                  "flags_sent": [], "contacted": {}, "dry_roles": [], "company_applied": {}, "email_sentences": [], "day": {}, "summary_pages": {}}
        if self.path.exists():
            self.d.update(json.loads(self.path.read_text(encoding="utf8")))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.d, indent=1, sort_keys=True), encoding="utf8")

    # --- time helpers
    @staticmethod
    def today() -> str:
        tz = ZoneInfo(config.profile().get("timezone", "America/New_York"))
        return datetime.now(tz).date().isoformat()

    # --- seen / dedupe
    def seen(self, posting_key: str) -> bool:
        return posting_key in self.d["jobs"]

    def mark_seen(self, posting_key: str, status: str):
        self.d["jobs"][posting_key] = {"status": status, "at": datetime.now(timezone.utc).isoformat()}

    def role_done(self, role_key: str, live: bool = True) -> bool:
        """True if we already applied (or attempted) this company+role. Dry-run sims only block other dry runs, never a live run."""
        return role_key in self.d["roles"] or (not live and role_key in self.d["dry_roles"])

    def mark_dry_role(self, role_key: str):
        if role_key not in self.d["dry_roles"]:
            self.d["dry_roles"].append(role_key)

    def mark_role(self, role_key: str, status: str):
        self.d["roles"][role_key] = {"status": status, "day": self.today()}

    # --- baseline (first run per source must not treat the whole board as new)
    def baselined(self, source_id: str) -> bool:
        return source_id in self.d["baselined"]

    def set_baselined(self, source_id: str):
        if source_id not in self.d["baselined"]:
            self.d["baselined"].append(source_id)

    # --- daily counters
    def applied_today(self) -> int:
        return self.d["applied_by_day"].get(self.today(), 0)

    def add_applied(self):
        t = self.today()
        self.d["applied_by_day"][t] = self.d["applied_by_day"].get(t, 0) + 1

    def emails_today(self) -> int:
        return self.d["emails_by_day"].get(self.today(), 0)

    def add_email(self):
        t = self.today()
        self.d["emails_by_day"][t] = self.d["emails_by_day"].get(t, 0) + 1

    # --- flags
    def flag_sent(self, key: str) -> bool:
        return key in self.d["flags_sent"]

    def add_flag(self, key: str):
        self.d["flags_sent"].append(key)

    # --- same-company 30-day rule
    def company_applied_within(self, company_key: str, days: int) -> str | None:
        from datetime import date
        d = self.d["company_applied"].get(company_key)
        if d and (date.fromisoformat(self.today()) - date.fromisoformat(d)).days < days:
            return d
        return None

    def mark_company_applied(self, company_key: str):
        self.d["company_applied"][company_key] = self.today()

    # --- email sentence history (no two emails may share more than one sentence)
    def remember_sentences(self, ss: list[str]):
        self.d["email_sentences"] = (self.d["email_sentences"] + ss)[-200:]

    # --- daily summary counters
    def bump(self, key: str, n: int = 1):
        day = self.d["day"].setdefault(self.today(), {})
        day[key] = day.get(key, 0) + n

    def day_stats(self) -> dict:
        return self.d["day"].setdefault(self.today(), {})

    def add_top(self, score: float, label: str, url: str):
        day = self.day_stats(); top = day.setdefault("top", [])
        top.append([score, label, url]); top.sort(key=lambda x: -x[0]); del top[3:]

    # --- packages (everything needed to submit after a one-click approval)
    @property
    def pkg_dir(self):
        return self.path.parent / "packages"

    def save_package(self, role_key: str, pkg: dict):
        import hashlib
        self.pkg_dir.mkdir(parents=True, exist_ok=True)
        (self.pkg_dir / (hashlib.sha1(role_key.encode()).hexdigest()[:16] + ".json")).write_text(json.dumps(pkg, indent=1, default=str), encoding="utf8")

    def load_package(self, role_key: str) -> dict | None:
        import hashlib
        f = self.pkg_dir / (hashlib.sha1(role_key.encode()).hexdigest()[:16] + ".json")
        return json.loads(f.read_text(encoding="utf8")) if f.exists() else None
