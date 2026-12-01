"""Screen: Tasks and activity log (view id "tasks").
"""
from __future__ import annotations

from ..engine import ASSIGN, can_tick_any, Ctx, part_done, ROLES, Snap, sup_of, task_status, todo
from ..fmt import day_of, fmt, hhmm, when
from .common import confirm_text, prop_view, task_view, team_names


def activity(ctx: Ctx, t: int) -> list:
    ev = []
    for x in ctx.store.tasks:
        if x["created"] <= t:
            ev.append([x["created"], x["by"], f"{'Raised' if x['check'] == 'manual' and x['rule'] == 'TASK' else 'Approved'} {x['rule']}: {x['action']}"])
        for a, at in (x.get("parts") or {}).items():
            if at <= t:
                ev.append([at, sup_of(x, a), f"Ticked {ASSIGN[a]['short']} part · {x['rule']}"])
        st = task_status(ctx, x, t)
        if st["st"] == "done" and st.get("at") is not None:
            ev.append([st["at"], "twin", f"Closed by the data · {x['rule']} ({'cleared before anyone acted' if st.get('out') == 'self' else 'resolved after action'})"])
    for q in ctx.store.proposals:
        if q["created"] <= t:
            ev.append([q["created"], q["by"], f"Proposed {q.get('rule') or ''}"])
    for d in ctx.store.dismissed:
        if d["created"] <= t:
            ev.append([d["created"], d["by"], f"Dismissed {d['rule']}: {d['reason']}"])
    for l in ctx.store.log:
        ev.append([l["t"], l["by"], l["msg"]])
    ev.sort(key=lambda e: -e[0])
    who = lambda w: "Twin" if w == "twin" else ROLES[w]["short"] if w in ROLES else w
    return [{"when": when(e[0]), "who": who(e[1]), "what": e[2]} for e in ev]


# ---------------------------------------------------------------- Tasks page (UX fix 4)
STATUS = {"todo": "To do", "progress": "In progress", "waitdata": "Waiting for data", "done": "Done", "over": "Act now"}
# UX fix 8: each task status is shown in one of the four states (act / soon / ok / info): past its due time = Act now,
# done = OK, still open = Info (the word says how far it got)
STATE = {"todo": "info", "progress": "info", "waitdata": "info", "done": "ok", "over": "act"}
VERB = {"shipped": "handed over", "packed": "packed", "received": "received", "linked": "linked to an order"}
UNIT = {"orders": ("order", "orders"), "asns": ("delivery", "deliveries"), "cartons": ("carton", "cartons"),
        "days": ("day", "days"), "fwds": ("forwarder", "forwarders")}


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
        text = f"{n} of {tot} part{'s' if tot != 1 else ''} ticked"
    elif x["check"] in VERB:
        one, many = UNIT.get(x.get("kind") or "", ("record", "records"))
        text = f"{fmt(n)} of {fmt(tot)} {one if tot == 1 else many} {VERB[x['check']]}"
    elif x["check"] == "label":
        text = f"{fmt(tot)} record{'s' if tot != 1 else ''} labelled"
    else:
        text = "Checked against next week’s data (not in this replay)"
    return {"text": text, "frac": (n / tot) if tot else 0.0}


def _due_group(ctx: Ctx, x: dict, t: int) -> str:
    d = x.get("due")
    if d is None:
        return "No due time"
    if status5(ctx, x, t) == "over":
        return "Act now · past due"
    if day_of(d) == day_of(t):
        return "Due today"
    return "Due later"


