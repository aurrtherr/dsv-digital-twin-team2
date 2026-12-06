"""MGR-05 · tomorrow's staffing (UX fix 20): book extra people from another warehouse, or say how many could be lent.

Raised once a day for the next day, from the staffing check hour (Settings "staffHour", default 15:00, before office
hours end). It uses the next-day projection in forecast.py (inbound + outbound lines for tomorrow, with a range from
its backtest), never tomorrow's actual lines. People = lines ÷ lines per person (the What-if setting: this week's
average lines a day ÷ the 20 people on shift, weekdays by default), rounded up; baseline = today's 20 people.
  - middle of the projection needs more than 20  → "book N extra" card, with the range so the manager can decide;
  - even the HIGH end needs fewer than 20       → "people that can be lent" card (only people above the high end);
  - otherwise                                   → no card ("20 people cover tomorrow").
A simple ratio from 20 people, not a staffing plan; every number is an assumption and the card says so. The 20-person
baseline is the client's illustrative assumption for the whole warehouse (Q5a, Q5b).
"""
from __future__ import annotations

from .dataset import get_dataset
from .fmt import day_n, fmt
from .forecast import STAFF_HOUR, _lines_on, next_day
from .i18n import DayS, M

DEFAULT_DAY_RATE = 92      # S$ per person-day; the live value comes from Settings ("dayRate")


def _r100(v: float) -> int:
    return int(round(v / 100.0) * 100)


def staffing(day: int, cfg: dict | None = None) -> dict | None:
    """Tomorrow's lines and people, projected at the staffing check hour today. kind: "book", "lend" or "ok"."""
    from .screens.whatif import STAFF, _need, lines_per_person
    cfg = cfg or {}
    hour = int(cfg.get("staffHour", STAFF_HOUR))
    if _lines_on(day + 1) is None:         # tomorrow is outside the extract (the data ends Mon 24): nothing to plan against
        return None
    f = next_day(day, hour)
    if f is None:
        return None
    prod, days = lines_per_person(get_dataset(), cfg)
    n, lo, hi = _need(f["value"], prod), _need(f["low"], prod), _need(f["high"], prod)
    rate = float(cfg.get("dayRate", DEFAULT_DAY_RATE))
    kind = "book" if n > STAFF else "lend" if hi < STAFF else "ok"
    extra = max(0, n - STAFF)
    lend = max(0, STAFF - hi) if kind == "lend" else 0     # only people above the HIGH end: no one needed tomorrow is lent
    X = day + 1
    v, vlo, vhi = _r100(f["value"]), _r100(f["low"]), _r100(f["high"])
    head = M("cards.MGR-05.head", f"Tomorrow ({day_n(X)}): about {fmt(v)} lines ({fmt(vlo)}–{fmt(vhi)}), about {n} people ({lo}–{hi}).",
             day=DayS(X), v=v, lo=vlo, hi=vhi, n=n, plo=lo, phi=hi)
    if kind == "book":
        text = M("cards.MGR-05.book", f"{head} Book {extra} extra from another warehouse; about S${fmt(round(extra * rate))} at S${fmt(round(rate))} per person-day.",
                 head=head, x=extra, cost=round(extra * rate), rate=round(rate))
    elif kind == "lend":
        text = M("cards.MGR-05.lend", f"Tomorrow ({day_n(X)}): at most {hi} people needed. Up to {lend} can be lent if another warehouse asks; keep {hi}.",
                 day=DayS(X), hi=hi, n=lend)
    else:
        text = M("cards.MGR-05.ok", f"{STAFF} people cover tomorrow ({day_n(X)}): about {n} people needed ({lo}–{hi}).", staff=STAFF, day=DayS(X), n=n, lo=lo, hi=hi)
    return {"day": day, "tomorrow": X, "hour": hour, "kind": kind, "lines": f["value"], "low": f["low"], "high": f["high"],
            "people": n, "peopleLow": lo, "peopleHigh": hi, "staff": STAFF, "perPerson": prod, "prodDays": days, "extra": extra,
            "cost": round(extra * rate), "rate": round(rate), "lend": lend, "keep": hi if kind == "lend" else None,
            "head": head, "text": text, "method": f["method"], "projText": M("cards.MGR-05.projText", f"about {fmt(v)} ({fmt(vlo)}–{fmt(vhi)})", v=v, lo=vlo, hi=vhi)}


def mgr05(day: int, t: int, cfg: dict | None = None) -> dict | None:
    """The MGR-05 card for today (about tomorrow), from the staffing check hour until midnight."""
    s = staffing(day, cfg)
    if s is None or t < day * 1440 + s["hour"] * 60 or s["kind"] == "ok":
        return None
    X, staff = s["tomorrow"], s["staff"]
    basis = M("cards.MGR-05.basis7" if s["prodDays"] == 7 else "cards.MGR-05.basis5", "all 7 days" if s["prodDays"] == 7 else "weekdays")
    ratio = M("cards.MGR-05.ratio", f"A simple ratio from {staff} people, not a staffing plan: people = lines ÷ {fmt(round(s['perPerson']))} lines per person "
              f"(this week’s average on {basis}, as in the What-if), rounded up.", staff=staff, per=round(s["perPerson"]), basis=basis)
    if s["kind"] == "book":
        why = M("cards.MGR-05.whyBook", f"{ratio} The range shows how far off past next-day projections were, so you can decide how many to book.", ratio=ratio)
        action = M("cards.MGR-05.actBook", f"Book {s['extra']} extra people from another warehouse for {day_n(X)}.", x=s["extra"], day=DayS(X))
        done = M("cards.MGR-05.done", "Extra people booked")
    else:
        why = M("cards.MGR-05.whyLend", f"{ratio} {s['head']} Only people above the high end are counted as free, so no one needed tomorrow is lent.",
                ratio=ratio, head=s["head"])
        action = M("cards.MGR-05.actLend", f"Nothing to book. Lend up to {s['lend']} only if another warehouse asks; keep {s['keep']}.", n=s["lend"], keep=s["keep"])
        done = M("cards.MGR-05.doneLend", "Tomorrow’s staffing reviewed")
    # ids = [today]: the engine checks `day not in covered("MGR-05")`, so an approved or dismissed card stays closed today
    return dict(rule="MGR-05", sev="due", owner="mgr", kind="days", check="review", assign=["mgr"], title=s["text"], why=why,
                action=action, doer=M("common.teams.mgr.name", "Operations manager"), ids=[day], done=done,
                proj={"label": M("cards.MGR-05.projLab", "Projected lines tomorrow"), "text": s["projText"], "method": s["method"], "done": False})
