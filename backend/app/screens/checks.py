"""Screen: Data checks (view id "checks").
"""
from __future__ import annotations

import math

from ..engine import Ctx, kpi_fns, Snap
from ..fmt import fmt, pct, to_fixed, when
from .common import page_cards, page_kpis, R
import numpy as np


def v_checks(ctx: Ctx, snap: Snap, p: dict) -> dict:
    q, K = ctx.D.dq, kpi_fns(ctx)
        # DQ-04 drill-down: mismatched Milkrun orders handed over by this time, with the SKU + lot lines that differ
    D, t = ctx.D, snap.t
    seen = sorted((i for i in D.cm if D.o_hand[i] <= t), key=lambda i: -int(D.o_hand[i]))
    cm_rows = [{"i": i, "order": D.order_keys[i], "handed": when(int(D.o_hand[i])),
                "lines": [{"sku": r[0], "lot": r[1], "rcv": fmt(r[2]), "shp": fmt(r[3]), "diff": fmt(r[2] - r[3]),
                           "dbl": r[3] > 0 and r[2] == 2 * r[3]} for r in D.cm[i]]} for i in seen]
    made = D.o_created <= t
    upto = lambda k, total: int(np.searchsorted(D.dq_t[k], t, side="right")) if k in D.dq_t else total
    wk = lambda n: f"{fmt(n)} this week"
    no_plan = made & ~D.o_has_plan
    by_type: dict[str, int] = {}
    for i in np.flatnonzero(no_plan):
        by_type[D.dns[D.o_dn[i]]] = by_type.get(D.dns[D.o_dn[i]], 0) + 1
    rows_t = int(D.o_rows[made].sum()) if D.dq_t else q["outbound_rows"]
    urg_t = int(D.o_urgent[made].sum()) if D.dq_t else q["urgent_y_rows"]
    rows = [
        ["DQ-01", "Planned date before order date", upto("early", q["planned_before_created"]), "orders",
         f"Label; ask the client which date is right · {wk(q['planned_before_created'])}"],
        ["DQ-02", "No planned date", int(no_plan.sum()), "orders",
         ", ".join(f"{k} {fmt(v)}" for k, v in sorted(by_type.items(), key=lambda kv: -kv[1])) + f" · {wk(q['no_planned_date'])}"],
        ["DQ-03", "Docked, no receipt for 120 h+", K["stuck"](snap), "ASNs", "Still at the dock at this time; raised live on Operations overview, not as a floor alert"],
        ["DQ-04", "Milkrun contents differ (received vs shipped, by SKU + lot)", len(seen) if "contents_mismatch" in q else None, "orders",
         f"{wk(q['contents_mismatch'])} · of {fmt(q['contents_checked'])} fully traced Milkrun orders" if "contents_mismatch" in q else "Rebuild twin_data.json to count"],
        ["DQ-06", "Identical outbound rows", upto("identical", q["identical_rows"]), "rows", f"Mark as checked; nothing is deleted · {wk(q['identical_rows'])}"],
        ["DQ-07", "Inbound rows with no dock time", upto("no_dock", q["rows_no_dock"]), "rows", f"{wk(q['rows_no_dock'])} ({fmt(q['asns_no_dock'])} ASNs)"],
        ["DQ-07", "Inbound rows with no putaway zone", upto("no_zone", q["rows_no_zone"]), "rows", wk(q["rows_no_zone"])],
        ["DQ-07", "Placeholder carton size (“X X”)", upto("placeholder", q["placeholder_sizes"]), "rows", f"No usable dimensions · {wk(q['placeholder_sizes'])}"],
        ["DQ-07", "Carton IDs shared by more than one order", upto("shared", q["shared_carton_ids"]), "cartons", wk(q["shared_carton_ids"])],
        ["—", "Urgent Flag = Y", urg_t, "rows", f"{to_fixed(pct(urg_t, rows_t), 0)}% of {fmt(rows_t)} outbound rows so far, so it cannot rank anything"],
    ]


    n_open = len(snap.noPlan) + K["early"](snap) + K["stuck"](snap)
    return {"lead": R((f"{fmt(n_open)} open record{'' if n_open == 1 else 's'} need a label right now.", True),
                      " The twin marks suspect records as checked and keeps them; nothing is deleted. Data problems go to you, not the floor."),
            "kpis": page_kpis(ctx, snap, ["noPlan", "early", "stuck"], "checks"),
            "rows": [{"rule": r[0], "check": r[1], "count": r[2], "countText": fmt(r[2]) if r[2] is not None else None,
                      "frac": min(1, math.sqrt(r[2]) / math.sqrt(2000)) if r[2] is not None else 0, "unit": r[3], "note": r[4]} for r in rows],
            "cm": {"n": len(seen), "tot": len(D.cm), "at": when(t), "rows": cm_rows},
            "cards": page_cards(ctx, snap, lambda c: c["rule"].startswith("DQ"), "Data cards")}
