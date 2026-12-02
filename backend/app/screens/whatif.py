"""Screen: Staffing what-if (view id "whatif").
If volume changes by X%, how many people are needed each day and what does
the extra manpower cost?
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

import numpy as np

from ..dataset import NULL, get_dataset
from ..engine import Ctx, Snap
from ..fmt import day_n, fmt, js_round, pct, to_fixed
from .common import bars_spec


WI_DAYS = ["2026-08-17", "2026-08-18", "2026-08-19", "2026-08-20", "2026-08-21", "2026-08-22", "2026-08-23"]

STAFF = 20            # people on shift per day today
PROD_BAND = 0.10      # people working 10% faster or slower, for the range in Details
WI_MIN, WI_MAX = -30, 60
DEFAULT_DAY_RATE = 92      # S$ per extra person-day; fallback only, the live value comes from Settings ("dayRate")
PROD_DAYS = {5: "weekdays (Mon–Fri)", 7: "all 7 days (Mon–Sun)"}   # Settings "prodDays": which days set lines per person


def money(v: float) -> str:
    return f"S${js_round(v):,}"


def _need(lines: float, prod: float) -> int:
    """People needed. 1e-9 stops float noise (20.0000001) rounding up to 21."""
    return math.ceil(lines / prod - 1e-9)


def day_lines(D, day: str) -> int:
    """Inbound + outbound lines on one day ("2026-08-18")."""
    return D.in_lines_day.get(day, 0) + D.out_lines_day.get(day, 0)


def lines_per_person(D, cfg: dict | None) -> tuple[float, int]:
    """Lines one person handles a day: this week's average lines a day ÷ today's STAFF, on weekdays (default) or all 7
    days (Settings "Base productivity on"). Shared by the What-if and the manager Dashboard's "People needed today".
    Returns (lines per person, days used)."""
    days = 7 if (cfg or {}).get("prodDays", 5) == 7 else 5
    return sum(day_lines(D, d) for d in WI_DAYS[:days]) / days / STAFF, days


def parse_wi(raw, prev: int = 0) -> int:
    """The volume change as typed, dragged or clicked: '-20', '−20', '+20', '20%' or 20. Clamped to -30…+60.
    Text that holds no number keeps the previous value. Every control goes through here, so all give the same answer."""
    if isinstance(raw, (int, float)):
        v = float(raw)
    else:
        m = re.fullmatch(r"\s*([+-]?)\s*(\d+(?:\.\d*)?|\.\d+)\s*%?\s*", str(raw).replace("\u2212", "-").replace("\u2013", "-"))
        if not m:
            return max(WI_MIN, min(WI_MAX, int(prev)))
        v = float(m.group(2)) * (-1 if m.group(1) == "-" else 1)
    return max(WI_MIN, min(WI_MAX, js_round(v)))


def whatif(ctx: Ctx, wi) -> dict:
    """UX fix 7 (redesign): one sentence that holds the control, a chart of people needed at 0% and with the change,
    and the busiest day's sum. Every number on the page comes from this one call for one parsed value of wi."""
    D = ctx.D
    wi = parse_wi(wi)
    x = wi / 100
    cfg = getattr(ctx, "cfg", {}) or {}
    rate = float(cfg.get("dayRate", DEFAULT_DAY_RATE))

    load = [day_lines(D, d) for d in WI_DAYS]
    load_x = [v * (1 + x) for v in load]
    # Lines per person: average lines a day ÷ today's people. On weekdays by default, so 0% = today's 20 on a typical weekday.
    prod, days_base = lines_per_person(D, cfg)
    need0 = [_need(v, prod) for v in load]
    need = [_need(v, prod) for v in load_x]
    wk0 = sum(load[:5]) / 5
    wk = wk0 * (1 + x)
    nw = _need(wk, prod)
    peak = max(range(5), key=lambda k: need[k] * 1e7 + load_x[k])     # busiest weekday after the change
    labs = [day_n(int(d[8:]) - 1) for d in WI_DAYS]
    pk = labs[peak].split()[0]                                         # "Tue", for the sentence and the sum

    def gap(n: int) -> str:
        return "even" if n == STAFF else f"short {n - STAFF}" if n > STAFF else f"spare {STAFF - n}"

    more = "the same as" if nw == STAFF else f"{abs(nw - STAFF)} {'more' if nw > STAFF else 'fewer'} than"
    pct = f"+{wi}" if wi > 0 else str(wi)
    rows, table = [], []
    for k in range(7):
        wkend = k > 4
        solid = ("color-mix(in srgb, var(--muted) 45%, transparent)" if wkend
                 else "var(--due)" if need[k] > STAFF else "var(--bar)")
        faint = f"color-mix(in srgb, var(--bar) {12 if wkend else 28}%, transparent)"
        rows.append({"label": labs[k], "vals": [need0[k], need[k]], "colors": [faint, solid],
                     "tips": [f"At today’s volume: {need0[k]} people", f"At {pct}%: {need[k]} people ({gap(need[k])})"],
                     "valLabels": ["", str(need[k])], "sub": "" if wkend else gap(need[k])})
        table.append({"day": labs[k], "weekend": wkend, "lines": fmt(load[k]), "linesX": fmt(js_round(load_x[k])),
                      "people0": need0[k], "people": need[k], "gap": gap(need[k]), "over": need[k] > STAFF})

    lo, hi = _need(wk, prod * (1 + PROD_BAND)), _need(wk, prod * (1 - PROD_BAND))
    extra = max(0, nw - STAFF) * rate
    return {
        "wi": wi, "pct": pct,
        # the sentence around the % box: before + [box] + after
        "before": "If volume goes", "after": f"%, you need {nw} people on a typical weekday: {more} today’s {STAFF}. "
                                             f"Busiest day: {pk}, {need[peak]}.",
        "answer": f"If volume goes {pct}%, you need {nw} people on a typical weekday: {more} today’s {STAFF}. "
                  f"Busiest day: {pk}, {need[peak]}.",
        "staff": STAFF,
        "typical": {"n": nw, "range": f"{lo}–{hi}"},
        "busiest": {"day": pk, "n": need[peak]},
        "sum": f"{pk}: {fmt(js_round(load_x[peak]))} lines ÷ {fmt(js_round(prod))} per person = {need[peak]} people",
        "speed": f"If people work 10% faster / slower: {lo}–{hi} people on a typical weekday",
        "cost": (f"≈ {money(extra)} extra a day at {money(rate)} per person-day (assumption)" if extra
                 else f"No extra cost a day: no more than today’s {STAFF} people needed (at {money(rate)} per person-day, assumption)"),
        "prodText": f"{fmt(js_round(prod))} lines per person a day: this week’s average on {PROD_DAYS[days_base]} ÷ {STAFF} people",
        "prodDays": days_base,
        "legend": {"base": "Today’s volume", "now": f"At {pct}%", "ref": f"Today’s {STAFF} people"},
        "chart": bars_spec(rows, f"People needed each day at today’s volume and at {pct}%; dashed line: today’s {STAFF} people",
                           max([45] + need + need0) * 1.1, [0, 10, 20, 30, 40], str, STAFF, f"Today’s {STAFF} people",
                           names=["At today’s volume", f"At {pct}%"], ref_name=f"today’s {STAFF}") | {"above": True},
        "table": table,
        "linesHead": f"Lines at {pct}%",
        "peopleHead": f"People at {pct}%",
    }