def history(ctx: Ctx, x: dict, t: int) -> list[dict]:
    who = lambda w: "Twin" if w == "twin" else ROLES[w]["short"] if w in ROLES else w
    ev = [[x["created"], x["by"], ("Raised" if x["rule"] == "TASK" else "Approved") + (" as an early action" if x.get("early") else "")
           + f" · sent to {team_names(x['assign'])}" if not x.get("edits") else ("Raised" if x["rule"] == "TASK" else "Approved")]]
    for a, at in (x.get("parts") or {}).items():
        if at <= t:
            ev.append([at, sup_of(x, a), f"Ticked {ASSIGN[a]['short']} part"])
    for e in x.get("edits") or []:
        if e["t"] <= t:
            ev.append([e["t"], e["by"], e["what"]])
    s = task_status(ctx, x, t)
    if s["st"] == "done" and s.get("at") is not None:
        ev.append([s["at"], "twin", "Closed by the data: " + ("cleared before anyone acted" if s.get("out") == "self" else "resolved after action")])
    elif x["check"] in VERB and s.get("n"):
        ev.append([t, "twin", "Twin check so far: " + _progress(ctx, x, t)["text"]])
    if x.get("cancelled"):
        ev.append([x["cancelled"]["t"], x["cancelled"]["by"], "Cancelled"])
    # Same minute: created, then edits, then ticks, then what the twin saw (the order they happen in)
    first = ev[0]
    rank = lambda e: 0 if e is first else 1 if e[2].startswith(("Due ", "Team ", "Note:")) else 2 if e[2].startswith("Ticked") else 3
    ev.sort(key=lambda e: (e[0], rank(e)))
    return [{"when": when(e[0]), "who": who(e[1]), "what": e[2]} for e in ev]


def task_row(ctx: Ctx, x: dict, t: int) -> dict:
    st = status5(ctx, x, t)
    tv = task_view(ctx, x, t)
    can_edit = ctx.can_act() and (x["by"] == ctx.role or can_tick_any(x, ctx.role))
    link = x.get("link")
    prog = _progress(ctx, x, t)
    prog["pct"] = f"{100 * prog['frac']:.1f}%"
    return {"id": x["id"], "title": x["action"], "sub": x["title"], "source": "Added by hand" if x["rule"] == "TASK" else x["rule"],
            "isRule": x["rule"] != "TASK", "team": team_names(x["assign"]), "assign": x["assign"],
            "due": x.get("due"), "dueText": f"Due {when(x['due'])}" if x.get("due") is not None else "No due time",
            "status": {"st": st, "state": STATE[st], "word": STATUS[st]}, "progress": prog,
            "groups": {"status": STATUS[st], "due": _due_group(ctx, x, t), "team": team_names(x["assign"])},
            "why": x.get("why"), "doer": x.get("doer"), "done": x.get("done"), "note": x.get("note") or "",
            "confirm": confirm_text(x.get("done")) if x.get("done") else None,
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
             "due": ["Act now · past due", "Due today", "Due later", "No due time"]}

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
        ["mine", "Mine", [x["id"] for x in live if todo(ctx, x, role, t)]],
        ["assigned", "I assigned", [x["id"] for x in live if x["by"] == role and not is_done(x)]],
        ["open", "All open", [x["id"] for x in live if not is_done(x)]],
        ["done", "Done", [x["id"] for x in live if is_done(x)]],
    ]
    props = list(reversed([q for q in ctx.store.proposals if q["by"] == role and q["created"] <= t]))
    dis = list(reversed([x for x in ctx.store.dismissed if x["created"] <= t]))
    act = activity(ctx, t)
    return {"title": f"Tasks · {ROLES[role]['name']}", "canAct": ctx.can_act(), "hh": hhmm(t), "nAll": len(live),
            "tabs": [{"k": k, "lab": lab, "n": len(ids), "ids": ids, "grouped": grouped(ids)} for k, lab, ids in tabs], "rows": rows,
            "groupBy": [["none", "No grouping"], ["status", "Status"], ["due", "Due time"], ["team", "Team"]],
            "props": [prop_view(ctx, q, t) for q in props], "showProps": bool(props),
            "activity": act[:80], "nActivity": len(act),
            "dismissed": [{"rule": x["rule"], "head": f"{when(x['created'])} by {ROLES[x['by']]['short']}", "title": x["title"], "reason": x["reason"]} for x in dis]}
