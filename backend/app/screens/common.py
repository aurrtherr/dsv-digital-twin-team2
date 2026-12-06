"""Shared building blocks used by several screens: rich text, cards, tasks, KPI tiles, charts, projections, order tables.

Rich text: short sentences with bold parts are sent as a list of [text, bold] segments (see R).

Owned by the shared-core owner. Change with care: every screen uses these.
"""
from __future__ import annotations

import math
from typing import Callable

from ..i18n import Day, DayS, Fix, Hm, M, mdayn, mmin, mwhen, reason_msg, RM, task_text, When
from ..engine import (
    all_cards, ASSIGN, auto_closed, can_tick, Ctx, group_by, kpi_fns, last_weekday, next_card_for,
    on_time, outcome, part_done, project, prop_status, ROLES, same_before, Snap, snapshot,
    task_status, TIER_ORDER, TIERS, WEEK)
from ..fmt import day_n, day_of, dkey, fmt, hhmm, in_min, js_num, js_round, to_fixed, when


Rich = list  # [[text, bold], ...]


def R(*parts) -> Rich:
    """R('plain ', ('bold', True), ' more') -> rich segments."""
    return [[p, False] if isinstance(p, str) else [p[0], True] for p in parts]


def num(x):
    return int(x) if isinstance(x, float) and x.is_integer() else x


def avg(xs):
    xs = list(xs)
    return sum(xs) / (len(xs) or 1)


# UX fix 8: one status vocabulary. Every tile, card, task and check is one of four states
# (the older words they replace are listed in docs/ux/UX_FIX_PLAN.md, Fix 8):
#   act  = Act now   (a problem exists now)
#   soon = Coming up (will become a problem today if nothing changes; also data checks to review)
#   ok   = OK        (at or better than usual)
#   info = Info      (context, no good or bad direction)
# The rules that decide a status are unchanged; only the names shown are.
STATE_WORD = {"act": M("common.st.act", "Act now"), "soon": M("common.st.soon", "Coming up"), "ok": "OK", "info": M("common.st.info", "Info"),
              "review": M("common.st.review", "Review")}
def SEV_LAB(c: dict) -> list:
    """Card severity → badge (I34): red Act now = already late; amber Act next = not late yet.
    "Coming up" is kept only for the Coming up today section (predictions)."""
    if c["sev"] == "late":
        return ["act", M("common.st.act", "Act now")]
    if c["sev"] == "remind":   # DSV 4 Dec: past the planned day only, a reminder, not an alert (neutral colour)
        return ["info", M("common.st.remind", "Reminder · past planned day")]
    if c.get("tier") == "prevent":
        return ["soon", M("common.st.soon", "Coming up")]
    return ["soon", M("priorities.actNext", "Act next")]

# UX fix 10: each card says what the twin waits to see in the data, e.g. "We'll confirm when: the orders are handed over".
# Plain wording for each rule's check (engine's "done" text); anything new falls back to the engine text.
CONFIRM = {
    "Order handed over": M("common.confirm.handed", "the orders are handed over"),
    "Handed over or new date set": M("common.confirm.handedOrNew", "the orders are handed over or get a new date"),
    "Count past planned day drops": M("common.confirm.drops", "the count past planned day drops"),
    "Packed before pickup": M("common.confirm.packed", "the orders are packed before pickup"),
    "Order linked to the carton": M("common.confirm.linked", "each carton is linked to an order"),
    "Receipt posted": M("common.confirm.receipt", "the receipt is posted"),
    "Record labelled": M("common.confirm.checked", "each record is marked as checked"),
    "Floor team ticks the inspection": M("common.confirm.floor", "the floor team ticks the inspection"),
    "Reviewed in the staffing plan": M("common.confirm.staff", "it is reviewed in the staffing plan"),
    "Reviewed with the inbound supervisor": M("common.confirm.reviewedIn", "it is reviewed with the inbound supervisor"),
    "Today’s on-time figure": M("common.confirm.todayOnTime", "today’s on-time figure is in"),
    "Next week’s on-time figure": M("common.confirm.nextOnTime", "next week’s on-time figure is in"),
    "Next week’s share after planned day for these forwarders": M("common.confirm.nextLate", "next week’s share after planned day for these forwarders is in"),
}


def confirm_text(done: str | None) -> str:
    if not done:
        return M("common.confirm.everyone", "everyone has ticked their part")
    return CONFIRM.get(done, done[:1].lower() + done[1:])


STAT = {"ok": ["✓", "OK"], "soon": ["●", M("common.st.soon", "Coming up")], "act": ["▲", M("common.st.act", "Act now")], "info": ["", M("common.st.info", "Info")],
        "review": ["", M("common.st.review", "Review")]}   # DSV 4 Dec: past the planned day only, blue, never red


ROLE_INFO = {
    "out": {"intro": M("common.intro.out", "Get today’s orders out the door. Start with the biggest groups past their planned day below."), "start": "outbound", "startLab": M("common.open.outbound", "Open Outbound")},
    "plan": {"intro": M("common.intro.plan", "Plan today’s packing and pickups. Send your suggestions to the outbound supervisor to approve."), "start": "priorities", "startLab": M("common.open.priorities", "Open Priorities")},
    "in": {"intro": M("common.intro.in", "Keep deliveries moving from the dock to the shelves. Start with the ones waiting longest."), "start": "inbound", "startLab": M("common.open.inbound", "Open Inbound")},
    "mgr": {"intro": M("common.intro.mgr", "See how the week is going against target, and decide where the team needs help."), "start": "trends", "startLab": M("common.open.trends", "Open Trends")},
    "dq": {"intro": M("common.intro.dq", "Check records that look wrong, so everyone works from data they can trust."), "start": "checks", "startLab": M("common.open.checks", "Open Data checks")},
}


