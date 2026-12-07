"""Request handling, independent of the web framework (so it can be tested directly).

`frame()` returns everything one screen render needs. The action functions change the
shared state and return a toast message plus an `undo` token the frontend can send back.
"""
from __future__ import annotations

import copy
from typing import Any

from .i18n import Day, DayS, Fix, Hm, M, When, to_store
from .dataset import T0, T1, get_dataset
from .engine import ASSIGN, ROLES, Ctx, all_cards, rules, same_before, snapshot, task_status, todo
from .fmt import day_label, day_of, fmt, hhmm, when
from .state import CFG_CHOICES, CFG_DEF, CFG_META, get_store, new_id
from .screens import (TL_NEXT, TL_PAST, VIEWS, asn_detail, lookup, order_detail, timeline, tl_window, whatif, work_badge)

NAV_GROUPS = [
    ["home", "Home", ["work", "dashboard"]],   # UX fix 18: Tasks first, Dashboard second. UX fix 17: Priorities and Tasks are one Work page (their routes open it)   # UX fix 5: Dashboard replaces the Operations overview tiles (shift stays reachable by link only)
    ["floor", "Floor", ["outbound", "inbound", "trace", "activity"]],
    ["analyse", "Analyse", ["trends", "whatif"]],
    ["setup", "Data & rules", ["checks", "rules", "settings"]],
]
# UX fix 11: each role's own screens (Home first) at the top of the sidebar; the rest sit under a collapsed "More".
# From the plan's role table, with Priorities + Tasks now one Work page (UX fix 17), shown as "Tasks" and first (UX fix 18).
ROLE_VIEWS = {
    "out": ["work", "dashboard", "outbound", "trace"],
    "plan": ["work", "dashboard", "outbound", "whatif"],
    "in": ["work", "dashboard", "inbound", "trace"],
    "mgr": ["work", "dashboard", "trends", "whatif", "settings"],
    "dq": ["work", "dashboard", "checks", "rules"],
}
VIEW_NAMES = [["work", "Tasks"], ["dashboard", "Dashboard"], ["outbound", "Outbound"], ["inbound", "Inbound"],
              ["trace", "Milkrun trace"], ["trends", "Trends"], ["whatif", "What-if"], ["checks", "Data checks"], ["rules", "Rules"],
              ["settings", "Settings"], ["activity", "Recent activity"]]
PROJ_VIEWS = ["priorities", "work", "shift", "atrisk", "outbound", "inbound", "trends"]


class ActionError(ValueError):
    pass


def _clamp_t(t: int) -> int:
    return max(T0, min(T1, int(t)))


def make_ctx(t: int, at: int | None, role: str) -> Ctx:
    if role not in ROLES:
        role = "out"
    t = _clamp_t(t)
    return Ctx(store=get_store(), t=t, at=None if at is None or int(at) == t else int(at), role=role)


def meta() -> dict:
    return {"T0": T0, "T1": T1, "roles": ROLES, "assign": ASSIGN, "views": VIEW_NAMES, "navGroups": NAV_GROUPS, "roleViews": ROLE_VIEWS,
            "projViews": PROJ_VIEWS, "cfgMeta": CFG_META, "cfgDef": CFG_DEF,
            "tlPast": {k: v[0] for k, v in TL_PAST.items()}, "tlNext": {k: v[0] for k, v in TL_NEXT.items()},
            "days": [[16 + k, day_label(16 + k).replace(" Aug", "")] for k in range(8)]}


FRAMES_MAX = 24   # hours per /api/frames request


def frames(t: int, ats: list[int | None], role: str, view: str, params: dict, ts: list[int] | None = None) -> dict:
    """Several hours of one screen in one response (UX fix 6b: the timeline pre-loads every visible hour).
    Each entry is exactly what /api/frame returns for that hour; at = None means now.
    With ts (I51), each entry is that simulated now instead (at = now): the browser pre-loads the whole week."""
    if len(ts or ats) > FRAMES_MAX:
        raise ActionError(M("svc.e.maxHours", f"At most {FRAMES_MAX} hours per request.", n=FRAMES_MAX))
    if ts:
        return {"frames": [frame(x, None, role, view, params) for x in ts]}
    return {"frames": [frame(t, a, role, view, params) for a in ats]}


