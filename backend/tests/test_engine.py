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
    # Client 4 Dec: a reminder from 2+ days after the planned day (the 313 HK orders are only 1 day past, so not shown)
    assert titles["OUT-01"] == "119 orders to US with FORWARDER 080 are still in the warehouse 2+ days after their planned day"
    assert {c["rule"]: c["sev"] for c in cards}["OUT-01"] == "remind" and "OUT-02" not in titles
    assert titles["MGR-01"] == "On-time for orders planned Thu 20 Aug was 61.1%"
    assert [c["rule"] for c in cards].count("MGR-01") == 2   # yesterday's review + today's prevent card


def test_whatif_plus20():
    # UX fix 7: lines per person from weekdays (603), so 0% = today's 20 on a typical weekday (was 29 / 27–32 / 37 on 7 days)
    w = svc.get_whatif(20)
    assert w["typical"]["n"] == 24 and w["typical"]["range"] == "22–27"
    assert w["busiest"] == {"day": "Tue", "n": 31}
    assert w["sum"] == "Tue: 18,419 lines ÷ 603 per person = 31 people"
    assert svc.get_whatif(0)["typical"]["n"] == 20


def test_approve_then_card_is_covered(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    c = next(c for c in all_cards(Ctx(store=store, t=FRI_0900), snapshot(FRI_0900)) if c["rule"] == "OUT-01")
    r = svc.approve(FRI_0900, "out", c["key"], ["out"], None)
    assert r["toast"].startswith("Moved to In progress · OUT-01")   # UX fix 17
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
    assert r["toast"] == "Moved to In progress · OUT-01 sent to Transport desk"
    x = store.tasks[0]
    assert x["assign"] == ["transport"]
    with pytest.raises(svc.ActionError):
        svc.tick(FRI_0900, "in", x["id"], "transport")
    assert svc.tick(FRI_0900, "out", x["id"], "transport")["toast"] == "OUT-01 · Transport desk part marked done"


def test_in04_goes_to_dsv_admin(store, monkeypatch):
    """IN-04's card says "Admin team creates the order": the dialog pre-selects the admin team; the inbound supervisor ticks it."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    t = 17 * 1440 + 15 * 60   # Mon 18 Aug 15:00, first hour IN-04 fires
    c = next(c for c in all_cards(Ctx(store=store, t=t), snapshot(t)) if c["rule"] == "IN-04")
    assert c["assign"] == ["admin"] and c["doer"].startswith("Admin team")
    x_id = svc.approve(t, "in", c["key"], c["assign"], None)["undo"]["id"]
    with pytest.raises(svc.ActionError):
        svc.tick(t, "dq", x_id, "admin")
    assert svc.tick(t, "in", x_id, "admin")["toast"] == "IN-04 · Admin team part marked done"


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
        assert g["nowWhat"] and g["targetWhat"] and g["projWhat"], role   # every value says what it counts
        seen.add(g["lab"])
        assert (d["packing"] is not None) == (role in ("plan", "out")), role
        affected = [c["nIds"] for grp in d["groups"] for c in grp["cards"] if grp["k"] == "now"]
        assert affected == sorted(affected, reverse=True), role   # ranked by orders or deliveries affected
    assert len(seen) == 5
    out = svc.frame(FRI_0900, None, "out", "priorities", {})["data"]["goal"]
    assert (out["nowText"], out["nowWhat"]) == ("2.8%", "handed over so far")   # I35: measured shares show 1 decimal
    assert "2.8% handed over so far" in out["sentence"] and "now 2.8%" not in out["sentence"]
    assert "atrisk" not in [v for g in svc.meta()["navGroups"] for v in g[2]]


def _approved_out01(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    c = _out01(store)
    svc.approve(FRI_0900, "out", c["key"], c["assign"], FRI_0900 + 180)
    return store.tasks[0]


def _row(store, role, task_id):
    return svc.frame(FRI_0900, None, role, "tasks", {})["data"]["rows"][task_id]


def test_edit_task_due_team_note_with_history_and_undo(store, monkeypatch):
    """UX fix 4: edit due, team and add a note; each change is in the task history; Undo restores it."""
    x = _approved_out01(store, monkeypatch)
    with pytest.raises(svc.ActionError):          # not on the task and did not set it
        svc.edit_task(FRI_0900, "dq", x["id"], note="hello")
    r = svc.edit_task(FRI_0900, "out", x["id"], due=FRI_0900 + 300, assign=["transport", "plan"], note="Call FORWARDER 013 first")
    assert x["due"] == FRI_0900 + 300 and x["assign"] == ["transport", "plan"]
    hist = [h["what"] for h in _row(store, "out", x["id"])["history"]]
    assert "Due changed to Fri 21 Aug 14:00" in hist
    assert "Team changed to Transport desk and Planner" in hist
    assert "Note: “Call FORWARDER 013 first”" in hist
    svc.undo(r["undo"])
    assert x["due"] == FRI_0900 + 180 and x["assign"] == ["transport"] and not x.get("notes") and not x.get("edits")
    assert svc.edit_task(FRI_0900, "out", x["id"])["toast"] == "No changes"


def test_cancel_task_and_undo(store, monkeypatch):
    """UX fix 4: cancelling removes the task (its card comes back); Undo brings the task back."""
    x = _approved_out01(store, monkeypatch)
    key = x["key"]
    assert _out01(store)["key"] != key                      # the approved group is covered by the task
    with pytest.raises(svc.ActionError):
        svc.cancel_task(FRI_0900, "in", x["id"])
    r = svc.cancel_task(FRI_0900, "out", x["id"])
    assert r["toast"] == "OUT-01 cancelled" and not store.tasks and store.s["cancelled"][0]["id"] == x["id"]
    assert _out01(store)["key"] == key                      # card is back on Priorities
    assert x["id"] not in svc.frame(FRI_0900, None, "out", "tasks", {})["data"]["rows"]
    svc.undo(r["undo"])
    assert [y["id"] for y in store.tasks] == [x["id"]] and not store.s["cancelled"] and "cancelled" not in x


def test_task_page_tabs_status_and_link(store, monkeypatch):
    x = _approved_out01(store, monkeypatch)
    d = svc.frame(FRI_0900, None, "out", "tasks", {})["data"]
    tabs = {tb["k"]: tb["ids"] for tb in d["tabs"]}
    assert x["id"] in tabs["mine"] and x["id"] in tabs["assigned"] and x["id"] in tabs["open"] and not tabs["done"]
    row = d["rows"][x["id"]]
    assert row["status"]["word"] == "To do" and row["source"] == "OUT-01" and row["team"] == "Transport desk"
    assert row["progress"]["text"].startswith("0 of ") and row["progress"]["text"].endswith("orders handed over")
    assert svc.frame(FRI_0900 + 200, None, "out", "tasks", {})["data"]["rows"][x["id"]]["status"]["word"] == "Act now"   # UX fix 8: was "Overdue"
    svc.new_task(FRI_0900, "in", "Recount the oldest delivery", ["in"], None, "", "0000032060")
    y = store.tasks[-1]
    assert y["link"]["kind"] == "asn" and _row(store, "in", y["id"])["source"] == "Added by hand"
    with pytest.raises(svc.ActionError):
        svc.new_task(FRI_0900, "in", "Bad link", ["in"], None, "", "nope-123")


def test_task_routes_in_both_servers():
    from app import dev_server, main
    paths = {r.path for r in main.app.routes}
    assert {"/api/actions/task-edit", "/api/actions/task-cancel"} <= paths
    import inspect
    src = inspect.getsource(dev_server._post)
    assert '"task-edit"' in src and '"task-cancel"' in src


def test_task_status_five_words_from_backend(store, monkeypatch):
    """UX fix 4b: the backend works out each task's status, word and icon; the page only shows them."""
    x = _approved_out01(store, monkeypatch)                                     # data-checked, due 12:00
    svc.tick(FRI_0900, "out", x["id"], "transport")                             # every part ticked, data not there yet
    svc.new_task(FRI_0900, "in", "Nothing ticked yet", ["in", "out"], None)
    todo_id = store.tasks[-1]["id"]
    svc.new_task(FRI_0900, "in", "One of two parts ticked", ["in", "out"], None)
    prog_id = store.tasks[-1]["id"]
    svc.tick(FRI_0900, "in", prog_id, "in")
    svc.new_task(FRI_0900, "in", "Every part ticked", ["in"], None)
    done_id = store.tasks[-1]["id"]
    svc.tick(FRI_0900, "in", done_id, "in")
    svc.new_task(FRI_0900, "in", "Past its due time", ["in"], FRI_0900 + 30)
    over_id = store.tasks[-1]["id"]
    d = svc.frame(FRI_0900 + 60, None, "in", "tasks", {})["data"]
    want = {todo_id: ("todo", "To do", "info"), prog_id: ("progress", "In progress", "info"),   # UX fix 8: shown as one of four states
            x["id"]: ("waitdata", "Waiting for data", "info"), done_id: ("done", "Done", "ok"),
            over_id: ("over", "Act now", "act")}
    for i, (st, word, icon) in want.items():
        assert d["rows"][i]["status"] == {"st": st, "word": word, "state": icon}, word
    by_status = next(tb for tb in d["tabs"] if tb["k"] == "open")["grouped"]["status"]
    assert [g for g, _ in by_status] == ["Act now", "To do", "In progress", "Waiting for data"]


def test_goal_status_three_states_and_lower_is_better():
    """UX fix 2b: On track / At risk / Behind from the projection, the target and the at-risk margin (default 5 points)."""
    from app.screens.priorities import goal_status
    from app.state import CFG_DEF
    m = CFG_DEF["atRisk"]
    assert m == 5
    assert goal_status(76, 70, "up", m, "by 18:00")["text"] == "On track: heading for 76% by 18:00 (target 70%)"
    assert goal_status(68, 70, "up", m, "by 18:00")["text"] == "At risk: heading for 68%, 2 points short of 70%"
    assert goal_status(61, 70, "up", m, "by 18:00")["text"] == "Behind: heading for 61%, 9 points short of 70%"
    assert [goal_status(p, 70, "up", m, "")["st"] for p in (70, 65, 64.4)] == ["ok", "soon", "act"]   # margin edge, rounded
    issues = ("open issue", "open issues")
    s = goal_status(36, 0, "down", m, "by 18:00", issues)
    assert (s["st"], s["text"]) == ("act", "Behind: heading for 36 open issues by 18:00 (target 0)")
    assert goal_status(4, 0, "down", m, "by 18:00", issues)["st"] == "soon"   # count goal: 5 items when 10% of target is smaller
    assert goal_status(0, 0, "down", m, "by 18:00", issues)["text"] == "On track: heading for 0 open issues by 18:00 (target 0)"
    assert goal_status(108, 100, "down", m, "", issues)["st"] == "soon" and goal_status(111, 100, "down", m, "", issues)["st"] == "act"  # 10% of 100


def test_at_risk_margin_is_a_manager_limit(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    with pytest.raises(svc.ActionError):
        svc.save_cfg(FRI_0900, "out", {"atRisk": 10})
    svc.save_cfg(FRI_0900, "mgr", {"atRisk": 10})
    g = svc.frame(FRI_0900, None, "out", "priorities", {})["data"]["goal"]
    assert g["statusText"].split(":")[0] in ("On track", "At risk", "Behind")
    rows = {r["k"]: r for r in svc.frame(FRI_0900, None, "mgr", "settings", {})["data"]["rows"]}
    assert rows["atRisk"]["value"] == 10 and rows["atRisk"]["def"] == 5 and rows["atRisk"]["changed"]


def test_dashboard_per_role(store, monkeypatch):
    """UX fix 5: every role gets 4 KPI tiles with a target or usual level, a main chart with actual, usual (or target)
    and projection, ranked stuck bars coloured only over the limit, a pipeline, and the top 3 from Priorities."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    assert svc.meta()["navGroups"][0][2] == ["work", "dashboard"]   # UX fix 17: one Work page, shown as Tasks and first (UX fix 18)
    assert "shift" not in [v[0] for v in svc.meta()["views"]]
    # UX fix 11: each role has 4-6 own screens, Home first; every other screen is under "More" (2 clicks at most)
    m = svc.meta()
    every = [v[0] for v in m["views"]]
    for role, own in m["roleViews"].items():
        assert role in m["roles"] and own[:2] == ["work", "dashboard"] and 4 <= len(own) <= 6 and set(own) <= set(every)
        assert set(own) | {v for g in m["navGroups"] for v in g[2]} == set(every)
    assert set(m["roleViews"]) == set(m["roles"])
    for T in (FRI_0900, 17 * 1440 + 180):
        for role in ["in", "out", "plan", "mgr", "dq"]:
            d = svc.frame(T, None, role, "dashboard", {})["data"]
            assert len(d["tiles"]) == 4, role
            for k in d["tiles"]:
                assert k["bullet"]["now"] is not None and k["bullet"]["target"] is not None, (role, k["lab"])
                assert k["word"] and (k["st"] in ("ok", "info") or k["word"] in ("Coming up", "Act now", "Review")), (role, k["lab"])
            c = d["chart"]
            assert c["actual"] and c["proj"] and (c["usual"] or c["target"] is not None), role
            ns = [r["n"] for r in d["stuck"]["rows"]]
            assert ns == sorted(ns, reverse=True) and len(ns) <= 5, role
            lim = d["stuck"]["limitFrac"]
            assert all(r["over"] == (lim is not None and r["frac"] >= lim - 1e-9) for r in d["stuck"]["rows"]), role
            assert len(d["pipe"]) >= 2 and len(d["need"]["items"]) <= 3, role
    out = svc.frame(FRI_0900, None, "out", "dashboard", {})["data"]
    assert [k["valText"] for k in out["tiles"]][:3] == ["1,460", "81", "313"]       # same numbers as the KPIs they reuse


def test_frames_route_matches_single_frames(store, monkeypatch):
    """UX fix 6b: /api/frames returns several hours at once, each exactly what /api/frame returns; both servers have it."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    ats = [FRI_0900 - 120, None, FRI_0900 + 60]
    assert svc.parse_ats(f"{FRI_0900 - 120},now,{FRI_0900 + 60}") == ats
    got = svc.frames(FRI_0900, ats, "out", "priorities", {})["frames"]
    for a, f in zip(ats, got):
        assert f == svc.frame(FRI_0900, a, "out", "priorities", {})
    with pytest.raises(svc.ActionError):
        svc.frames(FRI_0900, [FRI_0900] * (svc.FRAMES_MAX + 1), "out", "priorities", {})
    from app import dev_server, main
    assert "/api/frames" in {r.path for r in main.app.routes}
    import inspect
    assert '"/api/frames"' in inspect.getsource(dev_server._get)
    from fastapi.testclient import TestClient
    r = TestClient(main.app).get("/api/frames", params={"t": FRI_0900, "ats": f"{FRI_0900 - 60},now", "role": "in", "view": "dashboard"})
    assert r.status_code == 200 and [f["at"] for f in r.json()["frames"]] == [FRI_0900 - 60, None]


def test_putaway_zone_shares_add_up_and_filter_inbound(store, monkeypatch):
    """UX fix 5c: the inbound Dashboard's "Going to (putaway zone)" step; zone shares add up to 100%, and clicking a
    zone filters the Inbound screen's received list to deliveries going to that zone."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    from app.screens.dashboard import ratio_text, zone_shares, _received_today
    from app.dataset import get_dataset
    D = get_dataset()
    for T in (FRI_0900, 17 * 1440 + 180, 18 * 1440 + 900):
        sh = zone_shares(D, _received_today(D, snapshot(T)))
        assert sh and abs(sum(sh.values()) - 100) < 1e-6, T
        st = next(p for p in svc.frame(T, None, "in", "dashboard", {})["data"]["pipe"] if p.get("kind") == "zones")
        assert st["lab"] == "Going to (putaway zone)" and abs(sum(s["pct"] for s in st["segs"]) - 100) < 0.5
        assert st["cmp"].startswith("Non-AS today") and (st["st"] in ("ok", "info") or st["word"] in ("Coming up · above usual", "Coming up · below usual"))
    full = svc.frame(FRI_0900, None, "in", "inbound", {})["data"]
    seq = svc.frame(FRI_0900, None, "in", "inbound", {"inZone": "SEQ"})["data"]
    assert full["zone"] is None and seq["zone"] == {"k": "SEQ", "lab": "SEQ"} and len(seq["list"]) <= len(full["list"])
    assert ratio_text(1.04) == "1.04" and ratio_text(1.5) == "1.5" and ratio_text(0.97) == "0.97"


# ---------------------------------------------------------------- course rule: no client name on any screen
def test_no_client_name_on_screen(store, monkeypatch):
    """Everything the API sends to the screen, for every screen and role (now, looking back, projection), plus order,
    ASN, What-if and meta, must not name the client. Code, comments and docs may. Checks the responses, not the code."""
    import json
    import re
    from app.engine import ROLES
    from app.screens import VIEWS
    monkeypatch.setattr(svc, "get_store", lambda: store)
    bad = re.compile(r"dsv", re.I)
    hits = []

    def scan(label, obj):
        txt = json.dumps(obj, ensure_ascii=False)
        hits.extend(f"{label}: …{txt[max(0, m.start() - 50):m.end() + 50]}…" for m in bad.finditer(txt))

    for r in ("in", "out", "plan", "dq", "mgr"):                 # example tasks, so Tasks and task panels have content
        try:
            svc.seed(FRI_0900, r)
        except svc.ActionError:
            pass
    for t in (16 * 1440 + 540, 18 * 1440 + 1200, FRI_0900, 23 * 1440 + 600):
        for r in ROLES:
            for v in VIEWS:
                scan(f"{v}/{r}@{t}", svc.frame(t, None, r, v, {}))
            scan(f"past/{r}@{t}", svc.frame(t, t - 600, r, "priorities", {}))
            scan(f"projection/{r}@{t}", svc.frame(t, t + 300, r, "priorities", {}))
    scan("meta", svc.meta())
    scan("whatif", svc.get_whatif(20))
    for i in range(0, 19000, 499):
        scan(f"order {i}", svc.get_order(i, FRI_0900, None, "out"))
    for i in range(0, 1500, 37):
        scan(f"asn {i}", svc.get_asn(i, FRI_0900, None, "in"))
    assert not hits, "\n".join(hits[:20])


def test_no_client_name_in_page_head():
    """index.html: the browser tab title and the meta tags (what a shared link or the tab shows)."""
    import re
    html = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text()
    head = re.findall(r"<title>.*?</title>|<meta[^>]*>", html, re.S | re.I)
    assert head and not [h for h in head if re.search(r"dsv", h, re.I)]


def test_whatif_answer_first():
    """UX fix 7: one sentence holds the answer; typed text, the slider and the preset button all give the same output."""
    w = svc.get_whatif(20)
    assert w["answer"] == "If volume goes +20%, you need 24 people on a typical weekday: 4 more than today’s 20. Busiest day: Tue, 31."
    assert w["answer"] == f"{w['before']} {w['pct']}{w['after']}"
    assert svc.get_whatif("20") == w == svc.get_whatif("+20%") == svc.get_whatif(20, 0)   # typed, slider, +20% button
    assert all(svc.get_whatif(v)["wi"] == -20 for v in ("-20", "−20", " -20 %")) and svc.get_whatif("-20")["pct"] == "-20"
    assert svc.get_whatif("100")["wi"] == 60 and svc.get_whatif("-99")["wi"] == -30 and svc.get_whatif("abc", 35)["wi"] == 35
    t = {r["day"][:3]: r for r in w["table"]}
    assert t["Tue"]["people"] == w["busiest"]["n"] and t["Tue"]["linesX"] == "18,419"   # table, chart and sum agree
    assert [r["vals"][1] for r in w["chart"]["rows"]] == [r["people"] for r in w["table"]]
    assert [r["vals"][0] for r in w["chart"]["rows"]] == [r["people0"] for r in w["table"]]
    assert w["cost"] == "≈ S$368 extra a day at S$92 per person-day (assumption)"
    assert "fewer than" in svc.get_whatif(-20)["answer"]


def test_whatif_settings(store, monkeypatch):
    """UX fix 7: 'Base productivity on' and the cost per person-day are Settings values."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    with pytest.raises(svc.ActionError):
        svc.save_cfg(FRI_0900, "mgr", {"prodDays": 6})
    svc.save_cfg(FRI_0900, "mgr", {"prodDays": 7, "dayRate": 100})
    w = svc.get_whatif(0)
    assert w["typical"]["n"] == 24 and w["prodDays"] == 7          # all 7 days: 505 lines per person, as before the fix
    assert w["cost"] == "≈ S$400 extra a day at S$100 per person-day (assumption)"


def test_dashboard_people_matches_whatif(store, monkeypatch):
    """UX fix 7 + 14a: the manager Dashboard's 'People needed today' uses the What-if's lines per person and Settings
    choice, applied to today's lines projected to midnight (forecast.py), never today's own final total."""
    from app.forecast import forecast
    from app.screens.dashboard import v_dashboard
    from app.screens.whatif import _need, lines_per_person
    monkeypatch.setattr(svc, "get_store", lambda: store)
    lines = forecast("lines", FRI_0900, 21 * 1440)["value"]
    for days in (5, 7):
        if days == 7:
            svc.save_cfg(FRI_0900, "mgr", {"prodDays": 7})
        ctx = Ctx(store=store, t=FRI_0900, role="mgr")
        tile = next(k for k in v_dashboard(ctx, snapshot(FRI_0900), {})["tiles"] if k["lab"] == "People needed today")
        prod, _ = lines_per_person(ctx.D, store.cfg)
        assert tile["valText"] == str(_need(lines, prod)) and "projected to midnight" in tile["def"]


def test_old_wage_becomes_day_rate(tmp_path):
    """UX fix 7: a state.json from before keeps its monthly wage as a daily rate (÷ 23.83 working days), once."""
    import json
    from app.state import Store
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"cfg": {"wage": 2600, "cut": 17}}))
    s = Store(p)
    assert s.cfg["dayRate"] == 109 and "wage" not in s.cfg and s.cfg["cut"] == 17
    assert "wage" not in json.loads(p.read_text())["cfg"] and json.loads(p.read_text())["cfg"]["dayRate"] == 109
    p.write_text(json.dumps({"cfg": {"wage": 2600, "dayRate": 80}}))
    assert Store(p).cfg["dayRate"] == 80                      # a daily rate already set wins; the old key is dropped


