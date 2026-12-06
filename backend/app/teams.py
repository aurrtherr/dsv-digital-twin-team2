"""Who each rule's tasks go to (UX fix 1 follow-up, I24).

Each card carries its default team in `assign` (set in engine.py). The operations manager can
change it per rule on Settings; the choice is kept in cfg["team"] as {rule: [assign keys]}.
A changed rule gets the new teams on its cards, and its "Who does it" line says the same.
"""
from __future__ import annotations

from .engine import ASSIGN

# Default teams for every rule that can raise a card (same as the cards' own `assign`).
DEFAULT_TEAM: dict[str, list[str]] = {
    "IN-01": ["receiving"], "IN-02": ["receiving"], "IN-04": ["admin"], "IN-05": ["floor"],
    "OUT-01": ["transport"], "OUT-02": ["plan"], "OUT-03": ["out"], "OUT-04": ["transport"],
    "OUT-05": ["transport"], "OUT-06": ["packing"],
    "DQ-01": ["dq"], "DQ-02": ["dq"], "DQ-03": ["dq", "in"], "DQ-04": ["dq"],
    "MGR-01": ["mgr"], "MGR-02": ["mgr"], "MGR-03": ["mgr", "in"], "MGR-04": ["mgr", "plan"], "MGR-05": ["mgr"],
}


def names(keys: list[str]) -> str:
    n = [ASSIGN[k]["short"] for k in keys]
    if len(n) == 1:
        return n[0]
    from .i18n import Msg      # UX fix 16b: "A, B and C" as a message, so it is translated
    return Msg("common.teamsAnd", ", ".join(n[:-1]) + " and " + n[-1], a=n[:-1], b=n[-1])


def clean(rule: str, keys) -> list[str] | None:
    """A valid team list for a rule in ASSIGN order, or None if it is empty, unknown or the default."""
    if rule not in DEFAULT_TEAM:
        return None
    ks = [keys] if isinstance(keys, str) else list(keys or [])
    ks = [k for k in ASSIGN if k in ks]          # known keys only, fixed order, no duplicates
    if not ks or sorted(ks) == sorted(DEFAULT_TEAM[rule]):
        return None
    return ks


def overrides(cfg: dict) -> dict[str, list[str]]:
    """The manager's valid choices only (a plain key from older saves counts as a one-team list)."""
    out = {}
    for r, ks in (cfg.get("team") or {}).items():
        c = clean(r, ks)
        if c:
            out[r] = c
    return out


def apply_teams(cfg: dict, cards: list[dict]) -> list[dict]:
    ov = overrides(cfg)
    if not ov:
        return cards
    return [{**c, "assign": ov[c["rule"]], "doer": names(ov[c["rule"]])} if c["rule"] in ov else c for c in cards]


def team_rows(cfg: dict) -> list[dict]:
    """One row per rule for Settings: default and current teams, and whether the manager changed it."""
    from .screens.rules import RULES
    title = {r[0]: r[1] for r in RULES}
    ov = overrides(cfg)
    return [{"rule": r, "lab": title.get(r, ""), "def": d, "defText": names(d), "now": ov.get(r, d),
             "nowText": names(ov.get(r, d)), "changed": r in ov} for r, d in DEFAULT_TEAM.items()]
