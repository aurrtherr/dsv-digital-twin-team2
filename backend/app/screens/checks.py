"""Screen: Data checks (view id "checks").
"""
from __future__ import annotations

import math

from ..i18n import Day, DayS, Fix, Hm, M, mwhen, When
from ..engine import Ctx, kpi_fns, Snap
from ..fmt import fmt, pct, to_fixed, when
from .common import page_cards, page_kpis, R
import numpy as np

# I16: the identical outbound rows, measured in the source report (Daily_Outbound_Report.xlsx, 2 Dec 2026). They sit in
# 62 orders, 142 of them Milkrun. No total in the app depends on them (lines, cartons, Qty Shipped and times are counted
# once), so they stay "mark as checked" until the client answers whether they are duplicate postings (Q30, PC-18).
IDENTICAL_ORDERS = 62


def v_checks(ctx: Ctx, snap: Snap, p: dict) -> dict:
    q, K = ctx.D.dq, kpi_fns(ctx)
        # DQ-04 drill-down: mismatched Milkrun orders handed over by this time, with the SKU + lot lines that differ
    D, t = ctx.D, snap.t
    seen = sorted((i for i in D.cm if D.o_hand[i] <= t), key=lambda i: -int(D.o_hand[i]))
    cm_rows = [{"i": i, "order": D.order_keys[i], "handed": mwhen(int(D.o_hand[i])),
                "lines": [{"sku": r[0], "lot": r[1], "rcv": fmt(r[2]), "shp": fmt(r[3]), "diff": fmt(r[2] - r[3]),
                           "dbl": r[3] > 0 and r[2] == 2 * r[3]} for r in D.cm[i]]} for i in seen]
    made = D.o_created <= t
    upto = lambda k, total: int(np.searchsorted(D.dq_t[k], t, side="right")) if k in D.dq_t else total
    wk = lambda n: M("checks.b.week", f"{fmt(n)} this week", n=n)
    no_plan = made & ~D.o_has_plan
    by_type: dict[str, int] = {}
    for i in np.flatnonzero(no_plan):
        by_type[D.dns[D.o_dn[i]]] = by_type.get(D.dns[D.o_dn[i]], 0) + 1
    rows_t = int(D.o_rows[made].sum()) if D.dq_t else q["outbound_rows"]
    urg_t = int(D.o_urgent[made].sum()) if D.dq_t else q["urgent_y_rows"]
    # I17: ASNs with no shipment ref, counted once the delivery has arrived (docked, or received when it has no dock time)
    arrived = lambda i: (D.a_has_dock[i] and D.a_dock[i] <= t) or (not D.a_has_dock[i] and D.a_has_gr[i] and D.a_gr[i] <= t)
    no_ref = [i for i in range(len(D.asns)) if not D.asns[i][5]]
    no_ref_t, ref_types = 0, {}
    for i in no_ref:
        if arrived(i):
            no_ref_t += 1
            ref_types[D.types[D.a_type[i]]] = ref_types.get(D.types[D.a_type[i]], 0) + 1
    rows = [
        ["DQ-01", M("checks.b.c.planBefore", "Planned date before order date"), upto("early", q["planned_before_created"]), "orders",
         M("checks.b.c.planBeforeNote", f"Label as likely urgent orders · {wk(q['planned_before_created'])}", n=wk(q['planned_before_created']))],
        ["DQ-02", M("common.order.noPlan", "No planned date"), int(no_plan.sum()), "orders",
         ", ".join(f"{k} {fmt(v)}" for k, v in sorted(by_type.items(), key=lambda kv: -kv[1])) + f" · {wk(q['no_planned_date'])}"],
        ["DQ-03", M("checks.b.c.dock", "Docked, no receipt for 120 h+"), K["stuck"](snap), "ASNs", M("checks.b.c.dockNote", "Still at the dock at this time; raised live on Operations overview, not as a floor alert")],
        ["DQ-04", M("checks.b.c.contents", "Milkrun contents differ (received vs shipped, by SKU + lot)"), len(seen) if "contents_mismatch" in q else None, "orders",
         M("checks.b.c.contentsNote", f"{wk(q['contents_mismatch'])} · of {fmt(q['contents_checked'])} fully traced Milkrun orders", n=wk(q['contents_mismatch']), of=q['contents_checked']) if "contents_mismatch" in q else M("checks.b.c.rebuild", "Rebuild twin_data.json to count")],
        ["DQ-06", M("checks.b.c.identical", "Identical outbound rows"), upto("identical", q["identical_rows"]), "rows", M("checks.b.c.identicalNote", f"In {IDENTICAL_ORDERS} orders, mostly Milkrun. No total in the app changes either way; waiting for the client to say whether they are duplicate postings. Mark as checked; nothing is deleted · {wk(q['identical_rows'])}",
                                                                                         orders=IDENTICAL_ORDERS, n=wk(q['identical_rows']))],
        ["DQ-07", M("checks.b.c.noDock", "Inbound rows with no dock time"), upto("no_dock", q["rows_no_dock"]), "rows", M("checks.b.c.noDockNote", f"{wk(q['rows_no_dock'])} ({fmt(q['asns_no_dock'])} ASNs)", n=wk(q['rows_no_dock']), asns=q['asns_no_dock'])],
        ["DQ-07", M("checks.b.c.noZone", "Inbound rows with no putaway zone"), upto("no_zone", q["rows_no_zone"]), "rows", wk(q["rows_no_zone"])],
        ["DQ-07", M("checks.b.c.placeholder", "Placeholder carton size (“X X”)"), upto("placeholder", q["placeholder_sizes"]), "rows", M("checks.b.c.placeholderNote", f"No usable dimensions · {wk(q['placeholder_sizes'])}", n=wk(q['placeholder_sizes']))],
        ["DQ-07", M("checks.b.c.shared", "Carton IDs shared by more than one order"), upto("shared", q["shared_carton_ids"]), "cartons", wk(q["shared_carton_ids"])],
        ["—", M("checks.b.c.noRef", "ASNs with no shipment ref"), no_ref_t, "ASNs",
         M("checks.b.c.noRefNote", f"{', '.join(f'{k} {fmt(v)}' for k, v in sorted(ref_types.items(), key=lambda kv: -kv[1])) or 'None yet'} · supervisors check by ASN instead, until the client says which reference to use · {wk(len(no_ref))}",
           types=", ".join(f"{k} {fmt(v)}" for k, v in sorted(ref_types.items(), key=lambda kv: -kv[1])) or M("checks.b.noneYet", "None yet"), n=wk(len(no_ref)))],
        ["—", M("checks.b.c.urgent", "Urgent Flag = Y"), urg_t, "rows", M("checks.b.c.urgentNote", f"{to_fixed(pct(urg_t, rows_t), 0)}% of {fmt(rows_t)} outbound rows so far, so it cannot rank anything. Until the client says what the flag means, an order counts as urgent when its planned date is before its order date (DQ-01)", pct=Fix(pct(urg_t, rows_t), 0), rows=rows_t)],
    ]


    n_open = len(snap.noPlan) + K["early"](snap) + K["stuck"](snap)
    return {"lead": R((M("checks.b.needLabel", f"{fmt(n_open)} open record{'' if n_open == 1 else 's'} need a label right now.", count=n_open, n=n_open), True),
                      M("checks.b.leadRest", " The twin marks suspect records as checked and keeps them; nothing is deleted. Data problems go to you, not the floor.")),
            "kpis": page_kpis(ctx, snap, ["noPlan", "early", "stuck"], "checks"),
            "rows": [{"rule": r[0], "check": r[1], "count": r[2], "countText": fmt(r[2]) if r[2] is not None else None,
                      "frac": min(1, math.sqrt(r[2]) / math.sqrt(2000)) if r[2] is not None else 0, "unit": r[3], "note": r[4]} for r in rows],
            "cm": {"n": len(seen), "tot": len(D.cm), "at": mwhen(t), "rows": cm_rows},
            "cards": page_cards(ctx, snap, lambda c: c["rule"].startswith("DQ"), M("checks.b.cards", "Data cards"))}