# ================================================================ cards, tasks, proposals
def card_view(ctx: Ctx, c: dict, snap: Snap) -> dict:
    role = ctx.role
    is_owner, is_prop, early = role == c["owner"], c.get("proposer") == role, c.get("tier") == "prevent"
    prop = next((p for p in ctx.store.proposals if p["key"] == c["key"] and p["created"] <= snap.t), None)
    if ctx.mode == "past":
        ctl = {"kind": "outcome", **outcome(ctx, c, snap.t)}
    elif ctx.mode == "next":
        ctl = {"kind": "next"}
    elif c.get("proposer") and not prop:
        ctl = {"kind": "propose"} if is_prop else {"kind": "waitPropose", "who": ROLES[c["proposer"]]["short"].lower()}
    elif is_owner:
        ctl = {"kind": "owner", "early": early}
    else:
        ctl = {"kind": "viewOnly", "who": ROLES[c["owner"]]["short"].lower()}
    prev = same_before(ctx, c, snap.t)
    open_prev = [x for x in prev if task_status(ctx, x, snap.t)["st"] != "done"]
    done_prev = [x for x in prev if task_status(ctx, x, snap.t)["st"] == "done"]
    notes = []
    if open_prev:
        notes.append(["soon", M("common.note.openTask", f"Same group already has an open task (since {mwhen(open_prev[-1]['created'])})", when=When(open_prev[-1]['created']))])
    elif done_prev:
        notes.append(["info", M("common.note.repeat", f"Repeat · cleared before at {mwhen(task_status(ctx, done_prev[-1], snap.t)['at'])}", when=When(task_status(ctx, done_prev[-1], snap.t)['at']))])
    if prop:
        notes.append(["info", M("common.note.proposed", f"Proposed by planner {hhmm(prop['created'])}", at=Hm(prop['created']))])
    elif c.get("proposer"):
        notes.append(["", M("common.note.planProposes", "Planner proposes · supervisor approves")])
    tier_tag = None
    if early:
        trig = c["trig"]
        mid = trig >= (snap.day + 1) * 1440
        tier_tag = ["soon", M("common.tier.soonMid" if mid else "common.tier.soonAt",
                              f"Coming up · {'at midnight' if mid else 'at ' + hhmm(trig)} (in {in_min(num(max(0, trig - snap.t)))})",
                              at=Hm(trig), m=mmin(num(max(0, trig - snap.t))))]
    sev = SEV_LAB(c)
    if not early and c.get("tier") == "review":
        tier_tag = [sev[0], M("common.tier.weekly", "For weekly review")]   # I34: keeps the card's colour (red = already late, amber = not late yet)
        if c["rule"] == "MGR-05":   # UX fix 20: tomorrow's staffing is decided today, not in the weekly review
            tier_tag = [sev[0], M("common.tier.tomorrow", "For tomorrow")]
    state = tier_tag[0] if tier_tag else sev[0]
    return {"key": c["key"], "rule": c["rule"], "sev": c["sev"], "state": state, "sevCls": sev[0], "sevLab": sev[1], "tier": c.get("tier"),
            "tierTag": tier_tag, "ownerName": ROLES[c["owner"]]["name"], "notes": notes, "title": c["title"], "why": c["why"],
            "action": c["action"], "doer": c["doer"], "done": c["done"], "mine": is_owner or is_prop, "controls": ctl,
            "assign": c["assign"], "trig": num(c.get("trig")) if c.get("trig") is not None else None, "nIds": len(c["ids"]),
            "early": early,
            # UX fix 3 (short cards): one line of reason, the team for the button, and the status word for the meta line
            "reason": one_line(c["why"]), "toText": team_names(c["assign"]), "statusWord": tier_tag[1] if tier_tag else sev[1],
            "confirm": confirm_text(c["done"]),   # UX fix 10
            "proj": c.get("proj")}                # UX fix 14b: a projection on the card (label, range, method on hover)


def one_line(why: str) -> str:
    """The first sentence of a card's reason, for the collapsed card (the full text stays in `why`)."""
    s = why.strip()
    i = s.find(". ")
    if i < 0:
        return why
    # UX fix 16b: a message is cut after it is translated (the frontend cuts at ". " or "。")
    return M("common.firstSentence", s[:i + 1], v=why) if hasattr(why, "key") else s[:i + 1]


def team_names(keys: list[str]) -> str:
    n = [ASSIGN[k]["short"] for k in keys if k in ASSIGN]
    text = n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1] if n else ""
    return M("common.teamsAnd", text, a=n[:-1], b=n[-1]) if len(n) > 1 else text   # UX fix 16b


def other_row(c: dict) -> dict:
    s = SEV_LAB(c)
    return {"rule": c["rule"], "sevCls": s[0], "sevLab": s[1], "title": c["title"], "ownerShort": ROLES[c["owner"]]["short"],
            "ownerName": ROLES[c["owner"]]["name"]}


def task_view(ctx: Ctx, x: dict, t: int) -> dict:
    s = task_status(ctx, x, t)
    tag = ("info" if s.get("out") == "self" else "ok") if s["st"] == "done" else "info"
    ac = auto_closed(ctx, x, t)
    extra = []
    if s.get("late"):
        extra.append(["act", M("common.task.afterDue", "After the due time")])
    if x.get("early"):
        av = " · avoided" if s["st"] == "done" and s.get("at") is not None and s["at"] <= x["trig"] else ""
        extra.append(["soon", M("common.task.earlyAvoided" if av else "common.task.early", f"Early action · rule would fire {mwhen(x['trig'])}{av}", when=When(x["trig"]))])
    if x.get("repeatOf") is not None:
        extra.append(["info", M("common.task.repeat", f"Repeat · same issue cleared {mwhen(x['repeatOf'])}", when=When(x["repeatOf"]))])
    over = x.get("due") is not None and s["st"] not in ("done", "future") and t > x["due"]
    due_tag = None
    if x.get("due") is not None and s["st"] != "done":
        due_tag = ["act", M("common.task.wasDue", f"Act now · was due {mwhen(x['due'])}", when=When(x['due']))] if over else ["info", M("common.task.due", f"Due {mwhen(x['due'])}", when=When(x['due']))]
    prog = None
    if s["st"] != "future":
        if x["check"] == "manual":
            prog = {"kind": "parts", "n": s["n"], "tot": s["tot"], "text": M("common.task.partsTicked", f"{s['n']} of {s['tot']} parts ticked", n=s['n'], tot=s['tot'])}
        elif x["check"] not in ("label", "review"):
            prog = {"kind": "data", "n": s["n"], "tot": s["tot"], "text": M("common.task.resolvedInData", f"{fmt(s['n'])} of {fmt(s['tot'])} resolved in data", n=s['n'], tot=s['tot'])}
    parts = []
    for a in x["assign"]:
        d = part_done(x, a, t)
        can = ctx.can_act() and can_tick(x, a, ctx.role) and t >= x["created"]
        if not d and ac:
            parts.append({"a": a, "short": ASSIGN[a]["short"], "state": "nn"})
            continue
        parts.append({"a": a, "short": ASSIGN[a]["short"], "state": "ok" if d else "pending", "can": can,
                      "suffix": (M("common.task.you", " (you)") if a == ctx.role else M("common.task.viaYou", " (via you)")) if can else "",
                      "doneText": M("common.task.doneAt", "done " + mwhen(x["parts"][a]), when=When(x["parts"][a])) if d else M("common.task.pending", "pending"),
                      "btn": M("common.task.markMine", "Mark my part done") if a == ctx.role else M("common.task.markPart", f"Mark {ASSIGN[a]['short'].lower()} part done", team=M(f"common.teams.{a}.lower", ASSIGN[a]['short'].lower()))})
    return {"id": x["id"], "rule": x["rule"], "head": M("common.task.headRaised" if x["check"] == "manual" else "common.task.headApproved",
                                                        f"{'raised' if x['check'] == 'manual' else 'approved'} {mwhen(x['created'])} by {ROLES[x['by']]['short']}",
                                                        when=When(x["created"]), who=ROLES[x["by"]]["short"]),
            "statusTag": [tag, s["label"]], "dueTag": due_tag, "extra": extra, "over": over, "action": task_text(x, "action"),
            "sub": task_text(x, "title") if not x.get("note") else M("common.task.subNote", x["title"] + f" · “{x['note']}”", t=task_text(x, "title"), note=x["note"]), "progress": prog, "parts": parts}


