"""Screen: Inbound (view id "inbound").
"""
from __future__ import annotations

import numpy as np

from ..i18n import Day, DayS, Fix, Hm, M, mday, mdayn, mwhen, When
from ..engine import Ctx, DQ_WAIT, Snap, WEEK
from ..fmt import day_label, day_n, day_of, fmt, hhmm, hrs, js_num, js_round, when
from .common import bars_spec, hbars, page_cards, page_kpis, proj_panel, R, tip_cmp


def v_inbound(ctx: Ctx, snap: Snap, p: dict) -> dict:
    D, t = ctx.D, snap.t
    short = lambda m: f"{mdayn(day_of(m)).split(' ')[0]} {hhmm(m)}"
    rows = []
    for i in snap.dock:
        a = D.asns[i]
        w = t - int(D.a_dock[i])
        u = ctx.usual_min(i)
        st = "dq" if w > DQ_WAIT else "over" if w > u else "ok"
        cap = max(u * 1.6, min(w, u * 3))
        docked = mday(day_of(int(D.a_dock[i]))).split(" ", 1)[1] if w > 1440 * 6 else short(int(D.a_dock[i]))
        rows.append({"i": i, "asn": a[0], "hv": bool(D.hv[i]), "ref": a[5] or None, "docked": docked, "type": D.types[D.a_type[i]],
                     "lines": a[4], "st": st, "w": w, "u": u, "waited": hrs(w), "usual": js_num(u / 60),
                     "wf": min(100, 100 * w / cap), "uf": 100 * u / cap})
    rows.sort(key=lambda r: ((r["st"] == "dq"), -(r["w"] / r["u"])))
    over = [r for r in rows if r["st"] == "over"]
    dq = [r for r in rows if r["st"] == "dq"]
    if over:
        n = len(over)
        lead = R((M("inbound.b.pastUsual", f"{n} deliver{'ies are' if n > 1 else 'y is'} past the usual time.", count=n, n=n), True), M("inbound.b.startTop", " Start with the top row."))
    elif rows:
        lead = R(M("inbound.b.allWithin", f"All {len(rows) - len(dq)} real waits are within their usual time.", n=len(rows) - len(dq)),
                 *([M("inbound.b.dqWent", f" {len(dq)} record{'s look' if len(dq) > 1 else ' looks'} wrong and went to the data owner.", count=len(dq), n=len(dq))] if dq else []))
    else:
        lead = R(M("inbound.b.nothing", "Nothing is waiting at the dock."))
    m = D.a_has_gr & (D.a_gr > t - 1440) & (D.a_gr <= t)
    got = sorted([int(i) for i in np.flatnonzero(m)], key=lambda i: -int(D.a_gr[i]))
    zone = p.get("inZone") if p.get("inZone") in D.zones else None   # UX fix 5c: from the Dashboard's "Going to" step
    if zone:
        from .dashboard import asn_zone_qty, ZONE_LAB
        zq = asn_zone_qty(D)[:, D.zones.index(zone)]
        got = [i for i in got if zq[i] > 0]
    rr = sorted([[ty, sum(1 for i in got if D.a_type[i] == k)] for k, ty in enumerate(D.types)], key=lambda r: -r[1])
    rr = [r for r in rr if r[1]]
    lst = [{"i": i, "asn": D.asns[i][0], "hv": bool(D.hv[i]), "ref": D.asns[i][5] or "–", "type": D.types[D.a_type[i]],
            "docked": mwhen(int(D.a_dock[i])) if D.a_has_dock[i] else "—", "received": mwhen(int(D.a_gr[i])), "lines": D.asns[i][4]} for i in got[:60]]
        # I1: hourly receiving queue - ASNs docked but not yet received, each hour for the last 24 h
    
    qrows = []
    for k in range(24, -1, -1):
        m = t - k * 60
        n = int((D.a_has_dock & (D.a_dock <= m) & (m < D.a_gr)).sum())
        # usual (UX fix 5d hover): the same hour on this week's other days
        us = [int((D.a_has_dock & (D.a_dock <= mm) & (mm < D.a_gr)).sum()) for d in WEEK if d != day_of(m)
              for mm in [d * 1440 + m % 1440]]
        u = sum(us) / len(us) if us else None
        row = {"label": hhmm(m) if k % 4 == 0 else "", "vals": [n], "colors": ["var(--bar)"],
               "tips": [M("inbound.b.qTip", f"{n} ASNs waiting at {mwhen(m)}", n=n, m=When(m))], "time": mwhen(m), "faint": False, "head": mwhen(m),
               "usual": [None if u is None else fmt(js_round(u))], "cmp": [tip_cmp(n, u, M("inbound.b.usualHour", "usual at this hour"))]}
        if k in (24, 0):
            row["sub"] = mdayn(day_of(m))
        qrows.append(row)

    qtop = max([r["vals"][0] for r in qrows] + [5])
    step = 5 if qtop <= 25 else 10 if qtop <= 60 else 20
    queue = bars_spec(qrows, M("inbound.b.qChart", "ASNs docked, not yet received, each hour"), qtop * 1.15,
                      list(range(0, qtop + step, step)), str, names=[M("inbound.b.qName", "ASNs waiting")])
    return {
        "lead": lead, "proj": proj_panel(ctx, snap, "inbound"), "kpis": page_kpis(ctx, snap, ["dock", "dockOver", "linesIn", "stuck"], "inbound"),
        "rows": rows, "queue": queue, "queueRange": M("inbound.b.range", f"{mwhen(t - 1440)} to {mwhen(t)}", t0=When(t - 1440), to=When(t)), "got": fmt(len(got)),
        "byType": hbars([[M("inbound.b.typeRow", f"{r[0]} · usual {js_num(D.usual[r[0]])} h", type=r[0], u=D.usual[r[0]]), r[1]] for r in rr], max([r[1] for r in rr] + [1]), "acc"),
        "list": lst, "zone": {"k": zone, "lab": ZONE_LAB.get(zone, zone)} if zone else None, "cards": page_cards(ctx, snap, lambda c: c["rule"].startswith("IN") or c["rule"] == "DQ-03", M("inbound.b.cards", "Inbound cards")),
        "foot": M("inbound.b.foot", f"No shipment ref shown = the source report has none for that delivery (usual for Normal deliveries). {fmt(D.dq['asns_no_dock'])} ASNs have no dock time and never show here (DQ-07).", n=D.dq['asns_no_dock']),
    }
