"""Screen: Rules catalogue (view id "rules").
"""
from __future__ import annotations

from ..i18n import Hm, M, RM
from ..engine import all_cards, Ctx, Snap
from ..fmt import hhmm, js_num
from .common import R


RULES = [
    ["IN-01", M("rules.r.in01", "Docked, not received in usual time"), "in", "live"], ["IN-02", M("rules.r.in02", "High-value delivery waiting too long"), "in", "live"],
    ["IN-03", M("rules.r.in03", "Received quantity differs"), "in", M("rules.r.in03note", "Checked: 0 of 36,533 lines flagged this week")], ["IN-04", M("rules.r.in04", "Milkrun carton, no order"), "in", "live"],
    ["IN-05", M("rules.r.in05", "Returns (RMA) received"), "in", "live"],
    ["OUT-01", M("rules.r.out01", "Reminder: 2+ days past planned day (top group)"), "out", "live"], ["OUT-02", M("rules.r.out02", "Created late on its planned day"), "out", M("rules.r.off", "Off: client advice (4 Dec), the planned date alone is not a lateness signal")],
    ["OUT-03", M("rules.r.out03", "Not handed over by the cut-off"), "out", "live"], ["OUT-04", M("rules.r.out04", "Reminder: forwarder with many 2+ days past planned day"), "out", "live"],
    ["OUT-05", M("rules.r.out05", "Reminder: country with many 2+ days past planned day"), "out", "live"], ["OUT-06", M("rules.r.out06", "Due today, not fully packed (planner proposes)"), "out", "live"],
    ["DQ-01", M("rules.r.dq01", "Planned before created"), "dq", "live"], ["DQ-02", M("rules.r.dq02", "No planned date"), "dq", "live"], ["DQ-03", M("rules.r.dq03", "Dock with no receipt (120 h+)"), "dq", "live"],
    ["DQ-04", M("rules.r.dq04", "Contents mismatch"), "dq", "live"], ["DQ-05", M("rules.r.dq05", "Clock drift (+8 h)"), "dq", M("rules.r.dq05note", "Resolved on load")],
    ["DQ-06", M("rules.r.dq06", "Identical rows: mark as checked, nothing is deleted"), "dq", M("rules.r.dq06note", "Count on Data checks")], ["DQ-07", M("rules.r.dq07", "Missing fields"), "dq", M("rules.r.dq07note", "Counts on Data checks")],
    ["MGR-01", M("rules.r.mgr01", "On-time below target"), "mgr", "live"], ["MGR-02", M("rules.r.mgr02", "Reminder: forwarder with a high share after the planned day"), "mgr", "live"],
    ["MGR-03", M("rules.r.mgr03", "Receipts to SEQ / HBS above limit"), "mgr", "live"], ["MGR-04", M("rules.r.mgr04", "Workload above limit"), "mgr", "live"],
    ["MGR-05", M("rules.r.mgr05", "Tomorrow’s people: book extra or say how many can be lent (day before)"), "mgr", "live"],
]


