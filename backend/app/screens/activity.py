"""Screen: Recent activity (view id "activity").

I5: what the data recorded in the warehouse in the 3 hours up to the time on the timeline, newest first.
Read-only. Clicking an event opens the existing order or ASN page.
"""
from __future__ import annotations

import numpy as np

from ..engine import Ctx, Snap
from ..fmt import day_n, day_of, fmt, hhmm, when
from .common import R, bars_spec

HOURS = [1, 3, 6, 12] 
# event key, label, what the ID is
KINDS = [("dock", "ASN docked", "ASN"), ("gr", "ASN received", "ASN"), ("made", "Order created", "Order"),
         ("packed", "Order fully packed", "Order"), ("hand", "Order handed over", "Order"),
         ("cyc", "Milkrun carton into Cyclone", "Carton")]

# I5 part 2: hourly "work done" charts for the last 24 h. One small chart per event type, never stacked (different units).
# key, title, unit, note shown under the title
CHARTS = [("gr", "ASNs received", "ASNs", ""), ("made", "Orders created", "orders", ""),
          ("hand", "Orders handed over", "orders", "Handovers are scanned in batches, so this chart is spiky."),
          ("cyc", "Milkrun cartons into Cyclone", "cartons", "")]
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
                "tips": [f"{fmt(v)} {unit}, {when(lo)} to {hhmm(hi)}"], "faint": False,
               "vText": fmt(v), "time": f"{when(lo)} to {hhmm(hi)}"}   # for the hover box
        if k in (n - 1, 0):
            row["sub"] = day_n(day_of(lo))
        rows.append(row)
    top = max(vals + [4])
    step = next((s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000) if top / s <= 5), 2000)   # about 5 grid lines
    peak = max(range(len(vals)), key=lambda j: vals[j])
    lo_peak = t - (n - peak) * 60
    return {"spec": bars_spec(rows, f"{unit} each hour", top * 1.15, list(range(0, top + step, step)), lambda g: fmt(g)),
            "total": fmt(sum(vals)),
            "peak": f"busiest hour {when(lo_peak)}–{hhmm(lo_peak + 60)} ({fmt(vals[peak])})" if vals[peak] else "nothing recorded"}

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
        "lead": R((f"{fmt(len(ev))} events recorded", True), f" between {hhmm(t0)} and {hhmm(t)}. Newest first; click a blue number to open its order or ASN."),
        "range": f"{when(t0)} to {when(t)}",
        "hours": h, "hourOpts": HOURS,
        "kinds": [{"k": k, "lab": lab, "unit": u, "n": counts[k], "nText": fmt(counts[k])} for k, lab, u in KINDS],
        "events": [{"at": hhmm(e[0]), "k": e[1], "what": label[e[1]], "unit": unit[e[1]], "id": e[2], "sub": e[3], "open": e[4], "i": e[5]} for e in ev],
        "chartRange": f"{when(t - CHART_HOURS * 60)} to {when(t)}",
        "charts": [{"k": k, "lab": lab, "unit": u, "note": note, **_hourly(src[k], t, CHART_HOURS, u)} for k, lab, u, note in CHARTS],
        "foot": "Only what the source reports recorded. A quiet hour does not prove no work was done, and records with no time never appear (DQ-07). "
                "Counts are in different units (ASNs, orders, cartons), so don’t add them up. Inbound times are corrected +8 h to the outbound clock. A dash (—) means the source report left that field blank.",
    }