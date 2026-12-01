"""Screen: Settings and limits (view id "settings").
"""
from __future__ import annotations

from ..engine import Ctx, Snap


def v_settings(ctx: Ctx, snap: Snap, p: dict) -> dict:
    from ..engine import ASSIGN
    from ..state import CFG_CHOICES, CFG_DEF, CFG_META
    from ..teams import team_rows
    can = ctx.role == "mgr" and ctx.can_act()
    return {"can": can, "rows": [{"k": k, "lab": lab, "unit": unit, "rule": rule, "min": mn, "max": mx, "step": st, "value": ctx.cfg[k],
                                  "def": dict(CFG_CHOICES[k]).get(CFG_DEF[k], CFG_DEF[k]) if k in CFG_CHOICES else CFG_DEF[k],
                                  "opts": CFG_CHOICES.get(k), "changed": ctx.cfg[k] != CFG_DEF[k]} for k, lab, unit, rule, mn, mx, st in CFG_META],
            # who each rule's tasks go to (I24); options are every role and team the Approve dialog offers
            "teams": team_rows(ctx.cfg), "teamOpts": [[k, a["name"], a["short"]] for k, a in ASSIGN.items()]}
