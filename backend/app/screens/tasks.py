"""Screen: Tasks and activity log (view id "tasks").
"""
from __future__ import annotations

from ..i18n import Day, DayS, Fix, from_store, Hm, M, mwhen, reason_msg, task_text, When
from ..engine import ASSIGN, can_tick_any, Ctx, part_done, ROLES, Snap, sup_of, task_status, todo
from ..fmt import day_of, fmt, hhmm, when
from .common import confirm_text, prop_view, task_view, team_names


def activity(ctx: Ctx, t: int) -> list:
    ev = []
    for x in ctx.store.tasks:
        if x["created"] <= t:
            raised = x['check'] == 'manual' and x['rule'] == 'TASK'
            ev.append([x["created"], x["by"], M("tasks.b.ev.raised" if raised else "tasks.b.ev.approved",
                                                f"{'Raised' if raised else 'Approved'} {x['rule']}: {x['action']}", rule=x["rule"], action=task_text(x, "action"))])
        for a, at in (x.get("parts") or {}).items():
            if at <= t:
                ev.append([at, sup_of(x, a), M("tasks.b.ev.ticked", f"Ticked {ASSIGN[a]['short']} part · {x['rule']}", team=ASSIGN[a]['short'], rule=x['rule'])])
        st = task_status(ctx, x, t)
        if st["st"] == "done" and st.get("at") is not None:
            ev.append([st["at"], "twin", M("tasks.b.ev.closedSelf" if st.get("out") == "self" else "tasks.b.ev.closedAction",
                                           f"Closed by the data · {x['rule']} ({'cleared before anyone acted' if st.get('out') == 'self' else 'resolved after action'})", rule=x["rule"])])
    for q in ctx.store.proposals:
        if q["created"] <= t:
            ev.append([q["created"], q["by"], M("tasks.b.ev.proposed", f"Proposed {q.get('rule') or ''}", rule=q.get('rule') or '')])
    for d in ctx.store.dismissed:
        if d["created"] <= t:
            ev.append([d["created"], d["by"], M("tasks.b.ev.dismissed", f"Dismissed {d['rule']}: {d['reason']}", rule=d['rule'], reason=d['reason'])])
    for l in ctx.store.log:
        ev.append([l["t"], l["by"], from_store(l.get("m")) or l["msg"]])
    ev.sort(key=lambda e: -e[0])
    who = lambda w: M("tasks.b.twin", "Twin") if w == "twin" else ROLES[w]["short"] if w in ROLES else w
    return [{"when": mwhen(e[0]), "who": who(e[1]), "what": e[2]} for e in ev]


# ---------------------------------------------------------------- Tasks page (UX fix 4)
STATUS = {"todo": M("tasks.b.st.todo", "To do"), "progress": M("cards.task.inProgress", "In progress"), "waitdata": M("tasks.b.st.waitdata", "Waiting for data"), "done": M("common.done", "Done"), "over": M("common.st.act", "Act now")}
# UX fix 8: each task status is shown in one of the four states (act / soon / ok / info): past its due time = Act now,
# done = OK, still open = Info (the word says how far it got)
STATE = {"todo": "info", "progress": "info", "waitdata": "info", "done": "ok", "over": "act"}
VERB = {"shipped": M("tasks.b.verb.handed", "handed over"), "packed": M("tasks.b.verb.packed", "packed"), "received": M("tasks.b.verb.received", "received"),
        "linked": M("tasks.b.verb.linked", "linked to an order")}
_w = lambda k, one, many: (M(f"tasks.b.unit.{k}One", one), M(f"tasks.b.unit.{k}", many))
UNIT = {"orders": _w("orders", "order", "orders"), "asns": _w("asns", "delivery", "deliveries"), "cartons": _w("cartons", "carton", "cartons"),
        "days": _w("days", "day", "days"), "fwds": _w("fwds", "forwarder", "forwarders")}


def status5(ctx: Ctx, x: dict, t: int) -> str:
    """Task status on the Tasks page. Rules, in order:
    Done: the twin sees it resolved in the data (manual task: every part ticked).
    Act now (was Overdue): not done and past its due time.
    Waiting for data: every part is ticked but the data does not show the result yet (data-checked tasks only).
    In progress: some parts are ticked, or the data shows part of the result.
    To do: nothing ticked and nothing seen in the data yet."""
    s = task_status(ctx, x, t)
    if s["st"] == "done":
        return "done"
    if x.get("due") is not None and t > x["due"]:
        return "over"
    ticked = [a for a in x["assign"] if part_done(x, a, t)]
    if x["check"] != "manual" and len(ticked) == len(x["assign"]):
        return "waitdata"          # everyone has done their part; the twin waits to see it in the data
    if ticked or s.get("n"):
        return "progress"
    return "todo"