# I8: earlier-handover what-if (review notebook §9). Looks back at the whole week; not a forecast.
HO_HOURS = [*range(0, 25), 30, 36, 42, 48, 60, 72]      # the slider's steps
HO_BARS = [0, 4, 8, 12, 16, 24, 36, 48, 72]             # the steps shown in the chart
HO_D0, HO_D1 = 16, 22                                   # planned Mon 17 - Sun 23 Aug


def handover_cohort(D) -> dict:
    """Orders planned this week that have a handover time. bound = the later of created and fully packed: an order is
    never moved before it. Without a ready time, or handed over before its bound, the order stays as it happened."""
    sel = np.flatnonzero((D.o_planned >= HO_D0) & (D.o_planned <= HO_D1) & (D.o_hand != NULL))
    hand, bound = D.o_hand[sel], np.maximum(D.o_created[sel], D.o_ready[sel])
    ok = D.o_has_ready[sel] & (D.o_created[sel] != NULL) & (hand >= bound)
    return {"hand": hand, "bound": bound, "ok": ok, "planned": D.o_planned[sel], "dn": D.o_dn[sel]}


def handover_shift(c: dict, mode: str, hours: int) -> np.ndarray:
    """Handover time (minutes) under the scenario; never before the bound and never later than it really was.
    mode "earlier": actual − hours. mode "within": at most `hours` after the order was ready."""
    want = c["hand"] - hours * 60 if mode == "earlier" else c["bound"] + hours * 60
    return np.where(c["ok"], np.minimum(np.maximum(want, c["bound"]), c["hand"]), c["hand"])