def v_rules(ctx: Ctx, snap: Snap, p: dict) -> dict:
    cfg = ctx.cfg
    live: dict[str, int] = {}
    for c in all_cards(ctx, snap):
        live[c["rule"]] = live.get(c["rule"], 0) + 1
    j = js_num
    lim = {"IN-02": f"{j(cfg['hvWait'])} h", "IN-04": M("rules.lim.min", f"{j(cfg['milk'])} min", v=j(cfg['milk'])), "OUT-02": M("rules.lim.after", f"after {j(cfg['created'])}:00", h=j(cfg['created'])), "OUT-03": f"{j(cfg['cut'])}:00",
           "OUT-04": M("rules.lim.orders", f"{j(cfg['fwd'])}+ orders", v=j(cfg['fwd'])), "OUT-05": M("rules.lim.orders", f"{j(cfg['ctry'])}+ orders", v=j(cfg['ctry'])), "MGR-01": f"< {j(cfg['ontime'])}%", "MGR-02": M("rules.lim.late", f"{j(cfg['fwdLate'])}%+ after planned day", v=j(cfg['fwdLate'])),
           "MGR-03": f"> {j(cfg['zone'])}%", "MGR-04": f"> {j(cfg['load'])}×",  "MGR-05": M("rules.lim.staff", f"from {j(cfg['staffHour'])}:00 · vs 20 people", h=j(cfg['staffHour'])), "IN-01": M("rules.lim.usual", "usual time"), "DQ-03": "120 h"}
    grp = [["in", M("rules.grp.in", "Inbound · inbound supervisor approves")], ["out", M("rules.grp.out", "Outbound · outbound supervisor approves, planner proposes")],
           ["dq", M("rules.grp.dq", "Data checks · labels only, no floor alert")], ["mgr", M("rules.grp.mgr", "Manager reviews · operations manager decides")]]
    n_live = sum(1 for r in RULES if r[3] == "live")
    firing = len(live)
    kpi_reg = [
        [M("rules.kpi.ontime", "On time"), M("rules.kpi.ontimeDef", "Share of orders planned for a day that were handed over on that calendar day"), M("rules.kpi.ontimeWho", "Outbound sup., Ops manager"), M("rules.kpi.ontimeTarget", f"Target {j(cfg['ontime'])}% (proposed)", v=j(cfg['ontime']))],
        [M("common.glossary.late.w", "After planned day"), M("rules.kpi.lateDef", "Handed over on a later calendar day than the Planned Post Date. The planned day stands in for the collection day (assumption WA-05), so it is a signal to review, not proof of lateness"), M("rules.kpi.all", "All"), M("rules.kpi.lateTarget", "Client: not a lateness signal on its own (Round 2, 4 Dec)")],
        [M("rules.kpi.past", "Past planned day"), M("rules.kpi.pastDef", "Open orders whose planned day has passed"), M("rules.kpi.pastWho", "Outbound sup., Planner, Ops manager"), M("rules.kpi.baseline", "Baseline: week average at that hour")],
        [M("rules.kpi.notPacked", "Due today, not packed"), M("rules.kpi.notPackedDef", "Planned for today with cartons still to pack"), M("rules.kpi.notPackedWho", "Outbound sup., Planner"), M("rules.kpi.baseline", "Baseline: week average at that hour")],
        [M("rules.kpi.wait", "Waiting longer than usual"), M("rules.kpi.waitDef", "Docked, not received, past the time 90% of that delivery type finish within"), M("common.teams.in.short", "Inbound sup."), M("rules.kpi.baseline", "Baseline: week average at that hour")],
        [M("rules.kpi.load", "Workload"), M("rules.kpi.loadDef", "Inbound + outbound lines in a day"), M("rules.kpi.loadWho", "Ops manager, Planner"), M("rules.kpi.loadLimit", f"Limit {j(cfg['load'])}× the weekday average (proposed)", v=j(cfg['load']))],
        [M("rules.kpi.dq", "Suspect records open"), M("rules.kpi.dqDef", "Orders and deliveries caught by the data checks, not yet labelled"), M("common.teams.dq.name", "Data owner"), M("rules.kpi.dqTarget", "Target: falling")],
    ]
    return {"lead": RM("rules.lead", R((f"{n_live} of {len(RULES)} rules run on the data; {firing} {'is' if firing == 1 else 'are'} raising a card at {hhmm(snap.t)}.", True),
                         " A rule only raises a card; a person always approves or dismisses it. The operations manager sets the limits on Settings."),
                       live=n_live, all=len(RULES), count=firing, n=firing, at=Hm(snap.t)),
            "groups": [{"lab": lab, "rules": [{"id": r[0], "name": r[1], "lim": lim.get(r[0], "–"), "live": r[3] == "live", "note": r[3], "now": live.get(r[0], 0)}
                                              for r in RULES if r[2] == o]} for o, lab in grp],
            "kpiReg": kpi_reg}
