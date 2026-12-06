"""Screen: Priorities (view id "priorities", UX fix 2).

Home's decision page: one goal bar for the role (bullet graph: now, target, projection), then the role's cards in
three groups ranked by orders or deliveries affected (Act now, Coming up today, Waiting on others), then a collapsed
"On track" line. Packing groups (from Packing priorities, atrisk.py) are the planner's main list and sit under
Coming up for the outbound supervisor.

All values come from existing engine functions (project, snapshot, kpi_fns, covered, usual_min); no rule logic here.
"""
from __future__ import annotations

from ..i18n import Day, DayS, Fix, Hm, M, mwhen, When
from ..forecast import forecast, text as ftext
from ..engine import all_cards, Ctx, DQ_WAIT, kpi_fns, project, ROLES, Snap, snapshot, WEEK
from ..fmt import day_of, dkey, fmt, hhmm, js_num, to_fixed, when
from .atrisk import v_atrisk
from .common import card_view, urgency

GOALS = {
    "out": M("priorities.goals.out", "Hand over today’s orders on their planned day"),
    "plan": M("priorities.goals.plan", "Pack today’s orders before the 12:00 packing check"),
    "in": M("priorities.goals.in", "Receive deliveries within their usual dock-to-receipt time"),
    "mgr": M("priorities.goals.mgr", "Keep this week’s on-time share at or above target"),
    "dq": M("priorities.goals.dq", "Label every record with a data issue"),
}


def _pct(x: float | None, d: int = 1) -> str:
    """A measured share: 1 decimal, like the Dashboard tiles (I35). Projections pass d=0 (an estimate, not a count)."""
    return "–" if x is None else f"{to_fixed(x, d)}%"

def goal_status(proj, target, better: str, margin_setting: float, by: str, count: tuple[str, str] | None = None,
                usual: bool = False) -> dict:
    """Status of a goal from its projection (UX fix 2b).
    On track: the projection meets the target. At risk: it misses by no more than the margin. Behind: it misses by more.
    Margin: the at-risk setting in points for % goals; for count goals 10% of the target or the setting in items,
    whichever is larger. count = (one, many) unit words for count goals (None for % goals).
    The status is judged on the rounded projection, so the sentence and the status always agree."""
    if proj is None:
        none = M("priorities.goalBar.noProj", "No projection yet")
        return {"st": "info", "word": none, "text": none}
    pr, tg = round(proj), target
    miss = (tg - pr) if better == "up" else (pr - tg)
    margin = margin_setting if count is None else max(0.1 * tg, margin_setting)
    st = "ok" if miss <= 0 else "soon" if miss <= margin else "act"
    word = M(f"priorities.goalBar.{st}", {"ok": "On track", "soon": "At risk", "act": "Behind"}[st])
    when = f" {by}" if by else ""
    head = M("priorities.goalBar.usual" if usual else "priorities.goalBar.heading", "usually at" if usual else "heading for")   # UX fix 14d
    b = "By" if by else ""          # UX fix 16b: one message per shape of sentence, with or without "by …"
    if count is not None:
        text = M(f"priorities.goalBar.count{b}", f"{word}: {head} {fmt(pr)} {count[0] if pr == 1 else count[1]}{when} (target {fmt(tg)})",
                 word=word, head=head, pr=pr, unit=count[0] if pr == 1 else count[1], by=by, tg=tg)
    elif st == "ok":
        text = M(f"priorities.goalBar.pct{b}", f"{word}: {head} {pr}%{when} (target {js_num(tg)}%)", word=word, head=head, pr=pr, by=by, tg=tg)
    else:
        text = M("priorities.goalBar.short", f"{word}: {head} {pr}%, {miss} point{'s' if miss != 1 else ''} short of {js_num(tg)}%",
                 word=word, head=head, pr=pr, count=miss, miss=miss, tg=tg)
    return {"st": st, "word": word, "text": text}


def _bar(lab: str, now, target, proj, unit: str, better: str, now_text: str, target_text: str, proj_text: str,
         sentence: str, note: str, mx: float = 100, lo=None, hi=None, what: tuple[str, str, str] = ("", "", ""),
         margin: float = 5, by: str = "", count: tuple[str, str] | None = None, method: str | None = None,
         done: bool = False, fallback: bool = False) -> dict:
    """Bullet graph spec. Positions are 0–100 along the scale so the frontend only lays them out.
    what = the words after each value (now, target, projection), so "3%" reads "3% handed over so far".
    by = when the projection is for ("by 18:00"); the status sentence is added to the end of sentence."""
    pos = lambda v: None if v is None else max(0.0, min(100.0, 100 * v / mx)) if mx else 0.0
    gs = goal_status(proj, target, better, margin, by, count, usual=fallback)
    st, word = gs["st"], gs["word"]
    return {"lab": lab, "unit": unit, "better": better, "st": st, "word": word, "statusText": gs["text"],
            "sentence": M("priorities.goalBar.sentence", f"{sentence} · {gs['text']}", s=sentence, status=gs["text"]), "note": note,
            "now": pos(now), "target": pos(target), "proj": pos(proj), "lo": pos(lo), "hi": pos(hi),
            "nowText": now_text, "targetText": target_text, "projText": proj_text,
            "nowWhat": what[0], "targetWhat": what[1], "projWhat": what[2], "scaleText": [f"0{unit}", f"{js_num(mx)}{unit}"],
            "projMethod": method, "projDone": done, "projFallback": fallback}


