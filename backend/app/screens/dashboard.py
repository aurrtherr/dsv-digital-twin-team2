"""Screen: Dashboard (view id "dashboard", UX fix 5).

One screen per role at 1440 x 900, for looking, not acting:
  top     4 KPI tiles (status, label, number, bullet graph against the target or usual level)
  middle  the role's main chart (actual so far, usual for this hour, projection to the cut-off)
          and "Where it is stuck" (ranked horizontal bars, coloured only when over the limit)
  bottom  the pipeline (small multiples: a count and a comparison with usual) and "N need you"
          (the top 3 items from Priorities, as links).

Everything is counted from existing engine data (snapshot, kpi_fns, project, role_kpis, kpi_card, day_chart); no rule
logic and no limit changes here. "Usual" = the average of this week's other weekdays (Mon 17 – Fri 21) at the same
hour; the data holds one week, so there is no same-weekday history.
"""
from __future__ import annotations

import math
from statistics import median

import numpy as np

from ..i18n import Day, DayS, Fix, Hm, M, mdayn, mwhen, When
from ..engine import Ctx, DQ_WAIT, group_by, kpi_fns, on_time, project, prop_status, ROLES, Snap, snapshot, WEEK
from ..fmt import day_n, day_of, dkey, fmt, hhmm, js_num, js_round, to_fixed, when
from .common import avg, kpi_card, ratio_text, role_kpis, tip_cmp, tipd, trow
from ..forecast import forecast, history_days, shown, text as ftext, value_at

from .common import STATE_WORD as ST_WORD   # UX fix 8: Act now / Coming up / OK / Info


# ---------------------------------------------------------------- helpers
def _usual(snap: Snap, fn, t: int) -> float | None:
    """Average of this week's other weekdays at the same time of day."""
    others = [d for d in WEEK if d != snap.day]
    off = t - snap.day * 1440
    return avg(fn(snapshot(d * 1440 + off)) for d in others) if others else None


def _bullet(val: float, ref: float | None, mx: float | None = None, kind: str = "usual") -> dict:
    """Bullet graph positions (0-100) for a tile: bar = value, tick = target or usual."""
    top = mx if mx else max(val, ref or 0, 1) * 1.25
    pos = lambda v: None if v is None else max(0.0, min(100.0, 100 * v / top))
    return {"now": pos(val), "target": pos(ref), "proj": None, "lo": None, "hi": None, "refKind": kind}


def _tile(lab: str, val: float, text: str, st: str, cmp: str, defn: str, bullet: dict, go: str | None,
          ref: float | None = None, ref_name: str = M("dashboard.b.ref.usual", "usual"), f=lambda x: fmt(js_round(x)), tip: dict | None = None,
          word: str | None = None) -> dict:
    """tip: hover detail (UX fix 5d); by default the value, the reference (ref, called ref_name) and the difference."""
    if tip is None:
        rows = [trow(M("common.chart.now", "Now"), text)] + ([trow(M(getattr(ref_name, "key", "dashboard.b.ref") + "Cap", ref_name.capitalize(), **getattr(ref_name, "params", {})), f(ref))] if ref is not None else [])
        tip = tipd(lab, rows, tip_cmp(val, ref, ref_name, f, ratio=True) if ref is not None else (cmp or None))
    word = word or ST_WORD[st]
    return {"lab": lab, "valText": text, "st": st, "word": word, "cmp": cmp, "def": defn, "bullet": bullet, "go": go,
            "aria": M("dashboard.b.tileAria", f"{lab}: {text}. {cmp}. {word}.", lab=lab, text=text, cmp=cmp, word=word), "tip": tip}


def _from_kpi(ctx: Ctx, k: dict, snap: Snap, go: str | None = None) -> dict:
    """A tile from an existing KPI (role_kpis + kpi_card): same number, status and comparison text as before."""
    c = kpi_card(ctx, k, snap, big=False)
    st = "ok" if c["st"] == "ok" else c["st"]
    if k.get("mode") == "target":
        b = _bullet(k["val"], k["target"], 100, "target")
    else:
        b = _bullet(k["val"], k.get("base"), 100 if k.get("pct") else None)
    return _tile(c["lab"], k["val"], c["valText"], st, c["cmp"], c["def"], b, go or k.get("go"), tip=c["tip"], word=c["word"])


def _cmp(v: float, base: float | None, f=lambda x: fmt(js_round(x)), lab: str = M("dashboard.b.ref.usual", "usual")) -> str:
    if base is None:
        return ""
    if not base:
        return M("dashboard.b.usual", f"Usual {f(base)}", v=f(base))
    d = 100 * (v - base) / base
    return M("dashboard.b.sameAs", f"Same as {lab} ({f(base)})", lab=lab, v=f(base)) if abs(d) < 1 else M("dashboard.b.pctVs", f"{'▲' if d > 0 else '▼'} {to_fixed(abs(d), 0)}% vs {lab} ({f(base)})", arrow='▲' if d > 0 else '▼', d=Fix(abs(d), 0), lab=lab, v=f(base))


def _over_status(v: float, base: float | None, ctx: Ctx) -> str:
    """Counts where more is worse: over the workload limit (cfg load × usual) = act, a little over usual = watch."""
    if base is None or base == 0:
        return "info" if base is None else ("soon" if v > 0 else "ok")
    return "ok" if v <= 1.02 * base else "soon" if v <= ctx.cfg["load"] * base else "act"


