"""Screen: Outbound (view id "outbound").
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from ..i18n import Day, DayS, Fix, Hm, M, mdayn, When
from ..dataset import NULL, get_dataset
from ..engine import Ctx, group_by, Snap, task_status, WEEK
from ..fmt import day_n, fmt, hhmm, js_num, js_round, pct, to_fixed
from .common import bars_spec, hbars, order_table, page_cards, proj_panel, R


# I7: forwarder × country matrix of overdue orders (open and past their planned day)
MX_FWD, MX_CTRY = 10, 8


def overdue_matrix(D, past, sel_k: str | None) -> dict | None:
    """Top forwarders by top countries; the rest go into "Other" so every total adds up to all overdue orders.

    A cell's key is the lane key used by the group table ("country|forwarder"), so a click opens that lane."""
    if not len(past):
        return None
    cells = {k: len(v) for k, v in group_by(past, lambda i: (int(D.o_fwd[i]), int(D.o_country[i])))}
    f_all = [(f, len(v)) for f, v in group_by(past, lambda i: int(D.o_fwd[i]))]
    c_all = [(c, len(v)) for c, v in group_by(past, lambda i: int(D.o_country[i]))]
    fs, cs = [f for f, _ in f_all[:MX_FWD]], [c for c, _ in c_all[:MX_CTRY]]
    f_rest, c_rest = [f for f, _ in f_all[MX_FWD:]], [c for c, _ in c_all[MX_CTRY:]]
    mx, total = max(cells.values()), len(past)

    def row(lab, group, link):
        n_of = lambda ccs: sum(cells.get((f, c), 0) for f in group for c in ccs)
        out = []
        for c in cs:
            n = n_of([c])
            k = f"{c}|{group[0]}" if link and n else None
            # square root, so one very large lane does not wash out the others
            out.append({"k": k, "text": fmt(n) if n else None, "shade": round(45 * (n / mx) ** 0.5, 1) if k else 0,
                        "sel": k is not None and k == sel_k,
                        "tip": M("outbound.b.mxTip", f"{lab} · {D.countries[c]}: {fmt(n)} past planned day, {to_fixed(pct(n, total), 1)}% of all past planned day", lab=lab, ctry=D.countries[c], n=n, pct=Fix(pct(n, total), 1)) if n else ""})
        o = n_of(c_rest)
        return {"lab": lab, "cells": out, "other": fmt(o) if o else None, "total": fmt(n_of(cs) + o)}

    rows = [row(D.fwds[f], [f], True) for f in fs]
    if f_rest:
        rows.append(row(M("outbound.b.other", f"Other ({len(f_rest)})", n=len(f_rest)), f_rest, False))
    (top_f, top_c), top_n = max(cells.items(), key=lambda kv: kv[1])
    shown = sum(cells.get((f, c), 0) for f in fs for c in cs)
    return {"cols": [D.countries[c] for c in cs], "otherCol": M("outbound.b.other2", f"Other ({len(c_rest)})", n=len(c_rest)) if c_rest else None, "rows": rows,
            "colTotals": [fmt(n) for _, n in c_all[:MX_CTRY]], "otherTotal": fmt(sum(n for _, n in c_all[MX_CTRY:])), "total": fmt(total),
            "sub": R((f"{D.countries[top_c]} · {D.fwds[top_f]}", True),
                     M("outbound.b.mxSub", f" is the largest cell: {fmt(top_n)} of {fmt(total)} orders past planned day ({to_fixed(pct(top_n, total), 1)}%).", top=top_n, total=total, pct=Fix(pct(top_n, total), 1))),
            "note": M("outbound.b.mxNote", f"The named forwarders and countries cover {fmt(shown)} of {fmt(total)} orders past planned day; the rest are in Other, so every total adds up. "
                    "Stronger red = more orders. A count, not a rate: a busy lane can be large without being worse.", shown=shown, total=total)}


# I10: shipped quantity. Qty Shipped repeats on every carton row of a line, so it is counted once per Order Key + Line.
QTY_TOP = 8