def goal_bar(ctx: Ctx, snap: Snap) -> dict:
    D, cfg, role, t, day = ctx.D, ctx.cfg, ctx.role, snap.t, snap.day
    cut_t, mid_t = day * 1440 + cfg["cut"] * 60, (day + 1) * 1440
    target_ot = cfg["ontime"]
    m = cfg["atRisk"]     # at-risk margin (Settings)
    if role == "out":
        w = (M("priorities.what.handedSoFar", "handed over so far"), M("priorities.what.onTime", "on time"), M("priorities.what.onTimeMid", "on time by midnight"))
        o = project(ctx, snap, mid_t)["ontime"]
        if not o:
            return _bar(GOALS[role], None, target_ot, None, "%", "up", "–", f"{js_num(target_ot)}%", "–",
                        M("priorities.out.sentence", f"Hand over {js_num(target_ot)}% of today’s orders on their planned day", tg=target_ot),
                        M("priorities.out.few", "Fewer than 100 orders are planned for today, so there is no on-time share to track."), what=w, margin=m)
        now = 100 * o["shipped"] / o["N"]
        pj = o["mid"]
        return _bar(GOALS[role], now, target_ot, pj, "%", "up", _pct(now), f"{js_num(target_ot)}%", ftext(o["f"]),
                    M("priorities.out.sentenceNow", f"Hand over {js_num(target_ot)}% of today’s orders on their planned day · {_pct(now)} handed over so far", tg=target_ot, now=_pct(now)),
                    M("priorities.out.note", f"{fmt(o['shipped'])} of {fmt(o['N'])} orders planned today have left.", shipped=o['shipped'], n=o['N']),
                    lo=o["mn"], hi=o["mx"], what=w, margin=m, by=M("priorities.by.midnight", "by midnight"), method=o["method"])
    if role == "plan":
        due, npk = len(snap.due), len(snap.notPacked)
        now = 100 * (due - npk) / due if due else 100.0
        chk = day * 1440 + 720
        fc = forecast("packed", t, chk)          # UX fix 14a: the same projection as the planner's Dashboard chart
        if t >= chk:                            # UX fix 14b: the check has passed, so its result, not a projection
            from .dashboard import check_12
            pj, when_txt, ptxt = fc["value"], M("priorities.by.check12", "at the 12:00 check"), check_12(D, day)
        else:
            pj, when_txt, ptxt = fc["value"], M("priorities.by.noon", "by 12:00"), ftext(fc)
        return _bar(GOALS[role], now, 100, pj, "%", "up", _pct(now), "100%", ptxt,
                    M("priorities.plan.sentence", f"Pack every order due today before the 12:00 check · {_pct(now)} packed so far", now=_pct(now)),
                    M("proj.join2", f"{fmt(due - npk)} of {fmt(due)} orders due today are packed; {fmt(npk)} still to pack. "
                      + ("" if pj is not None else "No other day to compare with yet."),
                      a=M("priorities.plan.note", f"{fmt(due - npk)} of {fmt(due)} orders due today are packed; {fmt(npk)} still to pack. ", packed=due - npk, due=due, npk=npk),
                      b="" if pj is not None else M("priorities.plan.noOther", "No other day to compare with yet.")),
                    what=(M("priorities.what.packedSoFar", "packed so far"), "packed", "" if t >= chk else M("priorities.what.packedBy", f"packed {when_txt}", when=when_txt)), margin=m, by=when_txt,
                    lo=None if t >= chk else fc["low"], hi=None if t >= chk else fc["high"], method=fc["method"], done=t >= chk)
    if role == "in":
        T = cut_t if t < cut_t else mid_t
        rec = [i for i in range(len(D.asns)) if D.a_has_dock[i] and D.a_has_gr[i] and int(D.a_gr[i]) // 1440 == day
               and int(D.a_gr[i]) <= t and int(D.a_gr[i]) - int(D.a_dock[i]) <= DQ_WAIT]
        ok = sum(1 for i in rec if int(D.a_gr[i]) - int(D.a_dock[i]) <= ctx.usual_min(i))
        act = [i for i in snap.dock if t - int(D.a_dock[i]) <= DQ_WAIT]
        safe = sum(1 for i in act if int(D.a_dock[i]) + ctx.usual_min(i) > T)
        now = 100 * ok / len(rec) if rec else None
        fc = forecast("inusual", t, T)           # UX fix 14a: projected from the other days, not a worst case
        pj = fc["value"]
        at = hhmm(T) if T < mid_t else M("priorities.midnight", "midnight")
        return _bar(GOALS[role], now, 90, pj, "%", "up", _pct(now), "90%", ftext(fc),
                    M("priorities.in.sentence", f"Receive 90% of deliveries within their usual time · {_pct(now)} within usual time so far today", now=_pct(now)),
                    M("priorities.in.note", f"{ok} of {len(rec)} deliveries received today were within their usual time. Of the {len(act)} now at the dock, "
                    f"{len(act) - safe} pass their usual time by {at} if they are not received first. Usual time = 90% of that type finish within it.", ok=ok, rec=len(rec), act=len(act), np=len(act) - safe, at=at),
                    what=(M("priorities.what.inSoFar", "within usual time so far today"), M("priorities.what.in", "within usual time"), M("priorities.what.inBy", f"within usual time by {at}", at=at)), margin=m, by=M("priorities.by.at", f"by {at}", at=at),
                    lo=fc["low"], hi=fc["high"], method=fc["method"])
    if role == "mgr":
        n = ok = 0
        for y in WEEK:
            r = D.late_by_day.get(dkey(y))
            if y < day and r and r[0] >= 100:
                n, ok = n + r[0], ok + r[0] - r[1]
        now = 100 * ok / n if n else None
        o = project(ctx, snap, mid_t)["ontime"]
        wk = lambda v: 100 * (ok + v / 100 * o["N"]) / (n + o["N"])
        if o and o["mid"] is not None:
            pj, plo, phi = wk(o["mid"]), wk(o["mn"]), wk(o["mx"])
            ptxt = M("priorities.goalBar.aboutLow" if o["f"].get("lowConf") else "priorities.goalBar.about",
                     f"about {_pct(pj, 0)} ({_pct(plo, 0)}–{_pct(phi, 0)})" + (" · low confidence" if o["f"].get("lowConf") else ""),
                     v=_pct(pj, 0), lo=_pct(plo, 0), hi=_pct(phi, 0))
            meth = M("priorities.goalBar.methAdded", o["method"] + " Added to the earlier weekdays’ result.", m=o["method"])
        else:
            pj, plo, phi, ptxt, meth = now, None, None, _pct(now), None
        return _bar(GOALS[role], now, target_ot, pj, "%", "up", _pct(now), f"{js_num(target_ot)}%", ptxt,
                    M("priorities.mgr.sentence", f"This week’s on-time share against the {js_num(target_ot)}% target · {_pct(now)} on time so far this week", tg=target_ot, now=_pct(now)),
                    M("priorities.mgr.note", f"{fmt(ok)} of {fmt(n)} orders planned on earlier weekdays left on their planned day. Today is added from its projection.", ok=ok, n=n),
                    what=(M("priorities.what.weekSoFar", "on time so far this week"), M("priorities.what.week", "on time this week"), M("priorities.what.weekToday", "on time this week with today")), margin=m, by=M("priorities.by.week", "this week"),
                    lo=plo, hi=phi, method=meth)
    # data owner: suspect records not yet labelled (a task covers them once it is approved)
    K = kpi_fns(ctx)
    early = [i for i in snap.open if D.o_has_plan[i] and D.o_planned[i] < day_of(int(D.o_created[i]))]
    stuck = [i for i in snap.dock if t - int(D.a_dock[i]) > DQ_WAIT]
    open_n = (len(set(snap.noPlan) - ctx.covered("DQ-02", t)) + len(set(early) - ctx.covered("DQ-01", t))
              + len(set(stuck) - ctx.covered("DQ-03", t)))
    tot = K["noPlan"](snap) + K["early"](snap) + K["stuck"](snap)
    dq_by = M("priorities.by.time", f"by {hhmm(cut_t)}", at=Hm(cut_t)) if t < cut_t else M("priorities.by.midnight", "by midnight")
    # UX fix 14a: the same measure and projection as the data owner's Dashboard chart (open data issues, forecast.py)
    fc = forecast("issues", t, cut_t if t < cut_t else mid_t)
    pj = fc["value"] if fc["value"] is not None else tot
    mx = max(10, tot, pj) * 1.25
    return _bar(GOALS[role], tot, 0, pj, "", "down", fmt(tot), "0", ftext(fc) if fc["value"] is not None else fmt(round(pj)),
                M("priorities.dq.sentence", f"Label every record with a data issue · {fmt(tot)} open, {fmt(open_n)} not yet labelled", tot=tot, open=open_n),
                M("priorities.dq.note", f"{fmt(tot)} records look wrong now; {fmt(tot - open_n)} are already in a labelling task. Records only clear when they are labelled.", tot=tot, inTask=tot - open_n),
                mx=mx, lo=fc["low"], hi=fc["high"], what=(M("priorities.what.openNow", "open now"), "open", M("priorities.what.openBy", f"open {dq_by}", by=dq_by)),
                margin=m, by=dq_by, count=(M("priorities.unit.issue", "open issue"), M("priorities.unit.issues", "open issues")), method=fc["method"])