def _flow(ctx: Ctx, snap: Snap, fn, T: int, title: str, unit: str, labs: tuple[str, str, str], go: str,
          pct: bool = False, target: float | None = None, target_lab: str | None = None, key: str | None = None,
          measure: str = "", result: str | None = None) -> dict:
    """Main chart through today: actual so far (solid), usual for each hour (dashed), projection to T (dotted).
    key: the forecast.py measure. Usual and projection both come from forecast.py (UX fix 14a): the other days of the
    same kind, never today."""
    t, day = snap.t, snap.day
    t0 = min(day * 1440 + 360, t - 180)
    t1 = max(T, t + 60)
    actual, usual, proj = [], [], []
    u = math.ceil(t0 / 60) * 60
    hist = history_days(day) if key else None
    while u <= t1:
        b = (sum(vs) / len(vs) if (vs := [x for d in hist if (x := value_at(key, d * 1440 + u - day * 1440)) is not None]) else None) \
            if key else _usual(snap, fn, u)
        if b is not None:
            usual.append([u, b])
        if u <= t:
            actual.append([u, fn(snapshot(u))])
        u += 60
    v_now = fn(snap)
    actual.append([t, v_now])
    b_now = (sum(vs) / len(vs) if (vs := [x for d in hist if (x := value_at(key, d * 1440 + t - day * 1440)) is not None]) else None) \
        if key else _usual(snap, fn, t)
    band, fT = [], None
    if T > t and key:
        proj.append([t, v_now])
        band.append([t, v_now, v_now])
        for u2 in sorted({u for u, _ in usual if t < u < T} | {T}):
            fc = forecast(key, t, u2)
            if fc["value"] is None:
                break
            proj.append([u2, fc["value"]])
            band.append([u2, fc["low"], fc["high"]])
        fT = forecast(key, t, T)
    elif key:
        fT = forecast(key, t, T)          # the target time has passed: the result, not a projection (UX fix 14b)
    f = (lambda v: f"{to_fixed(v, 0)}%") if pct else (lambda v: fmt(js_round(v)))
    end = proj[-1][1] if proj else None
    # hover detail per hour (UX fix 5d): each series at that hour; after Now the projection is marked "projected"
    A, U, P = {u: v for u, v in actual if u % 60 == 0}, dict(usual), {u: v for u, v in proj if u > t}
    B = {u: (lo, hi) for u, lo, hi in band if u > t}
    hover = []
    for u in sorted(set(A) | set(U) | set(P)):
        rows, v = [], None
        if u in A:
            v = A[u]; rows.append(trow(labs[0], f(v), "var(--primary)"))
        elif u in P:
            v = P[u]; rows.append(trow(labs[2], M("dashboard.b.about", f"about {f(v)} ({f(B[u][0])}–{f(B[u][1])})", v=f(v), lo=f(B[u][0]), hi=f(B[u][1])) if u in B else f(v), "var(--primary)", proj=True))
        if u in U:
            rows.append(trow(labs[1], f(U[u]), "var(--muted)"))
        if target is not None:
            rows.append(trow(M("common.chart.target", "Target"), f(target), "var(--ink)"))
        hover.append({"x": u, **tipd(hhmm(u), rows, tip_cmp(v, U.get(u), "usual", f, pct=pct))})
    aria = (M("dashboard.b.ariaNow", f"{title}: now {f(v_now)}", title=title, v=f(v_now)) + (M("dashboard.b.ariaUsual", f", usual at this hour {f(b_now)}", v=f(b_now)) if b_now is not None else "")
            + (M("dashboard.b.ariaProj", f", projected {f(end)} by {_at(snap, t1)}", v=f(end), at=_at(snap, t1)) if end is not None else ""))
    return {"kind": "time", "title": title, "unit": unit, "pct": pct, "x0": t0, "x1": t1, "now": t,
            "actual": actual, "usual": usual, "proj": proj, "target": target, "targetLab": target_lab,
            "labs": {"actual": labs[0], "usual": labs[1], "proj": labs[2]},
            "ticks": [[t0, hhmm(t0)], [t, M("common.chart.now", "Now") if ctx.mode != "past" else hhmm(t)], [t1, _at(snap, t1)]],
            "nowText": f(v_now), "usualText": f(b_now) if b_now is not None else "–",
            "projText": ftext(fT) if fT else (f(end) if end is not None else "–"), "band": band,
            "projMethod": fT["method"] if fT else None, "aria": aria, "go": go, "hover": hover,
            "pj": ({**shown(fT, measure), **({"label": M("common.proj.result", "Result"), "text": result} if result and fT.get("done") else {})} if fT and fT["value"] is not None else None)}


def _at(snap: Snap, T: int) -> str:
    return "24:00" if T == (snap.day + 1) * 1440 else hhmm(T) if day_of(T) == snap.day else mwhen(T)


def _bars(rows: list[tuple[str, float, str]], limit: float | None, limit_lab: str, title: str, unit: str, go: str,
          worse: str = "act", empty: str = M("dashboard.b.nothingStuck", "Nothing stuck"), strict: bool = False) -> dict:
    """Ranked horizontal bars; a bar is coloured only when its value is over the limit
    (strict: only above it, as for waits, where exactly the usual time is not over)."""
    rows = sorted(rows, key=lambda r: -r[1])[:5]
    mx = max([r[1] for r in rows] + [limit or 0, 1]) * 1.08
    over = lambda v: limit is not None and (v > limit if strict else v >= limit)
    ratio = unit.startswith("×")
    lim = None if limit is None else M("dashboard.b.oneUsual", "1× (the usual time)") if ratio else fmt(js_round(limit))
    out = [{"nm": nm, "n": v, "nText": txt, "frac": v / mx, "over": over(v), "st": worse if over(v) else None,
            "tip": tipd(nm, [trow(M("common.chart.now", "Now"), txt)] + ([trow(limit_lab, lim)] if lim else []),
                        None if limit is None else (M("dashboard.b.overUsual" if over(v) else "dashboard.b.withinUsual", f"{'Over' if over(v) else 'Within'} the usual time") if ratio
                                                    else tip_cmp(v, limit, M("dashboard.b.theLimit", "the limit"))))}
           for nm, v, txt in rows]
    n_over = sum(1 for r in out if r["over"])
    return {"title": title, "unit": unit, "rows": out, "limitFrac": (limit / mx) if limit is not None else None, "limitLab": limit_lab,
            "nOver": n_over, "empty": empty, "go": go,
            "aria": M("dashboard.b.barsAria", f"{title}: " + ", ".join(f"{r['nm']} {r['nText']}{' (over the limit)' if r['over'] else ''}" for r in out), title=title,
                      items=[M("dashboard.b.barOver" if r["over"] else "dashboard.b.bar", f"{r['nm']} {r['nText']}{' (over the limit)' if r['over'] else ''}", nm=r["nm"], v=r["nText"]) for r in out])}


def _stage(lab: str, v: float, base: float | None, defn: str, go: str | None, worse_up: bool | None = None, ctx: Ctx | None = None) -> dict:
    st = "info"
    if worse_up is True and ctx is not None:
        st = _over_status(v, base, ctx)
    rows = [trow(M("common.chart.now", "Now"), fmt(js_round(v)))] + ([trow(M("dashboard.b.usualByHour", "Usual by this hour"), fmt(js_round(base)))] if base is not None else [])
    return {"lab": lab, "n": v, "nText": fmt(js_round(v)), "cmp": _cmp(v, base) if base is not None else M("dashboard.b.noUsual", "No usual level"),
            "bullet": _bullet(v, base), "st": st, "word": ST_WORD[st], "def": defn, "go": go,
            "tip": tipd(lab, rows, tip_cmp(v, base, "usual", ratio=True) if base is not None else M("dashboard.b.noUsual", "No usual level"))}


