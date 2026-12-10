"""The twin's calculations, ported from the single-file prototype (twin.html).

Everything here is plain Python + numpy and has no web code, so it can be tested
directly. A `Ctx` bundles one request: the dataset, the shared state (tasks, limits),
the simulated "now" (t), the moment being viewed (at) and the viewer's role.

Time is whole minutes since Sat 1 Aug 2026 00:00 (outbound clock). Day 16 = Mon 17 Aug.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable

import numpy as np

from .i18n import Day, Fix, Hm, M, When, reason_msg
from .dataset import NULL, T0, T1, Dataset, get_dataset
from .fmt import (day_label, day_n, day_of, dkey, fmt, hhmm, hrs, in_min, js_num, js_round, pct,
                  to_fixed, when)

WEEK = [16, 17, 18, 19, 20]   # Mon 17 – Fri 21
DQ_WAIT = 120 * 60            # a dock wait this long is treated as a data issue (DQ-03)

ROLES = {
    "in": {"name": M("common.teams.in.name", "Inbound supervisor"), "short": M("common.teams.in.short", "Inbound sup.")},
    "out": {"name": M("common.teams.out.name", "Outbound supervisor"), "short": M("common.teams.out.short", "Outbound sup.")},
    "plan": {"name": M("common.teams.plan.name", "Planner"), "short": M("common.teams.plan.short", "Planner")},
    "mgr": {"name": M("common.teams.mgr.name", "Operations manager"), "short": M("common.teams.mgr.short", "Ops manager")},
    "dq": {"name": M("common.teams.dq.name", "Data owner"), "short": M("common.teams.dq.short", "Data owner")},
}
ASSIGN = {**ROLES,
          "transport": {"name": M("common.teams.transport.name", "Transport desk (through the outbound supervisor)"), "short": M("common.teams.transport.short", "Transport desk")},
          "packing": {"name": M("common.teams.packing.name", "Packing team (through the outbound supervisor)"), "short": M("common.teams.packing.short", "Packing team")},
          "receiving": {"name": M("common.teams.receiving.name", "Receiving team (through the inbound supervisor)"), "short": M("common.teams.receiving.short", "Receiving team")},
          "admin": {"name": M("common.teams.admin.name", "Admin team (through the inbound supervisor)"), "short": M("common.teams.admin.short", "Admin team")},
          "floor": {"name": M("common.teams.floor.name", "Floor team (through its supervisor)"), "short": M("common.teams.floor.short", "Floor team")}}
# Teams are ticked off by their supervisor (UX fix 1). "floor" depends on the rule, see floor_sup().
TEAM_SUP = {"transport": "out", "packing": "out", "receiving": "in", "admin": "in"}
DATA_CHECK = {"shipped", "packed", "received", "linked"}


# ---------------------------------------------------------------- snapshot
@dataclass(frozen=True)
class Snap:
    t: int
    day: int
    open: tuple
    past: tuple
    due: tuple
    later: tuple
    noPlan: tuple
    notPacked: tuple
    pastPacked: int
    dock: tuple


@lru_cache(maxsize=4096)
def snapshot(t: int) -> Snap:
    D = get_dataset()
    day = day_of(t)
    open_m = (D.o_created <= t) & (D.o_hand > t)
    hp = D.o_has_plan
    past = open_m & hp & (D.o_planned < day)
    due = open_m & hp & (D.o_planned == day)
    later = open_m & hp & (D.o_planned > day)
    noplan = open_m & ~hp
    packed = D.o_has_ready & (D.o_ready <= t)
    dock = D.a_has_dock & (D.a_dock <= t) & (t < D.a_gr)
    ids = lambda m: tuple(int(i) for i in np.flatnonzero(m))
    return Snap(t, day, ids(open_m), ids(past), ids(due), ids(later), ids(noplan), ids(due & ~packed),
                int((past & packed).sum()), ids(dock))


def group_by(ids, key: Callable[[int], Any]) -> list[tuple[Any, list[int]]]:
    """Group ids by key; biggest group first, ties keep first-seen order (as in the JS)."""
    m: dict[Any, list[int]] = {}
    for i in ids:
        m.setdefault(key(i), []).append(i)
    return sorted(m.items(), key=lambda kv: -len(kv[1]))


# ---------------------------------------------------------------- request context
@dataclass
class Ctx:
    store: Any                         # state.Store
    t: int                             # simulated "now"
    at: int | None = None              # viewed moment (None = now)
    role: str = "out"
    D: Dataset = field(default_factory=get_dataset)
    _cache: dict = field(default_factory=dict)

    @property
    def cfg(self) -> dict:
        return self.store.cfg

    @property
    def mode(self) -> str:
        if self.at is None or self.at == self.t:
            return "now"
        return "past" if self.at < self.t else "next"

    def can_act(self) -> bool:
        return self.mode == "now"

    def view_t(self) -> int:
        return self.at if self.mode == "past" else self.t

    # ---- helpers used by many rules
    def usual_min(self, i: int) -> float:
        return float(self.D.a_usual_min[i])

    def covered(self, rule: str, t: int) -> set:
        s: set = set()
        for x in self.store.tasks:
            if x["rule"] == rule and x["created"] <= t:
                s.update(x["ids"])
        for x in self.store.dismissed:
            if x["rule"] == rule and x["created"] <= t:
                s.update(x["ids"])
        return s


# ---------------------------------------------------------------- rules
def _key(c: dict, prefix: str = "") -> str:
    return prefix + c["rule"] + "|" + ",".join(str(i) for i in c["ids"][:3]) + "|" + str(len(c["ids"]))


# DSV 4 Dec (Round 2, Q1a, Q7a, Q8b): the Planned Post Date alone does not prove a shipment is late, and alerts should
# not fire only because it has passed. The reports do not show the collection day Shipping Admin arranges, so the planned
# day stands in for it (assumption). Rules that look only at the planned date are therefore reminders, not alerts:
# they show orders still in the warehouse REMIND_DAYS or more days after their planned day (most cartons leave within
# about 3 days, DSV Q4b), in their own Reminders section, never in Act now.
REMIND_DAYS = 2
OFF = {"OUT-02"}   # switched off (DSV 4 Dec); the code stays so the team can switch it back on


def rules(ctx: Ctx, snap: Snap) -> list[dict]:
    ck = ("rules", snap.t)
    if ck in ctx._cache:
        return ctx._cache[ck]
    D, cfg, t, day = ctx.D, ctx.cfg, snap.t, snap.day
    h = (t % 1440) // 60
    cards: list[dict] = []
    cc = lambda i: D.countries[D.o_country[i]]
    fw = lambda i: D.fwds[D.o_fwd[i]]

    def free(rule, ids):
        c = ctx.covered(rule, t)
        return [i for i in ids if i not in c]

    def packed_share(ids):
        n = sum(1 for i in ids if D.o_has_ready[i] and D.o_ready[i] <= t)
        return M("cards.all", "All") if n == len(ids) else to_fixed(pct(n, len(ids)), 1) + "%"

    # Reminders use only orders REMIND_DAYS or more days past their planned day (see REMIND_DAYS above)
    old = [i for i in snap.past if D.o_planned[i] <= day - REMIND_DAYS]
    note = M("cards.remindNote", "The data has no collection day, so the planned day is used (assumption). Not proof of lateness.")
    # OUT-01 · reminder: largest group (country × forwarder) still in the warehouse 2+ days after its planned day
    gs = group_by(free("OUT-01", old), lambda i: f"{D.o_country[i]}|{D.o_fwd[i]}")
    if gs:
        k, ids = gs[0]
        c, f = cc(ids[0]), fw(ids[0])
        cards.append(dict(rule="OUT-01", grp="OUT-01|" + k, sev="remind", owner="out", kind="orders", check="shipped",
                          assign=["transport"], title=M("cards.OUT-01.title", f"{fmt(len(ids))} orders to {c} with {f} are still in the warehouse {REMIND_DAYS}+ days after their planned day", n=len(ids), c=c, f=f, d=REMIND_DAYS),
                          why=M("cards.OUT-01.why", f"The largest such group. {packed_share(ids)} are already packed. {note}", share=packed_share(ids), note=note),
                          action=M("cards.OUT-01.action", "Check with Shipping Admin that collection is arranged. If the order is on hold, the Shipping team reminds the customer."),
                          doer=M("cards.doer.outWithShipping", "Transport desk (Shipping team), through the outbound supervisor"),
                          ids=ids, done=M("cards.done.handed", "Order handed over")))
    # OUT-02 · created after the late-created hour on its planned day
    ids = free("OUT-02", [i for i in snap.due if D.o_created[i] >= day * 1440 + cfg["created"] * 60])
    if ids:
        cards.append(dict(rule="OUT-02", sev="due", owner="out", kind="orders", check="shipped", assign=["plan"],
                          title=M("cards.OUT-02.title", f"{fmt(len(ids))} orders were created after {js_num(cfg['created'])}:00 on their planned day", n=len(ids), h=cfg['created']),
                          why=M("cards.OUT-02.why", "Orders created this late on their planned day were mostly released late in this week’s data."),
                          action=M("cards.OUT-02.action", "Find the earliest pickup for these orders and tell the customer team."), doer=M("common.teams.plan.name", "Planner"),
                          ids=ids, done=M("cards.done.handed", "Order handed over")))
    # OUT-03 · from the cut-off, planned today and not handed over
    if h >= cfg["cut"]:
        ids = free("OUT-03", snap.due)
        if ids:
            cards.append(dict(rule="OUT-03", sev="late", owner="out", kind="orders", check="shipped", assign=["out"],
                              title=M("cards.OUT-03.title", f"{fmt(len(ids))} orders planned for today are not handed over yet", n=len(ids)),
                              why=M("cards.OUT-03.why", f"It is past {js_num(cfg['cut'])}:00. Without action these go past their planned day at midnight.", h=cfg['cut']),
                              action=M("cards.OUT-03.action", "Escalate: ship tonight or set a new date."), doer=M("cards.doer.outEscalates", "Outbound supervisor escalates"),
                              ids=ids, done=M("cards.done.handedOrNew", "Handed over or new date set")))
    # OUT-04 · reminder: forwarders with many orders still in the warehouse 2+ days after their planned day
    gs = [g for g in group_by(free("OUT-04", old), fw) if len(g[1]) >= cfg["fwd"]]
    if gs:
        ids = [i for g in gs for i in g[1]]
        n = len(gs)
        top = M("cards.top", "Top: " + ", ".join(f"{g[0]} ({fmt(len(g[1]))})" for g in gs[:3]) + ".", items=[M("cards.topItem", f"{g[0]} ({fmt(len(g[1]))})", name=g[0], n=len(g[1])) for g in gs[:3]])
        cards.append(dict(rule="OUT-04", sev="remind", owner="out", kind="orders", check="shipped", assign=["transport"],
                          title=M("cards.OUT-04.title", f"{n} forwarder{'s have' if n > 1 else ' has'} {js_num(cfg['fwd'])} or more orders still here {REMIND_DAYS}+ days after their planned day", count=n, n=n, lim=cfg['fwd'], d=REMIND_DAYS),
                          why=M("cards.remindWhy", f"{top} {note}", top=top, note=note),
                          action=M("cards.OUT-04.action", "Ask the Shipping team whether these forwarders have collections booked."), doer=M("cards.doer.outWithShipping", "Transport desk (Shipping team), through the outbound supervisor"),
                          ids=ids, done=M("cards.done.handed", "Order handed over")))
    # OUT-05 · reminder: countries with many orders still in the warehouse 2+ days after their planned day
    gs = [g for g in group_by(free("OUT-05", old), cc) if len(g[1]) >= cfg["ctry"]]
    if gs:
        ids = [i for g in gs for i in g[1]]
        n = len(gs)
        top = M("cards.top", "Top: " + ", ".join(f"{g[0]} ({fmt(len(g[1]))})" for g in gs[:3]) + ".", items=[M("cards.topItem", f"{g[0]} ({fmt(len(g[1]))})", name=g[0], n=len(g[1])) for g in gs[:3]])
        cards.append(dict(rule="OUT-05", sev="remind", owner="out", kind="orders", check="shipped", assign=["transport"],
                          title=M("cards.OUT-05.title", f"{n} countr{'ies have' if n > 1 else 'y has'} {js_num(cfg['ctry'])} or more orders still here {REMIND_DAYS}+ days after their planned day", count=n, n=n, lim=cfg['ctry'], d=REMIND_DAYS),
                          why=M("cards.remindWhy", f"{top} {note}", top=top, note=note),
                          action=M("cards.OUT-05.action", "Check with Shipping Admin whether these customers asked for a hold, and remind them to collect."),
                          doer=M("cards.doer.outWithShipping", "Transport desk (Shipping team), through the outbound supervisor"), ids=ids, done=M("cards.done.handed", "Order handed over")))
    # OUT-06 · due today, not fully packed (planner proposes, supervisor approves)
    ids = free("OUT-06", snap.notPacked)
    if ids:
        cards.append(dict(rule="OUT-06", sev="due", owner="out", proposer="plan", kind="orders", check="packed",
                          assign=["packing"], title=M("cards.OUT-06.title", f"{fmt(len(ids))} orders due today are not fully packed", n=len(ids)),
                          why=M("cards.OUT-06.why", f"Out of {fmt(len(snap.due))} orders due today. The rest are packed and waiting for pickup.", n=len(snap.due)),
                          action=M("cards.OUT-06.action", "Pack these first, then confirm today’s pickups."), doer=M("cards.doer.packingLead", "Packing team lead reorders work in the WMS"),
                          ids=ids, done=M("cards.done.packedBefore", "Packed before pickup")))
    # IN-01 / DQ-03 · docked, not received
    c1, c3 = ctx.covered("IN-01", t), ctx.covered("DQ-03", t)
    for i in snap.dock:
        a = D.asns[i]
        w = t - int(D.a_dock[i])
        u = ctx.usual_min(i)
        ty = D.types[D.a_type[i]]
        if w > DQ_WAIT:
            if i not in c3:
                cards.append(dict(rule="DQ-03", sev="dq", owner="dq", kind="asns", check="label", assign=["dq", "in"],
                                  title=M("cards.DQ-03.title", f"ASN {a[0]} shows {fmt(js_round(w / 60))} h at the dock", asn=a[0], h=js_round(w / 60)),
                                  why=M("cards.DQ-03.why", f"Docked {when(int(D.a_dock[i]))}, no receipt yet. A wait this long is far beyond any real wait (usual for {ty}: {js_num(u / 60)} h), so it is treated as a data issue and no floor alert is raised.", at=When(int(D.a_dock[i])), ty=ty, u=u / 60),
                                  action=M("cards.DQ-03.action", "Confirm or close this record."), doer=M("cards.doer.dqWithIn", "Data owner, with the inbound supervisor"),
                                  ids=[i], done=M("cards.done.labelled", "Record labelled")))
        elif w > u and i not in c1:
            cards.append(dict(rule="IN-01", sev="due", owner="in", kind="asns", check="received", assign=["receiving"],
                              title=M("cards.IN-01.title", f"ASN {a[0]} ({ty}) docked {hrs(w)} h ago, not received", asn=a[0], ty=ty, h=Fix((w) / 60, 1)),
                              why=M("cards.IN-01.why", f"Usual time for {ty} is {js_num(u / 60)} h (90% of this week’s {ty} deliveries were received within it). {a[4]} lines.", ty=ty, u=u / 60, lines=a[4]),
                              action=M("cards.IN-01.action", "Check its receipt status within 1 h."), doer=M("cards.doer.receivingLead", "Receiving team lead"), ids=[i], done=M("cards.done.receipt", "Receipt posted")))
    # IN-04 · Milkrun carton received a while ago, no outbound order yet
    c = ctx.covered("IN-04", t)
    m = D.c_has_gr & (D.c_gr <= t - cfg["milk"]) & (D.c_created > t)
    ids = [int(i) for i in np.flatnonzero(m) if int(i) not in c]
    if ids:
        n_asn = len({D.cartons[i][1] for i in ids})
        cards.append(dict(rule="IN-04", sev="due", owner="in", kind="cartons", check="linked", assign=["admin"],
                          title=M("cards.IN-04.title", f"{fmt(len(ids))} Milkrun cartons received {js_num(cfg['milk'] / 60)} h+ ago have no order yet", n=len(ids), h=cfg['milk'] / 60),
                          why=M("cards.IN-04.why", f"From {n_asn} ASN(s). They cannot ship until an order exists.", n=n_asn),
                          action=M("cards.IN-04.action", "Create the outbound orders for these cartons."), doer=M("cards.doer.adminCreates", "Admin team creates the order"),
                          ids=ids, done=M("cards.done.linked", "Order linked to the carton")))
    # DQ-01 · planned before created / DQ-02 · no planned date
    ids = free("DQ-01", [i for i in snap.open if D.o_has_plan[i] and D.o_planned[i] < day_of(int(D.o_created[i]))])
    if ids:
        cards.append(dict(rule="DQ-01", sev="dq", owner="dq", kind="orders", check="label", assign=["dq"],
                          title=M("cards.DQ-01.title", f"{fmt(len(ids))} open orders have a planned date before their order date", n=len(ids)),
                          why=M("cards.DQ-01.why", "They count as past their planned day the moment they are created. Figures on this screen keep them, labelled."),
                          action=M("cards.DQ-01.action", "Label these records as likely urgent orders."), doer=M("common.teams.dq.name", "Data owner"), ids=ids, done=M("cards.done.labelled", "Record labelled")))
    ids2 = free("DQ-02", snap.noPlan)
    if ids2:
        cards.append(dict(rule="DQ-02", sev="dq", owner="dq", kind="orders", check="label", assign=["dq"],
                          title=M("cards.DQ-02.title", f"{fmt(len(ids2))} open orders have no planned date", n=len(ids2)),
                          why=M("cards.DQ-02.why", "Mostly Milkrun to ABC. They cannot be past their planned day or due today, so they are left out of those counts."),
                          action=M("cards.DQ-02.action", "Label these records as internal movements: not judged against a planned day."), doer=M("common.teams.dq.name", "Data owner"), ids=ids2, done=M("cards.done.labelled", "Record labelled")))
    
        # DQ-04 · Milkrun contents mismatch: received vs shipped by SKU + lot, shown once the order has been handed over
    ids4 = free("DQ-04", sorted(i for i in D.cm if D.o_hand[i] <= t))
    if ids4:
        dbl = sum(1 for i in ids4 if all(r[3] > 0 and r[2] == 2 * r[3] for r in D.cm[i]))
        cards.append(dict(rule="DQ-04", sev="dq", owner="dq", kind="orders", check="label", assign=["dq"],
                          title=M("cards.DQ-04.title", f"{fmt(len(ids4))} Milkrun order{'s' if len(ids4) > 1 else ''}: received and shipped contents differ", count=len(ids4), n=len(ids4)),
                          why=M("cards.DQ-04.why", f"Compared by SKU and vendor lot. On {fmt(dbl)} of them inbound is exactly 2× outbound, which points to how quantities were recorded (client answers Q25/Q30), not missing stock.", dbl=dbl),
                          action=M("cards.DQ-04.action", "Open the orders and check the source rows; label them, never change them."), doer=M("common.teams.dq.name", "Data owner"), ids=ids4, done=M("cards.done.labelled", "Record labelled")))
    
    # MGR-01 · yesterday's on-time below target (only known once that day has ended)
    y = day - 1
    if 16 <= y <= 22:
        n, late = D.late_by_day[dkey(y)]
        on = pct(n - late, n)
        if n >= 100 and on < cfg["ontime"] and y not in ctx.covered("MGR-01", t):
            cards.append(dict(rule="MGR-01", sev="late", owner="mgr", kind="days", check="review", assign=["mgr"],
                              title=M("cards.MGR-01.title", f"On-time for orders planned {day_label(y)} was {to_fixed(on, 1)}%", day=Day(y), pct=Fix(on, 1)),
                              why=M("cards.MGR-01.why", f"{fmt(late)} of {fmt(n)} orders left on a later day than planned. Target: {js_num(cfg['ontime'])}% or better. The planned day stands in for the collection day (assumption).", late=late, n=n, target=cfg['ontime']),
                              action=M("cards.MGR-01.action", "Review pickup windows with the slowest forwarders."), doer=M("common.teams.mgr.name", "Operations manager"), ids=[y],
                              done=M("cards.done.nextOnTime", "Next week’s on-time figure")))
    # IN-02 · high-value delivery waiting longer than the limit
    c = ctx.covered("IN-02", t)
    ids = [i for i in snap.dock if D.hv[i] and t - D.a_dock[i] > cfg["hvWait"] * 60 and t - D.a_dock[i] <= DQ_WAIT and i not in c]
    if ids:
        cards.append(dict(rule="IN-02", sev="late", owner="in", kind="asns", check="received", assign=["receiving"],
                          title=M("cards.IN-02.title", f"High-value delivery {D.asns[ids[0]][0]} has waited {hrs(t - int(D.a_dock[ids[0]]))} h at the dock", asn=D.asns[ids[0]][0], h=Fix((t - int(D.a_dock[ids[0]])) / 60, 1)),
                          why=M("cards.IN-02.why", f"Flagged high value in the inbound report. The limit for high-value deliveries is {js_num(cfg['hvWait'])} h.", h=cfg['hvWait']),
                          action=M("cards.IN-02.action", "Receive it before other deliveries."), doer=M("cards.doer.receivingThroughIn", "Receiving team, through the inbound supervisor"),
                          ids=ids, done=M("cards.done.receipt", "Receipt posted")))
    # IN-05 · returns (RMA) received in the last 24 h
    if "RMA" in D.types:
        rma = D.types.index("RMA")
        c = ctx.covered("IN-05", t)
        m = (D.a_type == rma) & D.a_has_gr & (D.a_gr <= t) & (D.a_gr > t - 1440)
        ids = [int(i) for i in np.flatnonzero(m) if int(i) not in c]
        if ids:
            cards.append(dict(rule="IN-05", sev="due", owner="in", kind="asns", check="manual", assign=["floor"],
                              title=M("cards.IN-05.title", f"{len(ids)} return{'s' if len(ids) > 1 else ''} (RMA) received in the last 24 h", count=len(ids), n=len(ids)),
                              why=M("cards.IN-05.why", "Returned goods can be damaged or wrong. They should be checked before they go to a shelf."),
                              action=M("cards.IN-05.action", "Inspect these returns before putaway."), doer=M("cards.doer.floorThroughIn", "Floor team, through the inbound supervisor"),
                              ids=ids, done=M("cards.done.floorTicks", "Floor team ticks the inspection")))
    # MGR-02 · forwarders with a high late share (week so far)
    c = ctx.covered("MGR-02", t)
    by = fwd_late(day, t)
    gs = sorted([(f, r) for f, r in by if r[0] >= cfg["fwdMin"] and 100 * r[1] / r[0] >= cfg["fwdLate"] and f not in c],
                key=lambda x: -x[1][1])
    if gs:
        n = len(gs)
        cards.append(dict(rule="MGR-02", sev="remind", owner="mgr", kind="fwds", check="review", assign=["mgr"],
                          title=M("cards.MGR-02.title", f"{n} forwarder{'s' if n > 1 else ''} handed over {js_num(cfg['fwdLate'])}%+ of their orders after the planned day this week", count=n, n=n, lim=cfg['fwdLate']),
                          why=M("cards.MGR-02.why", "Top: " + ", ".join(f"{D.fwds[f]} ({fmt(r[1])} of {fmt(r[0])})" for f, r in gs[:3]) + ". A ranking, not a cause. The planned day stands in for the collection day (assumption).",
                                items=[M("cards.MGR-02.item", f"{D.fwds[f]} ({fmt(r[1])} of {fmt(r[0])})", name=D.fwds[f], late=r[1], n=r[0]) for f, r in gs[:3]]),
                          action=M("cards.MGR-02.action", "In the weekly review, ask the Shipping team whether these were holds or late collections."), doer=M("common.teams.mgr.name", "Operations manager"),
                          ids=[f for f, _ in gs], done=M("cards.done.nextLateRate", "Next week’s share after planned day for these forwarders")))
    # MGR-03 · share of yesterday's receipts going to SEQ / HBS zones
    y = day - 1
    if 16 <= y <= 23 and y not in ctx.covered("MGR-03", t):
        m = D.a_has_gr & (D.a_gr // 1440 == y)
        n, k = int(D.a_line_n[m].sum()), int(D.a_line_seq[m].sum())
        if n >= 100 and 100 * k / n > cfg["zone"]:
            cards.append(dict(rule="MGR-03", sev="due", owner="mgr", kind="days", check="review", assign=["mgr", "in"],
                              title=M("cards.MGR-03.title", f"{to_fixed(pct(k, n), 1)}% of {day_label(y)}’s received lines went to SEQ / HBS zones", pct=Fix(pct(k, n), 1), day=Day(y)),
                              why=M("cards.MGR-03.why", f"Above the {js_num(cfg['zone'])}% limit ({fmt(k)} of {fmt(n)} lines). These zones hold less, so space can run out.", lim=cfg['zone'], k=k, n=n),
                              action=M("cards.MGR-03.action", "Check those zones have space for the next days."), doer=M("cards.doer.mgrWithIn", "Operations manager with the inbound supervisor"),
                              ids=[y], done=M("cards.done.reviewedIn", "Reviewed with the inbound supervisor")))
    # MGR-04 · yesterday's workload above the limit
    y = day - 1
    if 16 <= y <= 22 and y not in ctx.covered("MGR-04", t):
        wk = [work(d) for d in WEEK]
        av = sum(wk) / len(wk)
        v = work(y)
        if v > cfg["load"] * av:
            cards.append(dict(rule="MGR-04", sev="due", owner="mgr", kind="days", check="review", assign=["mgr", "plan"],
                              title=M("cards.MGR-04.title", f"{day_label(y)} carried {to_fixed(v / av, 2)}× the weekday average workload", day=Day(y), x=Fix(v / av, 2)),
                              why=M("cards.MGR-04.why", f"{fmt(v)} inbound + outbound lines against an average of {fmt(js_round(av))}. The limit is {js_num(cfg['load'])}×.", v=v, av=js_round(av), lim=cfg['load']),
                              action=M("cards.MGR-04.action", "Plan extra people for days like this; check the What-if."), doer=M("cards.doer.mgrWithPlan", "Operations manager with the planner"),
                              ids=[y], done=M("cards.done.reviewedStaff", "Reviewed in the staffing plan")))
    # MGR-05 · tomorrow's staffing (new file, so this rule stays separate; UX fix 20 passes the limits)
    from .rules_staffing import mgr05
    x = mgr05(day, t, cfg)
    if x and day not in ctx.covered("MGR-05", t):
        cards.append(x)
        
    cards = [c for c in cards if c["rule"] not in OFF]
    for c in cards:
        c["key"] = _key(c)
    ctx._cache[ck] = cards
    return cards


def work(d: int) -> int:
    D = get_dataset()
    return D.in_lines_day.get(dkey(d), 0) + D.out_lines_day.get(dkey(d), 0)


@lru_cache(maxsize=1024)
def fwd_late(day: int, t: int) -> tuple:
    """Per forwarder [orders, late] for orders planned 17 Aug .. yesterday and handed over by t (first-seen order)."""
    D = get_dataset()
    m = D.o_has_plan & (D.o_planned >= 16) & (D.o_planned < day) & (D.o_hand <= t)
    idx = np.flatnonzero(m)
    out: dict[int, list[int]] = {}
    for i in idx:
        r = out.setdefault(int(D.o_fwd[i]), [0, 0])
        r[0] += 1
        if D.o_hand[i] // 1440 > D.o_planned[i]:
            r[1] += 1
    return tuple((f, tuple(r)) for f, r in out.items())


# ---------------------------------------------------------------- task checks
def done_time(ctx: Ctx, check: str, i: int):
    D = ctx.D
    if check == "shipped":
        return int(D.o_hand[i])
    if check == "packed":
        return int(D.o_hand[i]) if not D.o_has_ready[i] else int(min(D.o_ready[i], D.o_hand[i]))
    if check == "received":
        return None if not D.a_has_gr[i] else int(D.a_gr[i])
    if check == "linked":
        return int(D.c_created[i])
    return None


def part_done(x: dict, a: str, t: int) -> bool:
    p = x.get("parts") or {}
    return p.get(a) is not None and p[a] <= t


def task_status(ctx: Ctx, x: dict, t: int) -> dict:
    if t < x["created"]:
        return {"st": "future", "label": M("cards.task.created", f"Created {when(x['created'])}", when=When(x['created'])), "n": 0, "tot": len(x["ids"])}
    if x["check"] == "manual":
        n = sum(1 for a in x["assign"] if part_done(x, a, t))
        if n == len(x["assign"]):
            return {"st": "done", "label": M("cards.task.doneTicked", "Done: every part ticked"), "n": n, "tot": len(x["assign"])}
        return {"st": "wait", "label": M("cards.task.inProgress", "In progress"), "n": n, "tot": len(x["assign"])}
    if x["check"] == "label":
        return {"st": "done", "label": M("cards.task.doneLabelled", "Done in the twin: records labelled"), "n": len(x["ids"]), "tot": len(x["ids"])}
    if x["check"] == "review":
        return {"st": "wait", "label": M("cards.task.nextWeek", "Checked against next week’s data (not in this replay)"), "n": 0, "tot": 1}
    n, last = 0, 0
    for i in x["ids"]:
        d = done_time(ctx, x["check"], i)
        if d is not None and d <= t:
            n += 1
            last = max(last, d)
    tot = len(x["ids"])
    left = tot - n
    if n == tot:
        at = -(-last // 60) * 60
        parts = x.get("parts") or {}
        acted = any(parts.get(a) is not None and parts[a] <= last for a in x["assign"])
        late = x.get("due") is not None and last > x["due"]
        lab = M("cards.task.resolved" if acted else "cards.task.cleared",
                f"{'Resolved after action' if acted else 'Cleared before anyone acted'} · seen in data {when(at)}", when=When(at))
        return {"st": "done", "out": "action" if acted else "self", "late": late, "at": at, "n": n, "tot": tot, "label": lab}
    lab = M("cards.task.partly", f"Partly resolved · {fmt(left)} of {fmt(tot)} still open", left=left, tot=tot) if n else M("cards.task.open", "Open · waiting for the data to show it resolved")
    return {"st": "wait", "n": n, "tot": tot, "left": left, "label": lab}


def floor_sup(x: dict) -> str:
    return "in" if x["rule"].startswith("IN") or x["rule"].startswith("DQ") else "out"


def sup_of(x: dict, a: str) -> str:
    """The role who ticks part a: the role itself, or the supervisor of a team."""
    return TEAM_SUP.get(a) or (floor_sup(x) if a == "floor" else a)


def can_tick(x: dict, a: str, role: str) -> bool:
    return sup_of(x, a) == role


def my_parts(x: dict, role: str) -> list[str]:
    return [a for a in x["assign"] if can_tick(x, a, role)]


def auto_closed(ctx: Ctx, x: dict, t: int) -> bool:
    return x["check"] in DATA_CHECK and t >= x["created"] and task_status(ctx, x, t)["st"] == "done"


def todo(ctx: Ctx, x: dict, role: str, t: int) -> bool:
    return t >= x["created"] and not auto_closed(ctx, x, t) and any(not part_done(x, a, t) for a in my_parts(x, role))


def same_before(ctx: Ctx, c: dict, t: int) -> list[dict]:
    return [x for x in ctx.store.tasks if c.get("grp") and x.get("grp") == c["grp"] and x["created"] <= t]


def prop_status(ctx: Ctx, p: dict, t: int) -> dict:
    tk = next((x for x in ctx.store.tasks if x.get("key") == p["key"] and p["created"] <= x["created"] <= t), None)
    if tk:
        return {"st": "approved", "task": tk}
    d = next((x for x in ctx.store.dismissed if x.get("key") == p["key"] and p["created"] <= x["created"] <= t), None)
    if d:
        return {"st": "dismissed", "d": d}
    return {"st": "waiting"}


def can_tick_any(x: dict, role: str) -> bool:
    return any(can_tick(x, a, role) for a in x["assign"])


def mine(x: dict, role: str) -> bool:
    return role in x["assign"] or any(TEAM_SUP.get(a) == role for a in x["assign"]) or (
        "floor" in x["assign"] and ((role == "in" and x["rule"].startswith("IN")) or (role == "out" and x["rule"].startswith("OUT"))))


def outcome(ctx: Ctx, c: dict, t: int) -> dict:
    """In Past mode: what happened after this card was shown at t (looking back from now)."""
    now = ctx.t
    hit = lambda x: x["rule"] == c["rule"] and t < x["created"] <= now and (x.get("key") == c["key"] or any(i in c["ids"] for i in x["ids"]))
    tk = next((x for x in ctx.store.tasks if hit(x)), None)
    if tk:
        st = task_status(ctx, tk, now)
        return {"k": "approved", "text": M("cards.out.early" if tk.get("early") else "cards.out.approved",
                f"✓ {'Acted on early' if tk.get('early') else 'Approved'} {when(tk['created'])} by the {ROLES[tk['by']]['short'].lower()} → {st['label']}",
                when=When(tk["created"]), who=M(f"common.teams.{tk['by']}.lower", ROLES[tk["by"]]["short"].lower()), status=st["label"])}
    d = next((x for x in ctx.store.dismissed if hit(x)), None)
    if d:
        return {"k": "dismissed", "text": M("cards.out.dismissed", f"⨯ Dismissed {when(d['created'])}: “{d['reason']}”", when=When(d["created"]), reason=reason_msg(d["reason"]))}
    if c["check"] in DATA_CHECK:
        last, ok = 0, True
        for i in c["ids"]:
            dt = done_time(ctx, c["check"], i)
            if dt is None or dt > now:
                ok = False
                break
            last = max(last, dt)
        if ok:
            return {"k": "self", "text": M("cards.out.self", f"○ No one acted · cleared on its own at {when(-(-last // 60) * 60)}", when=When(-(-last // 60) * 60))}
        return {"k": "open", "text": M("cards.out.stillOpen", "● No one acted · still open now")}
    return {"k": "open", "text": M("cards.out.none", "● No one acted on this card")}


# ---------------------------------------------------------------- tiers and projections
TIERS = {"now": [M("common.st.act", "Act now"), M("cards.tier.nowSub", "The problem exists now")], "prevent": [M("cards.tier.prevent", "Coming up today"), M("cards.tier.preventSub", "Will happen if nothing changes")],
         "review": [M("cards.tier.review", "Review this week"), M("cards.tier.reviewSub", "Patterns over days · 1 week of data")],
         "remind": [M("cards.tier.remind", "Reminders"), M("cards.tier.remindSub", "Still in the warehouse 2+ days after the planned day · not an alert")]}
TIER_ORDER = {"out": ["now", "prevent", "review", "remind"], "in": ["now", "prevent", "review", "remind"], "plan": ["prevent", "now", "review", "remind"],
              "mgr": ["review", "now", "prevent", "remind"], "dq": ["now", "prevent", "review", "remind"]}


def tier_of(c: dict, snap: Snap) -> dict:
    if c["rule"].startswith("MGR"):
        return {**c, "tier": "review"}
    if c["sev"] == "remind":
        return {**c, "tier": "remind"}
    if c["rule"] == "OUT-06" and snap.t % 1440 < 720:
        return {**c, "tier": "prevent", "trig": snap.day * 1440 + 720,
                "title": M("cards.OUT-06.titleNoon", c["title"].replace("are not fully packed", "must be packed by 12:00"), **getattr(c["title"], "params", {}))}
    return {**c, "tier": "now"}


def _num(x):
    return int(x) if isinstance(x, float) and x.is_integer() else x


def _avg(xs):
    xs = list(xs)
    return sum(xs) / (len(xs) or 1)


def est_r(f: dict, worst: int) -> dict:
    """A forecast (forecast.py) in the shape the cards and projection panels use: mid, lo, hi, worst, days."""
    if f["value"] is None:
        return {"mid": None, "lo": 0, "hi": worst, "worst": worst, "days": 0, "method": f["method"], "f": f}
    return {"mid": js_round(f["value"]), "lo": js_round(f["low"]), "hi": js_round(f["high"]), "worst": worst,
            "days": len(f["days"]), "method": f["method"], "f": f}


def project(ctx: Ctx, snap: Snap, T: int) -> dict:
    ck = ("proj", snap.t, T)
    if ck in ctx._cache:
        return ctx._cache[ck]
    # UX fix 14a: every projection comes from forecast.py (other days of the week, never the projected day itself)
    from .forecast import forecast
    D, t, day = ctx.D, snap.t, snap.day
    dT = day_of(T)
    pool = [i for i in snap.open if D.o_has_plan[i] and D.o_planned[i] < dT]
    past = est_r(forecast("past", t, T), len(pool))
    due = est_r(forecast("due", t, T), len(snap.due)) if dT == day else None
    shipped = int((D.o_has_plan & (D.o_planned == day) & (D.o_hand <= t)).sum())
    Dn = len(snap.due)
    N = shipped + Dn
    ontime = None
    if N >= 100:
        f = forecast("ontime", t, (day + 1) * 1440)
        ok = f["value"] is not None
        ontime = {"lo": 100 * shipped / N, "hi": 100, "mid": f["value"] if ok else None,
                  "mn": f["low"] if ok else None, "mx": f["high"] if ok else None,
                  "shipped": shipped, "D": Dn, "N": N, "method": f["method"], "f": f}
    dock_pass = sorted([{"i": i, "at": _num(int(D.a_dock[i]) + ctx.usual_min(i))} for i in snap.dock
                        if t < int(D.a_dock[i]) + ctx.usual_min(i) <= T and t - int(D.a_dock[i]) <= DQ_WAIT],
                       key=lambda x: x["at"])
    lanes = [[D.lane(ids[0]), len(ids)] for _, ids in
             group_by([i for i in pool if D.o_planned[i] >= day], lambda i: f"{D.o_country[i]}|{D.o_fwd[i]}")[:6]]
    res = {"T": T, "past": past, "due": due, "notPacked": len(snap.notPacked), "ontime": ontime, "dockPass": dock_pass, "lanes": lanes}
    ctx._cache[ck] = res
    return res


def upcoming(ctx: Ctx, snap: Snap) -> list[dict]:
    """Coming up cards: rules whose trigger can be predicted from what is known now."""
    D, cfg, t, day = ctx.D, ctx.cfg, snap.t, snap.day
    cards = []
    cut_t, mid_t = day * 1440 + cfg["cut"] * 60, (day + 1) * 1440
    if t < cut_t:
        c = ctx.covered("OUT-03", t)
        ids = [i for i in snap.due if i not in c]
        if ids:
            e = project(ctx, snap, cut_t)["due"]
            why = (M("cards.P-OUT-03.why", f"Orders still open at {js_num(cfg['cut'])}:00 need escalation then; the projection below says how many that usually leaves.", h=cfg['cut'])
                   if e and e["mid"] is not None else M("cards.P-OUT-03.whyUpTo", f"Up to {fmt(len(ids))} would need escalation at {js_num(cfg['cut'])}:00.", n=len(ids), h=cfg['cut']))
            from .forecast import text as ftext
            pj = ({"label": M("cards.P-OUT-03.proj", f"Projected still open at {js_num(cfg['cut'])}:00", h=cfg['cut']), "text": ftext(e["f"]),
                   "method": e["method"], "lowConf": bool(e["f"].get("lowConf"))} if e and e["mid"] is not None else None)
            cards.append(dict(tier="prevent", trig=cut_t, rule="OUT-03", sev="due", owner="out", kind="orders", check="shipped", assign=["transport"],
                              title=M("cards.P-OUT-03.title", f"{fmt(len(ids))} orders due today must leave before {js_num(cfg['cut'])}:00", n=len(ids), h=cfg['cut']), why=why,
                              action=M("cards.P-OUT-03.action", "Confirm today’s pickups now so these leave before the cut-off."), doer=M("cards.doer.transportConfirms", "Transport desk confirms pickups"),
                              ids=ids, done=M("cards.done.handed", "Order handed over"), proj=pj))
    c = ctx.covered("IN-01", t)
    soon = sorted([{"i": i, "at": _num(int(D.a_dock[i]) + ctx.usual_min(i))} for i in snap.dock
                   if t < int(D.a_dock[i]) + ctx.usual_min(i) <= t + 180 and t - int(D.a_dock[i]) <= DQ_WAIT and i not in c],
                  key=lambda x: x["at"])
    for x in soon[:3]:
        i = x["i"]
        a, ty = D.asns[i], D.types[D.a_type[i]]
        cards.append(dict(tier="prevent", trig=x["at"], rule="IN-01", sev="due", owner="in", kind="asns", check="received", assign=["receiving"],
                          title=M("cards.P-IN-01.title", f"ASN {a[0]} ({ty}) passes its usual time at {hhmm(int(x['at']))}", asn=a[0], ty=ty, at=Hm(int(x['at']))),
                          why=M("cards.P-IN-01.why", f"Docked {when(int(D.a_dock[i]))}. 90% of {ty} deliveries are received within {js_num(ctx.usual_min(i) / 60)} h.", at=When(int(D.a_dock[i])), ty=ty, u=ctx.usual_min(i) / 60),
                          action=M("cards.P-IN-01.action", "Start receiving it before it goes over."), doer=M("cards.doer.receivingLead", "Receiving team lead"), ids=[i], done=M("cards.done.receipt", "Receipt posted")))
    c = ctx.covered("IN-04", t)
    milk = cfg["milk"]
    m = D.c_has_gr & (D.c_gr <= t) & (D.c_gr > t - milk) & (D.c_gr + milk <= t + 60) & (D.c_created > t)
    ids = [int(i) for i in np.flatnonzero(m) if int(i) not in c]
    if ids:
        first = int(min(D.c_gr[i] for i in ids) + milk)
        cards.append(dict(tier="prevent", trig=first, rule="IN-04", sev="due", owner="in", kind="cartons", check="linked", assign=["admin"],
                          title=M("cards.P-IN-04.title", f"{fmt(len(ids))} Milkrun cartons pass {js_num(milk / 60)} h without an order from {hhmm(first)}", n=len(ids), h=milk / 60, at=Hm(first)),
                          why=M("cards.P-IN-04.why", "They cannot ship until an order exists."), action=M("cards.P-IN-04.action", "Get the outbound orders created now."),
                          doer=M("cards.doer.adminCreates", "Admin team creates the order"), ids=ids, done=M("cards.done.linked", "Order linked to the carton")))
    if 16 <= day <= 20 and day not in ctx.covered("MGR-01", t):
        p = project(ctx, snap, mid_t)["ontime"]
        if p and p["mid"] is not None and p["mn"] < cfg["ontime"]:
            cards.append(dict(tier="prevent", trig=mid_t, rule="MGR-01", sev="late", owner="mgr", kind="days", check="review", assign=["mgr", "out"],
                              title=M("cards.P-MGR-01.title", f"Today’s on time is projected to end under the {js_num(cfg['ontime'])}% target", target=cfg['ontime']),
                              why=M("cards.P-MGR-01.why", f"Target {js_num(cfg['ontime'])}%. {fmt(p['shipped'])} of {fmt(p['N'])} orders planned today have left; {fmt(p['D'])} are still open.", target=cfg['ontime'], shipped=p['shipped'], n=p['N'], open=p['D']),
                              action=M("cards.P-MGR-01.action", "Ask the outbound supervisor to put today’s pickups first."), doer=M("cards.doer.mgrWithOut", "Operations manager with the outbound supervisor"),
                              ids=[day], done=M("cards.done.todayOnTime", "Today’s on-time figure"),
                              proj={"label": M("cards.P-MGR-01.proj", "Projected on time by midnight"), "text": __import__("app.forecast", fromlist=["text"]).text(p["f"]),
                                    "method": p["method"], "lowConf": bool(p["f"].get("lowConf"))}))
    for c in cards:
        c["key"] = _key(c, "P|")
    return cards


def all_cards(ctx: Ctx, snap: Snap) -> list[dict]:
    ck = ("all", snap.t)
    if ck not in ctx._cache:
        from .teams import apply_teams  # manager's "who is in charge" choices from Settings
        ctx._cache[ck] = apply_teams(ctx.cfg, [tier_of(c, snap) for c in rules(ctx, snap)] + upcoming(ctx, snap))
    return ctx._cache[ck]


def next_card_for(ctx: Ctx, role: str, t: int):
    u, n = t + 60, 0
    while u <= T1 and n < 72:
        cs = [c for c in rules(ctx, snapshot(u)) if c["owner"] == role or c.get("proposer") == role]
        if cs:
            return {"t": u, "c": cs[0]}
        u += 60
        n += 1
    return None


# ---------------------------------------------------------------- KPIs
def kpi_fns(ctx: Ctx) -> dict[str, Callable[[Snap], float]]:
    D, cfg = ctx.D, ctx.cfg
    return {
        "past": lambda s: len(s.past),
        "notPacked": lambda s: len(s.notPacked),
        "due": lambda s: len(s.due),
        "packedDue": lambda s: 100 * (len(s.due) - len(s.notPacked)) / len(s.due) if s.due else 100,
        "topGroup": lambda s: (len(g[0][1]) if (g := group_by(s.past, lambda i: f"{D.o_country[i]}|{D.o_fwd[i]}")) else 0),
        "fwd20": lambda s: len([g for g in group_by(s.past, lambda i: int(D.o_fwd[i])) if len(g[1]) >= cfg["fwd"]]),
        "dock": lambda s: len(s.dock),
        "dockOver": lambda s: sum(1 for i in s.dock if s.t - D.a_dock[i] > ctx.usual_min(i)),
        "stuck": lambda s: sum(1 for i in s.dock if s.t - D.a_dock[i] > DQ_WAIT),
        "noPlan": lambda s: len(s.noPlan),
        "early": lambda s: sum(1 for i in s.open if D.o_has_plan[i] and D.o_planned[i] < day_of(int(D.o_created[i]))),
        "milkIn": lambda s: int((D.c_has_gr & (D.c_gr <= s.t) & (D.c_hand > s.t)).sum()),
    }


def last_weekday(day: int):
    D = get_dataset()
    for y in range(day - 1, 15, -1):
        r = D.late_by_day.get(dkey(y))
        if r and r[0] >= 100:
            return y
    return None


def on_time(y: int):
    r = get_dataset().late_by_day.get(dkey(y))
    return 100 * (r[0] - r[1]) / r[0] if r else None