def _my_rules(role: str) -> list[list[str]]:
    from ..teams import DEFAULT_TEAM
    from .rules import RULES
    keep = {r[0] for r in RULES if r[2] == role and r[3] == "live"} | {r for r, d in DEFAULT_TEAM.items() if role in d}
    if role == "plan":
        keep.add("OUT-06")
    from ..engine import OFF
    keep -= OFF   # rules switched off (DSV 4 Dec) are not listed as on track
    return [[r[0], r[1]] for r in RULES if r[0] in keep]


def v_priorities(ctx: Ctx, snap: Snap, p: dict) -> dict:
    role = ctx.role
    cards = [c for c in all_cards(ctx, snap) if c["owner"] == role or c.get("proposer") == role]
    if ctx.mode == "next":   # Projection: only the cards that would have fired by then
        cards = [c for c in cards if c.get("tier") != "prevent" or c["trig"] <= ctx.at]
    cards = sorted(cards, key=urgency)
    views = [(c, card_view(ctx, c, snap)) for c in cards]
    wait = [v for c, v in views if v["controls"]["kind"] in ("waitPropose", "viewOnly")]
    soon = [v for c, v in views if v not in wait and c.get("tier") == "prevent"]
    remind = [v for c, v in views if v not in wait and (c.get("tier") == "remind" or c.get("sev") == "remind")]   # DSV 4 Dec: reminders, never Act now
    now = [v for c, v in views if v not in wait and v not in soon and v not in remind]
    for v in soon:
        v["when"] = M("priorities.when.at", f"at {hhmm(v['trig'])}", at=Hm(v['trig'])) if v.get("trig") is not None and v["trig"] < (snap.day + 1) * 1440 else M("priorities.when.midnight", "at midnight")
    units = {"orders": ("order", "orders"), "asns": ("delivery", "deliveries"), "cartons": ("carton", "cartons"),
             "days": ("day", "days"), "fwds": ("forwarder", "forwarders")}
    for c, v in views:
        one, many = units.get(c["kind"], ("record", "records"))
        v["affects"] = M(f"common.units.{c['kind'] if c['kind'] in units else 'records'}", f"{fmt(len(c['ids']))} {one if len(c['ids']) == 1 else many}",
                         count=len(c["ids"]), n=len(c["ids"]))
    firing = {c["rule"] for c in cards}
    on_track = [r for r in _my_rules(role) if r[0] not in firing]
    packing = None
    if role in ("plan", "out"):
        a = v_atrisk(ctx, snap, p)
        packing = {"lead": a["lead"], "lanes": a["lanes"], "sel": a["sel"], "hasLate": a["hasLate"], "where": "main" if role == "plan" else "soon"}
    groups = [
        {"k": "now", "name": M("common.st.act", "Act now"), "sub": M("cards.tier.nowSub", "The problem exists now"), "cards": now},
        {"k": "soon", "name": M("cards.tier.prevent", "Coming up today"), "sub": M("priorities.grp.soonSub", "Will become a problem today if nothing changes"), "cards": soon},
        {"k": "wait", "name": M("priorities.grp.wait", "Waiting on others"), "sub": M("priorities.grp.waitSub", "Proposals and cards someone else decides first"), "cards": wait},
        {"k": "remind", "name": M("cards.tier.remind", "Reminders"), "sub": M("cards.tier.remindSub", "Still in the warehouse 2+ days after the planned day · not an alert"), "cards": remind},
    ]
    return {
        "title": M("priorities.title", f"Priorities · {ROLES[role]['name']}", role=ROLES[role]['name']),
        "sub": M("priorities.sub", "Most urgent first. Approved cards move to In progress."),   # after the screen’s job (UX fix 10); order by urgency (I15)
        "goal": goal_bar(ctx, snap), "groups": groups, "packing": packing,
        "onTrack": {"n": len(on_track), "rows": on_track,
                    "text": M("priorities.onTrack", f"On track: {len(on_track)} check{'s' if len(on_track) != 1 else ''} need{'s' if len(on_track) == 1 else ''} nothing from you",
                              count=len(on_track), n=len(on_track))},
        "hh": hhmm(snap.t), "atWhen": mwhen(snap.t),
    }