def _progress(ctx: Ctx, x: dict, t: int) -> dict:
    s = task_status(ctx, x, t)
    n, tot = s.get("n", 0), s.get("tot", 0)
    if x["check"] == "manual":
        text = M("tasks.b.prog.parts", f"{n} of {tot} part{'s' if tot != 1 else ''} ticked", n=n, count=tot, tot=tot)
    elif x["check"] in VERB:
        one, many = UNIT.get(x.get("kind") or "", _w("records", "record", "records"))
        text = M("tasks.b.prog.data", f"{fmt(n)} of {fmt(tot)} {one if tot == 1 else many} {VERB[x['check']]}", n=n, tot=tot, unit=one if tot == 1 else many, verb=VERB[x['check']])
    elif x["check"] == "label":
        text = M("tasks.b.prog.labelled", f"{fmt(tot)} record{'s' if tot != 1 else ''} labelled", count=tot, n=tot)
    else:
        text = M("cards.task.nextWeek", "Checked against next week’s data (not in this replay)")
    return {"text": text, "frac": (n / tot) if tot else 0.0}


def _due_group(ctx: Ctx, x: dict, t: int) -> str:
    d = x.get("due")
    if d is None:
        return M("dialogs.due.none", "No due time")
    if status5(ctx, x, t) == "over":
        return M("tasks.b.due.pastDue", "Act now · past due")
    if day_of(d) == day_of(t):
        return M("outbound.dueToday", "Due today")
    return M("tasks.b.due.later", "Due later")


def history(ctx: Ctx, x: dict, t: int) -> list[dict]:
    who = lambda w: M("tasks.b.twin", "Twin") if w == "twin" else ROLES[w]["short"] if w in ROLES else w
    verb = "raised" if x["rule"] == "TASK" else "approved"
    first = (M(f"tasks.b.h.{verb}{'Early' if x.get('early') else ''}Sent",
               ("Raised" if x["rule"] == "TASK" else "Approved") + (" as an early action" if x.get("early") else "") + f" · sent to {team_names(x['assign'])}",
               team=team_names(x["assign"]))
             if not x.get("edits") else M(f"tasks.b.h.{verb}", "Raised" if x["rule"] == "TASK" else "Approved"))
    ev = [[x["created"], x["by"], first]]
    for a, at in (x.get("parts") or {}).items():
        if at <= t:
            ev.append([at, sup_of(x, a), M("tasks.b.h.ticked", f"Ticked {ASSIGN[a]['short']} part", team=ASSIGN[a]['short'])])
    for e in x.get("edits") or []:
        if e["t"] <= t:
            ev.append([e["t"], e["by"], from_store(e.get("msg")) or e["what"]])
    s = task_status(ctx, x, t)
    if s["st"] == "done" and s.get("at") is not None:
        ev.append([s["at"], "twin", M("tasks.b.h.closedSelf" if s.get("out") == "self" else "tasks.b.h.closedAction",
                                       "Closed by the data: " + ("cleared before anyone acted" if s.get("out") == "self" else "resolved after action"))])
    elif x["check"] in VERB and s.get("n"):
        ev.append([t, "twin", M("tasks.b.h.checkSoFar", "Twin check so far: " + _progress(ctx, x, t)["text"], v=_progress(ctx, x, t)["text"])])
    if x.get("cancelled"):
        ev.append([x["cancelled"]["t"], x["cancelled"]["by"], M("tasks.b.h.cancelled", "Cancelled")])
    # Same minute: created, then edits, then ticks, then what the twin saw (the order they happen in)
    first = ev[0]
    rank = lambda e: 0 if e is first else 1 if e[2].startswith(("Due ", "Team ", "Note:")) else 2 if e[2].startswith("Ticked") else 3
    ev.sort(key=lambda e: (e[0], rank(e)))
    return [{"when": mwhen(e[0]), "who": who(e[1]), "what": e[2]} for e in ev]