# ---------------------------------------------------------------- putaway zones (UX fix 5c)
ZONE_ORDER = ["AS", "HBS", "SEQ", "?"]          # "?" = Putaway Zone left blank in DSV's report
ZONE_LAB = {"AS": "AS", "HBS": "HBS", "SEQ": "SEQ", "?": M("dashboard.b.notSet", "Not set")}
_ZQ: dict[int, object] = {}


def asn_zone_qty(D):
    """Quantity received per ASN and putaway zone: array [ASN, zone index] (zone index as in D.zones).
    From the receipt lines (ASN + Ref Line + Functional Packing, Qty Rcvd summed); the zone comes with the receipt."""
    k = id(D)
    if k not in _ZQ:
        q = np.zeros((len(D.asns), len(D.zones)), dtype=float)
        for i, L in enumerate(D.extra["AL"]):
            for j in range(0, len(L), 6):
                q[i, L[j + 5]] += L[j + 4]
        _ZQ[k] = q
    return _ZQ[k]


def zone_shares(D, ids) -> dict:
    """{zone: % of quantity received} over the given ASNs, in ZONE_ORDER; empty when nothing was received."""
    q = asn_zone_qty(D)
    tot = q[list(ids)].sum(axis=0) if len(ids) else None
    if tot is None or tot.sum() <= 0:
        return {}
    s = float(tot.sum())
    return {z: 100 * float(tot[D.zones.index(z)]) / s if z in D.zones else 0.0 for z in ZONE_ORDER}


def _received_today(D, s: Snap) -> list[int]:
    return [int(i) for i in np.flatnonzero(D.a_has_gr & (D.a_gr > s.day * 1440) & (D.a_gr <= s.t))]


def zone_stage(D, snap: Snap) -> dict:
    """Pipeline step "Going to (putaway zone)": received today by putaway zone, by quantity, against the usual by this hour.
    Non-AS = HBS + SEQ (the zones that hold less, as in MGR-03). Coloured only when today's non-AS share is outside the
    range of this week's other weekdays at the same hour."""
    sh = zone_shares(D, _received_today(D, snap))
    non_as = lambda z: z.get("HBS", 0) + z.get("SEQ", 0)
    others = []
    for d in WEEK:
        if d == snap.day:
            continue
        z = zone_shares(D, _received_today(D, snapshot(d * 1440 + (snap.t - snap.day * 1440))))
        if z:
            others.append(non_as(z))
    segs = [{"k": z, "lab": ZONE_LAB[z], "pct": round(v, 1), "pctText": "<1%" if v < 0.5 else f"{to_fixed(v, 0)}%"} for z, v in sh.items() if v > 0]
    if not sh:
        return {"kind": "zones", "lab": M("dashboard.b.zones", "Going to (putaway zone)"), "n": None, "nText": "–", "segs": [], "cmp": M("dashboard.b.nothingReceived", "Nothing received yet today"),
                "bullet": None, "st": "info", "word": ST_WORD["info"], "go": "inbound",
                "def": M("dashboard.b.zonesDef", "Where today’s receipts go, by quantity received and putaway zone (from the receipt, not when putaway finished).")}
    v = non_as(sh)
    lo, hi = (min(others), max(others)) if others else (None, None)
    st = "info" if lo is None else "soon" if v < lo or v > hi else "ok"
    above = hi is not None and v > hi
    word = {"soon": M("dashboard.b.soonAbove" if above else "dashboard.b.soonBelow", "Coming up · " + ("above usual" if above else "below usual")),
            "ok": M("common.st.ok", "OK"), "info": ST_WORD["info"]}[st]
    cmp = M("dashboard.b.nonAsUsual", f"Non-AS today {to_fixed(v, 0)}% · usual {to_fixed(avg(others), 0)}% by this hour", v=Fix(v, 0), avg=Fix(avg(others), 0)) if others else M("dashboard.b.nonAs", f"Non-AS today {to_fixed(v, 0)}%", v=Fix(v, 0))
    if lo is not None:
        rg = M("dashboard.b.range", f" (range {to_fixed(lo, 0)}–{to_fixed(hi, 0)}%)", lo=Fix(lo, 0), hi=Fix(hi, 0))
        cmp = M("proj.join2", cmp + rg, a=cmp, b=rg)
    return {"kind": "zones", "lab": M("dashboard.b.zones", "Going to (putaway zone)"), "n": v, "nText": M("dashboard.b.nonAsN", f"{to_fixed(v, 0)}% non-AS", v=Fix(v, 0)), "segs": segs, "cmp": cmp,
            "bullet": None, "st": st, "word": word, "go": "inbound",
            "def": M("dashboard.b.zonesDef2", "Where today’s receipts go, by quantity received and putaway zone (from the receipt, not when putaway finished). "
                   "Non-AS = HBS + SEQ. Usual = this week’s other weekdays at the same hour.")}


