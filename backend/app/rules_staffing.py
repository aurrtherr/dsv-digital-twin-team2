"""MGR-05 · day-before manpower: how many extra people to borrow from the other warehouse for tomorrow.

Asked for by the client in person (4 Dec). Workload is counted in cartons (client answer Q6a). The 20-person
baseline is the client's illustrative assumption for the whole warehouse (Q5a, Q5b). Every number here is an
assumption and the card says so.
"""
from __future__ import annotations

import math

from .dataset import get_dataset
from .i18n import M

BASE_STAFF = 20          # client's illustrative baseline (Q5)
FROM_HOUR = 15           # the card appears from 15:00 the day before, before office hours end (assumption)
WEEK = range(16, 21)     # Mon 17 – Fri 21 Aug (day 16 = Mon 17 Aug, same as engine.WEEK)


def _known(D, day: int) -> int:
    """Cartons of orders planned for `day` that already exist at 15:00 the day before: what the manager can see then.
    Orders created later are not counted, so the rule never uses data from the future. The planned day stands in
    for the collection day (the reports do not show Shipping Admin's schedule)."""
    t = (day - 1) * 1440 + FROM_HOUR * 60
    m = D.o_has_plan & (D.o_planned == day) & (D.o_created <= t)
    return int(D.o_cartons[m].sum())


def mgr05(day: int, t: int) -> dict | None:
    D = get_dataset()
    if t < day * 1440 + FROM_HOUR * 60:
        return None
    tmr = day + 1
    exp = _known(D, tmr)
    avg = sum(_known(D, d) for d in WEEK) / len(WEEK)
    if exp <= 0 or avg <= 0:
        return None
    per = avg / BASE_STAFF                     # assumption: an average day needs exactly the 20 people
    n = math.ceil(exp / per) - BASE_STAFF
    if n <= 0:
        return None
    return dict(rule="MGR-05", sev="due", owner="mgr", kind="days", check="review", assign=["mgr"],
                title=M("cards.MGR-05.title", f"Extra people to book for tomorrow from the other warehouse: {n}", n=n),
                why=M("cards.MGR-05.why", f"{exp:,} cartons are already ordered for tomorrow, against {round(avg):,} at this time before an average weekday "
                      f"({per:.0f} cartons per person if 20 people handle an average day; assumption). All zones counted the same.",
                      exp=exp, avg=round(avg), per=round(per)),
                action=M("cards.MGR-05.action", "Check tomorrow’s collections with Shipping Admin, then book the extra people."),
                doer=M("common.teams.mgr.name", "Operations manager"), ids=[tmr], done=M("cards.MGR-05.done", "Extra people booked"))