def prop_view(ctx: Ctx, p: dict, t: int) -> dict:
    s = prop_status(ctx, p, t)
    owner = ROLES[p.get("owner") or "out"]["short"].lower()
    steps = [["ok", M("common.prop.proposed", f"Proposed {hhmm(p['created'])}", at=Hm(p['created']))]]
    if s["st"] == "waiting":
        steps.append(["info", M("common.prop.waiting", "Waiting for the " + owner, who=M(f"common.teams.{p.get('owner') or 'out'}.lower", owner))])
    elif s["st"] == "approved":
        steps.append(["ok", M("common.prop.approved", "Approved by the " + owner, who=M(f"common.teams.{p.get('owner') or 'out'}.lower", owner))])
        ts = task_status(ctx, s["task"], t)
        steps.append(["ok" if ts["st"] == "done" else "info", ts["label"]])
    else:
        steps.append(["act", M("common.prop.dismissed", "Dismissed by the " + owner, who=M(f"common.teams.{p.get('owner') or 'out'}.lower", owner))])
    return {"rule": p.get("rule") or "", "action": task_text(p, "action") or "", "title": task_text(p, "title") or "", "steps": steps,
            "reason": reason_msg(s["d"]["reason"]) if s["st"] == "dismissed" else None}


# ================================================================ KPIs
def kpi_status(ctx: Ctx, k: dict, v: float) -> str:
    if k.get("mode") == "target":
        return "ok" if v >= k["target"] else "soon" if v >= k["target"] - 10 else "act"
    if k.get("mode") == "review":
        return "soon" if v > 0 else "ok"
    if k.get("mode") == "remind":   # DSV 4 Dec: past the planned day alone is not an alert, so grey "Review", never red
        return "ok" if v == 0 else "review"
    if k.get("mode") == "info" or k.get("base") is None:
        return "info"
    if k.get("dir") == "up":
        return "ok" if v >= 0.98 * k["base"] else "soon" if v >= 0.8 * k["base"] else "act"
    return "ok" if v <= 1.02 * k["base"] else "soon" if v <= ctx.cfg["load"] * k["base"] else "act"


def day_chart(ctx: Ctx, k: dict, snap: Snap, st: str) -> dict:
    K = kpi_fns(ctx)
    t, day = snap.t, snap.day
    t0 = min(day * 1440 + 360, t - 180)
    t1 = max(t + 60, min((day + 1) * 1440, max(t, day * 1440 + 20 * 60)))
    fn, others = K[k["key"]], [d for d in WEEK if d != day]
    today, base, after = [], [], []
    u = math.ceil(t0 / 60) * 60
    while u <= t1:
        off = u - day * 1440
        if others:
            base.append([u, avg(fn(snapshot(d * 1440 + off)) for d in others)])
        if u <= t:
            today.append([u, fn(snapshot(u))])
        u += 60
    today.append([t, k["val"]])
    if ctx.mode == "past":
        u = math.ceil((t + 1) / 60) * 60
        while u <= min(t1, ctx.t):
            after.append([u, fn(snapshot(u))])
            u += 60
    aria = M("common.chart.dayAria", f"{k['lab']} through the day: now {fmt(js_round(k['val']))}", lab=k['lab'], v=js_round(k['val'])) + (M("common.chart.dayAriaUsual", f", usual at this hour {fmt(js_round(k['base']))}", v=js_round(k['base'])) if base else "")
    # hover detail per hour (UX fix 5d): today, usual, and in the past view what happened next
    f = (lambda v: to_fixed(v, 1) + "%") if k.get("pct") else (lambda v: fmt(js_round(v)))
    col = {"act": "var(--late)", "soon": "var(--due)", "ok": "var(--ok)"}.get(st, "var(--accent)")
    T_, B_, A_ = dict(p for p in today if p[0] % 60 == 0), dict(base), dict(after)
    hover = []
    for u, b in (base or [[u2, None] for u2, _ in today]):
        rows, v = [], None
        if u in T_:
            v = T_[u]; rows.append(trow(M("common.chart.today", "Today"), f(v), col))
        elif u in A_:
            v = A_[u]; rows.append(trow(M("common.chart.next", "What happened next"), f(v), "var(--muted)"))
        if b is not None:
            rows.append(trow(M("common.chart.usual", "Usual this week, same hour"), f(b), "var(--muted)"))
        if rows:
            hover.append({"x": u, **tipd(hhmm(u), rows, tip_cmp(v, b, "usual", f, pct=bool(k.get("pct"))))})
    t1_lab = hhmm(t1 - 1 if t1 % 1440 == 0 else t1).replace("23:59", "24:00")
    return {"type": "day", "t0": t0, "t1": t1, "t": t, "val": k["val"], "today": today, "base": base, "after": after, "st": st,
            "aria": aria, "t0Lab": hhmm(t0), "nowLab": hhmm(t) if ctx.mode == "past" else M("common.chart.now", "Now"), "t1Lab": t1_lab, "hover": hover}