def task_row(ctx: Ctx, x: dict, t: int) -> dict:
    st = status5(ctx, x, t)
    tv = task_view(ctx, x, t)
    can_edit = ctx.can_act() and (x["by"] == ctx.role or can_tick_any(x, ctx.role))
    link = x.get("link")
    prog = _progress(ctx, x, t)
    prog["pct"] = f"{100 * prog['frac']:.1f}%"
    return {"id": x["id"], "title": task_text(x, "action"), "sub": task_text(x, "title"), "source": M("tasks.b.byHand", "Added by hand") if x["rule"] == "TASK" else x["rule"],
            "isRule": x["rule"] != "TASK", "team": team_names(x["assign"]), "assign": x["assign"],
            "due": x.get("due"), "dueText": M("tasks.b.due.at", f"Due {mwhen(x['due'])}", when=When(x['due'])) if x.get("due") is not None else M("dialogs.due.none", "No due time"),
            "status": {"st": st, "state": STATE[st], "word": STATUS[st]}, "progress": prog,
            "groups": {"status": STATUS[st], "due": _due_group(ctx, x, t), "team": team_names(x["assign"])},
            "why": task_text(x, "why"), "doer": task_text(x, "doer"), "done": task_text(x, "done"), "note": x.get("note") or "",
            "confirm": confirm_text(task_text(x, "done")) if x.get("done") else None,
            "link": {"kind": link["kind"], "i": link["i"], "label": link["label"]} if link else None,
            "parts": tv["parts"], "history": history(ctx, x, t), "by": ROLES[x["by"]]["short"],
            "canEdit": can_edit, "canCancel": ctx.can_act() and x["by"] == ctx.role}


def v_tasks(ctx: Ctx, snap: Snap, p: dict) -> dict:
    t, role = snap.t, ctx.role
    live = [x for x in ctx.store.tasks if x["created"] <= t]
    rank = {"over": 0, "todo": 1, "progress": 2, "waitdata": 3, "done": 4}
    live.sort(key=lambda x: (rank[status5(ctx, x, t)], x.get("due") if x.get("due") is not None else 10 ** 9, -x["created"]))
    rows = {x["id"]: task_row(ctx, x, t) for x in live}
    is_done = lambda x: rows[x["id"]]["status"]["st"] == "done"
    order = {"status": [STATUS[k] for k in ("over", "todo", "progress", "waitdata", "done")],
             "due": [M("tasks.b.due.pastDue", "Act now · past due"), M("outbound.dueToday", "Due today"), M("tasks.b.due.later", "Due later"), M("dialogs.due.none", "No due time")]}

    def grouped(ids: list[str]) -> dict:
        """For each Group by choice: [[group name, ids], …] in display order (team groups in first-seen order)."""
        out = {"none": [["", ids]] if ids else []}
        for by in ("status", "due", "team"):
            g: dict[str, list[str]] = {}
            for i in ids:
                g.setdefault(rows[i]["groups"][by], []).append(i)
            known = order.get(by, [])
            out[by] = sorted(([k, v] for k, v in g.items()), key=lambda kv: known.index(kv[0]) if kv[0] in known else len(known))
        return out
    tabs = [
        ["mine", M("tasks.b.tab.mine", "Mine"), [x["id"] for x in live if todo(ctx, x, role, t)]],
        ["assigned", M("tasks.b.tab.assigned", "I assigned"), [x["id"] for x in live if x["by"] == role and not is_done(x)]],
        ["open", M("tasks.b.tab.open", "All open"), [x["id"] for x in live if not is_done(x)]],
        ["done", M("common.done", "Done"), [x["id"] for x in live if is_done(x)]],
    ]
    props = list(reversed([q for q in ctx.store.proposals if q["by"] == role and q["created"] <= t]))
    dis = list(reversed([x for x in ctx.store.dismissed if x["created"] <= t]))
    act = activity(ctx, t)
    return {"title": M("tasks.b.title", f"Tasks · {ROLES[role]['name']}", role=ROLES[role]['name']), "canAct": ctx.can_act(), "hh": hhmm(t), "nAll": len(live),
            "tabs": [{"k": k, "lab": lab, "n": len(ids), "ids": ids, "grouped": grouped(ids)} for k, lab, ids in tabs], "rows": rows,
            "groupBy": [["none", M("tasks.b.gb.none", "No grouping")], ["status", M("tasks.b.gb.status", "Status")], ["due", M("tasks.b.gb.due", "Due time")], ["team", M("tasks.panel.team", "Team")]],
            "props": [prop_view(ctx, q, t) for q in props], "showProps": bool(props),
            "activity": act[:80], "nActivity": len(act),
            "dismissed": [{"rule": x["rule"], "head": M("tasks.b.dismissedHead", f"{mwhen(x['created'])} by {ROLES[x['by']]['short']}", when=When(x['created']), who=ROLES[x['by']]['short']), "title": task_text(x, "title"), "reason": reason_msg(x["reason"])} for x in dis]}