def parse_ats(s: str | None) -> list[int | None]:
    """'27720,now,27840' -> [27720, None, 27840]."""
    return [None if x in ("", "now", "null") else int(x) for x in (s or "").split(",") if x.strip() != ""] if s else []


def parse_ts(s: str | None) -> list[int]:
    """'27720,27780' -> [27720, 27780] (I51)."""
    return [int(x) for x in (s or "").split(",") if x.strip() != ""]


def frame(t: int, at: int | None, role: str, view: str, params: dict) -> dict:
    ctx = make_ctx(t, at, role)
    if view not in VIEWS:
        view = "priorities"
    snap = snapshot(ctx.view_t())
    store = ctx.store
    my_open = sum(1 for x in store.tasks if x["created"] <= ctx.t and todo(ctx, x, ctx.role, ctx.t))
    w0, w1 = tl_window(ctx, params.get("tlPast"), params.get("tlNext"))
    return {"t": ctx.t, "at": ctx.at, "mode": ctx.mode, "role": ctx.role, "view": view, "myOpen": my_open, "workBadge": work_badge(ctx, snap), "cfg": store.cfg,
            "version": store.version, "timeline": timeline(ctx, params.get("tlPast"), params.get("tlNext")),
            "noPlan": fmt(len(snap.noPlan)), "data": VIEWS[view](ctx, snap, params)}


# ---------------------------------------------------------------- read endpoints
def get_order(i: int, t: int, at: int | None, role: str) -> dict:
    ctx = make_ctx(t, at, role)
    if not 0 <= i < ctx.D.n_orders:
        raise ActionError(M("svc.e.noOrder", "No such order"))
    return order_detail(ctx, i)


def get_asn(i: int, t: int, at: int | None, role: str) -> dict:
    ctx = make_ctx(t, at, role)
    if not 0 <= i < len(ctx.D.asns):
        raise ActionError(M("svc.e.noAsn", "No such ASN"))
    return asn_detail(ctx, i)


def get_lookup(q: str) -> dict:
    return lookup(make_ctx(T0, None, "out"), q)


def get_whatif(wi: int | str = 0, prev: int = 0) -> dict:
    """wi as typed, dragged or clicked; text with no number keeps prev (UX fix 7)."""
    from .screens.whatif import parse_wi
    return whatif(make_ctx(T0, None, "out"), parse_wi(wi, prev))


# ---------------------------------------------------------------- actions
def _find_card(ctx: Ctx, key: str) -> dict:
    c = next((x for x in all_cards(ctx, snapshot(ctx.t)) if x["key"] == key), None)
    if not c:
        raise ActionError(M("svc.e.noCard", "That card is no longer raised at this time. Refresh and try again."))
    return c


def _need_now(ctx: Ctx) -> None:
    if not ctx.can_act():
        raise ActionError(M("svc.e.nowOnly", "Actions are only possible in Now, not in Past or Projection."))


def _assign(a: list[str]) -> list[str]:
    a = [x for x in a if x in ASSIGN]
    if not a:
        raise ActionError(M("dialogs.err.tick", "Tick at least one role who will do this."))
    return a


def approve(t: int, role: str, key: str, assign: list[str], due: int | None, note: str = "") -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    c = _find_card(ctx, key)
    if c["owner"] != ctx.role:
        raise ActionError(M("svc.e.onlyApprove", f"Only the {ROLES[c['owner']]['short'].lower()} can approve this card.", who=M(f"common.teams.{c['owner']}.lower", ROLES[c['owner']]['short'].lower())))
    if c.get("proposer") and not any(p["key"] == key and p["created"] <= ctx.t for p in ctx.store.proposals):
        raise ActionError(M("svc.e.proposeFirst", "This card must be proposed by the planner first."))
    assign = _assign(assign)
    early = c.get("tier") == "prevent"
    with ctx.store.lock:
        dp = [x for x in same_before(ctx, c, ctx.t) if task_status(ctx, x, ctx.t)["st"] == "done"]
        x = {"id": new_id(), "parts": {}, "rule": c["rule"], "key": c["key"], "grp": c.get("grp"),
             "repeatOf": task_status(ctx, dp[-1], ctx.t)["at"] if dp else None, "kind": c["kind"], "check": c["check"], "ids": c["ids"],
             "title": c["title"], "action": c["action"], "assign": assign, "due": int(due) if due not in (None, "") else None,
             "note": (note or "").strip(), "by": ctx.role, "created": ctx.t,
             "why": c["why"], "doer": c["doer"], "done": c["done"],   # full card text for the Tasks side panel (UX fix 4)
             "msg": {k: to_store(c[k]) for k in ("title", "action", "why", "doer", "done") if k in c}}   # UX fix 16b: the same text as messages, so it can be translated after a restart
        if early:
            x["early"] = True
            x["trig"] = c["trig"]
        ctx.store.tasks.append(x)
        ctx.store.save()
    to = " and ".join(ASSIGN[a]["short"] for a in assign)
    if c["check"] == "label":   # labelling is done in the twin at once, so the card lands in Done (UX fix 17)
        return {"toast": M("svc.t.labelled", f"Moved to Done · {c['rule']} records labelled", rule=c["rule"]), "undo": {"type": "task", "id": x["id"]}}
    return {"toast": M("svc.t.addedEarly" if early else "svc.t.added", f"Moved to In progress · {c['rule']} {'early action' if early else ''} sent to {to}".replace('  ', ' '),
                       rule=c["rule"], to=[ASSIGN[a]["short"] for a in assign]),
            "undo": {"type": "task", "id": x["id"]}}


