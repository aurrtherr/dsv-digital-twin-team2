"""One forecast engine (UX fix 14a). Every projection in the app comes from here.

Method (WA-25): the other days of the week stand in for the history a live twin would have from earlier weeks.
  0. Within the day only: projections stop at midnight (one week gives no evidence for other days).
  1. History = the OTHER days of the same kind (weekdays for a weekday, weekend days for a weekend day); the projected
     day itself is always left out, so a projection never reads its own outcome.
  2. Baseline = the usual value at the target time on those days.
  3. Scaled by how today is running so far:
       counts ("ratio"): usual at the target time × (today now ÷ usual now)
       shares ("diff"):  today now + (usual at the target time − usual now)
  4. Range = 10th to 90th percentile of the same calculation done day by day.
Each projection returns value, low, high, the days used and a one-sentence method. Wording: "projected", "usual";
never "will".
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Callable

import numpy as np

from .i18n import DayS, Fix, Hm, M, Msg
from .dataset import NULL, T1, get_dataset
from .engine import DQ_WAIT, WEEK, snapshot
from .fmt import day_n, fmt, hhmm, to_fixed
from .forecast_table import lookup as _table_lookup   # I51: pre-computed answers. After changing this file run: python -m app.forecast_table

WEEKEND = [21, 22]                       # Sat 22, Sun 23 Aug
WEEKDAYS = list(WEEK)                    # Mon 17 – Fri 21 (Mon 24 is the last, partial day of the extract)
ALL_DAYS = list(range(16, 24))           # Mon 17 – Mon 24: the days a projection can be scored on


def history_days(day: int, only_before: bool = False, excl: tuple = ()) -> list[int]:
    """The other days of the same kind. only_before: rolling origin (days before `day` only), used by the backtest.
    excl: further days to leave out (the live projected day, when other days are scored for it)."""
    pool = WEEKEND if day in WEEKEND else WEEKDAYS
    return [d for d in pool if d != day and d not in excl and (d < day if only_before else True)]


# ---------------------------------------------------------------- the measures we project
def _usual_min(i: int) -> float:
    return float(get_dataset().a_usual_min[i])


def _ontime_share(s) -> float | None:
    """Orders planned for this day: share already handed over (of those created so far). At midnight = on time."""
    D = get_dataset()
    m = D.o_has_plan & (D.o_planned == s.day) & (D.o_created <= s.t)
    n = int(m.sum())
    return 100 * int((m & (D.o_hand <= s.t)).sum()) / n if n else None


def _within_usual(s) -> float | None:
    """Deliveries received today: share received within their usual time."""
    D = get_dataset()
    m = D.a_has_dock & D.a_has_gr & (D.a_gr // 1440 == s.day) & (D.a_gr <= s.t) & (D.a_gr - D.a_dock <= DQ_WAIT)
    n = int(m.sum())
    return 100 * int((m & (D.a_gr - D.a_dock <= D.a_usual_min)).sum()) / n if n else None


def _lines_today(s) -> float:
    D = get_dataset()
    a = D.a_has_gr & (D.a_gr // 1440 == s.day) & (D.a_gr <= s.t)
    o = (D.o_hand != NULL) & (D.o_hand // 1440 == s.day) & (D.o_hand <= s.t)
    return float(D.a_lines[a].sum() + D.o_lines[o].sum())


def _issues(s) -> float:
    D = get_dataset()
    early = sum(1 for i in s.open if D.o_has_plan[i] and D.o_planned[i] < int(D.o_created[i]) // 1440)
    stuck = sum(1 for i in s.dock if s.t - D.a_dock[i] > DQ_WAIT)
    return float(len(s.noPlan) + early + stuck)


# key: (label used on screen, value of a snapshot, mode, unit). Mode by what the measure is:
#   "ratio" = a stock that drains in proportion to what is left (orders due today still open): usual × today ÷ usual now
#   "diff"  = counts that build up or move through the day, and shares: today now + the usual change to the target time
MEASURES: dict[str, tuple[str, Callable, str, str]] = {
    "handed": (M("proj.m.handed", "orders handed over today"), lambda s: float(((get_dataset().o_hand > s.day * 1440) & (get_dataset().o_hand <= s.t)).sum()), "diff", "orders"),
    "past": (M("proj.m.past", "open orders past their planned day"), lambda s: float(len(s.past)), "diff", "orders"),
    "due": (M("proj.m.due", "orders planned for today still open"), lambda s: float(len(s.due)), "ratio", "orders"),
    "packed": (M("proj.m.packed", "share of today’s open orders packed"), lambda s: 100 * (len(s.due) - len(s.notPacked)) / len(s.due) if s.due else 100.0, "diff", "%"),
    "ontime": (M("proj.m.ontime", "share of today’s orders on time"), _ontime_share, "diff", "%"),
    "dock": (M("proj.m.dock", "deliveries at the dock"), lambda s: float(len(s.dock)), "diff", "deliveries"),
    "inusual": (M("proj.m.inusual", "share of today’s receipts within their usual time"), _within_usual, "diff", "%"),
    "issues": (M("proj.m.issues", "open data issues"), _issues, "diff", "records"),
    "lines": (M("proj.m.lines", "inbound + outbound lines today"), _lines_today, "diff", "lines"),
}


# Measures that count "today": at exactly midnight they are read at 23:59, the end of the day they describe
DAY_SCOPED = {"handed", "due", "packed", "ontime", "inusual", "lines"}


@lru_cache(maxsize=200_000)
def value_at(key: str, t: int) -> float | None:
    """The measure at time t (cached: the same hours are read by many screens and by the backtest)."""
    if key in DAY_SCOPED and t % 1440 == 0:
        t -= 1
    return MEASURES[key][1](snapshot(t))


def _pct(xs: list[float], q: float) -> float:
    return float(np.percentile(xs, q)) if xs else math.nan


def _fmt(key: str, v: float | None) -> str:
    if v is None:
        return "–"
    return f"{to_fixed(v, 0)}%" if MEASURES[key][3] == "%" else fmt(round(v))


def _at(day: int, T: int) -> str:
    return (M("proj.midnight", "midnight") if T == (day + 1) * 1440 else hhmm(T) if T // 1440 == day
            else M("proj.dayAt", f"{day_n(T // 1440)} {hhmm(T)}", d=DayS(T // 1440), at=Hm(T)))


@lru_cache(maxsize=400_000)
def _forecast(key: str, t: int, T: int, only_before: bool, excl: tuple = ()) -> dict:
    """Our projection (no choice of method yet): see the module docstring. excl = days its history must not use."""
    lab, _, mode, unit = MEASURES[key]
    day = t // 1440
    off_t, off_T = t - day * 1440, T - day * 1440
    now = value_at(key, t)
    at = _at(day, T)
    if T > (day + 1) * 1440:                     # within the day only: one week gives no evidence for other days
        return {"key": key, "t": t, "T": T, "done": False, "value": None, "low": None, "high": None, "days": [], "now": now,
                "usual": None, "at": at, "method": M("proj.stopMidnight", "Projections stop at midnight: one week of data gives no evidence for other days.")}
    if T <= t:                                   # the target time has passed: the result, not a projection
        return {"key": key, "t": t, "T": T, "done": True, "value": now, "low": now, "high": now, "days": [], "now": now,
                "usual": None, "at": at, "method": M("proj.resultAt", f"Result at {at}.", at=at)}
    days = [d for d in history_days(day, only_before, excl) if d * 1440 + off_T <= T1]
    pairs = [(value_at(key, d * 1440 + off_t), value_at(key, d * 1440 + off_T)) for d in days]
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    used = [d for d, (a, b) in zip(days, [(value_at(key, d * 1440 + off_t), value_at(key, d * 1440 + off_T)) for d in days]) if a is not None and b is not None]
    if now is None or not pairs:
        return {"key": key, "t": t, "T": T, "done": False, "value": None, "low": None, "high": None, "days": [], "now": now,
                "usual": None, "at": at, "method": M("proj.noOther", "No other day to compare with yet, so there is no projection.")}
    ua, ub = sum(a for a, _ in pairs) / len(pairs), sum(b for _, b in pairs) / len(pairs)
    kind = "weekend day" if day in WEEKEND else "weekday"
    n_txt = M("proj.otherWeekend" if day in WEEKEND else "proj.otherWeekday", f"{len(pairs)} other {kind}{'s' if len(pairs) != 1 else ''}",
              count=len(pairs), n=len(pairs))
    if key == "past":                             # UX fix 14g: a backlog model instead of scaling
        per, how = _backlog(t, T, used, only_before, excl, now)
        value = sum(per) / len(per)
        return {"key": key, "t": t, "T": T, "done": False, "value": value, "low": min(_pct(per, 10), value),
                "high": max(_pct(per, 90), value), "days": used, "now": now, "usual": ub, "usualNow": ua, "at": at, "method": how}
    if mode == "ratio" and ua > 0:
        k = now / ua
        per = [b * k for _, b in pairs]
        how = M("proj.ratio", f"Usual {lab} at {at} on {n_txt} ({_fmt(key, ub)}), scaled by how today is running so far "
                f"({_fmt(key, now)} now against a usual {_fmt(key, ua)} at this hour).",
                lab=lab, at=at, days=n_txt, ub=_fmt(key, ub), now=_fmt(key, now), ua=_fmt(key, ua))
    else:
        per = [now + (b - a) for a, b in pairs]
        how = M("proj.diff", f"Today so far ({_fmt(key, now)}) plus the usual change in {lab} from this hour to {at} "
                f"on {n_txt} ({'+' if ub - ua >= 0 else '−'}{_fmt(key, abs(ub - ua))}).",
                now=_fmt(key, now), lab=lab, at=at, days=n_txt, d=('+' if ub - ua >= 0 else '−') + _fmt(key, abs(ub - ua)))
    hi_cap = 100.0 if unit == "%" else math.inf
    per = [max(0.0, min(hi_cap, p)) for p in per]
    value = sum(per) / len(per)
    low, high = min(_pct(per, 10), value), max(_pct(per, 90), value)
    return {"key": key, "t": t, "T": T, "done": False, "value": value, "low": low, "high": high, "days": used, "now": now,
            "usual": ub, "usualNow": ua, "at": at, "method": M("proj.join2", how + " Range: 10th to 90th percentile of those days.",
                                                                a=how, b=M("proj.range10", " Range: 10th to 90th percentile of those days."))}


# ---------------------------------------------------------------- backlog model for "past planned day" (UX fix 14g)
def _backlog(t: int, T: int, days: list[int], only_before: bool, excl: tuple, now: float) -> tuple[list[float], str]:
    """Past planned day at T = the overdue orders now that usually do not clear by T (clearance rate from the other days
    at this hour) + at midnight, today's still-open orders weighted by their likely-late rate (similar orders on the
    other days; the general late rate of open orders at this hour when fewer than 20 are similar)."""
    D = get_dataset()
    day, off_t, off_T = t // 1440, t % 1440, T - (t // 1440) * 1440
    clear, late_all = [], []
    for d in days:
        td, tT = d * 1440 + off_t, d * 1440 + off_T
        od = (D.o_created <= td) & (D.o_hand > td) & D.o_has_plan & (D.o_planned < d)
        n = int(od.sum())
        if n:
            clear.append(int((od & (D.o_hand <= tT)).sum()) / n)
        du = (D.o_created <= td) & (D.o_hand > td) & D.o_has_plan & (D.o_planned == d)
        if int(du.sum()):
            late_all.append(int((du & (D.o_hand >= (d + 1) * 1440)).sum()) / int(du.sum()))
    joins, n_lookup = 0.0, 0
    if T >= (day + 1) * 1440:                       # today's open orders join the overdue list at midnight
        base = sum(late_all) / len(late_all) if late_all else 0.0
        hist = tuple(sorted(set(excl) | ({d for d in range(16, 24) if d >= day} if only_before else set())))
        for i in snapshot(t).due:
            lk = likely_late(i, t, hist)
            joins += lk["pct"] / 100 if lk else base
            n_lookup += 1 if lk else 0
    per = [max(0.0, now * (1 - c) + joins) for c in clear] or [now + joins]
    c_avg = sum(clear) / len(clear) if clear else 0.0
    mid = T >= (day + 1) * 1440
    how = M("proj.backlogMid" if mid else "proj.backlog",
            f"Backlog: {_fmt('past', now)} overdue now, of which usually {round(100 * c_avg)}% clear by {_at(day, T)} on the other days"
            + (f", plus today’s open orders weighted by how often similar orders were late (about {_fmt('past', joins)} join at midnight)"
               if mid else "") + ".", now=_fmt('past', now), pct=round(100 * c_avg), at=_at(day, T), joins=_fmt('past', joins))
    return per, how


# ---------------------------------------------------------------- the best method per measure and hour (UX fix 14e)
METHODS = ("proj", "usual", "now")
TIE = 1.10                     # within 10% of the best counts as a tie, and a tie keeps our projection


@lru_cache(maxsize=400_000)
def _day_err(key: str, off_t: int, off_T: int, d: int, excl: tuple) -> dict | None:
    """Scoring day d (leave-one-day-out): each method's value and its absolute error, with d's own history leaving out
    `excl` as well (the live projected day is never read)."""
    t, T = d * 1440 + off_t, d * 1440 + off_T
    if T > T1 or T <= t or d in excl:
        return None
    f = _forecast(key, t, T, False, excl)
    actual = value_at(key, T)
    if f["value"] is None or f["usual"] is None or actual is None:
        return None
    vals = {"proj": f["value"], "usual": f["usual"], "now": f["now"]}
    return {"actual": actual, "vals": vals, "err": {m: abs(v - actual) for m, v in vals.items()}}


def _scored(key: str, off_t: int, off_T: int, excl: tuple) -> dict:
    return {d: r for d in ALL_DAYS if d not in excl and (r := _day_err(key, off_t, off_T, d, excl))}


@lru_cache(maxsize=200_000)
def choose(key: str, off_t: int, off_T: int, excl: tuple = ()) -> dict:
    """Which method had the lowest leave-one-day-out error for this measure and hour (days in `excl` left out).
    Ties (within 10%) keep our projection, so screens do not flip between hours."""
    rows = _scored(key, off_t, off_T, excl)
    if not rows:
        return {"method": "proj", "mae": {}, "n": 0}
    mae = {m: sum(r["err"][m] for r in rows.values()) / len(rows) for m in METHODS}
    best = min(mae.values())
    m = "proj" if mae["proj"] <= TIE * best else min(("usual", "now"), key=lambda k: mae[k])
    return {"method": m, "mae": mae, "n": len(rows)}


# ---------------------------------------------------------------- honest ranges (UX fix 14f)
RANGE_Q = 80                   # range = value ± the 80th percentile of past absolute errors at this hour
LOW_CONF = 0.6                 # re-scored coverage under 6 in 10 → "low confidence"


def _halfwidth(key: str, off_t: int, off_T: int, excl: tuple, m: str) -> float | None:
    errs = [r["err"][m] for r in _scored(key, off_t, off_T, excl).values()]
    return _pct(errs, RANGE_Q) if errs else None


@lru_cache(maxsize=100_000)
def coverage(key: str, off_t: int, off_T: int, excl: tuple = ()) -> float | None:
    """Leave-one-day-out re-scoring of the range: each day is checked against a method and a range built only from the
    other days, so the range is never judged on the errors it was made from."""
    hit = n = 0
    for d, r in _scored(key, off_t, off_T, excl).items():
        ex = tuple(sorted(set(excl) | {d}))
        m = choose(key, off_t, off_T, ex)["method"]
        hw = _halfwidth(key, off_t, off_T, ex, m)
        if hw is None:
            continue
        n += 1
        hit += int(r["err"][m] <= hw)
    return hit / n if n else None


def _words(key: str, m: str, raw: dict, ch: dict) -> str:
    lab = MEASURES[key][0]
    if m == "proj":
        mt = raw["method"]
        return mt.params["a"] if isinstance(mt, Msg) and mt.key == "proj.join2" else mt
    tail = M("proj.tailMae" if ch["mae"] else "proj.tail", " On past days this was the most accurate guess at this hour" + (
        f" (off by about {_fmt(key, ch['mae'][m])} on average, against {_fmt(key, ch['mae']['proj'])} for the scaled projection)." if ch["mae"] else "."),
        e=_fmt(key, ch["mae"][m]) if ch["mae"] else "", ep=_fmt(key, ch["mae"]["proj"]) if ch["mae"] else "")
    if m == "usual":
        a = M("proj.usual", f"The usual {lab} at {raw['at']} on the other days ({_fmt(key, raw['usual'])}).", lab=lab, at=raw["at"], v=_fmt(key, raw["usual"]))
        return M("proj.join2", a + tail, a=a, b=tail)
    a = M("proj.staysIssues" if key == "issues" else "proj.stays",
          f"Stays as now ({_fmt(key, raw['now'])})" + (" unless records are labelled" if key == "issues" else "") + ".", v=_fmt(key, raw["now"]))
    return M("proj.join2", a + tail, a=a, b=tail)


def _method3(a, b, c):
    """A method sentence in up to three parts (method, range, low confidence), kept as one message (UX fix 16b)."""
    return M("proj.join3", a + b + c, a=a, b=b, c=c)


def forecast(key: str, t: int, T: int, only_before: bool = False) -> dict:
    """Project measure `key` from time t to time T. The value comes from whichever method (our projection, "usual for
    this hour", "same as now") had the lowest leave-one-day-out error for this measure and hour; the projected day is
    left out of every step. The method is always said in plain words."""
    t, T = int(t), int(T)
    hit = _table_lookup(key, t, T, bool(only_before)) if _table_lookup else None   # I51
    if hit is not None:
        return hit
    raw = dict(_forecast(key, t, T, only_before))
    if only_before or raw.get("done") or raw["value"] is None:
        return raw
    day = t // 1440
    ch = choose(key, t - day * 1440, T - day * 1440, (day,))
    m = ch["method"]
    v = {"proj": raw["value"], "usual": raw["usual"], "now": raw["now"]}[m]
    off_t, off_T = t - day * 1440, T - day * 1440
    hw = _halfwidth(key, off_t, off_T, (day,), m)
    cov = coverage(key, off_t, off_T, (day,))
    cap = 100.0 if MEASURES[key][3] == "%" else math.inf
    if hw is None:                                   # nothing scored yet: the spread of the other days
        lo, hi = raw["low"] - raw["value"] + v, raw["high"] - raw["value"] + v
        rng = M("proj.range10other", " Range: 10th to 90th percentile of the other days.")
    else:
        lo, hi = v - hw, v + hw
        rng = M("proj.rangeHw", f" Range: ± {_fmt(key, hw)}, the error that 8 in 10 past guesses like this at this hour stayed within.", v=_fmt(key, hw))
    low_conf = cov is not None and cov < LOW_CONF
    raw.update(value=v, low=max(0.0, min(lo, v)), high=min(cap, max(hi, v)), chosen=m, scores=ch["mae"], coverage=cov, lowConf=low_conf,
               method=_method3(_words(key, m, raw, ch), rng,
                               M("proj.lowConf", f" Low confidence: on past days the actual landed inside a range like this only {round(100 * cov)}% of the time.",
                                 pct=round(100 * cov)) if low_conf else ""))
    return raw


def text(f: dict) -> str:
    """'about 1,927 (1,696–2,158)', or the result once the target time has passed."""
    k = f["key"]
    if f["value"] is None:
        return "–"
    if f.get("done"):
        return _fmt(k, f["value"])
    return M("proj.aboutLow" if f.get("lowConf") else "proj.about",
             f"about {_fmt(k, f['value'])} ({_fmt(k, f['low'])}–{_fmt(k, f['high'])})" + (" · low confidence" if f.get("lowConf") else ""),
             v=_fmt(k, f["value"]), lo=_fmt(k, f["low"]), hi=_fmt(k, f["high"]))


def shown(f: dict, label: str) -> dict:
    """The one way a projection is shown (UX fix 14b): 'Projected <label>', the range, and the method on hover.
    Once the target time has passed it is the result instead."""
    if f.get("done"):
        return {"label": M("proj.resultLab", f"Result: {label}", label=label), "text": text(f), "method": f["method"], "done": True}
    return {"label": M("proj.projLab", f"Projected {label}", label=label), "text": text(f), "method": f["method"], "done": False,
            "lowConf": bool(f.get("lowConf"))}


# ---------------------------------------------------------------- likely late (UX fix 14c): a lookup rate, not a model
MIN_SIMILAR = 20


@lru_cache(maxsize=20_000)
def _similar(t: int, excl: tuple = ()) -> dict:
    """Orders due on their own day and still open at this time of day, on the other days of the same kind (and not in
    `excl`), grouped by (forwarder, created before 12:00, packed by this hour): [orders, released after their planned day]."""
    D = get_dataset()
    day, off = t // 1440, t % 1440
    n_f = len(D.fwds)
    n = np.zeros(n_f * 4, dtype=np.int64)
    lt = np.zeros(n_f * 4, dtype=np.int64)
    for d in history_days(day, False, excl):
        td = d * 1440 + off
        m = (D.o_created <= td) & (D.o_hand > td) & D.o_has_plan & (D.o_planned == d)
        idx = np.flatnonzero(m)
        k = D.o_fwd[idx].astype(np.int64) * 4 + ((D.o_created[idx] % 1440) < 720) * 2 + (D.o_has_ready[idx] & (D.o_ready[idx] <= td))
        n += np.bincount(k, minlength=n_f * 4)
        lt += np.bincount(k, weights=(D.o_hand[idx] >= (d + 1) * 1440), minlength=n_f * 4).astype(np.int64)
    return {(f, bool(e), bool(p)): [int(n[f * 4 + e * 2 + p]), int(lt[f * 4 + e * 2 + p])]
            for f in range(n_f) for e in (0, 1) for p in (0, 1) if n[f * 4 + e * 2 + p]}


def likely_late(i: int, t: int, excl: tuple = ()) -> dict | None:
    """For an open order due today: the late share of similar orders on the other days, with the reason in words.
    None when the order is not due today or fewer than MIN_SIMILAR orders are similar."""
    D = get_dataset()
    day = t // 1440
    if not (D.o_created[i] <= t < D.o_hand[i]) or not D.o_has_plan[i] or int(D.o_planned[i]) != day:
        return None
    early = int(D.o_created[i]) % 1440 < 720
    packed = bool(D.o_has_ready[i] and D.o_ready[i] <= t)
    n, late = _similar(t, excl).get((int(D.o_fwd[i]), early, packed), [0, 0])
    if n < MIN_SIMILAR:
        return None
    pct = 100 * late / n
    kind = "weekend days" if day in WEEKEND else "weekdays"
    why = M("proj.likely", f"{late} of {n} similar orders went past their planned day on the other {kind}: same forwarder ({D.fwds[D.o_fwd[i]]}), "
            f"created {'before' if early else 'after'} 12:00, {'packed' if packed else 'not packed'} by {hhmm(t)}, "
            f"due on their own day. After planned day = handed over after the planned day.",
            late=late, n=n, kind=M("proj.weekendDays" if day in WEEKEND else "proj.weekdays", kind), fwd=D.fwds[D.o_fwd[i]],
            ba=M("proj.before" if early else "proj.after", "before" if early else "after"),
            pk=M("proj.packed" if packed else "proj.notPacked", "packed" if packed else "not packed"), at=Hm(t))
    return {"pct": pct, "n": n, "late": late, "text": M("proj.similar", f"{to_fixed(pct, 0)}% · {n} similar", pct=Fix(pct, 0), n=n), "why": why}


# ---------------------------------------------------------------- how good are our projections? (UX fix 14d)
# The projections the screens make: measure, target time of day (minutes; 1440 = midnight), where it is shown
TARGETS = [
    ("handed", 18 * 60, M("proj.pq.handed18", "Outbound Dashboard: handed over by 18:00")),
    ("due", 18 * 60, M("proj.pq.open18", "Outbound: orders still open at the 18:00 cut-off (OUT-03 card)")),
    ("ontime", 1440, M("proj.pq.ontimeMid", "Outbound and manager: on time by midnight")),
    ("past", 1440, M("proj.pq.pastMid", "Projection mode and timeline: past planned day at midnight")),
    ("packed", 12 * 60, M("proj.pq.packed12", "Planner: packed at the 12:00 check")),
    ("dock", 18 * 60, M("proj.pq.dock18", "Inbound Dashboard: at the dock at 18:00")),
    ("inusual", 18 * 60, M("proj.pq.inusual18", "Inbound goal: within usual time by 18:00")),
    ("issues", 18 * 60, M("proj.pq.issues18", "Data owner: open data issues at 18:00")),
    ("lines", 1440, M("proj.pq.lines", "Manager: lines today (People needed)")),
]
ORIGINS = (9 * 60, 12 * 60, 15 * 60)


@lru_cache(maxsize=4)
def backtest(only_before: bool) -> tuple:
    """Every projection made at 09:00, 12:00 and 15:00 on every day, scored against what happened (UX fix 14d, 14i).
    only_before=False: leave-one-day-out (the app's method); True: rolling origin (only days before that day).
    Per (measure, origin): the average error of our projection, "usual for this hour" and "same as now", the method the
    screens use (lowest error, ties within 10% keep our projection), its error, and how often the actual landed inside
    the range (value ± the 80th percentile of earlier errors), re-scored without the day being checked."""
    rows = []
    for key, off_T, where in TARGETS:
        for off_t in ORIGINS:
            if off_t >= off_T:
                continue
            per = {}
            for day in ALL_DAYS:
                t, T = day * 1440 + off_t, day * 1440 + off_T
                if T > T1:
                    continue
                f = _forecast(key, t, T, only_before)
                actual = value_at(key, T)
                if f["value"] is None or actual is None or f["usual"] is None:
                    continue
                per[day] = {m: abs(v - actual) for m, v in (("proj", f["value"]), ("usual", f["usual"]), ("now", f["now"]))}
            if not per:
                rows.append({"key": key, "where": where, "origin": off_t, "target": off_T, "n": 0})
                continue
            m_ = lambda xs: sum(xs) / len(xs)
            mae = {m: m_([e[m] for e in per.values()]) for m in METHODS}
            if only_before:                            # choose and size the range from earlier days only
                hit = n_cov = 0
                for d in sorted(per):
                    prev = [per[x] for x in per if x < d]
                    if len(prev) < 2:
                        continue
                    pm = {m: m_([e[m] for e in prev]) for m in METHODS}
                    ch = "proj" if pm["proj"] <= TIE * min(pm.values()) else min(("usual", "now"), key=lambda k: pm[k])
                    n_cov += 1
                    hit += int(per[d][ch] <= _pct([e[ch] for e in prev], RANGE_Q))
                best = min(mae.values())
                chosen = "proj" if mae["proj"] <= TIE * best else min(("usual", "now"), key=lambda k: mae[k])
                cov = hit / n_cov if n_cov else None
            else:
                chosen = choose(key, off_t, off_T)["method"]
                cov = coverage(key, off_t, off_T)
            rows.append({"key": key, "where": where, "origin": off_t, "target": off_T, "n": len(per), "mae": mae["proj"],
                         "maeUsual": mae["usual"], "maeNow": mae["now"], "chosen": chosen, "maeChosen": mae[chosen],
                         "coverage": cov, "inside": cov if cov is not None else 0.0,
                         "beatsUsual": mae["proj"] < mae["usual"], "beatsNow": mae["proj"] < mae["now"]})
    return tuple(rows)


@lru_cache(maxsize=32)
def quality(key: str) -> dict | None:
    """The app's projection for `key` against the two benchmarks, over all origins (leave-one-day-out backtest).
    ok = it beats both "usual for this hour" and "same as now"."""
    rows = [r for r in backtest(False) if r["key"] == key and r["n"]]
    if not rows:
        return None
    n = sum(r["n"] for r in rows)
    w = lambda k: sum(r[k] * r["n"] for r in rows) / n
    mae, mu, mn = w("mae"), w("maeUsual"), w("maeNow")
    return {"mae": mae, "maeUsual": mu, "maeNow": mn, "inside": w("inside"), "ok": mae < mu and mae < mn}


# ---------------------------------------------------------------- time to limit (UX fix 14h)
@lru_cache(maxsize=4096)
def clearance(t: int, T: int) -> tuple[float, float]:
    """On the other days at this hour (projected day left out): the share of overdue orders handed over by T, and the
    late rate of orders due that day and still open at this hour."""
    D = get_dataset()
    day, off_t, off_T = t // 1440, t % 1440, T - (t // 1440) * 1440
    clear, late = [], []
    for d in history_days(day):
        td, tT = d * 1440 + off_t, d * 1440 + off_T
        od = (D.o_created <= td) & (D.o_hand > td) & D.o_has_plan & (D.o_planned < d)
        if int(od.sum()):
            clear.append(int((od & (D.o_hand <= tT)).sum()) / int(od.sum()))
        du = (D.o_created <= td) & (D.o_hand > td) & D.o_has_plan & (D.o_planned == d)
        if int(du.sum()):
            late.append(int((du & (D.o_hand >= (d + 1) * 1440)).sum()) / int(du.sum()))
    return (sum(clear) / len(clear) if clear else 0.0, sum(late) / len(late) if late else 0.0)


def p_late(i: int, t: int) -> float:
    """Chance an open order due today ends late: its likely-late rate, or the general rate when too few are similar."""
    lk = likely_late(i, t)
    return lk["pct"] / 100 if lk else clearance(t, (t // 1440 + 1) * 1440)[1]


# ---------------------------------------------------------------- tomorrow's workload (UX fix 20, rule MGR-05)
# Inbound + outbound lines for the next day, made at the staffing check hour (Settings, default 15:00) the day before:
#   outbound = lines on orders already planned for tomorrow at the check hour ÷ (1 − the share of a day's outbound lines
#              that was usually not yet on the books at that hour the day before, mostly created on the day itself);
#              when that share is over 90% (weekends: almost nothing is planned ahead), the usual number of those later
#              lines is added instead, because dividing by a share near 0 would blow up a handful of known lines
#   inbound  = the usual inbound lines for that kind of day
# History = the other days of the same kind as TOMORROW (weekday or weekend day); tomorrow itself is always left out,
# so the projection never reads tomorrow's actual lines. Range = value ± the 80th percentile of the backtest errors on
# the other days. A day's lines are counted as everywhere else (What-if, MGR-04): inbound lines by receipt day,
# outbound order lines by handover day.
STAFF_HOUR = 15                          # default "Staffing check hour" (Settings key "staffHour")
NEXT_DAYS = list(range(17, 24))          # days a next-day projection can be scored on: Tue 18 … Mon 24 (made the day before)
SHARE_MAX = 0.9                          # above this "not yet on the books" share, add the usual later lines instead


def _lines_on(d: int) -> int | None:
    """Inbound + outbound lines on day d (the same count as the What-if and MGR-04); None outside the extract."""
    from .fmt import dkey
    D = get_dataset()
    k = dkey(d)
    if k not in D.in_lines_day and k not in D.out_lines_day:
        return None
    return D.in_lines_day.get(k, 0) + D.out_lines_day.get(k, 0)


def _planned_lines(day: int, t: int) -> int:
    """Outbound lines on orders planned for `day` that already exist at time t."""
    D = get_dataset()
    return int(D.o_lines[D.o_has_plan & (D.o_planned == day) & (D.o_created <= t)].sum())


@lru_cache(maxsize=4096)
def _next_raw(X: int, hour: int, excl: tuple = ()) -> dict | None:
    """The projection for day X, made at `hour` on day X − 1, from the other days of X's kind (not X, not `excl`)."""
    from .fmt import dkey
    D = get_dataset()
    t = (X - 1) * 1440 + hour * 60
    known = _planned_lines(X, t)
    hist = []
    for Y in history_days(X, False, excl):
        out = D.out_lines_day.get(dkey(Y), 0)
        if _lines_on(Y) is None or out <= 0:
            continue
        k = _planned_lines(Y, (Y - 1) * 1440 + hour * 60)
        hist.append((Y, 1 - k / out, D.in_lines_day.get(dkey(Y), 0), _lines_on(Y), out - k))
    if not hist:
        return None
    share = sum(h[1] for h in hist) / len(hist)
    later = sum(h[4] for h in hist) / len(hist)
    add = share > SHARE_MAX
    out_p = known + later if add else known / (1 - share)
    in_u = sum(h[2] for h in hist) / len(hist)
    return {"X": X, "t": t, "known": known, "share": share, "later": later, "add": add, "out": out_p, "in": in_u, "value": out_p + in_u,
            "usual": sum(h[3] for h in hist) / len(hist), "days": [h[0] for h in hist], "weekend": X in WEEKEND}


def _next_err(X: int, hour: int, excl: tuple = ()) -> float | None:
    r, a = _next_raw(X, hour, excl), _lines_on(X)
    return None if r is None or a is None else abs(r["value"] - a)


def _next_hw(X: int, hour: int) -> float | None:
    """Range half-width for day X: the 80th percentile of the backtest errors on the other days (each of them also made
    without X), so the range never uses X's own outcome."""
    errs = [e for Y in NEXT_DAYS if Y != X and (e := _next_err(Y, hour, (X,))) is not None]
    return _pct(errs, RANGE_Q) if errs else None


def next_day(day: int, hour: int = STAFF_HOUR) -> dict | None:
    """Tomorrow's inbound + outbound lines, projected at `hour` today (UX fix 20): value, low, high and the method."""
    X = day + 1
    r = _next_raw(X, hour)
    if r is None:
        return None
    hw = _next_hw(X, hour)
    v = r["value"]
    lo, hi = (max(0.0, v - hw), v + hw) if hw is not None else (v, v)
    n = len(r["days"])
    kind = M("proj.otherWeekend" if r["weekend"] else "proj.otherWeekday", f"{n} other {'weekend day' if r['weekend'] else 'weekday'}{'s' if n != 1 else ''}", count=n, n=n)
    one = M("proj.aWeekendDay" if r["weekend"] else "proj.aWeekday", "a weekend day" if r["weekend"] else "a weekday")
    pct = round(100 * r["share"])
    hw_txt = fmt(round(hw)) if hw is not None else "–"
    if r["add"]:
        method = M("proj.nextDayAdd", f"{fmt(r['known'])} outbound lines are on orders already planned for {day_n(X)} at {hour:02d}:00 the day before; "
                   f"on {kind} {pct}% of a day’s outbound lines came in after that hour (most are created on the day itself), so the "
                   f"usual {fmt(round(r['later']))} later lines are added (outbound about {fmt(round(r['out']))}), plus the usual "
                   f"{fmt(round(r['in']))} inbound lines for {one}; range ± {hw_txt}, the error that 8 in 10 next-day projections on the "
                   f"other days stayed within.",
                   known=r["known"], day=DayS(X), hh=f"{hour:02d}:00", days=kind, pct=pct, later=round(r["later"]), out=round(r["out"]),
                   inn=round(r["in"]), one=one, hw=hw_txt)
    else:
        method = M("proj.nextDay", f"{fmt(r['known'])} outbound lines are on orders already planned for {day_n(X)} at {hour:02d}:00 the day before; "
                   f"on {kind} {pct}% of a day’s outbound lines were not yet on the books at that hour (most are created on the day "
                   f"itself), so outbound is about {fmt(round(r['out']))}, plus the usual {fmt(round(r['in']))} inbound lines for {one}; "
                   f"range ± {hw_txt}, the error that 8 in 10 next-day projections on the other days stayed within.",
                   known=r["known"], day=DayS(X), hh=f"{hour:02d}:00", days=kind, pct=pct, out=round(r["out"]), inn=round(r["in"]), one=one, hw=hw_txt)
    return {**r, "day": day, "hour": hour, "low": lo, "high": hi, "hw": hw, "method": method}


@lru_cache(maxsize=24)
def next_day_backtest(hour: int = STAFF_HOUR) -> dict:
    """UX fix 20: the next-day projection on every day that has a next day in the data (Mon 17 → Tue 18 … Sun 23 → Mon 24),
    against what happened and two benchmarks: "same as today" (today's lines) and "usual for that kind of day"
    (the other days of tomorrow's kind). Coverage: how often the actual landed inside the range made without that day."""
    rows = []
    for X in NEXT_DAYS:
        r, a, today = _next_raw(X, hour), _lines_on(X), _lines_on(X - 1)
        if r is None or a is None or today is None:
            continue
        hw = _next_hw(X, hour)
        err = r["value"] - a
        rows.append({"from": X - 1, "to": X, "proj": r["value"], "actual": a, "err": err, "errSame": today - a, "errUsual": r["usual"] - a,
                     "low": max(0.0, r["value"] - hw) if hw is not None else None, "high": r["value"] + hw if hw is not None else None,
                     "inside": hw is not None and abs(err) <= hw})
    m_ = lambda k: sum(abs(x[k]) for x in rows) / len(rows) if rows else None
    cov = sum(x["inside"] for x in rows) / len(rows) if rows else None
    mae, same, usual = m_("err"), m_("errSame"), m_("errUsual")
    return {"rows": rows, "mae": mae, "maeSame": same, "maeUsual": usual, "coverage": cov, "n": len(rows),
            "beats": mae is not None and mae < same and mae < usual}