def week_bars(ctx: Ctx, k: dict) -> dict:
    D = ctx.D
    if k["kind"] == "ontime":
        days = [d for d in WEEK if D.late_by_day.get(dkey(d)) and D.late_by_day[dkey(d)][0] >= 100 and d <= k["yd"]]
        vals = [on_time(d) for d in days]
        ref = k["target"]
        mx = 100
    else:
        days = [d for d in WEEK if d <= k["yd"]]
        vals = [k["src"](dkey(d)) for d in days]
        ref = k.get("base")
        mx = max(vals + [ref or 0]) * 1.12
    good = lambda v: v >= k["target"] if k["kind"] == "ontime" else (v <= ctx.cfg["load"] * k["base"] if k.get("dir") == "down" else True)
    lab = lambda v: to_fixed(v, 0) + "%" if k.get("pct") else fmt(v)
    ref_name = "target" if k["kind"] == "ontime" else M("common.chart.weekAvgLow", "week average")
    ref_row = lambda: trow(M("common.chart.target", f"Target") if k["kind"] == "ontime" else M("common.chart.weekAvg", "Week average"), lab(ref) if ref is not None else "–")
    bars = [{"label": mdayn(d), "valText": lab(v), "frac": v / mx if mx else 0, "good": good(v), "current": d == k["yd"],
             "tip": tipd(mdayn(d), [trow(k["lab"], lab(v)), ref_row()],
                         tip_cmp(v, ref, ref_name, lambda x: fmt(js_round(x)), pct=bool(k.get("pct")), ratio=not k.get("pct")))}
            for d, v in zip(days, vals)]
    return {"type": "week", "bars": bars, "refFrac": (ref / mx) if (ref is not None and mx) else None, "info": k.get("dir") == "info",
            "aria": M("common.chart.byDayAria", f"{k['lab']} by day: ", lab=k['lab']) + ", ".join(f"{b['label']} {b['valText']}" for b in bars),
            "refLab": M("common.chart.targetPct", f"Target {js_num(k['target'])}%", tg=k['target']) if k["kind"] == "ontime" else M("common.chart.weekAvg", "Week average"),
            "badLab": M("common.kpi.belowTarget", "Act now · below target") if k["kind"] == "ontime" else M("common.kpi.overLimit", "Act now · over the limit")}


def kpi_card(ctx: Ctx, k: dict, snap: Snap, big: bool = True) -> dict:
    st = kpi_status(ctx, k, k["val"])
    ic, word = STAT[st]
    f = (lambda v: to_fixed(v, 1) + "%") if k.get("pct") else (lambda v: fmt(js_round(v)))
    cmp = ""
    if k.get("mode") == "target":
        d = k["val"] - k["target"]
        cmp = M("common.kpi.ptsVsTarget", f"{'▲' if d >= 0 else '▼'} {to_fixed(abs(d), 1)} pts vs {js_num(k['target'])}% target", arrow='▲' if d >= 0 else '▼', d=Fix(abs(d), 1), tg=k['target'])
    elif k.get("base") is not None and k.get("mode") not in ("review", "info"):
        d = 100 * (k["val"] - k["base"]) / k["base"] if k["base"] else 0
        cmp = (M("common.kpi.sameAs", f"Same as {k['baseLab']} ({f(k['base'])})", base=k['baseLab'], v=f(k['base'])) if abs(d) < 1
               else M("common.kpi.pctVs", f"{'▲' if d > 0 else '▼'} {to_fixed(abs(d), 0)}% vs {k['baseLab']} ({f(k['base'])})", arrow='▲' if d > 0 else '▼', d=Fix(abs(d), 0), base=k['baseLab'], v=f(k['base'])))
    elif k.get("mode") == "review":
        cmp = M("common.kpi.markChecked", "Mark each record as checked; nothing is deleted") if k["val"] else M("common.kpi.nothingReview", "Nothing to review")
    if k.get("mode") == "info" and k.get("base") is not None:
        d = 100 * (k["val"] - k["base"]) / k["base"] if k["base"] else 0
        cmp = (M("common.kpi.sameAs", f"Same as {k['baseLab']} ({f(k['base'])})", base=k["baseLab"], v=f(k["base"])) if abs(d) < 1 else
               M("common.kpi.pctVs", f"{('▲ ' if d > 0 else '▼ ') + to_fixed(abs(d), 0) + '% vs'} {k['baseLab']} ({f(k['base'])})",
                 arrow='▲' if d > 0 else '▼', d=Fix(abs(d), 0), base=k["baseLab"], v=f(k["base"])))
    chart = None
    if big:
        chart = day_chart(ctx, k, snap, st) if k.get("key") else week_bars(ctx, k)
    return {"lab": k["lab"], "valText": f(k["val"]), "st": st, "icon": ic, "word": word, "cmp": cmp, "def": k["def"],
            "go": k.get("go"), "goLab": k.get("goLab"), "chart": chart, "tip": kpi_tip(k, f)}


def kpi_tip(k: dict, f: Callable) -> dict:
    """Hover detail for a KPI tile (UX fix 5d): value, target or usual, and the difference."""
    rows = [trow(M("common.chart.now", "Now"), f(k["val"]))]
    if k.get("mode") == "target":
        rows.append(trow(M("common.chart.target", "Target"), f"{js_num(k['target'])}%"))
        return tipd(k["lab"], rows, tip_cmp(k["val"], k["target"], "target", pct=True))
    if k.get("base") is not None and k.get("mode") != "review":
        rows.append(trow(k.get("baseLab", "usual").capitalize(), f(k["base"])))
        return tipd(k["lab"], rows, tip_cmp(k["val"], k["base"], k.get("baseLab", "usual"), f, pct=bool(k.get("pct")), ratio=True))
    return tipd(k["lab"], rows)


