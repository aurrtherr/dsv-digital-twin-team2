"""Screen: Work (view id "work", UX fix 17): Priorities and Tasks on one page.

priorities.py and tasks.py stay the data sources (rules, numbers and who a card goes to are unchanged). This module
only puts them together and adds what the page needs: the three tab counts (To decide, In progress, Done), the tab
to open on, the cancelled tasks for Done, and the sidebar badge (Act now cards + overdue tasks).
"""
from __future__ import annotations

from ..engine import all_cards, Ctx, ROLES, Snap, todo
from ..i18n import M
from .common import card_view
from .priorities import v_priorities
from .tasks import status5, task_row, v_tasks


def act_now_cards(ctx: Ctx, snap: Snap) -> int:
    """Cards in Priorities' "Act now" group that are already a problem (red), the same split as v_priorities."""
    role = ctx.role
    cards = [c for c in all_cards(ctx, snap) if c["owner"] == role or c.get("proposer") == role]
    if ctx.mode == "next":
        cards = [c for c in cards if c.get("tier") != "prevent" or c["trig"] <= ctx.at]
    n = 0
    for c in cards:
        v = card_view(ctx, c, snap)
        if v["controls"]["kind"] in ("waitPropose", "viewOnly") or c.get("tier") == "prevent":
            continue
        n += v["state"] == "act"
    return n


def overdue_tasks(ctx: Ctx, t: int) -> int:
    """Open tasks past their due time that are this role's to do or that this role set."""
    role = ctx.role
    return sum(1 for x in ctx.store.tasks if x["created"] <= t and status5(ctx, x, t) == "over" and (todo(ctx, x, role, t) or x["by"] == role))


def work_badge(ctx: Ctx, snap: Snap) -> int:
    return act_now_cards(ctx, snap) + overdue_tasks(ctx, snap.t)


def v_work(ctx: Ctx, snap: Snap, p: dict) -> dict:
    t = snap.t
    pri = v_priorities(ctx, snap, p)
    tk = v_tasks(ctx, snap, p)
    tabs = {x["k"]: x for x in tk["tabs"]}
    # Done also lists cancelled tasks (with their history in the side panel); they are kept in the store for Undo
    cancelled = []
    for x in ctx.store.s.get("cancelled", []):
        if x["created"] <= t and x.get("cancelled", {}).get("t", 0) <= t:
            row = task_row(ctx, x, t)
            row.update(status={"st": "cancelled", "state": "info", "word": M("work.cancelled", "Cancelled")}, canEdit=False, canCancel=False)
            cancelled.append(row)
    for r in cancelled:
        tk["rows"][r["id"]] = r
    act = act_now_cards(ctx, snap)
    n_decide = sum(len(g["cards"]) for g in pri["groups"])
    return {
        "title": M("work.title", f"Tasks · {ROLES[ctx.role]['name']}", role=ROLES[ctx.role]["name"]),
        "pri": pri, "tasks": tk, "cancelled": [r["id"] for r in cancelled],
        "counts": {"decide": n_decide, "progress": tabs["open"]["n"],
                   "done": tabs["done"]["n"] + len(cancelled) + len(tk["dismissed"])},
        "actNow": act, "openOn": "decide" if act else "progress",
    }