def dismiss(t: int, role: str, key: str, reason: str, details: str = "") -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    c = _find_card(ctx, key)
    if c["owner"] != ctx.role:
        raise ActionError(M("svc.e.onlyDismiss", f"Only the {ROLES[c['owner']]['short'].lower()} can dismiss this card.", who=M(f"common.teams.{c['owner']}.lower", ROLES[c['owner']]['short'].lower())))
    if reason == "Other" and not (details or "").strip():
        raise ActionError(M("dialogs.err.why", "Add a few words on why, so the team knows."))
    full = reason + (": " + details.strip() if (details or "").strip() else "")
    d = {"id": new_id(), "rule": c["rule"], "key": c["key"], "ids": c["ids"], "title": c["title"], "reason": full, "by": ctx.role, "created": ctx.t,
         "msg": {"title": to_store(c["title"])}}
    with ctx.store.lock:
        ctx.store.dismissed.append(d)
        ctx.store.save()
    return {"toast": M("svc.t.dismissed", f"{c['rule']} dismissed", rule=c['rule']), "undo": {"type": "dismissed", "id": d["id"]}}


def propose(t: int, role: str, key: str) -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    c = _find_card(ctx, key)
    if c.get("proposer") != ctx.role:
        raise ActionError(M("svc.e.onlyPlanner", "Only the planner proposes this card."))
    p = {"id": new_id(), "key": key, "created": ctx.t, "by": ctx.role, "rule": c["rule"], "title": c["title"], "action": c["action"], "owner": c["owner"],
         "msg": {"title": to_store(c["title"]), "action": to_store(c["action"])}}
    with ctx.store.lock:
        ctx.store.proposals.append(p)
        ctx.store.save()
    return {"toast": M("svc.t.proposed", f"{c['rule']} proposed · waiting for the {ROLES[c['owner']]['short'].lower()}", rule=c['rule'], who=M(f"common.teams.{c['owner']}.lower", ROLES[c['owner']]['short'].lower())), "undo": {"type": "proposal", "id": p["id"]}}


def tick(t: int, role: str, task_id: str, part: str, done: bool = True) -> dict:
    from .engine import can_tick
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    x = next((y for y in ctx.store.tasks if y["id"] == task_id), None)
    if not x or part not in x["assign"]:
        raise ActionError(M("svc.e.noPart", "No such task part."))
    if not can_tick(x, part, ctx.role):
        raise ActionError(M("svc.e.cannotTick", "You cannot tick this part."))
    with ctx.store.lock:
        prev = x["parts"].get(part)
        if done:
            x["parts"][part] = ctx.t
        else:
            x["parts"].pop(part, None)
        ctx.store.save()
    if not done:
        return {"toast": None, "undo": None}
    return {"toast": M("svc.t.ticked", f"{x['rule']} · {ASSIGN[part]['short']} part marked done", rule=x['rule'], team=ASSIGN[part]['short']), "undo": {"type": "part", "id": task_id, "part": part, "prev": prev}}