# ---------------------------------------------------------------- time to limit (UX fix 14h)
def _crossing(key: str, t: int, T: int, limit: float, below: bool = False) -> int | None:
    """The first whole hour after t at which the hourly projection of `key` crosses `limit` (below=True: falls under it)."""
    u = (t // 60 + 1) * 60
    while u <= T:
        v = forecast(key, t, u)["value"]
        if v is not None and ((v < limit) if below else (v >= limit)):
            return u
        u += 60
    return None


def _lim(text: str, rule: str, at: int, row: str | None = None) -> dict:
    return {"text": text, "rule": rule, "at": at, "row": row}


def time_to_limit(ctx: Ctx, snap: Snap) -> list[dict]:
    """What is projected to cross a rule's limit before midnight, and when. Counts only what can really go over: what is
    already over, plus open items weighted by their likely rate (for orders, the likely-late rate). Soonest first."""
    from ..forecast import clearance, p_late
    D, cfg, role, t, day = ctx.D, ctx.cfg, ctx.role, snap.t, snap.day
    mid_t, out = (day + 1) * 1440, []
    when_ = lambda u: M("dashboard.b.atMidnight", "at midnight") if u >= mid_t else M("dashboard.b.around", f"around {hhmm(u)}", u=Hm(u))
    if role == "out":
        # orders due today join the overdue list only at midnight; overdue ones that usually clear by then are taken off
        c, _ = clearance(t, mid_t)
        for rid, lim, key, names in (("OUT-04", cfg["fwd"], D.o_fwd, D.fwds), ("OUT-05", cfg["ctry"], D.o_country, D.countries)):
            past = {k: len(v) for k, v in group_by(snap.past, lambda i: int(key[i]))}
            due = {k: sum(p_late(i, t) for i in v) for k, v in group_by(snap.due, lambda i: int(key[i]))}
            for k in set(due):
                now_n, pj = past.get(k, 0), past.get(k, 0) * (1 - c) + due[k]
                if now_n < lim <= pj:
                    out.append(_lim(M("dashboard.b.limFwd", f"{names[k]}: about {fmt(round(pj))} past planned day projected {when_(mid_t)}, over the {js_num(lim)}-order limit "
                                    f"({fmt(now_n)} now; today’s open orders weighted by how often similar orders went past their planned day)", name=names[k], pj=round(pj), when=when_(mid_t), lim=lim, now=now_n), rid, mid_t, names[k]))
    elif role == "in":
        nxt = sorted((int(D.a_dock[i]) + ctx.usual_min(i), i) for i in snap.dock
                     if t < int(D.a_dock[i]) + ctx.usual_min(i) <= mid_t and t - int(D.a_dock[i]) <= DQ_WAIT)
        if nxt:
            at, i = nxt[0]
            out.append(_lim(M("dashboard.b.limAsnMore" if len(nxt) > 1 else "dashboard.b.limAsn",
                              f"ASN {D.asns[i][0]} ({D.types[D.a_type[i]]}) passes its usual time {when_(int(at))}"
                              + (f"; {len(nxt) - 1} more at the dock pass theirs before midnight" if len(nxt) > 1 else ""),
                              asn=D.asns[i][0], ty=D.types[D.a_type[i]], when=when_(int(at)), more=len(nxt) - 1), "IN-01", int(at),
                            f"{D.types[D.a_type[i]]}"))
        u = None
        for h in range((t // 60 + 1) * 60, mid_t + 1, 60):
            f = forecast("dock", t, h)
            if f["value"] is not None and f.get("usual") is not None and f["value"] > 1.1 * f["usual"] and f["chosen"] != "usual":
                u = h
                break
        if u is not None and len(snap.dock) <= 1.1 * (forecast("dock", t, t + 60).get("usualNow") or 0):
            out.append(_lim(M("dashboard.b.limDock", f"The dock queue is projected to go above usual {when_(u)}", when=when_(u)), "IN-01", u))
    elif role == "plan":
        chk = day * 1440 + 720
        if t < chk:
            fp, fd = forecast("packed", t, chk), forecast("due", t, chk)
            if fp["value"] is not None and fd["value"] is not None:
                short = fd["value"] * (100 - fp["value"]) / 100
                if short >= 1:
                    out.append(_lim(M("dashboard.b.limPack", f"About {fmt(round(short))} orders projected still unpacked at the 12:00 check", n=round(short)), "OUT-06", chk))
    elif role == "mgr":
        o = forecast("ontime", t, mid_t)
        if o["value"] is not None and o["value"] < cfg["ontime"]:
            out.append(_lim(M("dashboard.b.limOntime", f"Today’s on time is projected to end around {to_fixed(o['value'], 0)}% at midnight, under the "
                            f"{js_num(cfg['ontime'])}% target", v=Fix(o['value'], 0), tg=cfg['ontime']), "MGR-01", mid_t))
        from .trends import week_average
        lim = cfg["load"] * week_average(D, {"flow": "all"})
        if (value_at("lines", t) or 0) < lim:
            u = _crossing("lines", t, mid_t, lim)
            if u is not None:
                out.append(_lim(M("dashboard.b.limLoad", f"Today’s workload is projected to cross {js_num(cfg['load'])}× the weekday average ({fmt(round(lim))} lines) "
                                f"{when_(u)}", x=cfg['load'], lim=round(lim), when=when_(u)), "MGR-04", u))
    elif role == "dq":
        nxt = sorted((int(D.a_dock[i]) + DQ_WAIT, i) for i in snap.dock if t < int(D.a_dock[i]) + DQ_WAIT <= mid_t)
        if nxt:
            at, i = nxt[0]
            out.append(_lim(M("dashboard.b.limDq03More" if len(nxt) > 1 else "dashboard.b.limDq03",
                              f"ASN {D.asns[i][0]} passes 5 days at the dock {when_(at)}" + (f"; {len(nxt) - 1} more before midnight" if len(nxt) > 1 else ""),
                              asn=D.asns[i][0], when=when_(at), more=len(nxt) - 1), "DQ-03", at, "DQ-03"))
        cut_t = day * 1440 + cfg["cut"] * 60
        if t < cut_t:
            f = forecast("issues", t, cut_t)
            if f["value"] is not None:
                out.append(_lim(M("dashboard.b.limDq", f"About {fmt(round(f['value']))} open data issues projected at {hhmm(cut_t)} if nobody labels them", n=round(f['value']), at=Hm(cut_t)),
                                "DQ-02", cut_t))
    out.sort(key=lambda x: x["at"])
    for x in out:
        x["at"] = "midnight" if x["at"] >= mid_t else hhmm(x["at"])
    return out


def check_12(D, day: int) -> str:
    """The 12:00 packing check, once it has passed: the result, not a projection (UX fix 14b)."""
    s = snapshot(day * 1440 + 720)
    due, npk = len(s.due), len(s.notPacked)
    return M("dashboard.b.check12", f"12:00 check: {to_fixed(100 * (due - npk) / due if due else 100, 0)}% packed, {fmt(npk)} order{'s' if npk != 1 else ''} short",
             v=Fix(100 * (due - npk) / due if due else 100, 0), count=npk, n=npk)


# ---------------------------------------------------------------- per role
def _received_between(D, a: int, b: int) -> list[int]:
    return [i for i in range(len(D.asns)) if D.a_has_gr[i] and a < int(D.a_gr[i]) <= b]


def _role_parts(ctx: Ctx, snap: Snap) -> dict:
    D, cfg, role, t, day = ctx.D, ctx.cfg, ctx.role, snap.t, snap.day
    K = kpi_fns(ctx)
    cut_t, mid_t, chk_t = day * 1440 + cfg["cut"] * 60, (day + 1) * 1440, day * 1440 + 720
    day0 = day * 1440
    lane = lambda i: D.lane(i)
    handed = lambda s: int(((D.o_hand > s.day * 1440) & (D.o_hand <= s.t)).sum())
    packed_today = lambda s: int(((D.o_has_ready) & (D.o_ready > s.day * 1440) & (D.o_ready <= s.t)).sum())
    created_today = lambda s: int(((D.o_created > s.day * 1440) & (D.o_created <= s.t)).sum())
    docked_today = lambda s: int((D.a_has_dock & (D.a_dock > s.day * 1440) & (D.a_dock <= s.t)).sum())
    received_today = lambda s: int((D.a_has_gr & (D.a_gr > s.day * 1440) & (D.a_gr <= s.t)).sum())
    waiting_pack = lambda s: int(sum(1 for i in s.open if D.o_has_ready[i] and D.o_ready[i] <= s.t))
    issues = lambda s: K["noPlan"](s) + K["early"](s) + K["stuck"](s)
    ks = {k.get("key") or k.get("kind"): k for k in role_kpis(ctx, snap)}

    if role == "out":
        tiles = [_from_kpi(ctx, k, snap) for k in role_kpis(ctx, snap)]
        chart = _flow(ctx, snap, handed, cut_t, M("dashboard.b.handedToday", "Orders handed over today"), "orders",
                      (M("dashboard.b.handedSoFar", "Handed over so far"), M("dashboard.b.usualByHour", "Usual by this hour"), M("dashboard.b.projHandedBy", f"Projected handed over by {hhmm(cut_t)}", at=Hm(cut_t))), "outbound", key="handed",
                      measure=M("dashboard.b.handedBy", f"handed over by {hhmm(cut_t)}", at=Hm(cut_t)))
        g = group_by(snap.past, lambda i: f"{D.o_country[i]}|{D.o_fwd[i]}")
        stuck = _bars([(lane(ids[0]), len(ids), fmt(len(ids))) for _, ids in g], cfg["fwd"],
                      M("dashboard.b.limitOut04", f"Limit {js_num(cfg['fwd'])} (OUT-04)", v=cfg['fwd']), M("dashboard.b.overdueBy", "Past planned day by country and forwarder"), "orders", "outbound", worse="review",
                      empty=M("dashboard.b.noPast", "No orders are past their planned day"))
        pipe = [_stage(M("dashboard.b.openNotPacked", "Open, not packed"), len(snap.open) - waiting_pack(snap), _usual(snap, lambda s: len(s.open) - waiting_pack(s), t),
                       M("dashboard.b.openNotPackedDef", "Orders created and not yet packed."), "outbound", True, ctx),
                _stage(M("dashboard.b.packedWaiting", "Packed, waiting for pickup"), waiting_pack(snap), _usual(snap, waiting_pack, t),
                       M("dashboard.b.packedWaitingDef", "Fully packed and not yet handed over."), "outbound", True, ctx),
                _stage(M("dashboard.b.handedTodayStage", "Handed over today"), handed(snap), _usual(snap, handed, t), M("dashboard.b.handedTodayDef", "Left the warehouse since midnight."), "outbound")]
    elif role == "plan":
        due_n, np_n = len(snap.due), len(snap.notPacked)
        waiting = [q for q in ctx.store.proposals if q["by"] == "plan" and q["created"] <= t and prop_status(ctx, q, t)["st"] == "waiting"]
        k_due, k_np, k_pk = ks.get("due"), ks.get("notPacked"), ks.get("packedDue")
        tiles = [_from_kpi(ctx, k_due, snap, "outbound"), _from_kpi(ctx, k_pk, snap, "priorities")]
        left = _tile(M("dashboard.b.leftToPack", "Left to pack by 12:00"), np_n, fmt(np_n), "ok" if np_n == 0 else "act" if t >= chk_t else "soon",
                     M("dashboard.b.checkPassed", "The 12:00 packing check has passed") if t >= chk_t else M("dashboard.b.stillToPack", f"{fmt(np_n)} of {fmt(due_n)} due today still to pack", np=np_n, due=due_n),
                     M("dashboard.b.leftToPackDef", "Due today with cartons still to pack, before the 12:00 packing check."), _bullet(np_n, 0, max(due_n, 1), "target"), "priorities",
                     ref=0, ref_name=M("dashboard.b.target12", "the 12:00 target"))
        props = _tile(M("dashboard.b.propsWaiting", "Proposals waiting"), len(waiting), fmt(len(waiting)), "ok" if not waiting else "soon",
                      M("dashboard.b.waitingOut", "Waiting for the outbound supervisor") if waiting else M("dashboard.b.noneWaiting", "None waiting"),
                      M("dashboard.b.propsDef", "Your proposals the outbound supervisor has not decided yet."), _bullet(len(waiting), 0, max(3, len(waiting)), "target"), "tasks")
        tiles += [left, props]
        chart = _flow(ctx, snap, K["packedDue"], chk_t, M("dashboard.b.sharePacked", "Share of today’s orders packed"), "%",
                      (M("dashboard.b.packedSoFar", "Packed so far"), M("dashboard.b.usualByHour", "Usual by this hour"), M("dashboard.b.projPacked12", "Projected packed at the 12:00 check")), "priorities",
                      pct=True, target=100, target_lab=M("dashboard.b.check12All", "12:00 check: all packed"), key="packed",
                      measure=M("dashboard.b.packed12", "packed at the 12:00 check"), result=check_12(D, day) if t >= chk_t else None)
        g = group_by(snap.notPacked, lambda i: f"{D.o_country[i]}|{D.o_fwd[i]}")
        stuck = _bars([(lane(ids[0]), len(ids), fmt(len(ids))) for _, ids in g], cfg["fwd"],
                      M("dashboard.b.limitUnpacked", f"Limit {js_num(cfg['fwd'])} unpacked", v=cfg['fwd']), M("dashboard.b.unpackedBy", "Unpacked by country and forwarder"), "orders", "priorities", worse="soon",
                      empty=M("dashboard.b.allPacked", "Every order due today is packed"))
        pipe = [_stage(M("dashboard.b.created", "Created today"), created_today(snap), _usual(snap, created_today, t), M("dashboard.b.createdDef", "Orders created since midnight."), "outbound"),
                _stage(M("dashboard.b.packedToday", "Packed today"), packed_today(snap), _usual(snap, packed_today, t), M("dashboard.b.packedTodayDef", "Orders fully packed since midnight."), "priorities")]
    elif role == "in":
        k_dock, k_over = ks.get("dock"), ks.get("dockOver")
        tiles = [_from_kpi(ctx, k_dock, snap), _from_kpi(ctx, k_over, snap)]
        rec_fn = lambda s: len(_received_between(D, s.t - 1440, s.t))
        rec = _received_between(D, t - 1440, t)
        rec_b = _usual(snap, rec_fn, t)
        tiles.append(_tile(M("dashboard.b.rec24", "Received in the last 24 h"), len(rec), fmt(len(rec)), "info", _cmp(len(rec), rec_b),
                           M("dashboard.b.rec24Def", "Deliveries received (GR) in the 24 hours before now."), _bullet(len(rec), rec_b), "inbound",
                           ref=rec_b, ref_name=M("dashboard.b.usualLow", "usual by this hour")))
        w = [int(D.a_gr[i]) - int(D.a_dock[i]) for i in rec if D.a_has_dock[i] and 0 <= int(D.a_gr[i]) - int(D.a_dock[i]) <= DQ_WAIT]
        wk = [int(D.a_gr[i]) - int(D.a_dock[i]) for i in range(len(D.asns)) if D.a_has_dock[i] and D.a_has_gr[i]
              and day_of(int(D.a_gr[i])) in WEEK and 0 <= int(D.a_gr[i]) - int(D.a_dock[i]) <= DQ_WAIT]
        med, med_wk = (median(w) / 60 if w else None), (median(wk) / 60 if wk else None)
        # Same rule as the other "lower is better" KPIs (common.kpi_status): Coming up above 1.02 × the week median,
        # Act now above the workload limit (cfg "load", 1.25 ×). The sub-line names the threshold (UX fix 5c).
        st = "info" if med is None or med_wk is None else "ok" if med <= 1.02 * med_wk else "soon" if med <= cfg["load"] * med_wk else "act"
        dec = 2 if med is not None and med_wk is not None and to_fixed(med, 1) == to_fixed(med_wk, 1) else 1
        if med_wk is None:
            sub = M("dashboard.b.noReceipts", "No receipts")
        elif st == "ok":
            sub = M("dashboard.b.medSoon", f"Week median {to_fixed(med_wk, dec)} h · Coming up above {to_fixed(1.02 * med_wk, 2)} h (+2%)", med=Fix(med_wk, dec), v=Fix(1.02 * med_wk, 2))
        elif st == "soon":
            sub = M("dashboard.b.medOver", f"Over {to_fixed(1.02 * med_wk, 2)} h (week median {to_fixed(med_wk, dec)} h + 2%) · limit {to_fixed(cfg['load'] * med_wk, 2)} h", v=Fix(1.02 * med_wk, 2), med=Fix(med_wk, dec), lim=Fix(cfg['load'] * med_wk, 2))
        else:
            sub = M("dashboard.b.medAct", f"Act now: over {to_fixed(cfg['load'] * med_wk, 2)} h ({js_num(cfg['load'])}× week median {to_fixed(med_wk, dec)} h)", lim=Fix(cfg['load'] * med_wk, 2), x=cfg['load'], med=Fix(med_wk, dec))
        tiles.append(_tile(M("dashboard.b.d2r", "Dock-to-receipt time"), med or 0, f"{to_fixed(med, dec)} h" if med is not None else "–", st, sub,
                           M("dashboard.b.d2rDef", "Median hours from docking to goods receipt for deliveries received in the last 24 hours."),
                           _bullet(med or 0, med_wk), "inbound",
                           tip=tipd(M("dashboard.b.d2r", "Dock-to-receipt time"), [trow(M("dashboard.b.last24", "Last 24 h (median)"), f"{to_fixed(med, dec)} h" if med is not None else "–"),
                                                             trow(M("dashboard.b.weekMed", "Week median"), f"{to_fixed(med_wk, dec)} h" if med_wk is not None else "–")],
                                    M("dashboard.b.xWeekMed", f"{ratio_text(med / med_wk)}× week median", v=ratio_text(med / med_wk)) if med is not None and med_wk else None)))
        T_in = cut_t if t < cut_t else (day + 1) * 1440          # the same horizon as the inbound goal bar on Priorities
        chart = _flow(ctx, snap, K["dock"], T_in, M("dashboard.b.atDock", "Deliveries at the dock"), "deliveries",
                      (M("dashboard.b.atDockNow", "At the dock now"), M("dashboard.b.usualEach", "Usual at each hour"), M("dashboard.b.projDockAt", f"Projected at the dock at {_at(snap, T_in)}", at=_at(snap, T_in))), "inbound", key="dock",
                      measure=M("dashboard.b.dockAt", f"at the dock at {_at(snap, T_in)}", at=_at(snap, T_in)))
        by_type: dict[str, list[float]] = {}
        for i in snap.dock:
            by_type.setdefault(D.types[D.a_type[i]], []).append((t - int(D.a_dock[i])) / ctx.usual_min(i) if ctx.usual_min(i) else 0)
        rows = [(f"{ty} ({len(v)})", max(v), M("dashboard.b.xUsual", f"{ratio_text(max(v))}× usual", v=ratio_text(max(v)))) for ty, v in by_type.items()]
        stuck = _bars(rows, 1, M("dashboard.b.usualType", "Usual time for the type"), M("dashboard.b.longestWait", "Longest wait by delivery type"), M("dashboard.b.xUsualTime", "× usual time"), "inbound",
                      empty=M("dashboard.b.noDock", "No deliveries at the dock"), strict=True)   # same rule as the Inbound screen: over = longer than usual
        pipe = [_stage(M("dashboard.b.dockedToday", "Docked today"), docked_today(snap), _usual(snap, docked_today, t), M("dashboard.b.dockedTodayDef", "Deliveries docked since midnight."), "inbound"),
                _stage(M("dashboard.b.receivedToday", "Received today"), received_today(snap), _usual(snap, received_today, t), M("dashboard.b.receivedTodayDef", "Goods receipt (GR) since midnight."), "inbound"),
                zone_stage(D, snap)]
    elif role == "mgr":
        from .whatif import STAFF, _need, day_lines, lines_per_person
        n = ok = 0
        days = []
        for y in WEEK:
            r = D.late_by_day.get(dkey(y))
            if y < day and r and r[0] >= 100:
                n, ok = n + r[0], ok + r[0] - r[1]
                days.append(y)
        wk = 100 * ok / n if n else None
        o = project(ctx, snap, mid_t)["ontime"]
        k_on = {"lab": M("dashboard.b.ontimeWeek", "On time this week"), "val": wk or 0, "pct": True, "mode": "target", "target": cfg["ontime"],
                "def": M("dashboard.b.ontimeWeekDef", f"Orders planned on this week’s earlier weekdays that left on their planned day. Target {js_num(cfg['ontime'])}%.", tg=cfg['ontime'])}
        on_tile = _from_kpi(ctx, k_on, snap, "trends") if wk is not None else _tile(M("dashboard.b.ontimeWeek", "On time this week"), 0, "–", "info", M("dashboard.b.noFullDay", "No full weekday yet"), k_on["def"], _bullet(0, cfg["ontime"], 100, "target"), "trends")
        tiles = [on_tile, _from_kpi(ctx, ks["past"], snap), _from_kpi(ctx, ks["fwd20"], snap)]
        prod, pdays = lines_per_person(D, cfg)          # same lines per person and Settings choice as the What-if
        # UX fix 14a: today's lines are projected to midnight (forecast.py), not read from today's own final total
        fl = forecast("lines", t, mid_t)
        today = fl["value"] if fl["value"] is not None else day_lines(D, dkey(day))
        need = _need(today, prod)
        n_lo, n_hi = (_need(fl["low"], prod), _need(fl["high"], prod)) if fl["value"] is not None else (need, need)
        tiles.append(_tile(M("dashboard.b.people", "People needed today"), need, str(need), "ok" if need <= STAFF else "soon" if need <= STAFF + 2 else "act",
                           M("dashboard.b.peopleCmp", f"Projected about {need} ({n_lo}–{n_hi}) · " + (f"{'+' if need > STAFF else ''}{need - STAFF} vs {STAFF} on shift" if need != STAFF else M("dashboard.b.sameStaff", f"same as the {STAFF} on shift", n=STAFF)),
                             need=need, lo=n_lo, hi=n_hi, vs=M("dashboard.b.vsStaff", f"{'+' if need > STAFF else ''}{need - STAFF} vs {STAFF} on shift", d=f"{'+' if need > STAFF else ''}{need - STAFF}", n=STAFF) if need != STAFF else M("dashboard.b.sameStaff", f"same as the {STAFF} on shift", n=STAFF)),
                           M("dashboard.b.peopleDef7" if pdays == 7 else "dashboard.b.peopleDef",
                             f"Today’s inbound + outbound lines, projected to midnight ({ftext(fl)}), ÷ {fmt(round(prod))} lines per person "
                             f"(this week’s average on {'all 7 days' if pdays == 7 else 'weekdays'}, as in the What-if). " + fl["method"],
                             proj=ftext(fl), prod=round(prod), method=fl["method"]),
                           _bullet(need, STAFF, max(need, STAFF) * 1.25, "target"), "whatif", ref=STAFF, ref_name=M("dashboard.b.staffRef", f"the {STAFF} on shift", n=STAFF)))
        actual = [[y, on_time(y)] for y in days]
        proj = [[day, o["mid"]]] if o and o.get("mid") is not None else []
        chart = {"kind": "days", "title": M("dashboard.b.ontimeByDay", "On-time share by planned day"), "unit": "%", "pct": True,
                 "x0": WEEK[0] - 0.5, "x1": WEEK[-1] + 0.5, "now": day, "actual": actual, "usual": [], "proj": proj,
                 "target": cfg["ontime"], "targetLab": M("dashboard.b.targetPct", f"Target {js_num(cfg['ontime'])}%", tg=cfg['ontime']),
                 "labs": {"actual": M("dashboard.b.ontimeByDayLab", "On time, by planned day"), "usual": "", "proj": M("dashboard.b.projOntimeMid", "Projected on time by midnight (today)")},
                 "ticks": [[y, mdayn(y)] for y in WEEK],
                 "nowText": f"{to_fixed(wk, 1)}%" if wk is not None else "–", "usualText": f"{js_num(cfg['ontime'])}%",
                 "projText": ftext(o["f"]) if proj else "–", "go": "trends",
                 "pj": shown(o["f"], M("dashboard.b.ontimeMidToday", "on time by midnight (today)")) if proj else None, "band": [],
                 "aria": M("dashboard.b.ontimeAriaProj" if proj else "dashboard.b.ontimeAria",
                           "On-time share by planned day: " + ", ".join(f"{mdayn(y)} {to_fixed(v, 1)}%" for y, v in actual)
                           + (f"; today projected {to_fixed(o['mid'], 0)}%" if proj else "") + f"; target {js_num(cfg['ontime'])}%",
                           days=[M("trends.b.dayPct", f"{mdayn(y)} {to_fixed(v, 1)}%", day=DayS(y), v=Fix(v, 1)) for y, v in actual],
                           p=Fix(o["mid"], 0) if proj else "", tg=cfg["ontime"]),
                 # hover detail per day (UX fix 5d)
                 "hover": [{"x": y, **tipd(mdayn(y), [trow(M("rules.kpi.ontime", "On time") if pr is None else M("common.chart.today", "Today"), f"{to_fixed(v, 1)}%", "var(--primary)", proj=pr is not None),
                                                      trow(M("common.chart.target", "Target"), f"{js_num(cfg['ontime'])}%", "var(--ink)")],
                                          tip_cmp(v, cfg["ontime"], "target", pct=True))}
                           for y, v, pr in [(y, v, None) for y, v in actual] + [(y, v, 1) for y, v in proj]]}
        g = group_by(snap.past, lambda i: int(D.o_fwd[i]))
        stuck = _bars([(D.fwds[k], len(ids), fmt(len(ids))) for k, ids in g], cfg["fwd"],
                      M("dashboard.b.limitOut04b", f"Limit {js_num(cfg['fwd'])} (OUT-04)", v=cfg['fwd']), M("dashboard.b.fwdsByOverdue", "Forwarders by orders past planned day"), "orders", "outbound", worse="review",
                      empty=M("dashboard.b.noPast", "No orders are past their planned day"))
        pipe = [_stage(M("dashboard.b.inDocked", "Inbound · docked today"), docked_today(snap), _usual(snap, docked_today, t), M("dashboard.b.dockedTodayDef", "Deliveries docked since midnight."), "inbound"),
                _stage(M("dashboard.b.inReceived", "Inbound · received today"), received_today(snap), _usual(snap, received_today, t), M("dashboard.b.inReceivedDef", "Goods receipt since midnight."), "inbound"),
                _stage(M("dashboard.b.outPacked", "Outbound · packed today"), packed_today(snap), _usual(snap, packed_today, t), M("dashboard.b.packedTodayDef", "Orders fully packed since midnight."), "outbound"),
                _stage(M("dashboard.b.outHanded", "Outbound · handed over today"), handed(snap), _usual(snap, handed, t), M("dashboard.b.outHandedDef", "Orders handed over since midnight."), "outbound")]
    else:   # data owner
        open_n, base = issues(snap), _usual(snap, issues, t)
        new_fn = lambda s: (sum(1 for i in s.noPlan if D.o_created[i] > s.day * 1440)
                            + sum(1 for i in s.open if D.o_has_plan[i] and D.o_planned[i] < day_of(int(D.o_created[i])) and D.o_created[i] > s.day * 1440)
                            + sum(1 for i in s.dock if s.t - D.a_dock[i] > DQ_WAIT and D.a_dock[i] + DQ_WAIT > s.day * 1440))
        lab_tasks = [x for x in ctx.store.tasks if x["check"] == "label" and x["created"] <= t]
        lab_today = sum(len(x["ids"]) for x in lab_tasks if x["created"] > day0)
        ages = ([t - int(D.o_created[i]) for i in snap.noPlan] + [t - int(D.a_dock[i]) for i in snap.dock if t - D.a_dock[i] > DQ_WAIT]
                + [t - int(D.o_created[i]) for i in snap.open if D.o_has_plan[i] and D.o_planned[i] < day_of(int(D.o_created[i]))])
        oldest = max(ages) / 1440 if ages else 0
        tiles = [_tile(M("dashboard.b.dqOpen", "Open data issues"), open_n, fmt(open_n), "ok" if open_n == 0 else "soon", _cmp(open_n, base),
                       M("dashboard.b.dqOpenDef", "Records that look wrong now: no planned date, planned before created, or at the dock over 5 days."),
                       _bullet(open_n, base), "checks", ref=base, ref_name=M("dashboard.b.usualLow", "usual by this hour")),
                 _tile(M("dashboard.b.newToday", "New today"), new_fn(snap), fmt(new_fn(snap)), "info", _cmp(new_fn(snap), _usual(snap, new_fn, t)),
                       M("dashboard.b.newTodayDef", "Issues on records created or docked since midnight."), _bullet(new_fn(snap), _usual(snap, new_fn, t)), "checks",
                       ref=_usual(snap, new_fn, t), ref_name=M("dashboard.b.usualLow", "usual by this hour")),
                 _tile(M("dashboard.b.labelledToday", "Labelled today"), lab_today, fmt(lab_today), "info", M("dashboard.b.labTasks", f"{len(lab_tasks)} labelling task{'s' if len(lab_tasks) != 1 else ''} so far", count=len(lab_tasks), n=len(lab_tasks)),
                       M("dashboard.b.labelledTodayDef", "Records put into a labelling task since midnight."), _bullet(lab_today, open_n or 1), "tasks"),
                 _tile(M("dashboard.b.oldest", "Oldest open issue"), oldest, M("dashboard.b.days", f"{to_fixed(oldest, 1)} days", v=Fix(oldest, 1)), "soon" if oldest > 5 else "info",
                       M("dashboard.b.limit5", "Limit 5 days (at the dock over 5 days = DQ-03)"), M("dashboard.b.oldestDef", "Age of the oldest record that still looks wrong."),
                       _bullet(oldest, 5, max(oldest, 5) * 1.25, "target"), "checks", ref=5, ref_name=M("dashboard.b.limit5d", "the 5-day limit"),
                       f=lambda x: M("dashboard.b.days2", f"{to_fixed(x, 1)} days", v=Fix(x, 1)))]
        T_dq = cut_t if t < cut_t else (day + 1) * 1440          # the same horizon as the data owner's goal bar on Priorities
        chart = _flow(ctx, snap, issues, T_dq, M("dashboard.b.dqOpen", "Open data issues"), "records",
                      (M("dashboard.b.openNow", "Open now"), M("dashboard.b.usualEach", "Usual at each hour"), M("dashboard.b.projTo", f"Projection to {_at(snap, T_dq)}", at=_at(snap, T_dq))), "checks",
                      target=0, target_lab=M("dashboard.b.target0", "Target 0"), key="issues", measure=M("dashboard.b.dqAt", f"open data issues at {_at(snap, T_dq)}", at=_at(snap, T_dq)))
        cm = sum(1 for i in D.cm if D.o_hand[i] <= t)
        early = K["early"](snap)
        stuck = _bars([(M("dashboard.b.dq02", "DQ-02 · No planned date"), len(snap.noPlan), fmt(len(snap.noPlan))),
                       (M("dashboard.b.dq01", "DQ-01 · Planned before created"), early, fmt(early)),
                       (M("dashboard.b.dq03", "DQ-03 · At the dock over 5 days"), K["stuck"](snap), fmt(K["stuck"](snap))),
                       (M("dashboard.b.dq04", "DQ-04 · Milkrun contents differ"), cm, fmt(cm))], 1, M("dashboard.b.anyOpen", "Any open record"), M("dashboard.b.byCheck", "Issues by check"), "records", "checks",
                      worse="soon", empty=M("dashboard.b.noIssues", "No data issues"))
        found = open_n + sum(len(x["ids"]) for x in lab_tasks)
        pipe = [_stage(M("dashboard.b.found", "Found"), found, None, M("dashboard.b.foundDef", "Records that looked wrong at some point today or are open now."), "checks"),
                _stage(M("dashboard.b.labelled", "Labelled"), sum(len(x["ids"]) for x in lab_tasks), None, M("dashboard.b.labelledDef", "Records put into a labelling task."), "tasks")]
    lim = time_to_limit(ctx, snap)                 # UX fix 14h: at most 2 lines in "Where it is stuck", then "+N more"
    stuck["limits"], stuck["limitsMore"] = lim[:2], max(0, len(lim) - 2)
    return {"tiles": tiles[:4], "chart": chart, "stuck": stuck, "pipe": pipe}


def v_dashboard(ctx: Ctx, snap: Snap, p: dict) -> dict:
    from .priorities import v_priorities
    pr = v_priorities(ctx, snap, p)
    # the same cards, in the same order, as Tasks · To decide (Act now, Coming up today, Waiting on others, Reminders),
    # so N matches the To decide count there (packing groups are not counted on either page)
    need = [c for g in pr["groups"] for c in g["cards"]]
    parts = _role_parts(ctx, snap)
    return {
        "title": M("dashboard.b.title", f"Dashboard · {ROLES[ctx.role]['name']}", role=ROLES[ctx.role]['name']), "at": mwhen(snap.t),
        **parts,
        "need": {"n": len(need), "items": [{"rule": c["rule"], "title": c["title"], "word": c["statusWord"], "sev": c["sev"],
                                           "affects": c.get("affects") or "", "when": c.get("when"),
                                           # the To decide card look, its one-line recommendation only
                                           "key": c["key"], "state": c["state"], "early": c["early"], "mine": c["mine"], "action": c["action"]}
                                          for c in need[:3]],
                 "more": max(0, len(need) - 3)},
    }
