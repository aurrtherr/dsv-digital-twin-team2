"""Screen: Trends (view id "trends"): the weekly review (UX fix 13).
Look back over the week, find what keeps going wrong, and decide what to change.
"""
from __future__ import annotations

import math
from collections import Counter

import numpy as np

from ..dataset import NULL
from ..engine import Ctx, DQ_WAIT, Snap, snapshot, WEEK
from ..fmt import day_label, day_n, fmt, hrs, js_num, js_round, pct, to_fixed, when
from .common import bars_spec, order_table, ratio_text


# I4: stage timing for exactly linked Milkrun cartons (review notebook §3.1)
STAGES = [["Dock → receipt", "c_dock", "c_gr"], ["Receipt → order", "c_gr", "c_created"],
          ["Order → handover", "c_created", "c_hand"], ["Dock → handover", "c_dock", "c_hand"]]


def stage_timing(D, t: int) -> list[dict]:
    """Median and P90 (minutes) per stage, using only events at or before t.

    Population: inbound LPN = outbound Carton ID, already received and ordered by t. Only completed stages
    count towards the median and P90; a stage still open is compared with the P90 using its wait so far."""
    seen = D.c_has_gr & (D.c_gr <= t) & (D.c_created != NULL) & (D.c_created <= t)
    out = []
    for lab, a, b in STAGES:
        s, e = getattr(D, a)[seen], getattr(D, b)[seen]
        started = (s != NULL) & (s <= t)
        ended = (e != NULL) & (e <= t)
        valid = started & ended & (e >= s)   # a negative sequence is excluded, never counted as zero
        dur, wait = (e - s)[valid], (t - s)[started & ~ended]
        p90 = float(np.percentile(dur, 90)) if len(dur) else None
        out.append({"lab": lab, "cartons": len(s), "done": len(dur), "open": len(wait),
                    "excluded": len(s) - len(dur) - len(wait),
                    "median": float(np.median(dur)) if len(dur) else None, "p90": p90,
                    "doneOver": int((dur > p90).sum()) if p90 is not None else 0,
                    "openOver": int((wait > p90).sum()) if p90 is not None else 0,
                    # cartons enter the population once received and ordered, so these stages can never be open
                    "canWait": b == "c_hand"})
    return out


def stage_view(D, t: int) -> dict:
    st = stage_timing(D, t)
    h = lambda m: "–" if m is None else to_fixed(m / 60, 1) + " h"
    top = max([x["p90"] / 60 for x in st if x["p90"] is not None] + [1]) * 1.12
    step = next((g for g in (1, 2, 5, 10, 20, 50, 100) if top / g <= 6), 200)
    rows = [{"label": x["lab"], "vals": [x["median"] / 60, x["p90"] / 60], "colors": ["var(--bar-2)", "var(--bar)"],
             "tips": ["median " + h(x["median"]), "P90 " + h(x["p90"])]}
            for x in st if x["p90"] is not None]
    return {
        "at": when(t), "n": fmt(st[0]["cartons"]),
        "chart": bars_spec(rows, "Median and P90 hours by stage", top, [g for g in range(0, int(top) + 1, step)], lambda g: f"{g} h",
                           names=["Median", "P90 (9 in 10 done within)"]),
        "rows": [{"lab": x["lab"], "done": fmt(x["done"]), "median": h(x["median"]), "p90": h(x["p90"]),
                  "doneOver": fmt(x["doneOver"]) if x["p90"] is not None else "–",
                  "open": fmt(x["open"]) if x["canWait"] else "n/a",
                  "openOver": "n/a" if not x["canWait"] else fmt(x["openOver"]) if x["p90"] is not None else "–",
                  "excluded": fmt(x["excluded"])} for x in st],
    }


# ================================================================ Fix 13: the weekly review
# Four questions, each with a one-line answer worked out from the data, insight cards for the manager rules that fire
# in the filtered period, and a drill-down list behind every bar. Rule maths come from engine.py (work, fwd_late,
# on_time) or repeat it on the same fields, so the numbers match the Dashboard, Rules and What-if (tests check this).
# Cards and answers state patterns, never causes (DSV addendum).

FIRST, LAST = 16, 23                 # 17–24 Aug
WEEKEND = {21, 22}                    # Sat 22, Sun 23
STAFF = 20
LATE_DEFS = {   # I6: an order planned for day d is late when released strictly after this minute (A = the rules' definition)
    "A": ("A · released on a later day than planned", lambda d: (d + 1) * 1440 - 1),
    "B": ("B · released 2 or more days after the planned day", lambda d: (d + 2) * 1440 - 1),
    "C": ("C · released after 18:00 on the planned day or later", lambda d: d * 1440 + 18 * 60),
    "D": ("D · released after 12:00 on the day after the planned day", lambda d: (d + 1) * 1440 + 12 * 60),
}   # over all planned orders: A 23.4%, B 5.6%, C 56.8%, D 20.0% (as in docs/analysis, Block 14d)
FLOWS = {"all": "All flows", "milk": "Milkrun", "normal": "Normal", "other": "Other (RMA, AIFTA, stock transfer, scrap)"}
_ZONE_LINES: dict = {}