def new_task(t: int, role: str, title: str, assign: list[str], due: int | None, note: str = "", link: str = "") -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    title = (title or "").strip()
    if not title:
        raise ActionError(M("dialogs.err.what", "Say what needs doing."))
    assign = _assign(assign)
    x = {"id": new_id(), "parts": {}, "rule": "TASK", "key": "manual|" + new_id(), "kind": None, "check": "manual", "ids": [],
         "title": "Raised by the " + ROLES[ctx.role]["short"].lower(), "action": title[:120], "assign": assign,
         "due": int(due) if due not in (None, "") else None, "note": (note or "").strip(), "by": ctx.role, "created": ctx.t}
    if (link or "").strip():   # optional order or ASN number (UX fix 4)
        hit = lookup(ctx, link.strip())
        if hit.get("kind") not in ("order", "asn"):
            raise ActionError(hit.get("msg") or M("svc.e.noRecord", "No order or ASN with that number."))
        x["link"] = {"kind": hit["kind"], "i": hit["i"], "label": link.strip()}
    with ctx.store.lock:
        ctx.store.tasks.append(x)
        ctx.store.save()
    return {"toast": M("svc.t.taskCreated", f"Task created · {len(assign)} role{'s' if len(assign) > 1 else ''}", count=len(assign), n=len(assign)), "undo": {"type": "task", "id": x["id"]}}


# ---------------------------------------------------------------- task edits (UX fix 4)
def _own_task(ctx: Ctx, task_id: str) -> dict:
    from .engine import can_tick_any
    x = next((y for y in ctx.store.tasks if y["id"] == task_id and y["created"] <= ctx.t), None)
    if not x:
        raise ActionError(M("svc.e.noTask", "No such task."))
    if x["by"] != ctx.role and not can_tick_any(x, ctx.role):
        raise ActionError(M("svc.e.notYours", "Only the person who set this task, or someone on it, can change it."))
    return x


def edit_task(t: int, role: str, task_id: str, due: int | None = None, assign: list[str] | None = None, note: str = "",
              clear_due: bool = False) -> dict:
    """Change a task's due time or team, or add a note. Every change goes into the task's history; Undo restores it."""
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    x = _own_task(ctx, task_id)
    prev = copy.deepcopy({k: x.get(k) for k in ("due", "assign", "parts", "notes", "edits")})
    ch = []
    if clear_due and x.get("due") is not None:
        ch.append(M("svc.ed.dueRemoved", "Due time removed"))
        x_due = None
    elif due not in (None, "") and int(due) != x.get("due"):
        x_due = int(due)
        ch.append(M("svc.ed.due", f"Due changed to {when(x_due)}", when=When(x_due)))
    else:
        x_due = x.get("due")
    new_assign = None
    if assign is not None:
        a = _assign(assign)
        if sorted(a) != sorted(x["assign"]):
            new_assign = a
            ch.append(M("svc.ed.team", "Team changed to " + " and ".join(ASSIGN[k]["short"] for k in a), teams=[ASSIGN[k]["short"] for k in a]))
    note = (note or "").strip()
    if note:
        ch.append(M("svc.ed.note", f"Note: “{note[:200]}”", note=note[:200]))
    if not ch:
        return {"toast": M("svc.t.noChanges", "No changes"), "undo": None}
    with ctx.store.lock:
        x["due"] = x_due
        if new_assign is not None:
            x["assign"] = new_assign
            x["parts"] = {k: v for k, v in (x.get("parts") or {}).items() if k in new_assign}
        if note:
            x.setdefault("notes", []).append({"t": ctx.t, "by": ctx.role, "text": note[:200]})
        x.setdefault("edits", []).extend({"t": ctx.t, "by": ctx.role, "what": c, "msg": to_store(c)} for c in ch)
        ctx.store.save()
    return {"toast": M("svc.t.edited", f"{x['rule'] if x['rule'] != 'TASK' else 'Task'} · " + "; ".join(ch),
                       what=x["rule"] if x["rule"] != "TASK" else M("svc.t.task", "Task"), ch=M("svc.t.semi", "; ".join(ch), items=ch)),
            "undo": {"type": "task-edit", "id": x["id"], "prev": prev}}