def test_hover_detail():
    """UX fix 5d: hover boxes say the value, the usual or target and the difference; after Now is 'projected'."""
    from app.screens.common import tip_cmp
    assert tip_cmp(38, 31, "usual") == "+7 above usual"
    assert tip_cmp(104, 100, "usual", ratio=True) == "+4 above usual (1.04×)"      # 2 decimals when it rounds to 1.0
    assert tip_cmp(150, 100, "usual", ratio=True) == "+50 above usual (1.5×)"
    assert tip_cmp(61.1, 70, "target", pct=True) == "−8.9 pts below target" and tip_cmp(5, None, "usual") is None
    d = svc.frame(FRI_0900, None, "out", "dashboard", {})["data"]
    c = d["chart"]
    assert all(e["x"] % 60 == 0 for e in c["hover"])                                  # snapped to whole hours
    after = [e for e in c["hover"] if e["x"] > c["now"]]
    assert after and all(e["rows"][0]["proj"] for e in after) and not any(e["rows"][0]["proj"] for e in c["hover"] if e["x"] <= c["now"])
    assert all(t["tip"]["rows"][0]["val"] == t["valText"] for t in d["tiles"] if t["tip"]["rows"][0]["name"] == "Now")


# ---------------------------------------------------------------- UX fix 13: Trends as the weekly review
from app.fmt import day_n, to_fixed  # noqa: E402
from app.screens.dashboard import ratio_text  # noqa: E402


