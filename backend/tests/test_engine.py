"""Headline numbers from the prototype, checked against the backend.

Run from backend/:  pytest -q
These values were verified against the original single-file prototype (twin.html).
"""
from pathlib import Path

import pytest

from app import service as svc
from app.engine import Ctx, all_cards, snapshot
from app.state import Store

FRI_0900 = 20 * 1440 + 540   # Fri 21 Aug 09:00


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "state.json")


def test_snapshot_fri_0900():
    s = snapshot(FRI_0900)
    assert (len(s.open), len(s.past), len(s.due), len(s.later), len(s.noPlan), len(s.notPacked), len(s.dock)) == (3744, 1460, 1652, 612, 20, 81, 3)


def test_cards_fri_0900(store):
    cards = all_cards(Ctx(store=store, t=FRI_0900), snapshot(FRI_0900))
    titles = {c["rule"]: c["title"] for c in cards if c.get("tier") != "prevent"}
    assert titles["OUT-01"] == "313 orders to HK with FORWARDER 013 are past their planned day"
    assert titles["MGR-01"] == "On-time for orders planned Thu 20 Aug was 61.1%"
    assert [c["rule"] for c in cards].count("MGR-01") == 2   # yesterday's review + today's prevent card


def test_whatif_plus20():
    w = svc.get_whatif(20)
    assert w["typical"]["n"] == 29 and w["typical"]["range"] == "range 27–32"
    assert w["busiest"]["n"] == 37


def test_approve_then_card_is_covered(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    c = next(c for c in all_cards(Ctx(store=store, t=FRI_0900), snapshot(FRI_0900)) if c["rule"] == "OUT-01")
    r = svc.approve(FRI_0900, "out", c["key"], ["out"], None)
    assert r["toast"].startswith("Added to Tasks · OUT-01")
    after = all_cards(Ctx(store=store, t=FRI_0900), snapshot(FRI_0900))
    assert not any(x["key"] == c["key"] for x in after)
    svc.undo(r["undo"])
    assert not store.tasks


def test_approve_sends_to_card_team(store, monkeypatch):
    """UX fix 1: the card's team is the default; its supervisor ticks the team's part."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    c = next(c for c in all_cards(Ctx(store=store, t=FRI_0900), snapshot(FRI_0900)) if c["rule"] == "OUT-01")
    assert c["assign"] == ["transport"] and c["doer"].startswith("Transport desk")
    r = svc.approve(FRI_0900, "out", c["key"], c["assign"], None)
    assert r["toast"] == "Added to Tasks · OUT-01 sent to Transport desk"
    x = store.tasks[0]
    assert x["assign"] == ["transport"]
    with pytest.raises(svc.ActionError):
        svc.tick(FRI_0900, "in", x["id"], "transport")
    assert svc.tick(FRI_0900, "out", x["id"], "transport")["toast"] == "OUT-01 · Transport desk part marked done"


def test_in04_goes_to_dsv_admin(store, monkeypatch):
    """IN-04's card says "DSV admin creates the order": the dialog pre-selects DSV admin; the inbound supervisor ticks it."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    t = 17 * 1440 + 15 * 60   # Mon 18 Aug 15:00, first hour IN-04 fires
    c = next(c for c in all_cards(Ctx(store=store, t=t), snapshot(t)) if c["rule"] == "IN-04")
    assert c["assign"] == ["admin"] and c["doer"].startswith("DSV admin")
    x_id = svc.approve(t, "in", c["key"], c["assign"], None)["undo"]["id"]
    with pytest.raises(svc.ActionError):
        svc.tick(t, "dq", x_id, "admin")
    assert svc.tick(t, "in", x_id, "admin")["toast"] == "IN-04 · DSV admin part marked done"


def _out01(store):
    return next(c for c in all_cards(Ctx(store=store, t=FRI_0900), snapshot(FRI_0900)) if c["rule"] == "OUT-01")


def test_manager_changes_rule_teams(store, monkeypatch):
    """I24: the manager sends OUT-01 to several teams on Settings; card, Who-does-it line and approval follow."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    with pytest.raises(svc.ActionError):
        svc.save_cfg(FRI_0900, "out", {"team": {"OUT-01": ["plan"]}})
    for bad in ({"OUT-01": []}, {"OUT-01": ["nobody"]}, {"XX-99": ["plan"]}):
        with pytest.raises(svc.ActionError):
            svc.save_cfg(FRI_0900, "mgr", {"team": bad})
    r = svc.save_cfg(FRI_0900, "mgr", {"team": {"OUT-01": ["floor", "plan"]}})
    assert r["toast"] == "1 rule team saved"
    c = _out01(store)
    assert c["assign"] == ["plan", "floor"] and c["doer"] == "Planner and Floor team"
    assert store.log[-1]["msg"] == "Changed who OUT-01 goes to: Transport desk → Planner and Floor team"
    svc.approve(FRI_0900, "out", c["key"], c["assign"], None)
    assert store.tasks[0]["assign"] == ["plan", "floor"]
    svc.undo(r["undo"])
    assert _out01(store)["assign"] == ["transport"]


def test_rule_team_default_and_reset(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    assert svc.save_cfg(FRI_0900, "mgr", {"team": {"OUT-01": ["transport"]}})["toast"] == "No changes"
    svc.save_cfg(FRI_0900, "mgr", {"team": {"DQ-03": ["dq"]}})
    assert store.cfg["team"] == {"DQ-03": ["dq"]}
    svc.reset_cfg(FRI_0900, "mgr")
    assert store.cfg["team"] == {}
    from app.state import CFG_DEF
    assert CFG_DEF["team"] == {}


def test_only_manager_changes_limits(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    with pytest.raises(svc.ActionError):
        svc.save_cfg(FRI_0900, "out", {"cut": 17})
    assert svc.save_cfg(FRI_0900, "mgr", {"cut": 17})["toast"] == "1 limit saved"


def test_priorities_goal_and_packing_per_role(store, monkeypatch):
    """UX fix 2: every role gets its own goal bar (now, target, projection) and packing groups only for planner and outbound."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    seen = set()
    for role in ["in", "out", "plan", "mgr", "dq"]:
        d = svc.frame(FRI_0900, None, role, "priorities", {})["data"]
        g = d["goal"]
        assert g["now"] is not None and g["target"] is not None and g["proj"] is not None, role
        seen.add(g["lab"])
        assert (d["packing"] is not None) == (role in ("plan", "out")), role
        affected = [c["nIds"] for grp in d["groups"] for c in grp["cards"] if grp["k"] == "now"]
        assert affected == sorted(affected, reverse=True), role   # ranked by orders or deliveries affected
    assert len(seen) == 5
    assert "atrisk" not in [v for g in svc.meta()["navGroups"] for v in g[2]]
