"""Shared twin state: tasks, dismissals, proposals, alert limits and the change log.

In the single-file prototype this lived in the browser (localStorage). Here it lives on
the server in one JSON file, so everyone using the same backend sees the same tasks.
UI-only preferences (screen, role, theme, simulated time) stay in the browser.
"""
from __future__ import annotations

import copy
import json
import os
import threading
import time
import random
import string
from pathlib import Path

STATE_FILE = Path(os.environ.get("TWIN_STATE_FILE", Path(__file__).parent.parent / "state.json"))

CFG_DEF = {"cut": 18, "created": 12, "fwd": 20, "ctry": 50, "milk": 120, "hvWait": 4,
           "ontime": 70, "fwdLate": 90, "fwdMin": 30, "zone": 25, "load": 1.25, "dayRate": 92, "prodDays": 5,
           "atRisk": 5, "staffHour": 15, "team": {}}   # who is in charge per rule, set on Settings: {rule: assign key}; empty = defaults (see teams.py)
# The old "wage" setting (S$ a month) became "dayRate" (S$ per person-day, UX fix 7). The old cost worked a month out as
# 52 weeks × 44 h ÷ 12 months ÷ 8 h a day = 23.83 working days, so the daily rate is the monthly wage ÷ that.
OLD_WORK_DAYS_PER_MONTH = 52 * 44 / 12 / 8


def migrate_cfg(cfg: dict) -> bool:
    """Convert an old monthly wage to the daily rate once and drop the old key. True if cfg changed."""
    if "wage" not in cfg:
        return False
    wage = cfg.pop("wage")
    if "dayRate" not in cfg:
        try:
            cfg["dayRate"] = max(20, min(1000, round(float(wage) / OLD_WORK_DAYS_PER_MONTH)))
        except (TypeError, ValueError):
            pass
    return True


# Settings rows picked from a list instead of typed (UX fix 7): key -> [[value, label]]
CFG_CHOICES = {"prodDays": [[5, "Weekdays (Mon–Fri)"], [7, "All 7 days (Mon–Sun)"]]}
# key, label, unit, used by, min, max, step
CFG_META = [
    ["cut", "Escalation cut-off on the planned day (assumption: forwarder cut-offs not confirmed)", "h (24 h clock)", "OUT-03", 12, 23, 1],
    ["created", "Late-created hour on the planned day", "h", "OUT-02", 8, 18, 1],
    ["fwd", "Overdue orders per forwarder", "orders", "OUT-04", 5, 100, 5],
    ["ctry", "Overdue orders per country", "orders", "OUT-05", 10, 200, 10],
    ["milk", "Milkrun carton with no order after", "minutes", "IN-04", 30, 480, 30],
    ["hvWait", "High-value delivery waiting longer than", "h", "IN-02", 1, 24, 1],
    ["ontime", "On-time target for a planned day (assumption, not confirmed)", "%", "MGR-01 and KPIs", 50, 100, 5],
    ["fwdLate", "Forwarder late share worth a review", "%", "MGR-02", 50, 100, 5],
    ["fwdMin", "Minimum orders for that forwarder review", "orders", "MGR-02", 10, 200, 10],
    ["zone", "Share of receipts to SEQ / HBS zones", "%", "MGR-03", 10, 60, 5],
    ["load", "Workload vs the week average", "× average", "MGR-04 and KPIs", 1.05, 2, 0.05],
    ["dayRate", "Cost of one extra person for a day (assumption)", "S$ / person-day", "Staffing what-if", 20, 1000, 1],
    ["prodDays", "Base productivity on", "", "Staffing what-if", 5, 7, 2],
    ["atRisk", "Goal bar: at risk when the projection misses the target by up to", "points (count goals: items, or 10% of the target if larger)", "Priorities goal bar", 1, 20, 1],
    ["staffHour", "Staffing check hour: tomorrow’s people are projected from this hour (assumption)", "h (24 h clock)", "MGR-05", 12, 21, 1],   # UX fix 20
]


def new_id() -> str:
    return "t" + format(int(time.time() * 1000), "x") + "".join(random.choices(string.ascii_lowercase + string.digits, k=4))


def _empty() -> dict:
    # "cancelled": tasks cancelled on the Tasks page (UX fix 4), kept for their history and for Undo
    return {"tasks": [], "dismissed": [], "proposals": [], "cfg": copy.deepcopy(CFG_DEF), "log": [], "cancelled": []}


class Store:
    """Very small JSON-file store. One process; a lock keeps writes consistent."""

    def __init__(self, path: Path = STATE_FILE):
        self.path = path
        self.lock = threading.RLock()
        self.version = 0
        self.s = _empty()
        migrated = False
        if path.exists():
            try:
                with open(path) as f:
                    loaded = json.load(f)
                self.s.update({k: loaded[k] for k in self.s if k in loaded})
                old = dict(self.s.get("cfg", {}))
                migrated = migrate_cfg(old)
                self.s["cfg"] = {**CFG_DEF, **old}
            except (OSError, ValueError):
                pass
        for i, x in enumerate(self.s["tasks"]):
            x.setdefault("id", f"t{i}_{x.get('created')}")
            x.setdefault("parts", {})
        if migrated:                      # write the converted daily rate back once, without the old key
            self.save()

    def save(self) -> None:
        with self.lock:
            self.version += 1
            tmp = self.path.with_suffix(".tmp")
            with open(tmp, "w") as f:
                json.dump(self.s, f)
            tmp.replace(self.path)

    def reset(self) -> None:
        with self.lock:
            self.s = _empty()
            self.save()

    # shorthand
    @property
    def tasks(self) -> list[dict]:
        return self.s["tasks"]

    @property
    def dismissed(self) -> list[dict]:
        return self.s["dismissed"]

    @property
    def proposals(self) -> list[dict]:
        return self.s["proposals"]

    @property
    def cfg(self) -> dict:
        return self.s["cfg"]

    @property
    def log(self) -> list[dict]:
        return self.s["log"]


_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        _store = Store()
    return _store
