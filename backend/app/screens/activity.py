"""Screen: Recent activity (view id "activity").

I5: what the data recorded in the warehouse in the 3 hours up to the time on the timeline, newest first.
Read-only. Clicking an event opens the existing order or ASN page.
"""
from __future__ import annotations

import numpy as np

from ..engine import Ctx, Snap
from ..fmt import fmt, hhmm, when
from .common import R

HOURS = [1, 3, 6, 12] 
# event key, label, what the ID is
KINDS = [("dock", "ASN docked", "ASN"), ("gr", "ASN received", "ASN"), ("made", "Order created", "Order"),
         ("packed", "Order fully packed", "Order"), ("hand", "Order handed over", "Order"),
         ("cyc", "Milkrun carton into Cyclone", "Carton")]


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
    return {
        "lead": R((f"{fmt(len(ev))} events recorded", True), f" between {hhmm(t0)} and {hhmm(t)}. Newest first; click a blue number to open its order or ASN."),
        "range": f"{when(t0)} to {when(t)}",
        "hours": h, "hourOpts": HOURS,
        "kinds": [{"k": k, "lab": lab, "unit": u, "n": counts[k], "nText": fmt(counts[k])} for k, lab, u in KINDS],
        "events": [{"at": hhmm(e[0]), "k": e[1], "what": label[e[1]], "unit": unit[e[1]], "id": e[2], "sub": e[3], "open": e[4], "i": e[5]} for e in ev],
        "foot": "Only what DSV’s reports recorded. A quiet hour does not prove no work was done, and records with no time never appear (DQ-07). "
                "Counts are in different units (ASNs, orders, cartons), so don’t add them up. Inbound times are corrected +8 h to the outbound clock. A dash (—) means DSV’s report left that field blank.",
    }