def line_quantities(lines: list) -> tuple[int, int, int]:
    """One order's flat detail list [line, sku, qty, carton, line, ...] -> (quantity, lines counted, lines left out).
    A line whose carton rows disagree on the quantity is left out and reported, never guessed."""
    q: dict = {}
    bad = set()
    for j in range(0, len(lines), 4):
        if q.setdefault(lines[j], lines[j + 2]) != lines[j + 2]:
            bad.add(lines[j])
    return sum(v for k, v in q.items() if k not in bad), len(q) - len(bad), len(bad)


@lru_cache(maxsize=1)
def _order_quantities() -> np.ndarray:
    """One row per order: quantity, lines counted, lines left out. Worked out once; it does not depend on the clock."""
    return np.array([line_quantities(x) for x in get_dataset().extra["OL"]], dtype=np.int64).reshape(-1, 3)


def qty_short(v: int) -> str:
    return f"{to_fixed(v / 1e6, 1)}M" if v >= 1e6 else fmt(v)


def shipped_quantity(D, Q: np.ndarray, t: int, day: int, key_of, lab_of) -> dict:
    """Quantity handed over this week up to t (nothing later), by day and by the chosen grouping.
    An order counts when its last carton is handed over, the same moment it stops being an open order."""
    qty, lines = Q[:, 0], Q[:, 1]
    week = (D.o_hand >= WEEK[0] * 1440) & (D.o_hand <= t)
    today = week & (D.o_hand // 1440 == day)
    opened = (D.o_created != NULL) & (D.o_created <= t) & ((D.o_hand == NULL) | (D.o_hand > t))
    tot = lambda m, a=qty: int(a[m].sum())
    wk, td, op = tot(week), tot(today), tot(opened)
    milk = np.array(["milkrun" in x.lower() for x in D.dns], dtype=bool)[D.o_dn]
    share = lambda a, b: f"{to_fixed(pct(a, b), 1)}%" if b else "–"
    tile = lambda lab, m, v, foot: {"lab": lab, "val": qty_short(v), "full": fmt(v), "foot": M("outbound.b.tileFoot", f"{fmt(int(m.sum()))} orders, {fmt(tot(m, lines))} order lines{foot}", orders=int(m.sum()), lines=tot(m, lines), foot=foot)}
    ids = [int(i) for i in np.flatnonzero(week)]
    groups = [{"lab": lab_of(g[0]).replace("?", "not recorded"), "week": int(qty[g].sum()), "today": int(qty[[i for i in g if today[i]]].sum()), "lines": int(lines[g].sum())}
              for _, g in group_by(ids, key_of)]
    groups.sort(key=lambda r: -r["week"])
    rest = groups[QTY_TOP:]
    shown = groups[:QTY_TOP] + ([{"lab": M("outbound.b.other3", f"Other ({len(rest)})", n=len(rest)), **{k: sum(r[k] for r in rest) for k in ("week", "today", "lines")}}] if rest else [])
    row = lambda r: {"lab": r["lab"], "week": fmt(r["week"]), "today": fmt(r["today"]) if r["today"] else None, "lines": fmt(r["lines"]), "share": share(r["week"], wk)}
    vals = [tot(week & (D.o_hand // 1440 == d)) for d in range(WEEK[0], day + 1)]
    top = max(vals + [1]) / 1e6 * 1.15
    step = next((s for s in (0.5, 1, 2, 5, 10, 20, 50, 100) if top / s <= 6), 200)
    bars = [{"label": mdayn(WEEK[0] + k), "sub": M("outbound.b.soFar", "so far") if WEEK[0] + k == day else "", "vals": [v / 1e6], "colors": ["var(--bar)"],
             "tips": [M("outbound.b.handedTip", f"{fmt(v)} handed over", v=v)], "valLabels": [qty_short(v)], "hl": WEEK[0] + k == day} for k, v in enumerate(vals)]
    left_out, big = int(Q[week, 2].sum()), int(qty[week].max()) if len(ids) else 0
    return {
        "sub": R((qty_short(wk), True), M("outbound.b.qtySub", f" handed over from {mdayn(WEEK[0])} to {mdayn(day)} {hhmm(t)}; {share(tot(week & milk), wk)} of it is Milkrun.", d0=DayS(WEEK[0]), day=DayS(day), t=Hm(t), milk=share(tot(week & milk), wk))),
        "tiles": [tile(M("outbound.b.tToday", "Handed over today"), today, td, M("outbound.b.soFarSp", " so far")), tile(M("outbound.b.tWeek", "Handed over this week"), week, wk, M("outbound.b.soFarSp", " so far")),
                  tile(M("outbound.b.tOpen", "Still in open orders"), opened, op, M("outbound.b.notYet", ", not handed over yet"))],
        "chart": bars_spec(bars, M("outbound.b.qtyChart", "Quantity handed over per day, in millions"), top, [step * k for k in range(int(top / step) + 1)],
                           lambda g: f"{js_num(g)}M" if g else "0", names=[M("outbound.b.handed", "Handed over")], vf=lambda v: qty_short(js_round(v * 1e6))) | {"above": True},
        "rows": [row(r) for r in shown], "total": row({"lab": M("outbound.total", "Total"), "week": wk, "today": td, "lines": tot(week, lines)}),
        "note": _note3("Assumption, to confirm with the client: Qty Shipped is the total of an order line and repeats on each of its carton rows, so it is counted once per "
                "order line. The report gives no unit of measure and the total adds up different products, so use it for size and shares, not as a count of pieces. ",
                (M("outbound.b.largest", f"The largest single order this week is {qty_short(big)} ({share(big, wk)}). ", big=qty_short(big), share=share(big, wk)) if wk else "")
                , (M("outbound.b.leftOut", f"{fmt(left_out)} lines with conflicting quantities are left out.", n=left_out) if left_out else M("outbound.b.noConflict", "No line has conflicting quantities."))),
    }


def _note3(a: str, b, c):
    """The quantity note: the assumption, the largest order, the left-out lines, as one message (UX fix 16b)."""
    a = M("outbound.b.qtyAssume", a)
    return M("proj.join3", a + b + c, a=a, b=b, c=c)


def v_outbound(ctx: Ctx, snap: Snap, p: dict) -> dict:
    D, t = ctx.D, snap.t
    by = p.get("obBy") or "lane"
    seg = [[M("common.order.past", "Past planned day"), len(snap.past), "var(--late)"], [M("common.order.due", "Due today"), len(snap.due), "var(--due)"],
           [M("common.order.later", "Planned later"), len(snap.later), "var(--bar)"], [M("common.order.noPlan", "No planned date"), len(snap.noPlan), "var(--bar-2)"]]
    key_of = (lambda i: f"{D.o_country[i]}|{D.o_fwd[i]}") if by == "lane" else (lambda i: f"f|{D.o_fwd[i]}") if by == "fwd" else (lambda i: f"c|{D.o_country[i]}")
    lab_of = D.lane if by == "lane" else (lambda i: D.fwds[D.o_fwd[i]]) if by == "fwd" else (lambda i: D.countries[D.o_country[i]])
    live = [x for x in ctx.store.tasks if x["created"] <= t and x.get("kind") == "orders" and task_status(ctx, x, t)["st"] != "done"]
    rows = []
    for k, ids in group_by(snap.open, key_of):
        pp = [i for i in ids if D.o_has_plan[i] and D.o_planned[i] < snap.day]
        dd = [i for i in ids if D.o_has_plan[i] and D.o_planned[i] == snap.day]
        npk = sum(1 for i in dd if not D.o_has_ready[i] or D.o_ready[i] > t)
        pk = sum(1 for i in pp if D.o_has_ready[i] and D.o_ready[i] <= t)
        tk = next((x for x in live if any(key_of(i) == k for i in x["ids"])), None)
        rows.append({"k": k, "lab": lab_of(ids[0]), "ids": ids, "open": len(ids), "past": len(pp), "due": len(dd), "np": npk, "pk": pk,
                     "tk": tk["rule"] if tk else None})
    rows.sort(key=lambda r: (-r["past"], -r["open"]))
    top = rows[:12]
    mx = max([r["past"] for r in top] + [1])
    sel = next((r for r in rows if r["k"] == p.get("obSel")), top[0] if top else None)
    if top and top[0]["past"]:
        r0 = top[0]
        allpk = r0["pk"] == r0["past"]
        lead = R((r0["lab"], True), M("outbound.b.holdsPacked" if allpk else "outbound.b.holds",
                                      f" holds the most orders past planned day ({fmt(r0['past'])}{', all packed: the hold-up is the pickup' if allpk else ''}).", n=r0["past"]))
    else:
        lead = R(M("outbound.b.noneOverdue", "No orders are past their planned day."))
    buckets = [[M("outbound.b.d1", "1 day after"), 1, 1], [M("outbound.b.d2", "2 days after"), 2, 2], [M("outbound.b.d3", "3–6 days after"), 3, 6], [M("outbound.b.d7", "7+ days after"), 7, 99]]
    b = [[l, sum(1 for i in snap.past if a <= snap.day - D.o_planned[i] <= z)] for l, a, z in buckets]
    old = b[2][1] + b[3][1]
    cap = int(p.get("obCap") or 15)
    return {
        "lead": lead, "proj": proj_panel(ctx, snap, "outbound"),   # UX fix 9: no tiles here (they repeated Home); the grouped list leads
        "total": fmt(len(snap.open)), "hh": hhmm(t), "seg": [[s[0], s[1], s[2], fmt(s[1])] for s in seg],
        "age": {"sub": R(M("outbound.b.ageSub", f"Days past their planned day, at {hhmm(t)}. ", t=Hm(t)), *((fmt(old), True), M("outbound.b.ageOld", " have waited 3 days or more: chase these first.")) if old else (M("outbound.b.ageNone", "None has waited more than 2 days."),)),
                "bars": hbars(b, max([x[1] for x in b] + [1]))},
        "by": by, "groupHead": M("priorities.lane", "Country · forwarder") if by == "lane" else M("outbound.tbl.fwd", "Forwarder") if by == "fwd" else M("outbound.tbl.country", "Country"),
        "rows": [{"k": r["k"], "lab": r["lab"], "past": r["past"], "pastText": fmt(r["past"]), "frac": r["past"] / mx,
                  "due": fmt(r["due"]) if r["due"] else None, "np": fmt(r["np"]) if r["np"] else None, "tk": r["tk"], "sel": r is sel} for r in top],
        "groupsNote": M("outbound.b.groupsNote", f"Top {len(top)} of {fmt(len(rows))} groups. “Not packed” = due today with cartons still to pack.", top=len(top), rows=len(rows)),
        "sel": {"lab": sel["lab"], "open": fmt(sel["open"]), "table": order_table(ctx, sel["ids"], t, cap, "cf" if by == "lane" else "f" if by == "fwd" else "c", likely=True),
                # UX fix 14c: the group's orders due today, most likely late first (a lookup on similar orders, never a cause)
                "dueTable": (order_table(ctx, [i for i in sel["ids"] if D.o_has_plan[i] and D.o_planned[i] == snap.day], t, 10,
                                         "cf" if by == "lane" else "f" if by == "fwd" else "c", likely=True)
                             if any(D.o_has_plan[i] and D.o_planned[i] == snap.day for i in sel["ids"]) else None),
                "moreBtn": ("more" if min(60, len(sel["ids"])) - cap > 0 else "fewer") if len(sel["ids"]) > cap else None} if sel else None,
        "matrix": overdue_matrix(D, snap.past, sel["k"] if sel else None),
        "qty": shipped_quantity(D, _order_quantities(), t, snap.day, key_of, lab_of),
        "cards": page_cards(ctx, snap, lambda c: c["rule"].startswith("OUT"), M("outbound.b.cards", "Outbound cards")),
        "foot": M("outbound.b.foot", f"{fmt(len(snap.noPlan))} open orders with no planned date are left out of past-planned-day and due-today counts (DQ-02).", n=len(snap.noPlan)),
    }