def role_kpis(ctx: Ctx, snap: Snap, pick: list[str] | None = None, view: str | None = None) -> list[dict]:
    D, cfg = ctx.D, ctx.cfg
    K = kpi_fns(ctx)
    t, hh = snap.t, hhmm(snap.t)
    wk_idx = WEEK.index(snap.day) if snap.day in WEEK else -1
    tl = [mdayn(d) for d in WEEK]

    def hour_kpi(key, **o):
        tr = [K[key](snapshot(d * 1440 + (t % 1440))) for d in WEEK]
        return {"key": key, "val": K[key](snap), "base": avg(tr), "baseLab": M("common.kpi.weekAvgAt", f"week avg at {hh}", hh=hh), "trend": tr, "cur": wk_idx, "tlabels": tl, **o}

    y = last_weekday(snap.day)
    ys = [d for d in WEEK if D.late_by_day.get(dkey(d)) and D.late_by_day[dkey(d)][0] >= 100]
    on_k = None if y is None else {"kind": "ontime", "yd": y, "lab": M("common.kpi.ontimeLab", f"On time, orders planned {mdayn(y)}", day=DayS(y)), "val": on_time(y), "pct": True,
                                   "mode": "target", "target": cfg["ontime"], "def": M("common.kpi.ontimeDef", f"Share handed over on their planned day. Target: {js_num(cfg['ontime'])}%.", tg=cfg['ontime']),
                                   "go": "trends", "goLab": M("common.kpi.seeTrend", "See trend")}

    def lines(src, lab, defn, dirn):
        if y is None:
            return None
        tr = [src(dkey(d)) for d in WEEK]
        return {"kind": "lines", "src": src, "yd": y, "lab": lab, "val": src(dkey(y)), "base": avg(tr), "baseLab": M("common.kpi.weekAvgShort", "week avg"), "dir": dirn,
                "mode": "info" if dirn == "info" else None, "def": defn}

    wk = lambda k: D.in_lines_day.get(k, 0) + D.out_lines_day.get(k, 0)
    yl = mdayn(y) if y is not None else ""
    past_k = hour_kpi("past", mode="remind", lab=M("common.kpi.past", "Open orders past planned day"), **{"def": M("common.kpi.pastDef", "Not yet handed over, and the planned day has passed.")}, go="outbound", goLab=M("common.kpi.seeOrders", "See orders"))
    np_k = hour_kpi("notPacked", lab=M("common.kpi.notPacked", "Due today, not fully packed"), **{"def": M("common.kpi.notPackedDef", "Planned for today with cartons still to pack.")}, go="outbound", goLab=M("common.kpi.seeOrders", "See orders"))
    top_g = lambda: hour_kpi("topGroup", mode="remind", lab=M("common.kpi.largest", "Largest group past planned day"), **{"def": M("common.kpi.largestDef", "Most orders past their planned day for one country and forwarder. One pickup clears it.")}, go="outbound", goLab=M("common.kpi.seeGroups", "See groups"))
    due_k = lambda go: hour_kpi("due", lab=M("common.kpi.due", "Orders due today"), mode="info", **{"def": M("common.kpi.dueDef", "Planned for today and not yet handed over.")}, go=go, goLab=M("common.kpi.seePacking", "See packing priorities") if go == "atrisk" else M("common.kpi.seeOrders", "See orders"))
    packed_k = lambda: hour_kpi("packedDue", lab=M("common.kpi.packed", "Due today already packed"), pct=True, dir="up", **{"def": M("common.kpi.packedDef", "Share of today’s orders ready for pickup.")})
    dock_k = lambda: hour_kpi("dock", lab=M("common.kpi.dock", "Deliveries waiting at the dock"), **{"def": M("common.kpi.dockDef", "Docked but not yet received.")}, go="inbound", goLab=M("common.kpi.seeDeliveries", "See deliveries"))
    over_k = lambda: hour_kpi("dockOver", lab=M("common.kpi.overUsual", "Waiting longer than usual"), **{"def": M("common.kpi.overUsualDef", "Over the usual dock-to-receipt time for their type (90% finish within it).")}, go="inbound", goLab=M("common.kpi.seeDeliveries", "See deliveries"))
    lines_in = lambda: lines(lambda k: D.in_lines_day.get(k, 0), M("common.kpi.lines", f"Lines received {yl}", yl=yl), M("common.kpi.linesDef", "Inbound lines received that day."), "info")
    stuck_k = lambda d=M("common.kpi.dqDef", "Almost certainly a data issue, not a real wait. Sent to the data owner."), goLab=M("common.kpi.seeChecks", "See data checks"): hour_kpi("stuck", lab=M("common.kpi.dock5", "At the dock over 5 days"), mode="review", **{"def": d}, go="checks", goLab=goLab)
    fwd_k = lambda lab, d: hour_kpi("fwd20", mode="remind", lab=lab, **{"def": d}, go="outbound", goLab=M("common.kpi.seeFwds", "See forwarders"))
    work_k = lambda: lines(wk, M("common.kpi.workload", f"Workload {yl} (lines)", yl=yl), M("common.kpi.workloadDef", f"Inbound + outbound lines. Over {js_num(cfg['load'])}× the week average means plan extra people.", lim=cfg['load']), "down")
    noplan_k = lambda: hour_kpi("noPlan", lab=M("common.kpi.noPlan", "Open orders with no planned date"), mode="review", **{"def": M("common.kpi.noPlanDef", "Internal movements (Milkrun to ABC, Scrap): not judged against a planned day.")}, go="checks", goLab=M("common.kpi.review", "Review"))
    early_k = lambda: hour_kpi("early", lab=M("common.kpi.planBefore", "Planned before they were created"), mode="review", **{"def": M("common.kpi.planBeforeDef", "They look past their planned day the moment they appear. Label them; don’t delete.")}, go="checks", goLab=M("common.kpi.review", "Review"))

    if pick:
        lib = {"past": lambda: past_k, "notPacked": lambda: np_k, "onTime": lambda: on_k, "topGroup": top_g, "due": lambda: due_k("atrisk"),
               "packedDue": packed_k, "dock": dock_k, "dockOver": over_k, "linesIn": lines_in, "stuck": stuck_k,
               "fwd20": lambda: fwd_k(M("common.kpi.fwdOver", f"Forwarders with {js_num(cfg['fwd'])}+ past planned day", n=cfg['fwd']), M("common.kpi.fwdOverDef", f"Forwarders holding {js_num(cfg['fwd'])} or more orders past their planned day. Worth a check with the Shipping team.", n=cfg['fwd'])),
               "work": work_k, "noPlan": noplan_k, "early": early_k}
        ks = [k for k in (lib[n]() for n in pick) if k]
        out = []
        for k in ks:
            k = dict(k)
            if k.get("go") == view:
                k["go"] = None
            out.append(k)
        return out
    sets = {
        "out": [past_k, np_k, top_g(), on_k],
        "plan": [due_k("outbound"), np_k, packed_k(), past_k],
        "in": [dock_k(), over_k(), lines_in(), stuck_k()],
        "mgr": [on_k, past_k, fwd_k(M("common.kpi.fwd20", "Forwarders with 20+ past planned day"), M("common.kpi.fwd20Def", "Forwarders holding 20 or more orders past their planned day. Worth a check with the Shipping team.")), work_k()],
        "dq": [noplan_k(), early_k(), stuck_k(M("common.kpi.dock5Def", "Docked weeks ago with no receipt. Confirm or close the record."), M("common.kpi.review", "Review"))],
    }
    return [k for k in sets.get(ctx.role, sets["out"]) if k]


def chart_worth(k: dict) -> bool:
    """UX fix 9: a tile keeps its chart only where the shape over time changes a decision: open orders past their planned
    day through the day, and the on-time share by day. Every other tile shows its number and comparison text."""
    return k.get("key") == "past" or k.get("kind") == "ontime"


def page_kpis(ctx: Ctx, snap: Snap, pick=None, view=None) -> list[dict]:
    out = []
    for k in role_kpis(ctx, snap, pick, view):
        c = kpi_card(ctx, k, snap, big=chart_worth(k))
        out.append(c)
    return out


def page_cards(ctx: Ctx, snap: Snap, test: Callable[[dict], bool], title: str) -> dict:
    cs = [c for c in all_cards(ctx, snap) if test(c)]
    mine_c = [c for c in cs if c["owner"] == ctx.role or c.get("proposer") == ctx.role]
    rest = [c for c in cs if c not in mine_c]
    return {"title": title, "n": len(cs), "sub": M("common.page.cardsSub", "Cards raised by the rules for this screen.") if cs else M("common.page.noCards", f"No rule has fired for this screen at {hhmm(snap.t)}.", at=Hm(snap.t)),
            "mine": [card_view(ctx, c, snap) for c in mine_c], "rest": [other_row(c) for c in rest]}