def parse_filters(p: dict, day: int) -> dict:
    """trF = "from-to|flow|fwd|ctry|late", e.g. "16-23|all|||A"; trWk = whole week (else weekdays only)."""
    parts = (str(p.get("trF") or "") + "||||").split("|")
    try:
        a, b = (int(x) for x in parts[0].split("-"))
    except ValueError:
        a, b = FIRST, LAST
    a, b = sorted((max(FIRST, min(LAST, a)), max(FIRST, min(LAST, b))))
    wk = p.get("trWk") not in (False, None, "", "false", "0")
    num = lambda x: int(x) if x.strip().lstrip("-").isdigit() else None
    flow = parts[1] if parts[1] in FLOWS else "all"
    late = parts[4] if parts[4] in LATE_DEFS else "A"
    days = [d for d in range(a, min(b, day) + 1) if wk or d not in WEEKEND]   # no looking past the replay clock
    return {"from": a, "to": b, "wk": wk, "flow": flow, "fwd": num(parts[2]), "ctry": num(parts[3]), "late": late, "days": days}


def _flow_o(D, flow):
    if flow == "all":
        return np.ones(D.n_orders, dtype=bool)
    milk = [k for k, n in enumerate(D.dns) if n.startswith("Milkrun")]
    norm = [D.dns.index("Normal")]
    keep = milk if flow == "milk" else norm if flow == "normal" else [k for k in range(len(D.dns)) if k not in milk + norm]
    return np.isin(D.o_dn, keep)


def _flow_a(D, flow):
    if flow == "all":
        return np.ones(len(D.asns), dtype=bool)
    milk = [k for k, n in enumerate(D.types) if n.startswith("Milkrun")]
    norm = [D.types.index("Normal")]
    keep = milk if flow == "milk" else norm if flow == "normal" else [k for k in range(len(D.types)) if k not in milk + norm]
    return np.isin(D.a_type, keep)


def zone_lines(D) -> dict[str, np.ndarray]:
    """Received lines per ASN by putaway zone (AS, SEQ, HBS, blank); SEQ + HBS = the MGR-03 count (a_line_seq)."""
    if not _ZONE_LINES:
        al = D.extra["AL"]
        for zi, z in enumerate(D.zones):
            _ZONE_LINES[z] = np.array([sum(1 for j in range(5, len(L), 6) if L[j] == zi) for L in al], dtype=np.int64)
    return _ZONE_LINES


def order_mask(D, f: dict) -> np.ndarray:
    m = D.o_has_plan & _flow_o(D, f["flow"])
    if f["fwd"] is not None:
        m &= D.o_fwd == f["fwd"]
    if f["ctry"] is not None:
        m &= D.o_country == f["ctry"]
    return m


def late_split(D, m: np.ndarray, d: int, t: int, late: str):
    """Orders in mask m planned for day d: (n, on time, late, not yet known at t). Only events up to t count."""
    m = m & (D.o_planned == d)
    thr = LATE_DEFS[late][1](d)
    handed = D.o_hand <= t
    lt = m & ((handed & (D.o_hand > thr)) | (~handed & (thr < t)))
    ok = m & handed & (D.o_hand <= thr)
    return int(m.sum()), int(ok.sum()), int(lt.sum()), int((m & ~handed & (thr >= t)).sum())


def late_by(D, f: dict, t: int, day: int, key) -> dict[int, list[int]]:
    """Per forwarder (or country) [orders, late] for orders planned in the filtered days before the replay day and
    handed over by t: the MGR-02 population (engine.fwd_late), with the chosen definition of late."""
    m = order_mask(D, f) & np.isin(D.o_planned, [d for d in f["days"] if d < day]) & (D.o_hand <= t)
    out: dict[int, list[int]] = {}
    thr = {d: LATE_DEFS[f["late"]][1](d) for d in f["days"]}
    for i in np.flatnonzero(m):
        r = out.setdefault(int(key[i]), [0, 0])
        r[0] += 1
        if D.o_hand[i] > thr[int(D.o_planned[i])]:
            r[1] += 1
    return out