def _trends(t, **p):
    return svc.frame(t, None, "mgr", "trends", {"trWk": True, **p})["data"]


def test_trends_numbers_match_the_rules(store, monkeypatch):
    monkeypatch.setattr(svc, "get_store", lambda: store)
    """On-time per day, forwarder late share, zone share and workload ratio equal what MGR-01..04 use."""
    import numpy as np
    from app.engine import fwd_late, on_time, work, WEEK
    from app.screens.trends import late_by, parse_filters, zone_lines
    from app.dataset import get_dataset
    D = get_dataset()
    t = 23 * 1440 + 600                                           # Mon 24 Aug 10:00: the whole week is in the past
    d = _trends(t)
    a = {r["label"]: r for r in d["sections"][0]["chart"]["rows"]}
    for y in range(16, 21):                                       # MGR-01: on time per planned day
        n, late = D.late_by_day[f"2026-08-{y + 1:02d}"]
        assert a[day_n(y)]["valLabels"][0] == f"{to_fixed(on_time(y), 1)}%"   # I35: 1 decimal
        assert f"{late:,} late of {n:,} orders" in a[day_n(y)]["tips"][0]
    f = parse_filters({"trWk": True}, 23)                         # MGR-02: forwarder late share = engine.fwd_late
    assert {k: tuple(v) for k, v in late_by(D, f, t, 23, D.o_fwd).items()} == dict(fwd_late(23, t))
    zl = zone_lines(D)                                            # MGR-03: SEQ + HBS lines = the rule's count
    assert (zl["SEQ"] + zl["HBS"] == D.a_line_seq).all()
    z = {r["label"]: r for r in d["sections"][1]["zones"]["rows"]}
    for y in range(16, 23):
        m = D.a_has_gr & (D.a_gr // 1440 == y)
        assert z[day_n(y)]["valLabels"][0] == f"{to_fixed(100 * D.a_line_seq[m].sum() / D.a_line_n[m].sum(), 0)}%"
    av = sum(work(x) for x in WEEK) / len(WEEK)                   # MGR-04: workload ratio against the weekday average
    w = {r["label"]: r for r in d["sections"][2]["chart"]["rows"]}
    for y in range(16, 23):
        assert w[day_n(y)]["vals"][0] == work(y)
        assert f"{ratio_text(work(y) / av)}×" == w[day_n(y)]["valLabels"][0]


def test_trends_cards_follow_the_rules_and_filters(store, monkeypatch):
    from app.engine import rules
    monkeypatch.setattr(svc, "get_store", lambda: store)
    t = 20 * 1440 + 540                                           # Fri 21 Aug 09:00
    d = _trends(t)
    cards = {c["rule"]: c for c in d["cards"]}
    mgr02 = next(c for c in rules(Ctx(store=store, t=t), snapshot(t)) if c["rule"] == "MGR-02")
    assert cards["MGR-02"]["finding"].startswith(f"{len(mgr02['ids'])} of ")   # same forwarders as the rule
    for c in d["cards"]:                                          # rule, limit, evidence and one action on every card
        assert c["rule"] and c["limit"] and c["finding"] and c["chart"]["bars"] and c["action"]["lab"]
    words = " ".join([c["finding"] for c in d["cards"]] + [s["answer"] for s in d["sections"]]).lower()
    assert not any(w in words for w in ("because", "bottleneck", "slowest", "due to", "caused", "root cause"))
    assert all(int(r["pick"].split("|")[1]) <= 20 for r in d["sections"][2]["chart"]["rows"])   # nothing after the replay day
    assert d["sections"][2]["chart"]["rows"][-1]["sub"] == "partial"                         # today so far is marked
    milk = _trends(t, trF="16-23|milk|||A")                       # a filter changes every section
    assert all(a["answer"] != b["answer"] for a, b in zip(d["sections"][:3], milk["sections"][:3]))
    late_b = _trends(t, trF="16-23|all|||B")
    assert late_b["sections"][0]["answer"] != d["sections"][0]["answer"]
    dr = _trends(t, trSel="dl|19")["drill"]                       # a bar opens the orders behind it
    assert dr["kind"] == "orders" and dr["n"] == 1213
    import numpy as np                                            # I6 definitions A–D reproduce the analysis (Block 14d)
    from app.dataset import get_dataset
    from app.screens.trends import LATE_DEFS
    D = get_dataset()
    m = D.o_has_plan
    lates = {k: int((D.o_hand[m] > np.array([f(int(x)) for x in D.o_planned[m]])).sum()) for k, (_, f) in LATE_DEFS.items()}
    assert lates == {"A": 4436, "B": 1059, "C": 10775, "D": 3798}


# ---------------------------------------------------------------- UX fix 14a: one forecast engine
def test_forecast_never_reads_its_own_day():
    """Every projection leaves the projected day out of its history (weekdays and weekend days apart), and its range
    holds the value. Checked for every measure from several hours of every day."""
    from app.forecast import MEASURES, WEEKEND, forecast
    for day in range(16, 23):
        for h in (6, 9, 12, 15, 20):
            t = day * 1440 + h * 60
            for T in (day * 1440 + 18 * 60, (day + 1) * 1440):
                if T <= t:
                    continue
                for k in MEASURES:
                    f = forecast(k, t, T)
                    assert day not in f["days"]
                    assert all((d in WEEKEND) == (day in WEEKEND) for d in f["days"])
                    if f["value"] is not None:
                        assert f["low"] <= f["value"] <= f["high"], (k, t, T, f)
                        assert f["method"] and "will" not in f["method"].lower().split()


def test_forecast_ignores_the_projected_day():
    """No projection of any measure reads its own day after now (a test that fails if one does), and nothing is
    projected past midnight."""
    from app import forecast as F
    real = F.value_at
    for t in (FRI_0900, 17 * 1440 + 14 * 60):
        day = t // 1440
        for T in (day * 1440 + 12 * 60, day * 1440 + 18 * 60, (day + 1) * 1440):
            if T <= t:
                continue
            for k in F.MEASURES:
                F._forecast.cache_clear()

                def no_future(key, x, day=day, t=t):
                    assert not (x // 1440 == day and x > t) and not (x % 1440 == 0 and x // 1440 == day + 1 and key in F.DAY_SCOPED), \
                        f"{key} read its own day after now"
                    return real(key, x)
                F.value_at = no_future
                try:
                    F.forecast(k, t, T)
                finally:
                    F.value_at = real
    F._forecast.cache_clear()
    assert F.forecast("handed", FRI_0900, 22 * 1440)["value"] is None      # within the day only


def test_projections_use_the_forecast_engine(store, monkeypatch):
    """Cards, goal bars and the Dashboard all take their projection from forecast.py."""
    from app.engine import project
    from app.forecast import forecast
    monkeypatch.setattr(svc, "get_store", lambda: store)
    ctx = Ctx(store=store, t=FRI_0900, role="out")
    p = project(ctx, snapshot(FRI_0900), 20 * 1440 + 18 * 60)
    assert p["due"]["mid"] == round(forecast("due", FRI_0900, 20 * 1440 + 18 * 60)["value"])
    assert p["ontime"]["mid"] == forecast("ontime", FRI_0900, 21 * 1440)["value"]


# ---------------------------------------------------------------- UX fix 14b: projections shown the same way
def test_projections_shown_one_way(store, monkeypatch):
    """Same measure, same number on Dashboard and Priorities; every projection has a range and a method; after the
    12:00 check the planner sees its result; no 'will' or 'AI' in any projection text."""
    import json
    import re
    monkeypatch.setattr(svc, "get_store", lambda: store)
    for t in (FRI_0900, 20 * 1440 + 14 * 60, 17 * 1440 + 10 * 60):
        for r in ("out", "in", "plan", "mgr", "dq"):
            dash = svc.frame(t, None, r, "dashboard", {})["data"]
            goal = svc.frame(t, None, r, "priorities", {})["data"]["goal"]
            pj = dash["chart"]["pj"]
            assert pj and pj["method"] and goal["projMethod"]
            assert pj["label"].startswith(("Projected", "Result"))
            if not pj.get("done"):
                assert re.match(r"about .+ \(.+–.+\)( · low confidence)?$", pj["text"]), pj
            if r in ("plan", "dq"):          # the same measure on both screens
                assert pj["text"] == goal["projText"], (r, t, pj["text"], goal["projText"])
            txt = json.dumps([dash, goal], ensure_ascii=False)
            assert not re.search(r"\b(will|AI)\b", " ".join(re.findall(r'"(?:text|label|method|projText|projMethod|why)": "([^"]*)"', txt)))
    plan = svc.frame(20 * 1440 + 14 * 60, None, "plan", "dashboard", {})["data"]["chart"]["pj"]
    assert plan["done"] and plan["text"].startswith("12:00 check: ") and "orders short" in plan["text"]


# ---------------------------------------------------------------- UX fix 14c: likely late
def test_likely_late_is_a_lookup_on_other_days():
    """The late share of similar orders on the other days: never today's own orders, hidden under 20 similar, only for
    orders due today, explained in words without 'will' or a cause."""
    import re
    import numpy as np
    from app.dataset import get_dataset
    from app.forecast import MIN_SIMILAR, _similar, likely_late
    D = get_dataset()
    t = 20 * 1440 + 14 * 60
    s = snapshot(t)
    shown = [(i, likely_late(i, t)) for i in s.due]
    assert any(x for _, x in shown) and all(x is None or x["n"] >= MIN_SIMILAR for _, x in shown)
    assert all(likely_late(i, t) is None for i in s.past[:200])          # already past their planned day
    i, x = next((i, x) for i, x in shown if x)
    assert x["text"] == f"{round(x['pct'])}% · {x['n']} similar" or x["text"].endswith(f"· {x['n']} similar")
    assert "similar orders went past their planned day" in x["why"] and not re.search(r"\b(will|because|AI)\b", x["why"])
    # the groups are built from the other weekdays only: Friday's own orders are never counted
    tot = sum(n for n, _ in _similar(t).values())
    other = 0
    for d in (16, 17, 18, 19):
        td = d * 1440 + 14 * 60
        other += int(((D.o_created <= td) & (D.o_hand > td) & D.o_has_plan & (D.o_planned == d)).sum())
    assert tot == other
    tb = svc.frame(t, None, "out", "outbound", {})["data"]["sel"]["table"]
    assert tb.get("likelyCol") and "likely" in tb["rows"][0]


# ---------------------------------------------------------------- UX fix 14d: how good are our projections?
def test_projection_backtest():
    """Every projection the screens make, from 09:00, 12:00 and 15:00 on every day, scored both ways against both
    benchmarks; the outbound cut-off projection beats both; a projection that does not falls back to the usual level."""
    from app.forecast import ORIGINS, TARGETS, backtest, forecast, quality
    for ob in (False, True):
        rows = backtest(ob)
        assert {(r["key"], r["origin"]) for r in rows} == {(k, o) for k, T, _ in TARGETS for o in ORIGINS if o < T}
    cut = [r for r in backtest(False) if r["key"] == "due"]
    assert cut and all(r["beatsUsual"] and r["beatsNow"] for r in cut) and quality("due")["ok"]
    q = svc.frame(23 * 1440 + 600, None, "mgr", "trends", {})["data"]["projQuality"]
    assert len(q["rows"]) == len(backtest(False)) and q["answer"].startswith("Best projection: orders still open at the 18:00 cut-off")


# ---------------------------------------------------------------- UX fix 14e: the best method per measure and hour
def test_best_method_per_measure_and_hour():
    """Each projection uses the method with the lowest leave-one-day-out error (projected day left out); within 10%
    our projection is kept; the screen always says the method in words."""
    from app.forecast import MEASURES, TIE, choose, forecast
    for k in MEASURES:
        for h in (9, 12, 15):
            T = 20 * 1440 + (12 * 60 if k == "packed" else 18 * 60)
            t = 20 * 1440 + h * 60
            if T <= t:
                continue
            f = forecast(k, t, T)
            if f["value"] is None:
                continue
            ch = choose(k, h * 60, T - 20 * 1440, (20,))
            assert f["chosen"] == ch["method"]
            best = min(ch["mae"].values())
            if ch["mae"]["proj"] <= TIE * best:
                assert f["chosen"] == "proj"
            else:
                assert ch["mae"][f["chosen"]] == best
            assert f["method"] and not __import__("re").search(r"\b(will|AI)\b", f["method"])


# ---------------------------------------------------------------- UX fix 14f: honest ranges
def test_honest_ranges():
    """Range = value ± the 80th percentile of past absolute errors (projected day left out); coverage is re-scored leave-
    one-day-out; under 6 in 10 the projection says "low confidence"."""
    from app.forecast import LOW_CONF, _halfwidth, coverage, forecast
    t, T = FRI_0900, 20 * 1440 + 18 * 60
    for k in ("due", "handed", "issues", "dock"):
        f = forecast(k, t, T)
        hw = _halfwidth(k, 540, 1080, (20,), f["chosen"])
        assert abs((f["high"] - f["value"]) - hw) < 1e-6 or f["high"] == 100 or f["low"] == 0
        assert f["coverage"] == coverage(k, 540, 1080, (20,))
        assert f["lowConf"] == (f["coverage"] < LOW_CONF) and (("low confidence" in __import__("app.forecast", fromlist=["text"]).text(f)) == f["lowConf"])


# ---------------------------------------------------------------- UX fix 14g: backlog model for "past planned day"
def test_past_backlog_model():
    """Overdue now × (1 − usual clearance) + at midnight today's open orders weighted by their likely-late rate; before
    midnight nothing joins. It beats the scaling it replaced at every hour (leave-one-day-out)."""
    from app.forecast import _forecast, backtest
    f_mid = _forecast("past", FRI_0900, 21 * 1440, False)
    f_six = _forecast("past", FRI_0900, 20 * 1440 + 18 * 60, False)
    assert f_mid["method"].startswith("Backlog") and "join at midnight" in f_mid["method"]
    assert "join at midnight" not in f_six["method"] and f_six["value"] <= f_six["now"]
    old = {9 * 60: 529, 12 * 60: 460, 15 * 60: 448}              # LOO error of the scaling (UX fix 14d table)
    for r in backtest(False):
        if r["key"] == "past":
            assert r["mae"] < old[r["origin"]]


# ---------------------------------------------------------------- UX fix 14h: time to limit for every role
def test_time_to_limit(store, monkeypatch):
    """At most 2 lines in "Where it is stuck", each naming an hour and the rule that owns the limit; outbound counts
    today's open orders by their likely-late rate, never all of them."""
    import re
    from app.screens.dashboard import time_to_limit
    monkeypatch.setattr(svc, "get_store", lambda: store)
    rules = {"out": {"OUT-04", "OUT-05"}, "in": {"IN-01"}, "plan": {"OUT-06"}, "mgr": {"MGR-01", "MGR-04"}, "dq": {"DQ-03", "DQ-02"}}
    for t in (17 * 1440 + 11 * 60, 19 * 1440 + 14 * 60):
        for r, own in rules.items():
            st = svc.frame(t, None, r, "dashboard", {})["data"]["stuck"]
            assert len(st["limits"]) <= 2
            for x in time_to_limit(Ctx(store=store, t=t, role=r), snapshot(t)):
                assert x["rule"] in own and re.match(r"^(\d\d:\d\d|midnight)$", x["at"])
                assert x["at"] == "midnight" or x["at"] > f"{(t % 1440) // 60:02d}:{t % 60:02d}"
    out = time_to_limit(Ctx(store=store, t=19 * 1440 + 14 * 60, role="out"), snapshot(19 * 1440 + 14 * 60))
    assert all("weighted by how often similar orders went past their planned day" in x["text"] for x in out)


def test_tasks_is_the_main_page(store, monkeypatch):
    """UX fix 18: the Work page is called Tasks and comes first in every role's sidebar."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    m = svc.meta()
    assert dict(m["views"])["work"] == "Tasks" and m["views"][0][0] == "work"
    assert all(own[0] == "work" for own in m["roleViews"].values())
    assert svc.frame(FRI_0900, None, "out", "work", {})["data"]["title"].startswith("Tasks · ")


def test_next_day_projection_never_reads_tomorrow(monkeypatch):
    """UX fix 20: tomorrow's projection (and its range) is the same whatever tomorrow's actual lines are."""
    from app import forecast as F
    from app.dataset import get_dataset
    from app.fmt import dkey
    D = get_dataset()
    for day in range(16, 23):
        k = dkey(day + 1)
        F._next_raw.cache_clear()
        before = F.next_day(day)
        monkeypatch.setitem(D.in_lines_day, k, 10 ** 7)
        monkeypatch.setitem(D.out_lines_day, k, 10 ** 7)
        F._next_raw.cache_clear()
        after = F.next_day(day)
        monkeypatch.undo()
        assert (after["value"], after["low"], after["high"]) == (before["value"], before["low"], before["high"]), day
        assert day + 1 not in after["days"]
    F._next_raw.cache_clear()


def test_next_day_backtest():
    """UX fix 20: scored on every day with a next day (Mon 17 → Tue 18 … Sun 23 → Mon 24); it beats both benchmarks."""
    from app.forecast import next_day_backtest
    b = next_day_backtest(15)
    assert [(r["from"], r["to"]) for r in b["rows"]] == [(d, d + 1) for d in range(16, 23)]
    assert b["mae"] < b["maeSame"] and b["mae"] < b["maeUsual"] and b["beats"]
    assert (round(b["mae"]), round(b["maeSame"]), round(b["maeUsual"]), sum(r["inside"] for r in b["rows"])) == (1694, 3012, 2095, 4)


def test_mgr05_lend_never_exceeds_the_high_end():
    """UX fix 20: people that can be lent never exceed 20 minus the people the HIGH end of the range needs, and a booking
    is only made when the middle needs more than 20."""
    from app.rules_staffing import staffing
    from app.state import CFG_DEF
    for prod_days in (5, 7):
        for hour in range(12, 22):
            for day in range(16, 23):
                s = staffing(day, {**CFG_DEF, "prodDays": prod_days, "staffHour": hour})
                assert s["peopleLow"] <= s["people"] <= s["peopleHigh"]
                assert 0 <= s["lend"] <= max(0, 20 - s["peopleHigh"])
                assert (s["lend"] > 0) <= (s["kind"] == "lend") and (s["kind"] == "lend") == (s["peopleHigh"] < 20)
                assert (s["kind"] == "book") == (s["people"] > 20) and s["extra"] == max(0, s["people"] - 20)
    assert staffing(23, CFG_DEF) is None          # Mon 24: tomorrow is outside the extract


def test_mgr05_card(store, monkeypatch):
    """UX fix 20: MGR-05 shows from the staffing check hour (15:00) for the next day: book on Mon 17, lend on Thu 20 and
    Fri 21, nothing on Tue 18 (20 people cover Wed 19); approving it closes it for the day."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    def card(t, role="mgr"):
        d = svc.frame(t, None, role, "work", {})["data"]
        return next((c for g in d["pri"]["groups"] for c in g["cards"] if c["rule"] == "MGR-05"), None)
    mon, tue, thu, fri = 16 * 1440, 17 * 1440, 19 * 1440, 20 * 1440
    assert card(mon + 14 * 60 + 59) is None and card(mon + 16 * 60, "out") is None
    c = card(mon + 16 * 60)
    assert c["title"] == ("Tomorrow (Tue 18): about 13,000 lines (10,900–15,200), about 22 people (19–26). "
                          "Book 2 extra from another warehouse; about S$184 at S$92 per person-day.")
    assert "not a staffing plan" in c["why"] and c["proj"]["method"] and c["statusWord"] == "For tomorrow"
    assert card(tue + 16 * 60) is None
    assert card(thu + 16 * 60)["title"] == "Tomorrow (Fri 21): at most 17 people needed. Up to 3 can be lent if another warehouse asks; keep 17."
    assert card(fri + 16 * 60)["title"] == "Tomorrow (Sat 22): at most 14 people needed. Up to 6 can be lent if another warehouse asks; keep 14."
    # the Dashboard's Recommendations for the operations manager list it
    assert "MGR-05" in [x["rule"] for x in svc.frame(mon + 16 * 60, None, "mgr", "dashboard", {})["data"]["need"]["items"]]
    # Settings: a later check hour moves the card
    svc.save_cfg(mon + 16 * 60, "mgr", {"staffHour": 17})
    assert card(mon + 16 * 60) is None and card(mon + 17 * 60) is not None
    # approving closes it for the rest of the day
    svc.approve(mon + 17 * 60, "mgr", card(mon + 17 * 60)["key"], ["mgr"], None)
    assert card(mon + 18 * 60) is None


def test_dashboard_recommendations_match_tasks(store, monkeypatch):
    """UX fix 19b: the Dashboard's "Recommendations (N)" is the Tasks page's To decide list: the same count (Act now,
    Coming up today, Waiting on others, Reminders) and its first 3 cards in the same order; the rest as "+N more"."""
    monkeypatch.setattr(svc, "get_store", lambda: store)
    for t in (16 * 1440 + 16 * 60, 19 * 1440 + 16 * 60, 20 * 1440 + 16 * 60):   # Mon 17, Thu 20 and Fri 21 at 16:00
        for role in ("out", "plan", "in", "mgr", "dq"):
            w = svc.frame(t, None, role, "work", {})["data"]
            need = svc.frame(t, None, role, "dashboard", {})["data"]["need"]
            cards = [c for g in w["pri"]["groups"] for c in g["cards"]]
            assert need["n"] == w["counts"]["decide"] == len(cards), (t, role)
            assert [x["key"] for x in need["items"]] == [c["key"] for c in cards[:3]], (t, role)
            assert need["more"] == max(0, len(cards) - 3), (t, role)
    # the case that was reported: Outbound on Thu 20 has 5 to decide on Tasks, and the Dashboard said 1
    assert svc.frame(19 * 1440 + 16 * 60, None, "out", "dashboard", {})["data"]["need"]["n"] == 5