# ================================================================ projections
def rng(e: dict) -> dict:
    if e["mid"] is not None:
        return {"main": M("common.proj.about", f"about {fmt(e['mid'])}", v=e['mid']), "sub": f"({fmt(e['lo'])}–{fmt(e['hi'])})", "method": e.get("method")}
    return {"main": M("common.proj.upTo", f"up to {fmt(e['worst'])}", v=e['worst']), "sub": None}


def proj_series(ctx: Ctx, snap: Snap, T: int, key: str) -> dict:
    now = snap.t
    t0 = max(snap.day * 1440 + 360, now - 720)
    stp = max(60, math.ceil((T - now) / 24 / 60) * 60)
    val = (lambda s: len(s.past)) if key == "past" else (lambda s: len(s.due)) if key == "due" else (lambda s: len(s.notPacked))
    hist, proj = [], []
    t = math.ceil(t0 / 60) * 60
    while t < now:
        hist.append([t, val(snapshot(t))])
        t += 60
    hist.append([now, val(snap)])
    if key != "np" and T > now:
        ts = list(range(now + stp, T, stp)) + [T]
        for u in ts:
            e = project(ctx, snap, u)[key]
            if not e:
                break
            proj.append([u, e["mid"] if e["mid"] is not None else e["worst"], e["lo"], e["hi"]])
    t1 = max(snap.day * 1440 + ctx.cfg["cut"] * 60 + 60, now + 60) if key == "np" else max(T, now + 60)
    return {"type": "proj", "hist": hist, "proj": proj, "t0": hist[0][0], "t1": t1, "now": now}


def _at_label(snap: Snap, T: int) -> str:
    return "midnight" if T == (snap.day + 1) * 1440 else hhmm(T) if day_of(T) == snap.day else mwhen(T)


def proj_kpis(ctx: Ctx, snap: Snap, T: int) -> dict:
    p, role, cfg = project(ctx, snap, T), ctx.role, ctx.cfg
    at = _at_label(snap, T)
    cut_t = snap.day * 1440 + cfg["cut"] * 60

    def card(lab, val, foot, st="soon", chart=None, marks=None):
        if chart is not None and marks:
            chart["marks"] = [[m[0], m[1]] for m in marks]
        return {"lab": lab, "val": val, "foot": foot, "st": st, "chart": chart}

    def past_c():
        e = p["past"]
        foot = (M("common.proj.pastFoot", f"Projected. {e['method']} {fmt(e['worst'])} if nothing ships.", method=e['method'], worst=e['worst'])
                if e["mid"] is not None else M("common.proj.ifNothing", f"If nothing ships. {e.get('method') or ''}", method=e.get('method') or ''))
        st = "act" if e["mid"] is not None and e["mid"] > len(snap.past) else "soon"
        return card(M("common.proj.pastAt", f"Past planned day at {at}", at=at), rng(e), foot, st, proj_series(ctx, snap, T, "past"), [[(snap.day + 1) * 1440, M("dashboard.midnight", "Midnight")]])

    def due_c():
        if not p["due"]:
            return None
        return card(M("common.proj.dueAt", f"Due today, still open at {at}", at=at), rng(p["due"]), M("common.proj.dueFoot", f"Projected. {fmt(p['due']['worst'])} are open now; anything still open at midnight is past its planned day. {p['due'].get('method') or ''}", n=p['due']['worst'], method=p['due'].get('method') or ''),
                    "soon", proj_series(ctx, snap, T, "due"), [[cut_t, M("common.proj.cutoff", f"Cut-off {js_num(cfg['cut'])}:00", h=cfg['cut'])]])

    def ot_c():
        o = p["ontime"]
        if not o:
            return None
        val = ({"main": M("common.proj.aboutPct", f"about {to_fixed(o['mid'], 0)}%", v=Fix(o['mid'], 0)), "sub": f"({to_fixed(o['mn'], 0)}–{to_fixed(o['mx'], 0)}%)"} if o["mid"] is not None
               else {"main": f"{to_fixed(o['lo'], 0)}–100%", "sub": None})
        done = 100 * o["shipped"] / o["N"]
        chart = {"type": "ontime", "done": done, "mid": o["mid"], "mn": o["mn"], "mx": o["mx"], "target": cfg["ontime"],
                 "doneText": to_fixed(done, 0), "midText": to_fixed(o["mid"], 0) if o["mid"] is not None else "?"}
        return card(M("common.proj.ontimeLab", "On time today, by midnight"), val,
                    M("common.proj.ontimeFoot", f"Projected. Target {js_num(cfg['ontime'])}%. {fmt(o['shipped'])} of {fmt(o['N'])} orders planned today have left so far; {fmt(o['D'])} are still open. {o.get('method') or ''}", tg=cfg['ontime'], shipped=o['shipped'], n=o['N'], open=o['D'], method=o.get('method') or ''),
                    "act" if o["mid"] is not None and o["mid"] < cfg["ontime"] else "ok", chart)

    def np_c():
        sr = proj_series(ctx, snap, T, "np")
        first = sr["hist"][0][1]
        n = p["notPacked"]
        foot = (M("common.proj.packBefore", f"Must be packed before the {js_num(cfg['cut'])}:00 cut-off", h=cfg['cut']) + (M("common.proj.inMin", f" (in {in_min(cut_t - snap.t)})", m={"m": cut_t - snap.t}) if snap.t < cut_t else "") + ". "
                + (M("common.proj.packedSince", f"{fmt(first - n)} packed since {hhmm(sr['t0'])}.", n=first - n, at=Hm(sr['t0'])) if first > n else ""))
        return card(M("common.proj.notPackedDue", "Not packed, due today"), {"main": fmt(n), "sub": None}, foot, "soon" if n else "ok", sr, [[cut_t, M("common.proj.cutoff", f"Cut-off {js_num(cfg['cut'])}:00", h=cfg['cut'])]])

    def dock_c():
        D = ctx.D
        W = max(60, T - snap.t)
        pts = [{"asn": D.asns[x["i"]][0], "atHH": hhmm(x["at"]), "left": 100 * (x["at"] - snap.t) / W, "type": D.types[D.a_type[x["i"]]]} for x in p["dockPass"]]
        n = len(pts)
        chart = {"type": "dock", "points": pts, "nowLab": hhmm(snap.t), "endLab": mwhen(T)}
        return card(M("common.proj.dockPass", f"Deliveries passing usual time by {at}", at=at), {"main": fmt(n), "sub": None},
                    M("common.proj.dockDot", "Each dot is a delivery now at the dock, at the moment it goes over its usual time.") if n else M("common.proj.dockNone", "None of the deliveries now at the dock goes over before then."),
                    "soon" if n else "ok", chart)

    sets = {"out": [past_c, due_c, ot_c], "plan": [due_c if p["due"] else past_c, np_c, ot_c], "in": [dock_c, past_c],
            "mgr": [ot_c, past_c, due_c], "dq": []}
    cards = [c for c in (f() for f in sets.get(role, [])) if c]
    known = hhmm(snap.t) if day_of(T) == snap.day else mwhen(snap.t)
    return {"cards": cards, "legend": M("common.proj.legend", f"Projections use what is known at {known} and the usual pattern of the other days of this week (never the projected day itself), and stop at midnight. The range is the 10th to 90th percentile of those days; see how good they have been on Trends.", known=known)}


