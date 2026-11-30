"""Screen: Data checks (view id "checks").
"""
from __future__ import annotations

import math

from ..engine import Ctx, kpi_fns, Snap
from ..fmt import fmt, pct, to_fixed, when
from .common import page_cards, page_kpis, R


def v_checks(ctx: Ctx, snap: Snap, p: dict) -> dict:
    q, K = ctx.D.dq, kpi_fns(ctx)
        # DQ-04 drill-down: mismatched Milkrun orders handed over by this time, with the SKU + lot lines that differ
    D, t = ctx.D, snap.t
    seen = sorted((i for i in D.cm if D.o_hand[i] <= t), key=lambda i: -int(D.o_hand[i]))
    cm_rows = [{"i": i, "order": D.order_keys[i], "handed": when(int(D.o_hand[i])),
                "lines": [{"sku": r[0], "lot": r[1], "rcv": fmt(r[2]), "shp": fmt(r[3]), "diff": fmt(r[2] - r[3]),
                           "dbl": r[3] > 0 and r[2] == 2 * r[3]} for r in D.cm[i]]} for i in seen]
    rows = [
        ["DQ-01", "Planned date before order date", q["planned_before_created"], "orders", "Label; ask DSV which date is right"],
        ["DQ-02", "No planned date", q["no_planned_date"], "orders", ", ".join(f"{k} {fmt(v)}" for k, v in q["no_planned_date_by_type"].items())],
        ["DQ-03", "Docked, no receipt for 120 h+", None, "ASNs", "Raised live on Operations overview, not as a floor alert"],
        ["DQ-04", "Milkrun contents differ (received vs shipped, by SKU + lot)", len(seen) if "contents_mismatch" in q else None, "orders",f"{fmt(q['contents_mismatch'])} this week · of {fmt(q['contents_checked'])} fully traced Milkrun orders" if "contents_mismatch" in q else "Rebuild twin_data.json to count"],
        ["DQ-06", "Identical outbound rows", q["identical_rows"], "rows", "Label, never delete"],
        ["DQ-07", "Inbound rows with no dock time", q["rows_no_dock"], "rows", f"{fmt(q['asns_no_dock'])} ASNs"],
        ["DQ-07", "Inbound rows with no putaway zone", q["rows_no_zone"], "rows", ""],
        ["DQ-07", "Placeholder carton size (“X X”)", q["placeholder_sizes"], "rows", "No usable dimensions"],
        ["DQ-07", "Carton IDs shared by more than one order", q["shared_carton_ids"], "cartons", ""],
        ["—", "Urgent Flag = Y", q["urgent_y_rows"], "rows", f"{to_fixed(pct(q['urgent_y_rows'], q['outbound_rows']), 0)}% of {fmt(q['outbound_rows'])} outbound rows, so it cannot rank anything"],
    ]


    n_open = len(snap.noPlan) + K["early"](snap) + K["stuck"](snap)
    return {"lead": R((f"{fmt(n_open)} open record{'' if n_open == 1 else 's'} need a label right now.", True),
                      " The twin labels suspect records and keeps them; it never deletes. Data problems go to you, not the floor."),
            "kpis": page_kpis(ctx, snap, ["noPlan", "early", "stuck"], "checks"),
            "rows": [{"rule": r[0], "check": r[1], "count": r[2], "countText": fmt(r[2]) if r[2] is not None else None,
                      "frac": min(1, math.sqrt(r[2]) / math.sqrt(2000)) if r[2] is not None else 0, "unit": r[3], "note": r[4]} for r in rows],
            "cm": {"n": len(seen), "tot": len(D.cm), "at": when(t), "rows": cm_rows},
            "cards": page_cards(ctx, snap, lambda c: c["rule"].startswith("DQ"), "Data cards")}