def handover_whatif(D) -> dict | None:
    """Every step of both modes at once, so the slider needs no further request."""
    c = handover_cohort(D)
    n = len(c["hand"])
    if not n:
        return None
    is_late = lambda h: h // 1440 > c["planned"]        # handed over on a later calendar day than planned
    late0 = is_late(c["hand"])
    n0 = int(late0.sum())
    share = lambda k: f"{to_fixed(pct(k, n), 1)}%"
    dns = [int(d) for d in np.unique(c["dn"])]

    def step(mode: str, x: int) -> dict:
        h = handover_shift(c, mode, x)
        late = is_late(h)
        k = int(late.sum())
        how = f"handed over {x} h earlier" if mode == "earlier" else f"handed over within {x} h of being ready" if x else "handed over as soon as it was ready"
        if n0 == 0:
            answer = "No order was late this week, so there is nothing to fix."
        elif k == n0:
            answer = f"{'No change' if mode == 'earlier' and x == 0 else f'If every order had been {how}, no late order would have been on time'}: {fmt(n0)} of {fmt(n)} orders stay late ({share(n0)})."
        else:
            answer = f"If every order had been {how}, {fmt(n0 - k)} of {fmt(n0)} late orders would have been on time: late share {share(n0)} → {share(k)}."
        return {"h": x, "hText": f"{x} h", "answer": answer, "late": fmt(k), "fixed": fmt(n0 - k), "share": share(k),
                "moved": fmt(int((h < c["hand"]).sum())),
                "dn": [{"name": D.dns[d], "orders": fmt(int((c["dn"] == d).sum())), "late0": fmt(int((late0 & (c["dn"] == d)).sum())),
                        "late": fmt(int((late & (c["dn"] == d)).sum()))} for d in dns], "n": k}

    top = max(n0, 1) * 1.15
    gap = next((g for g in (1, 5, 10, 50, 100, 500, 1000, 5000) if top / g <= 6), 10000)

    def view(mode: str, label: str, slider: str, start: int, names: str) -> dict:
        steps = [step(mode, x) for x in HO_HOURS]
        rows = [{"label": s["hText"], "h": s["h"], "vals": [s["n"]], "colors": ["var(--bar)"], "tips": [f"{s['late']} late orders ({s['share']})"],
                 "valLabels": [s["late"]]} for s in steps if s["h"] in HO_BARS]
        return {"key": mode, "label": label, "slider": slider, "start": HO_HOURS.index(start), "steps": steps,
                "chart": bars_spec(rows, f"Late orders by {names}; dashed line: what happened", top, list(range(0, int(top) + 1, gap)), fmt,
                                   n0, f"What happened: {fmt(n0)} late", names=["Late orders"], ref_name="what happened") | {"above": True}}

    facts = []
    if n0:
        # whole minutes past the end of the planned day, plus one to be back inside it
        over = (c["hand"] - (c["planned"] + 1) * 1440 + 1)[late0]
        stuck = int((late0 & c["ok"] & is_late(c["bound"])).sum())
        held = int((late0 & ~c["ok"]).sum())
        facts = [f"The smallest move that puts a late order on time is {to_fixed(int(over.min()) / 60, 1)} h; half of the late orders need {to_fixed(float(np.median(over)) / 60, 1)} h or more. "
                 "Late means a later calendar day, so a move only counts once it crosses midnight.",
                 f"{fmt(n0 - stuck - held)} of {fmt(n0)} late orders were ready before their planned day ended. {fmt(stuck)} became ready too late: no earlier handover can put them on time."]
        if held:
            facts.append(f"{fmt(held)} late orders have no usable ready time and stay as they happened.")
    return {"n": fmt(n), "late0": fmt(n0), "share0": share(n0), "facts": facts,
            "modes": [view("earlier", "Hours earlier", "Hours earlier than it really happened", 12, "hours handed over earlier"),
                      view("within", "Within hours of ready", "Most hours allowed between ready and handover", 24, "hours allowed after ready")]}


@lru_cache(maxsize=1)
def _handover_cached() -> dict | None:
    return handover_whatif(get_dataset())   # the week never changes, so it is worked out once


def v_whatif(ctx: Ctx, snap: Snap, p: dict) -> dict:
    return whatif(ctx, p.get("wi", 0)) | {"handover": _handover_cached()}