def proj_panel(ctx: Ctx, snap: Snap, page: str):
    if ctx.mode != "next":
        return None
    D = ctx.D
    p = project(ctx, snap, ctx.at)
    at = _at_label(snap, ctx.at)
    if page == "inbound":
        rows = [{"asn": D.asns[x["i"]][0], "type": D.types[D.a_type[x["i"]]], "docked": mwhen(int(D.a_dock[x["i"]])), "passes": hhmm(x["at"])} for x in p["dockPass"]]
        return {"at": at, "kind": "inbound", "rows": rows}
    chips = [RM("common.proj.chipPast", R(f"Projected past planned day at {at}: ", (_rng_text(p["past"]), True)), at=at, v=_rng_text(p["past"]))]
    if p["due"]:
        chips.append(RM("common.proj.chipDue", R(f"Projected due today, still open at {at}: ", (_rng_text(p["due"]), True)), at=at, v=_rng_text(p["due"])))
    chips.append(RM("common.proj.chipNotPacked", R("Not packed now: ", (fmt(p["notPacked"]), True)), v=p["notPacked"]))
    return {"at": at, "kind": "orders", "chips": chips, "lanes": p["lanes"], "method": p["past"].get("method")}


def _rng_text(e):
    r = rng(e)
    return r["main"] + (" " + r["sub"] if r["sub"] else "")


def hindsight(ctx: Ctx, snap: Snap) -> dict:
    cs = [c for c in all_cards(ctx, snap) if c["owner"] == ctx.role or c.get("proposer") == ctx.role]
    os_ = [outcome(ctx, c, snap.t)["k"] for c in cs]
    n = lambda k: sum(1 for x in os_ if x == k)
    gone = sum(1 for i in snap.past if ctx.D.o_hand[i] <= ctx.t)
    return {"sub": M("common.hind.sub", f"Looking back from {mwhen(ctx.t)} at the {len(cs)} card{'' if len(cs) == 1 else 's'} you had at {mwhen(snap.t)}.",
                     now=When(ctx.t), count=len(cs), n=len(cs), then=When(snap.t)),
            "approved": n("approved"), "dismissed": n("dismissed"), "self": n("self"), "open": n("open"),
            "pastThen": fmt(len(snap.past)), "gone": fmt(gone)}


# ================================================================ shared pieces
SEV_RANK = {"late": 0, "due": 1, "dq": 2, "remind": 3}   # I15 / WA-21: overdue first, then due soon, then data checks


def urgency(c: dict) -> tuple:
    """Card order (WA-21): most urgent first, then the soonest deadline, then the bigger group."""
    return (SEV_RANK.get(c.get("sev"), 3), c.get("trig") or 0, -len(c["ids"]))

def recs(ctx: Ctx, snap: Snap, mine_c: list[dict]) -> dict:
    t = snap.t
    if ctx.mode == "next":
        cs = [c for c in mine_c if c.get("tier") == "prevent" and c["trig"] <= ctx.at]
        return {"kind": "next", "atWhen": mwhen(ctx.at), "atHH": hhmm(ctx.at), "cards": [card_view(ctx, c, snap) for c in cs]}
    if not mine_c:
        nx = next_card_for(ctx, ctx.role, t) if ctx.can_act() else None
        return {"kind": "empty", "hh": hhmm(t),
                "next": {"rule": nx["c"]["rule"], "title": nx["c"]["title"], "t": nx["t"], "when": mwhen(nx["t"])} if nx else None}
    tiers = []
    for k in TIER_ORDER.get(ctx.role, TIER_ORDER["out"]):
        cs = sorted([c for c in mine_c if c.get("tier") == k], key=urgency)
        if not cs:
            continue
        tiers.append({"k": k, "name": TIERS[k][0], "sub": TIERS[k][1], "n": len(cs), "open": k not in ("review", "remind") or (k == "review" and ctx.role == "mgr"),
                      "shown": [card_view(ctx, c, snap) for c in cs[:3]], "rest": [card_view(ctx, c, snap) for c in cs[3:]]})
    return {"kind": "tiers", "tiers": tiers}


def hbars(rows, mx=None, cls=""):
    mx = mx if mx is not None else max([r[1] for r in rows] + [1])
    return {"kind": "hbars", "rows": [{"nm": r[0], "n": r[1], "nText": fmt(r[1]), "frac": (r[1] / mx) if mx else 0} for r in rows], "cls": cls}


def look_first(ctx: Ctx, snap: Snap) -> dict:
    D, r, t = ctx.D, ctx.role, snap.t
    if r == "plan":
        g = [[k, len(v)] for k, v in group_by(snap.notPacked, D.lane)[:8]]
        return {"h": M("common.look.h", "Where to look first"), "sub": M("common.look.packSub", "Due today and not fully packed, by country · forwarder. Pack the top lanes first."),
                "body": hbars(g, g[0][1], "acc") if g else {"kind": "empty", "text": M("common.look.allPacked", "Everything due today is packed.")}}
    if r == "in":
        rows = sorted([[f"{D.asns[i][0]} · {D.types[D.a_type[i]]}", js_round((t - D.a_dock[i]) / 60), ctx.usual_min(i) / 60] for i in snap.dock],
                      key=lambda x: -x[1])[:8]
        body = ({"kind": "dock", "rows": [{"nm": nm, "h": h, "hText": fmt(h), "over": h > u, "frac": min(1, h / max(u * 1.5, 1))} for nm, h, u in rows]}
                if rows else {"kind": "empty", "text": M("common.look.noDock", "No deliveries waiting at the dock.")})
        return {"h": M("common.look.h", "Where to look first"), "sub": M("common.look.dockSub", "Deliveries waiting at the dock, longest wait first."), "body": body}
    if r == "mgr":
        rows = []
        for d in WEEK:
            v = D.late_by_day.get(dkey(d))
            if v and v[0] >= 100:
                rows.append({"nm": mdayn(d), "v": 100 * v[1] / v[0], "sub": "n=" + fmt(v[0])})
        return {"h": M("common.look.h", "Where to look first"), "sub": M("common.look.lateSub", "Share handed over after the planned day, by planned day (weekdays). On-time target 70% = at most 30% after; red bars miss it."),
                "body": {"kind": "pct", "rows": [{**x, "vText": to_fixed(x["v"], 0) + "%", "frac": min(100, x["v"]) / 100, "red": x["v"] >= 30} for x in rows]}}
    if r == "dq":
        K = kpi_fns(ctx)
        g = sorted([[M("common.look.dq02", "DQ-02 · no planned date"), K["noPlan"](snap)], [M("common.look.dq01", "DQ-01 · planned before created"), K["early"](snap)],
                    [M("common.look.dq03", "DQ-03 · docked over 5 days"), K["stuck"](snap)]], key=lambda x: -x[1])
        return {"h": M("common.look.h", "Where to look first"), "sub": M("common.look.dqSub", "Open suspect records by data check, at this hour."), "body": hbars(g, max(1, g[0][1]), "acc")}
    g = [[k, len(v)] for k, v in group_by(snap.past, D.lane)[:8]]
    return {"h": M("common.look.h", "Where to look first"), "sub": M("common.look.pastSub", "Open orders past their planned day, by country · forwarder"),
            "body": hbars(g, g[0][1]) if g else {"kind": "empty", "text": M("common.look.noPast", "No orders past their planned day at this time.")}}