def workload(D, f: dict, d: int, t: int) -> tuple[int, int]:
    """(inbound lines received, outbound lines handed over) on day d up to t, for the chosen flow."""
    am = _flow_a(D, f["flow"]) & D.a_has_gr & (D.a_gr // 1440 == d) & (D.a_gr <= t)
    om = _flow_o(D, f["flow"]) & (D.o_hand // 1440 == d) & (D.o_hand <= t)
    return int(D.a_lines[am].sum()), int(D.o_lines[om].sum())


def week_average(D, f: dict) -> float:
    """MGR-04's baseline: average inbound + outbound lines over this week's weekdays (engine.work over WEEK).
    The same weekday basis as the What-if's lines per person (UX fix 7)."""
    END = 10 ** 9
    return sum(sum(workload(D, f, d, END)) for d in WEEK) / len(WEEK)


def _mini(vals: list[tuple[str, float, str, bool]], ref: float | None = None, unit: str = "") -> dict:
    """A small bar chart for an insight card: (label, value, value text, over the limit)."""
    mx = max([v for _, v, _, _ in vals] + [ref or 0, 1]) * 1.15
    return {"bars": [{"lab": a, "frac": v / mx, "text": tx, "over": o} for a, v, tx, o in vals],
            "refFrac": (ref / mx) if ref else None, "unit": unit}


def v_trends(ctx: Ctx, snap: Snap, p: dict) -> dict:
    D, cfg, t, day = ctx.D, ctx.cfg, snap.t, snap.day
    f = parse_filters(p, day)
    days, dn = f["days"], (lambda d: day_n(d))
    part = lambda d: d >= day                                   # today so far
    can = ctx.role in ("mgr", "plan") and ctx.can_act()
    om = order_mask(D, f)
    tgt = cfg["ontime"]
    defl = LATE_DEFS[f["late"]][0]

    # ---- a. Are we shipping on time?
    rows_a, done_days = [], []
    for d in days:
        n, ok, lt, unk = late_split(D, om, d, t, f["late"])
        if not n:
            continue
        known = ok + lt
        v = 100 * ok / known if known else None
        partial = part(d) or unk > 0
        small = n < 100
        if not partial and not small and v is not None:
            done_days.append((d, v, n, lt))
        # a partial day shows no bar: only the orders already handed over are known, which would read as near 100%
        rows_a.append({"label": dn(d), "sub": ("partial" if partial else f"{fmt(n)} orders"), "vals": [0 if partial else (v or 0)],
                       "faint": partial or small, "colors": ["var(--ok)" if (v or 0) >= tgt else "var(--late)"],
                       "valLabels": ["so far" if partial else f"{to_fixed(v, 0)}%" if v is not None else "–"], "pick": f"dl|{d}",
                       **({"cmp": [None]} if partial else {}),   # a partial day is not compared with the target
                       "tips": [(f"{to_fixed(v, 1)}% on time, " if v is not None else "") + f"{fmt(lt)} late of {fmt(n)} orders"
                                + (f" · {fmt(unk)} not known yet (partial)" if partial else "") + (" · under 100 orders" if small else "")]})
    met = [x for x in done_days if x[1] >= tgt]
    fl = late_by(D, f, t, day, D.o_fwd)
    elig = {k: r for k, r in fl.items() if r[0] >= cfg["fwdMin"]}
    flag = sorted([(k, r) for k, r in elig.items() if 100 * r[1] / r[0] >= cfg["fwdLate"]], key=lambda x: -x[1][1])
    all_late = sum(r[1] for r in fl.values())
    if done_days:
        lo = min(done_days, key=lambda x: x[1])
        ans_a = (f"On time {len(met)} of {len(done_days)} weekday{'s' if len(done_days) != 1 else ''}; {day_n(lo[0])} "
                 f"{'lowest at ' if len(done_days) > 1 else 'at '}{to_fixed(lo[1], 0)}% (target {js_num(tgt)}%)")
    else:
        ans_a = "No complete day in this range yet"
    if flag:
        ans_a += (f". {len(flag)} forwarder{'s' if len(flag) != 1 else ''} left {js_num(cfg['fwdLate'])}%+ late, "
                  f"most late orders: {D.fwds[flag[0][0]]} ({fmt(flag[0][1][1])})")
    ans_a += "."
    fwd_rows = sorted(elig.items(), key=lambda x: -x[1][1])[:10]
    cl = late_by(D, f, t, day, D.o_country)
    ctry_rows = sorted([(k, r) for k, r in cl.items() if r[0] >= cfg["fwdMin"]], key=lambda x: -x[1][1])[:10]
    lr = lambda k, r, names, pk: {"k": f"{pk}|{k}", "nm": names[k], "n": fmt(r[0]), "late": fmt(r[1]),
                                  "share": to_fixed(pct(r[1], r[0]), 0) + "%", "frac": r[1] / r[0] if r[0] else 0,
                                  "flag": pk == "fw" and 100 * r[1] / r[0] >= cfg["fwdLate"]}
    past = [i for i in snap.past if om[i] and int(D.o_planned[i]) in days]
    from .outbound import overdue_matrix
    sec_a = {"q": "Are we shipping on time?", "answer": ans_a,
             "chart": bars_spec(rows_a, f"On-time share by planned day ({defl})", 110, [0, 25, 50, 75, 100], lambda g: f"{g}%", tgt,
                                f"Target {js_num(tgt)}% on time (Settings)", names=["On time"], ref_name="the target", pct=True),
             "fwd": [lr(k, r, D.fwds, "fw") for k, r in fwd_rows], "ctry": [lr(k, r, D.countries, "ct") for k, r in ctry_rows],
             "fwdNote": f"Forwarders with {js_num(cfg['fwdMin'])}+ orders planned in the range and handed over by {when(t)}. "
                        f"Flagged = {js_num(cfg['fwdLate'])}%+ late (MGR-02). A ranking, not a cause.",
             "matrix": overdue_matrix(D, past, None), "matrixAt": when(t)}

    # ---- b. Is inbound keeping up?
    am = _flow_a(D, f["flow"]) & D.a_has_gr & (D.a_gr <= t) & np.isin(D.a_gr // 1440, days)
    wait = D.a_gr - D.a_dock
    ok_w = am & D.a_has_dock & (wait >= 0) & (wait <= DQ_WAIT)
    rows_w, over_t = [], []
    for k, ty in enumerate(D.types):
        w = wait[ok_w & (D.a_type == k)]
        if not len(w):
            continue
        med, us = float(np.median(w)) / 60, D.usual[ty]
        r = med / us if us else 0
        if r > 1.02:
            over_t.append((ty, r))
        rows_w.append({"label": ty.replace("Milkrun to ABC", "Milkrun"), "sub": f"{len(w)} ASNs", "vals": [r], "pick": f"ty|{k}",
                       "colors": ["var(--due)" if r > 1.02 else "var(--bar)"], "valLabels": [f"{ratio_text(r)}×"],
                       "tips": [f"median {to_fixed(med, 1)} h against a usual {js_num(us)} h ({ratio_text(r)}× usual)"]})
    zl = zone_lines(D)
    rows_r, rows_z, zone_hi = [], [], []
    tot_z = {z: 0 for z in D.zones}
    for d in days:
        md = am & (D.a_gr // 1440 == d)
        n_asn, n_ln = int(md.sum()), int(D.a_line_n[md].sum())
        rows_r.append({"label": dn(d), "sub": "partial" if part(d) else "", "vals": [n_asn], "faint": part(d), "pick": f"rc|{d}",
                       "colors": ["var(--bar)"], "valLabels": [fmt(n_asn)], "tips": [f"{fmt(n_asn)} ASNs received, {fmt(n_ln)} lines"]})
        k_seq = int(D.a_line_seq[md].sum())
        for z in D.zones:
            tot_z[z] += int(zl[z][md].sum())
        sh = 100 * k_seq / n_ln if n_ln else 0
        hi = n_ln >= 100 and sh > cfg["zone"] and not part(d)
        if hi:
            zone_hi.append((d, sh, k_seq, n_ln))
        rows_z.append({"label": dn(d), "sub": "partial" if part(d) else f"{fmt(n_ln)} lines", "vals": [sh], "faint": part(d) or n_ln < 100,
                       **({"cmp": [None]} if part(d) else {}),
                       "colors": ["var(--due)" if hi else "var(--bar)"], "valLabels": [f"{to_fixed(sh, 0)}%"], "pick": f"zn|{d}",
                       "tips": [f"{to_fixed(sh, 1)}% of {fmt(n_ln)} received lines went to SEQ / HBS ({fmt(k_seq)})"]})
    zsum = sum(tot_z.values()) or 1
    mix = ", ".join(f"{'blank' if z == '?' else z} {to_fixed(100 * tot_z[z] / zsum, 0)}%" for z in ["AS", "SEQ", "HBS", "?"] if z in tot_z)
    zdays = [x for x in rows_z if not x["faint"]]
    ans_b = (f"Dock waits within usual for {len(rows_w) - len(over_t)} of {len(rows_w)} delivery types"
             + (f"; {over_t[0][0]} at {ratio_text(max(over_t, key=lambda x: x[1])[1])}× usual" if over_t else "")
             + f". SEQ / HBS share above the {js_num(cfg['zone'])}% limit on {len(zone_hi)} of {len(zdays)} days"
             + (f" ({day_n(max(zone_hi, key=lambda x: x[1])[0])}: {to_fixed(max(zone_hi, key=lambda x: x[1])[1], 0)}%)" if zone_hi else "") + ".")
    sec_b = {"q": "Is inbound keeping up?", "answer": ans_b,
             "waits": bars_spec(rows_w, "Median dock-to-receipt time against usual, by delivery type", max([r["vals"][0] for r in rows_w] + [1.5]) * 1.15,
                                [0, 0.5, 1, 1.5, 2], lambda g: f"{g}×", 1, "Usual for the type (1×)",
                                names=["Median wait ÷ usual"], ref_name="usual", vf=lambda v: f"{to_fixed(v, 2)}×"),
             "receipts": bars_spec(rows_r, "ASNs received per day", max([r["vals"][0] for r in rows_r] + [10]) * 1.15,
                                   _grid(max([r["vals"][0] for r in rows_r] + [10])), fmt, names=["ASNs received"]),
             "zones": bars_spec(rows_z, "Share of received lines going to SEQ / HBS zones", 100, [0, 25, 50, 75, 100], lambda g: f"{g}%",
                                cfg["zone"], f"MGR-03 limit {js_num(cfg['zone'])}%", names=["SEQ / HBS share"], ref_name="the limit", pct=True),
             "mix": f"Received lines in the range by zone: {mix}."}

    # ---- c. Is the workload above what 20 people can handle?
    av = week_average(D, f)
    lim = cfg["load"] * av
    rows_c, over_c = [], []
    for d in days:
        i_n, o_n = workload(D, f, d, t)
        v = i_n + o_n
        r = v / av if av else 0
        need = math.ceil(v / (av / STAFF) - 1e-9) if av else 0
        hi = not part(d) and v > lim
        if hi:
            over_c.append((d, r))
        rows_c.append({"label": dn(d), "sub": "partial" if part(d) else f"≈ {need} people", "vals": [v], "faint": part(d), "pick": f"wl|{d}",
                       **({"cmp": [None]} if part(d) else {}),
                       "colors": ["var(--due)" if hi else "var(--bar)"], "valLabels": [f"{ratio_text(r)}×"], "day": d,
                       "tips": [f"{fmt(v)} lines ({fmt(i_n)} in + {fmt(o_n)} out), {ratio_text(r)}× the weekday average, ≈ {need} people for {STAFF}"
                                + (" · partial" if part(d) else "")]})
    full = [(x["day"], x["vals"][0]) for x in rows_c if not x["faint"]]
    busy = max(full, key=lambda x: x[1]) if full else None
    ans_c = (f"Above the {js_num(cfg['load'])}× limit on {len(over_c)} of {len(full)} days"
             + (f"; busiest {day_n(busy[0])} at {ratio_text(busy[1] / av)}× the weekday average (≈ {math.ceil(busy[1] / (av / STAFF) - 1e-9)} people for {STAFF})" if busy and av else "")
             + ".")
    sec_c = {"q": f"Is the workload above what {STAFF} people can handle?", "answer": ans_c,
             "chart": bars_spec(rows_c, "Inbound + outbound lines per day", max([x["vals"][0] for x in rows_c] + [lim]) * 1.15,
                                _grid(max([x["vals"][0] for x in rows_c] + [lim])), fmt, lim,
                                f"MGR-04 limit: {js_num(cfg['load'])}× the weekday average ({fmt(js_round(av))} lines)",
                                names=["Inbound + outbound lines"], ref_name="the limit"),
             "busy": day_n(busy[0]) if busy else None,
             "basis": f"Weekday average {fmt(js_round(av))} lines a day = {STAFF} people, so one person ≈ {fmt(js_round(av / STAFF))} lines (the What-if basis)."}

    # ---- d. Can we trust the data?
    checks = [("DQ-01", "Planned date before order date", "early"), ("DQ-06", "Identical outbound rows", "identical"),
              ("DQ-07", "Inbound rows with no dock time", "no_dock"), ("DQ-07", "Inbound rows with no putaway zone", "no_zone"),
              ("DQ-07", "Placeholder carton size", "placeholder"), ("DQ-07", "Carton IDs shared by more than one order", "shared")]
    per = {}
    no_plan = ~D.o_has_plan & _flow_o(D, f["flow"]) & (D.o_created <= t)
    for d in days:
        lo_t, hi_t = d * 1440, min((d + 1) * 1440, t + 1)
        cnt = {"DQ-02 · No planned date": int((no_plan & (D.o_created // 1440 == d)).sum())}
        for rid, lab, k in checks:
            arr = D.dq_t.get(k)
            if arr is not None:
                cnt[f"{rid} · {lab}"] = int(np.searchsorted(arr, hi_t, side="left") - np.searchsorted(arr, lo_t, side="left"))
        per[d] = cnt
    totals: dict[str, int] = {}
    for c in per.values():
        for k, v in c.items():
            totals[k] = totals.get(k, 0) + v
    n_all = sum(totals.values())
    big = max(totals.items(), key=lambda kv: kv[1]) if totals else None
    rows_d = [{"label": dn(d), "sub": "partial" if part(d) else "", "vals": [sum(per[d].values())], "faint": part(d), "pick": f"dq|{d}",
               "colors": ["var(--bar)"], "valLabels": [fmt(sum(per[d].values()))],
               "tips": ["; ".join(f"{k} {fmt(v)}" for k, v in per[d].items() if v) or "none"]} for d in days]
    npl = totals.get("DQ-02 · No planned date", 0)
    ans_d = (f"{fmt(n_all)} records flagged in this range" + (f"; the largest check is {big[0].split(' · ')[1].lower()} ({fmt(big[1])})" if big and big[1] else "")
             + f". {fmt(npl)} order{'s have' if npl != 1 else ' has'} no planned date and {'are' if npl != 1 else 'is'} left out of on-time.")
    sec_d = {"q": "Can we trust the data?", "answer": ans_d,
             "chart": bars_spec(rows_d, "Records flagged by the data checks, per day", max([x["vals"][0] for x in rows_d] + [10]) * 1.15,
                                _grid(max([x["vals"][0] for x in rows_d] + [10])), fmt, names=["Records flagged"]),
             "table": [{"check": k, "n": fmt(v)} for k, v in sorted(totals.items(), key=lambda kv: -kv[1]) if v]}

    cards = insight_cards(ctx, snap, f, done_days, flag, elig, all_late, zone_hi, over_c, av)
    return {
        "purpose": "Look back over the week, find what keeps going wrong and why, and decide what to change.",
        "filters": {"from": f["from"], "to": f["to"], "wk": f["wk"], "flow": f["flow"], "fwd": f["fwd"], "ctry": f["ctry"], "late": f["late"],
                    "days": [[d, day_label(d), day_n(d)] for d in range(FIRST, LAST + 1)], "today": day,
                    "shown": (f"{day_n(days[0])} – {day_n(days[-1])}" if days else "no days") + (" · today so far is partial" if days and days[-1] >= day else "")
                             + (" · later days are hidden until the replay reaches them" if f["to"] > day else ""),
                    "flows": [[k, v] for k, v in FLOWS.items()], "lates": [[k, v[0]] for k, v in LATE_DEFS.items()],
                    "fwds": [[k, D.fwds[k]] for k, _ in sorted(Counter(int(x) for x in D.o_fwd).items(), key=lambda kv: -kv[1])],
                    "ctrys": [[k, D.countries[k]] for k, _ in sorted(Counter(int(x) for x in D.o_country).items(), key=lambda kv: -kv[1])],
                    "note": "Forwarder and country apply to the outbound parts only."},
        "sections": [sec_a, sec_b, sec_c, sec_d], "cards": cards, "canAct": can, "isMgr": ctx.role == "mgr" and ctx.can_act(),
        "drill": drill(ctx, snap, f, str(p.get("trSel") or "")),
        "projQuality": proj_quality(), "stages": stage_view(D, t),
    }


def proj_quality() -> dict:
    """UX fix 14d / 14i: how good are our projections? Every projection the screens make, made at 09:00, 12:00 and 15:00
    on every day, against what happened, two ways: leave-one-day-out (the app's method) and rolling origin."""
    from ..forecast import MEASURES, backtest
    NAME = {"proj": "Our projection", "usual": "Usual for this hour", "now": "Same as now"}
    loo, roll = backtest(False), backtest(True)
    f = lambda k, v: "–" if v is None else (f"{to_fixed(v, 1)} pts" if MEASURES[k][3] == "%" else fmt(js_round(v)))
    pc = lambda v: "–" if v is None else f"{to_fixed(100 * v, 0)}%"
    at = lambda m: "midnight" if m == 1440 else f"{m // 60:02d}:00"
    cell = lambda r: ({"n": r["n"], "proj": f(r["key"], r["mae"]), "usual": f(r["key"], r["maeUsual"]), "now": f(r["key"], r["maeNow"]),
                       "method": NAME[r["chosen"]], "chosenErr": f(r["key"], r["maeChosen"]), "coverage": pc(r["coverage"]),
                       "low": r["coverage"] is not None and r["coverage"] < 0.6} if r["n"] else {"n": 0})
    rows = [{"key": a["key"], "where": a["where"], "from": at(a["origin"]), "to": at(a["target"]), "loo": cell(a), "roll": cell(b)}
            for a, b in zip(loo, roll)]
    # the plain line: the projection that gains most on the usual level (leave-one-day-out, where our projection is used)
    gain: dict[str, list] = {}
    for r in loo:
        if r["n"] and r["chosen"] == "proj":
            gain.setdefault(r["key"], []).append(r)
    key = max(gain, key=lambda k: sum(1 - r["mae"] / r["maeUsual"] for r in gain[k]) / len(gain[k]))
    g = gain[key]
    m_ = lambda xs: sum(xs) / len(xs)
    unit = {"orders": "orders", "deliveries": "deliveries", "records": "records", "lines": "lines", "%": "points"}[MEASURES[key][3]]
    cov_all = [r for r in loo if r["n"] and r["coverage"] is not None]
    cover = sum(r["coverage"] * r["n"] for r in cov_all) / sum(r["n"] for r in cov_all)
    return {"rows": rows,
            "answer": (f"Best projection: {g[0]['where'].split(': ', 1)[-1].replace(' (OUT-03 card)', '')}: off by about "
                       f"{f(key, m_([r['mae'] for r in g]))} {unit if unit != 'points' else ''} on average, against "
                       f"{f(key, m_([r['maeUsual'] for r in g]))} for the usual level; inside its range "
                       f"{to_fixed(100 * m_([r['coverage'] for r in g]), 0)}% of the time. Across all projections the actual landed "
                       f"inside the range {to_fixed(100 * cover, 0)}% of the time (target 80%).").replace("  ", " "),
            "note": "Error = average distance between what was shown at that hour and what happened. Each screen uses the method with "
                    "the lowest leave-one-day-out error for that measure and hour (within 10% counts as a tie, and a tie keeps our "
                    "projection) and says which in words. Range = value ± the error that 8 in 10 past guesses stayed within; "
                    "coverage is re-scored without the day being checked, and under 60% the screen says “low confidence”. "
                    "Leave-one-day-out treats the other days of the week as the history a live twin would have from earlier weeks "
                    "(WA-25); rolling origin uses only earlier days, so it has less history (and only 2–4 days to check coverage) "
                    "but no future data."}


def _grid(top: float) -> list:
    step = next((g for g in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000) if top / g <= 5), 20000)
    return list(range(0, int(top) + 1, step))


def _end_of(d: int, t: int) -> int:
    return min((d + 1) * 1440 - 1, t)


def insight_cards(ctx: Ctx, snap: Snap, f: dict, done_days, flag, elig, all_late, zone_hi, over_c, av) -> list[dict]:
    """One card per manager rule that fires in the filtered period, plus OUT-04 / OUT-05 patterns on 2+ days.
    Each: a finding with numbers, a small chart, the rule and its limit, one action. Patterns only, never causes."""
    D, cfg, t, day = ctx.D, ctx.cfg, snap.t, snap.day
    days, out = f["days"], []
    tgt = cfg["ontime"]
    defl = "" if f["late"] == "A" else f" (late = definition {f['late']})"
    miss = [x for x in done_days if x[1] < tgt]
    if miss:
        w = min(miss, key=lambda x: x[1])
        out.append({"rule": "MGR-01", "limit": f"Target {js_num(tgt)}% on time", "limitKey": "ontime",
                    "finding": f"On time missed the {js_num(tgt)}% target on {len(miss)} of {len(done_days)} weekdays{defl}: "
                               + ", ".join(f"{day_n(d)} {to_fixed(v, 1)}%" for d, v, _, _ in sorted(miss, key=lambda x: x[1])) + ".",
                    "chart": _mini([(day_n(d).split()[0], v, f"{to_fixed(v, 0)}%", v < tgt) for d, v, _, _ in done_days], tgt, "%"),
                    "action": {"kind": "task", "lab": "Create task", "title": f"Review pickup windows for the days under {js_num(tgt)}% on time ({day_n(w[0])} lowest)",
                               "assign": ["mgr", "out"]}})
    if flag:
        top = flag[0]
        flate = sum(r[1] for _, r in flag)
        od = Counter(int(D.o_fwd[i]) for i in snap.past)
        n_od = od.get(top[0], 0)
        out.append({"rule": "MGR-02", "limit": f"{js_num(cfg['fwdLate'])}%+ late, {js_num(cfg['fwdMin'])}+ orders", "limitKey": "fwdLate",
                    "finding": f"{len(flag)} of {len(elig)} forwarders hold {to_fixed(pct(flate, all_late), 0)}% of late orders{defl}. "
                               f"Biggest: {D.fwds[top[0]]} ({fmt(top[1][1])} of {fmt(top[1][0])} late"
                               + (f"; {fmt(n_od)} overdue at {when(t)})." if n_od else ")."),
                    "chart": _mini([(D.fwds[k].replace("FORWARDER ", ""), 100 * r[1] / r[0], f"{to_fixed(pct(r[1], r[0]), 0)}%", True) for k, r in flag[:8]],
                                   cfg["fwdLate"], "%"),
                    "action": {"kind": "task", "lab": "Create task", "title": f"Set up a weekly review with {D.fwds[top[0]]}", "assign": ["mgr", "transport"]}})
    if zone_hi:
        w = max(zone_hi, key=lambda x: x[1])
        out.append({"rule": "MGR-03", "limit": f"SEQ / HBS share above {js_num(cfg['zone'])}% of received lines", "limitKey": "zone",
                    "finding": f"SEQ / HBS share was above {js_num(cfg['zone'])}% on {len(zone_hi)} day{'s' if len(zone_hi) != 1 else ''}; "
                               f"highest {day_n(w[0])} at {to_fixed(w[1], 1)}% ({fmt(w[2])} of {fmt(w[3])} lines).",
                    "chart": _mini([(day_n(d).split()[0], sh, f"{to_fixed(sh, 0)}%", True) for d, sh, _, _ in zone_hi], cfg["zone"], "%"),
                    "action": {"kind": "limit", "lab": "Change limit", "title": f"Check SEQ / HBS space after {day_n(w[0])}", "assign": ["mgr", "in"]}})
    if over_c:
        w = max(over_c, key=lambda x: x[1])
        out.append({"rule": "MGR-04", "limit": f"{js_num(cfg['load'])}× the weekday average workload", "limitKey": "load",
                    "finding": f"Workload was above {js_num(cfg['load'])}× the weekday average on {len(over_c)} day{'s' if len(over_c) != 1 else ''}; "
                               f"highest {day_n(w[0])} at {ratio_text(w[1])}× ({fmt(js_round(w[1] * av))} lines, ≈ {math.ceil(w[1] * STAFF - 1e-9)} people for {STAFF}).",
                    "chart": _mini([(day_n(d).split()[0], r, f"{ratio_text(r)}×", True) for d, r in over_c], cfg["load"], "×"),
                    "action": {"kind": "whatif", "lab": "Open What-if", "day": day_n(w[0])}})
    # OUT-04 / OUT-05: groups over the overdue limit at the end of 2 or more days
    om = order_mask(D, f)
    for rid, lim_key, key, names, unit in (("OUT-04", "fwd", D.o_fwd, D.fwds, "forwarder"), ("OUT-05", "ctry", D.o_country, D.countries, "country")):
        lim = cfg[lim_key]
        hits: dict[int, list[tuple[int, int]]] = {}
        for d in days:
            c = Counter(int(key[i]) for i in snapshot(_end_of(d, t)).past if om[i])
            for k, n in c.items():
                if n >= lim:
                    hits.setdefault(k, []).append((d, n))
        rep = sorted([(k, v) for k, v in hits.items() if len(v) >= 2], key=lambda kv: (-len(kv[1]), -max(n for _, n in kv[1])))
        if rep:
            k, v = rep[0]
            dmax, nmax = max(v, key=lambda x: x[1])
            out.append({"rule": rid, "limit": f"{js_num(lim)}+ overdue orders per {unit}", "limitKey": lim_key,
                        "finding": f"{len(rep)} {unit if len(rep) == 1 else ('countries' if unit == 'country' else 'forwarders')} had {js_num(lim)}+ overdue orders at the end of 2 or more days. "
                                   f"Most often: {names[k]} on {len(v)} of {len(days)} days (most {fmt(nmax)}, {day_n(dmax)}).",
                        "chart": _mini([(day_n(d).split()[0], n, fmt(n), True) for d, n in v], lim, ""),
                        "action": {"kind": "task", "lab": "Create task",
                                   "title": f"Call {names[k]} about overdue orders that repeat" if rid == "OUT-04" else f"Put {names[k]} first in the plan while overdue orders repeat",
                                   "assign": ["transport"] if rid == "OUT-04" else ["plan"]}})
    return out


def drill(ctx: Ctx, snap: Snap, f: dict, sel: str) -> dict | None:
    """The orders or deliveries behind a clicked bar (trSel = "kind|value")."""
    if "|" not in sel:
        return None
    D, t = ctx.D, snap.t
    kind, v = sel.split("|", 1)
    try:
        v = int(v)
    except ValueError:
        return None
    om = order_mask(D, f)
    if kind in ("dl", "fw", "ct"):
        if kind == "dl":
            ds, title = [v], f"Late orders planned {day_label(v)}"
            m = om & (D.o_planned == v)
        else:
            ds = [d for d in f["days"] if d < snap.day]
            m = om & np.isin(D.o_planned, ds) & (D.o_hand <= t) & ((D.o_fwd if kind == "fw" else D.o_country) == v)
            title = f"Late orders · {(D.fwds if kind == 'fw' else D.countries)[v]}"
        thr = np.array([LATE_DEFS[f["late"]][1](int(d)) if d >= 0 else 0 for d in D.o_planned])
        ids = [int(i) for i in np.flatnonzero(m & (((D.o_hand <= t) & (D.o_hand > thr)) | ((D.o_hand > t) & (thr < t))))]
        return {"kind": "orders", "title": title, "n": len(ids), "table": order_table(ctx, ids, t)}
    if kind == "wl":
        ids = [int(i) for i in np.flatnonzero(_flow_o(D, f["flow"]) & (D.o_hand // 1440 == v) & (D.o_hand <= t))]
        return {"kind": "orders", "title": f"Orders handed over {day_label(v)}", "n": len(ids), "table": order_table(ctx, ids, t)}
    if kind == "dq":
        ids = [int(i) for i in np.flatnonzero(~D.o_has_plan & _flow_o(D, f["flow"]) & (D.o_created // 1440 == v) & (D.o_created <= t))]
        return {"kind": "orders", "title": f"Orders created {day_label(v)} with no planned date (DQ-02)", "n": len(ids),
                "table": order_table(ctx, ids, t), "more": "The other checks count rows, not orders: open Data checks for them."}
    am = _flow_a(D, f["flow"]) & D.a_has_gr & (D.a_gr <= t)
    if kind == "ty":
        wait = D.a_gr - D.a_dock
        m = am & np.isin(D.a_gr // 1440, f["days"]) & (D.a_type == v) & D.a_has_dock & (wait > D.a_usual_min) & (wait <= DQ_WAIT)
        title = f"{D.types[v]} deliveries that waited longer than usual"
    elif kind == "rc":
        m, title = am & (D.a_gr // 1440 == v), f"Deliveries received {day_label(v)}"
    elif kind == "zn":
        m, title = am & (D.a_gr // 1440 == v) & (D.a_line_seq > 0), f"Deliveries received {day_label(v)} with lines to SEQ / HBS"
    else:
        return None
    ids = sorted((int(i) for i in np.flatnonzero(m)), key=lambda i: -int(D.a_gr[i]))
    rows = [{"i": i, "asn": D.asns[i][0], "type": D.types[D.a_type[i]], "docked": when(int(D.a_dock[i])) if D.a_has_dock[i] else "—",
             "received": when(int(D.a_gr[i])), "wait": hrs(int(D.a_gr[i] - D.a_dock[i])) + " h" if D.a_has_dock[i] else "—",
             "lines": int(D.a_line_n[i]), "seq": int(D.a_line_seq[i])} for i in ids[:60]]
    return {"kind": "asns", "title": title, "n": len(ids), "rows": rows,
            "more": f"Showing 60 of {fmt(len(ids))}, latest first." if len(ids) > 60 else None}
