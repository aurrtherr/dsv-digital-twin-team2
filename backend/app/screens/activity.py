"""Screen: Recent activity (view id "activity").

I5: what the data recorded in the warehouse in the 3 hours up to the time on the timeline, newest first.
Read-only. Clicking an event opens the existing order or ASN page.
"""
from __future__ import annotations

import numpy as np

from ..i18n import Day, DayS, Fix, Hm, M, mdayn, mwhen, When
from ..engine import Ctx, Snap
from ..fmt import day_n, day_of, fmt, hhmm, when
from .common import R, bars_spec

HOURS = [1, 3, 6, 12] 
# event key, label, what the ID is
KINDS = [("dock", M("activity.b.k.docked", "ASN docked"), "ASN"), ("gr", M("activity.b.k.received", "ASN received"), "ASN"), ("made", M("activity.b.k.created", "Order created"), "Order"),
         ("packed", M("activity.b.k.packed", "Order fully packed"), "Order"), ("hand", M("activity.b.k.handed", "Order handed over"), "Order"),
         ("cyc", M("activity.b.k.cyclone", "Milkrun carton into Cyclone"), "Carton")]

# I5 part 2: hourly "work done" charts for the last 24 h. One small chart per event type, never stacked (different units).
# key, title, unit, note shown under the title
CHARTS = [("gr", M("activity.b.c.received", "ASNs received"), "ASNs", ""), ("made", M("activity.b.c.created", "Orders created"), "orders", ""),
          ("hand", M("activity.b.c.handed", "Orders handed over"), "orders", M("activity.b.c.spiky", "Handovers are scanned in batches, so this chart is spiky.")),
          ("cyc", M("activity.b.c.cyclone", "Milkrun cartons into Cyclone"), "cartons", "")]
CHART_HOURS = 24


def _hourly(arr, t: int, n: int, unit: str) -> dict:
    """Bar chart: how many records fall in each of the last n hours up to t (oldest bar on the left)."""
    every = 4                                              # label every 4th hour so labels don't overlap
    rows, vals = [], []
    for k in range(n - 1, -1, -1):
        lo, hi = t - (k + 1) * 60, t - k * 60
        v = int(((arr > lo) & (arr <= hi)).sum())          # same rule as the list: after lo, up to and including hi
        vals.append(v)
        row = {"label": hhmm(lo) if k % every == 0 else "", "vals": [v], "colors": ["var(--bar)"],
                "tips": [M("activity.b.tip", f"{fmt(v)} {unit}, {mwhen(lo)} to {hhmm(hi)}", v=v, unit=unit, lo=When(lo), hi=Hm(hi))], "faint": False,
               "vText": fmt(v), "time": M("activity.b.range", f"{mwhen(lo)} to {hhmm(hi)}", lo=When(lo), hi=Hm(hi))}   # for the hover box
        if k in (n - 1, 0):
            row["sub"] = mdayn(day_of(lo))
        rows.append(row)
    top = max(vals + [4])
    step = next((s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000) if top / s <= 5), 2000)   # about 5 grid lines
    peak = max(range(len(vals)), key=lambda j: vals[j])
    lo_peak = t - (n - peak) * 60
    return {"spec": bars_spec(rows, M("activity.b.perHour", f"{unit} each hour", unit=unit), top * 1.15, list(range(0, top + step, step)), lambda g: fmt(g)),
            "total": fmt(sum(vals)),
            "peak": M("activity.b.busiest", f"busiest hour {mwhen(lo_peak)}–{hhmm(lo_peak + 60)} ({fmt(vals[peak])})", a=When(lo_peak), b=Hm(lo_peak + 60), v=vals[peak]) if vals[peak] else M("activity.b.nothing", "nothing recorded")}

def _lane(D, i: int) -> str:
    """Where the order is going, in words. '?' in the data means it was not recorded, shown as a dash."""
    c, f = D.countries[D.o_country[i]], D.fwds[D.o_fwd[i]]
    if c == "?" and f == "?":
        return "—"
    return f"To {c if c != '?' else '—'} · {f if f != '?' else '—'}"

def v_activity(ctx: Ctx, snap: Snap, p: dict) -> dict:
    D, t = ctx.D, snap.t
    h = int(p.get("acH") or 3)
    if h not in HOURS:
        h = 3
    t0 = t - h * 60
    hits = lambda arr: np.flatnonzero((arr > t0) & (arr <= t))   # missing times (NULL) are never in the window
    ev = []
    for k, arr in (("dock", D.a_dock), ("gr", D.a_gr)):
        for i in hits(arr):
            ev.append([int(arr[i]), k, D.asns[i][0], "", "asn", int(i)])
    for k, arr in (("made", D.o_created), ("packed", D.o_ready), ("hand", D.o_hand)):
        for i in hits(arr):
            ev.append([int(arr[i]), k, D.order_keys[i], _lane(D, i), "order", int(i)])
    for i in hits(D.c_cyc):
        c = D.cartons[i]
        o = D.order_index.get(c[5])
        ev.append([int(D.c_cyc[i]), "cyc", c[0], c[5], "order" if o is not None else "", o])
    ev.sort(key=lambda e: -e[0])
    label = {k: lab for k, lab, _ in KINDS}
    unit = {k: u for k, _, u in KINDS}
    counts = {k: sum(1 for e in ev if e[1] == k) for k, _, _ in KINDS}
    src = {"gr": D.a_gr, "made": D.o_created, "hand": D.o_hand, "cyc": D.c_cyc}   # which times each chart counts
    return {
        "lead": R((M("activity.b.lead", f"{fmt(len(ev))} events recorded", n=len(ev)), True), M("activity.b.leadRest", f" between {hhmm(t0)} and {hhmm(t)}. Newest first; click a blue number to open its order or ASN.", t0=Hm(t0), t=Hm(t))),
        "range": M("activity.b.range2", f"{mwhen(t0)} to {mwhen(t)}", t0=When(t0), t=When(t)),
        "hours": h, "hourOpts": HOURS,
        "kinds": [{"k": k, "lab": lab, "unit": u, "n": counts[k], "nText": fmt(counts[k])} for k, lab, u in KINDS],
        "events": [{"at": hhmm(e[0]), "k": e[1], "what": label[e[1]], "unit": unit[e[1]], "id": e[2], "sub": e[3], "open": e[4], "i": e[5]} for e in ev],
        "chartRange": M("activity.b.range3", f"{mwhen(t - CHART_HOURS * 60)} to {mwhen(t)}", a=When(t - CHART_HOURS * 60), t=When(t)),
        "charts": [{"k": k, "lab": lab, "unit": u, "note": note, **_hourly(src[k], t, CHART_HOURS, u)} for k, lab, u, note in CHARTS],
        "foot": M("activity.b.foot", "Only what the source reports recorded. A quiet hour does not prove no work was done, and records with no time never appear (DQ-07). "
                "Counts are in different units (ASNs, orders, cartons), so don’t add them up. Inbound times are corrected +8 h to the outbound clock. A dash (—) means the source report left that field blank."),
    }