def cancel_task(t: int, role: str, task_id: str) -> dict:
    """Cancel a task: it leaves the lists (its card comes back if the issue is still there). Undo brings it back."""
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    x = _own_task(ctx, task_id)
    if x["by"] != ctx.role:
        raise ActionError(M("svc.e.onlyOwner", f"Only the {ROLES[x['by']]['short'].lower()}, who set this task, can cancel it.", who=M(f"common.teams.{x['by']}.lower", ROLES[x['by']]['short'].lower())))
    with ctx.store.lock:
        ctx.store.tasks.remove(x)
        x["cancelled"] = {"t": ctx.t, "by": ctx.role}
        ctx.store.s.setdefault("cancelled", []).append(x)
        ctx.store.save()
    return {"toast": M("svc.t.cancelled", f"{x['rule'] if x['rule'] != 'TASK' else 'Task'} cancelled", what=x["rule"] if x["rule"] != "TASK" else M("svc.t.task", "Task")),
            "undo": {"type": "task-cancel", "id": x["id"]}}


def seed(t: int, role: str) -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    at = min(ctx.t, T1)
    cs = rules(ctx, snapshot(at))
    made = []
    with ctx.store.lock:
        for r in ["OUT-01", "OUT-06", "IN-01", "DQ-03", "MGR-01"]:
            c = next((x for x in cs if x["rule"] == r and not any(y.get("key") == x["key"] for y in ctx.store.tasks)), None)
            if c:
                ctx.store.tasks.append({"id": new_id(), "parts": {}, "rule": c["rule"], "key": c["key"], "grp": c.get("grp"), "kind": c["kind"],
                                        "check": c["check"], "ids": c["ids"], "title": c["title"], "action": c["action"], "assign": c["assign"],
                                        "due": at + 180, "note": "Example task", "by": c["owner"], "created": at, "msg": {k: to_store(c[k]) for k in ("title", "action", "why", "doer", "done") if k in c}})
                made.append(c["rule"])
        if not any(x["rule"] == "IN-01" for x in cs):
            ctx.store.tasks.append({"id": new_id(), "parts": {}, "rule": "TASK", "key": "manual|" + new_id(), "kind": None, "check": "manual", "ids": [],
                                    "title": "Raised by the inbound sup.", "action": "Recount the oldest delivery at the dock with the floor team",
                                    "assign": ["in", "floor"], "due": at + 120, "note": "Example task", "by": "in", "created": at,
                                    "msg": {"title": to_store(M("svc.seed.title", "Raised by the inbound sup.")),
                                            "action": to_store(M("svc.seed.action", "Recount the oldest delivery at the dock with the floor team"))}})
            made.append("TASK")
        ctx.store.save()
    return {"toast": M("svc.t.seeded", f"Added {len(made)} example tasks ({', '.join(made)})", count=len(made), n=len(made), rules=", ".join(made)), "undo": None}