def order_state(ctx: Ctx, i: int, t: int) -> str:
    D = ctx.D
    if D.o_created[i] > t:
        return M("common.order.notCreated", "Not created yet")
    if D.o_hand[i] <= t:
        return M("common.order.handed", "Handed over")
    if not D.o_has_plan[i]:
        return M("common.order.noPlan", "No planned date")
    d = day_of(t)
    return M("common.order.past", "Past planned day") if D.o_planned[i] < d else M("common.order.due", "Due today") if D.o_planned[i] == d else M("common.order.later", "Planned later")


def order_table(ctx: Ctx, ids: list[int], t: int, cap: int = 60, hide: str = "", likely: bool = False) -> dict:
    """likely (UX fix 14c, Outbound): add the "Likely late" column, the late share of similar orders on the other days."""
    from ..forecast import likely_late, MIN_SIMILAR
    D = ctx.D
    lk = {i: likely_late(i, t) for i in ids} if likely else {}
    # oldest planned day first; within a day, the most likely late first (UX fix 14c: a tie-breaker only)
    srt = sorted(ids, key=lambda i: ((int(D.o_planned[i]) if D.o_has_plan[i] else 99), -((lk.get(i) or {}).get("pct") or -1), int(D.o_created[i])))
    rows = []
    for i in srt[:cap]:
        rows.append({"i": i, "key": D.order_keys[i], "country": D.countries[D.o_country[i]], "fwd": D.fwds[D.o_fwd[i]],
                     "planned": mdayn(int(D.o_planned[i])) if D.o_has_plan[i] else "—", "state": order_state(ctx, i, t),
                     "stK": order_state(ctx, i, t).key.split(".")[-1],
                     "packed": hhmm(int(D.o_ready[i])) if D.o_has_ready[i] and D.o_ready[i] <= t else None,
                     "lines": int(D.o_lines[i]), "cartons": int(D.o_cartons[i]),
                     **({"likely": lk.get(i)} if likely else {})})
    return {"rows": rows, "hideC": "c" in hide, "hideF": "f" in hide, "total": len(ids), "cap": cap,
            **({"likelyCol": True, "likelyNote": M("common.likely.note", f"Likely after planned day = the share of similar orders handed over after their planned day on the other days of this week "
                                                 f"(same forwarder, created before or after 12:00, packed or not by now). "
                                                 f"Shown for orders due today with at least {MIN_SIMILAR} similar orders.", n=MIN_SIMILAR)} if likely else {}),
            "more": M("common.table.showing", f"Showing {cap} of {fmt(len(ids))}, oldest planned day first.", cap=cap, n=len(ids)) if len(ids) > cap else None}


def bars_spec(rows: list[dict], label: str, mx: float, grid: list, gfmt: Callable, ref=None, ref_label=None,
              names: list[str] | None = None, ref_name: str | None = None, vf: Callable | None = None, pct: bool = False,
              refs: list[float] | None = None) -> dict:
    """Grouped bars. Hover detail (UX fix 5d): names = one name per series; each bar is compared with the reference line
    (ref, called ref_name) or with its own series' reference (refs, e.g. the week average); vf formats a value.
    A row that already has "cmp" keeps it."""
    vf = vf or (lambda v: fmt(js_round(v)))
    for r in rows:
        if "cmp" in r:
            continue
        rs = refs if refs is not None else [ref] * len(r["vals"]) if ref is not None else None
        if rs is not None:
            r["cmp"] = [tip_cmp(v, b, ref_name or ref_label or M("common.chart.theLine", "the line"), vf, pct=pct) for v, b in zip(r["vals"], rs)]
    return {"label": label, "max": mx, "grid": [[g, gfmt(g)] for g in grid], "rows": rows, "ref": ref, "refLabel": ref_label,
            "names": names}


# ================================================================ hover detail on charts (UX fix 5d)
def ratio_text(v: float, limit: float = 1.0) -> str:
    """A ratio shown next to a status word (UX fix 5c): one decimal, but two when it would round to the limit,
    so a flagged 1.04× never reads as exactly usual ("1.0×")."""
    return to_fixed(v, 2) if to_fixed(v, 1) == to_fixed(limit, 1) else to_fixed(v, 1)


def tip_cmp(v: float | None, ref: float | None, name: str, f: Callable = lambda x: fmt(js_round(x)),
            pct: bool = False, ratio: bool = False) -> str | None:
    """'+7 above usual', '3.1 pts below target', 'Same as usual'; ratio adds '(1.04×)', two decimals when it would
    round to 1.0. None when there is nothing to compare with."""
    if v is None or ref is None:
        return None
    d = v - ref
    mag = M("common.cmp.pts", f"{to_fixed(abs(d), 1)} pts", d=Fix(abs(d), 1)) if pct else f(abs(d))
    if mag in (f(0), M("common.cmp.pts0d", "0.0 pts"), M("common.cmp.pts0", "0 pts")):
        s = M("common.cmp.sameAs", f"Same as {name}", name=name)
    else:
        s = f"{'+' if d > 0 else '−'}{mag} {'above' if d > 0 else 'below'} {name}"
    if ratio and not pct and ref > 0:
        s += f" ({ratio_text(v / ref)}×)"
    return s


def trow(name: str, val: str, col: str | None = None, proj: bool = False) -> dict:
    """One line of a hover box: legend colour, series name, value; proj marks a point after Now."""
    return {"name": name, "val": val, "col": col, "proj": proj}


def tipd(head: str, rows: list[dict], cmp: str | None = None) -> dict:
    return {"head": head, "rows": rows, "cmp": cmp}