def save_cfg(t: int, role: str, values: dict) -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    if ctx.role != "mgr":
        raise ActionError(M("svc.e.onlyMgr", "Only the operations manager can change the limits."))
    prev = copy.deepcopy(ctx.store.cfg)
    ch, new = [], dict(ctx.store.cfg)
    for k, lab, unit, _, mn, mx, _st in CFG_META:
        try:
            v = float(values.get(k, ctx.store.cfg[k]))
        except (TypeError, ValueError):
            raise ActionError(M("svc.e.enter", f"{lab}: enter {mn}–{mx}", lab=lab, mn=mn, mx=mx))
        v = int(v) if v.is_integer() else v
        if not (mn <= v <= mx) or (k in CFG_CHOICES and v not in [c[0] for c in CFG_CHOICES[k]]):
            raise ActionError(M("svc.e.enter2", f"{lab}: enter {mn}–{mx}", lab=lab, mn=mn, mx=mx) if k not in CFG_CHOICES else M("svc.e.pick", f"{lab}: pick one of the choices", lab=lab))
        if v != ctx.store.cfg[k]:
            ch.append(f"{lab} {ctx.store.cfg[k]} → {v}")
            new[k] = v
    msgs = [M("svc.log.limit", "Changed limit: " + m, v=m) for m in ch]
    # Who each rule's tasks go to (I24): {rule: [assign keys]}; the default list means "no override"
    tch = []
    if "team" in values:
        from .teams import DEFAULT_TEAM, clean, names, overrides
        if not isinstance(values["team"], dict):
            raise ActionError(M("svc.e.teams", "Teams: send one list of teams per rule."))
        cur = overrides(ctx.store.cfg)
        team = dict(cur)
        for r, ks in values["team"].items():
            if r not in DEFAULT_TEAM:
                raise ActionError(M("svc.e.noCards", f"{r} has no cards to send.", r=r))
            ks = [ks] if isinstance(ks, str) else list(ks or [])
            if not ks:
                raise ActionError(M("svc.e.pickTeam", f"{r}: pick at least one team.", r=r))
            if any(k not in ASSIGN for k in ks):
                raise ActionError(M("svc.e.unknownTeam", f"{r}: unknown team.", r=r))
            c = clean(r, ks)
            was, now = cur.get(r, DEFAULT_TEAM[r]), c or DEFAULT_TEAM[r]
            if sorted(was) != sorted(now):
                tch.append(M("svc.log.teams", f"Changed who {r} goes to: {names(was)} → {names(now)}", r=r, was=names(was), now=names(now)))
            if c:
                team[r] = c
            else:
                team.pop(r, None)
        if tch:
            new["team"] = team
    if not ch and not tch:
        return {"toast": M("svc.t.noChanges", "No changes"), "undo": None}
    with ctx.store.lock:
        ctx.store.s["cfg"] = new
        for m in msgs + tch:
            ctx.store.log.append({"t": ctx.t, "by": ctx.role, "msg": m, "m": to_store(m)})
        ctx.store.save()
    parts = ([M("svc.t.nLimits", f"{len(ch)} limit{'s' if len(ch) > 1 else ''}", count=len(ch), n=len(ch))] if ch else []) + \
        ([M("svc.t.nTeams", f"{len(tch)} rule team{'s' if len(tch) > 1 else ''}", count=len(tch), n=len(tch))] if tch else [])
    return {"toast": M("svc.t.saved", " and ".join(parts) + " saved", what=M("svc.t.and", " and ".join(parts), items=parts)),
            "undo": {"type": "cfg", "prev": prev, "nlog": len(ch) + len(tch)}}


def reset_cfg(t: int, role: str) -> dict:
    ctx = make_ctx(t, None, role)
    _need_now(ctx)
    if ctx.role != "mgr":
        raise ActionError(M("svc.e.onlyMgr", "Only the operations manager can change the limits."))
    prev = copy.deepcopy(ctx.store.cfg)
    with ctx.store.lock:
        ctx.store.s["cfg"] = copy.deepcopy(CFG_DEF)
        ctx.store.log.append({"t": ctx.t, "by": ctx.role, "msg": M("svc.log.reset", "Reset all limits to defaults")})
        ctx.store.save()
    return {"toast": M("svc.t.reset", "Limits back to defaults"), "undo": {"type": "cfg", "prev": prev, "nlog": 1}}


def undo(token: dict) -> dict:
    store = get_store()
    ty = token.get("type")
    with store.lock:
        if ty in ("task", "dismissed", "proposal"):
            lst = {"task": store.tasks, "dismissed": store.dismissed, "proposal": store.proposals}[ty]
            for k, x in enumerate(lst):
                if x.get("id") == token.get("id"):
                    del lst[k]
                    break
        elif ty == "part":
            x = next((y for y in store.tasks if y["id"] == token.get("id")), None)
            if x:
                if token.get("prev") is None:
                    x["parts"].pop(token["part"], None)
                else:
                    x["parts"][token["part"]] = token["prev"]
        elif ty == "task-edit":
            x = next((y for y in store.tasks if y["id"] == token.get("id")), None)
            if x:
                for k, v in (token.get("prev") or {}).items():
                    if v is None:
                        x.pop(k, None)
                    else:
                        x[k] = v
                x.setdefault("parts", {})
        elif ty == "task-cancel":
            cl = store.s.setdefault("cancelled", [])
            x = next((y for y in cl if y["id"] == token.get("id")), None)
            if x:
                cl.remove(x)
                x.pop("cancelled", None)
                store.tasks.append(x)
        elif ty == "cfg":
            store.s["cfg"] = {**CFG_DEF, **(token.get("prev") or {})}
            n = int(token.get("nlog") or 0)
            if n:
                del store.log[-n:]
        else:
            raise ActionError(M("svc.e.nothingUndo", "Nothing to undo."))
        store.save()
    return {"toast": M("svc.t.undone", "Undone"), "undo": None}


def reset_demo() -> dict:
    get_store().reset()
    return {"toast": M("svc.t.demoReset", "Demo reset"), "undo": None}
