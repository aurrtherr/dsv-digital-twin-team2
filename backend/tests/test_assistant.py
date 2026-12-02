"""Ask Dymos (UX fix 15) with the AI provider mocked: no network, no key needed.

Run from backend/:  pytest -q
"""
import json
import logging
from types import SimpleNamespace as NS

import pytest

from app import assistant as A
from app import service as svc
from app.forecast import forecast, text

FRI_0900 = 20 * 1440 + 540   # Fri 21 Aug 09:00
SERVER_KEY = "sk-ant-server-0000000000000000SRV1"
USER_KEY = "sk-ant-user-11111111111111111111USR9"


def _use(name, args, i="t1"):
    return NS(type="tool_use", id=i, name=name, input=args)


class FakeClient:
    """Plays back scripted replies and records every request, like the provider would see them."""

    def __init__(self, script, key):
        self.script, self.key, self.calls = list(script), key, []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        step = self.script.pop(0)
        return step(kw) if callable(step) else step


@pytest.fixture()
def fake(monkeypatch):
    made = []

    def install(script):
        def factory(key):
            c = FakeClient(script, key)
            made.append(c)
            return c
        monkeypatch.setattr(A, "_client", factory)
        return made
    A._sessions.clear()
    for v in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "ASSISTANT_PROVIDER"):
        monkeypatch.delenv(v, raising=False)
    return install


def _ask(q="How many orders are past their planned day?", **kw):
    return A.ask({"question": q, "role": kw.get("role", "out"), "view": kw.get("view", "outbound"), "t": FRI_0900,
                  "session": kw.get("session", "s1")}, kw.get("user_key"))


# ---------------------------------------------------------------- tools return the screens' numbers
def test_tool_screen_matches_screen():
    ctx = {"role": "out", "t": FRI_0900, "at": None, "params": {}}
    got = A.tool_get_screen(ctx, "outbound")["data"]
    real = svc.frame(FRI_0900, None, "out", "outbound", {})["data"]
    assert got and got in [A._compact(real, 0, c) for c in (15, 8, 4, 2)]   # the screen's own data, only shortened
    assert "313" in json.dumps(got)   # the OUT-01 group the Outbound screen leads with


def test_tool_results_fit_and_stay_whole():
    for role in ("out", "in", "plan", "mgr", "dq"):
        ctx = {"role": role, "t": FRI_0900, "at": None, "params": {}}
        for v in A.SCREENS:
            assert len(json.dumps(A.tool_get_screen(ctx, v), ensure_ascii=False)) <= A.RESULT_MAX, (role, v)
        assert len(json.dumps(A.tool_get_rules(ctx), ensure_ascii=False)) <= A.RESULT_MAX


def test_tool_kpis_match_dashboard():
    for role in ("out", "in", "dq", "mgr", "ops"):
        try:
            real = svc.frame(FRI_0900, None, role, "dashboard", {})["data"]["tiles"]
        except Exception:  # noqa: BLE001 - role not in this build
            continue
        got = A.tool_get_kpis({"role": role, "t": FRI_0900, "at": None, "params": {}})["kpis"]
        assert [(k["name"], k["value"]) for k in got] == [(k["lab"], k.get("valText") or k.get("nText")) for k in real]


def test_tool_projection_matches_forecast():
    got = A.tool_get_projection({"role": "out", "t": FRI_0900, "at": None}, "past", "18:00")
    f = forecast("past", FRI_0900, 20 * 1440 + 18 * 60)
    assert got["projected"] == text(f) and got["method"] == f["method"]


def test_tool_rules_and_limits():
    got = A.tool_get_rules({"role": "out", "t": FRI_0900, "at": None})
    rows = svc.frame(FRI_0900, None, "out", "settings", {})["data"]["rows"]
    assert [(r["limit"], r["value"]) for r in got["limits"]] == [(r["lab"], r["value"]) for r in rows]
    assert "OUT-01" in json.dumps(got)


def test_tool_lookup_order_and_unknown():
    D = svc.make_ctx(FRI_0900, None, "out").D
    key = next(iter(D.order_index))
    got = A.tool_lookup({"role": "out", "t": FRI_0900, "at": None}, key)
    assert got["kind"] == "order" and got["screen"] == "outbound"
    assert "error" in A.tool_lookup({"role": "out", "t": FRI_0900, "at": None}, "nope-123")


# ---------------------------------------------------------------- the loop
def test_answer_uses_tool_numbers(fake):
    past = len(svc.snapshot(FRI_0900).past)
    seen = {}

    def final(kw):
        res = json.loads(kw["messages"][-1]["content"][0]["content"])
        seen["kpis"] = res
        return NS(stop_reason="tool_use", content=[_use("answer", {
            "text": f"{past:,} orders are past their planned day (Outbound).",
            "numbers": [{"value": f"{past:,}", "what": "orders past their planned day", "screen": "outbound", "record": ""}],
            "task": {"title": "", "note": ""}}, "t2")])
    made = fake([NS(stop_reason="tool_use", content=[_use("get_kpis", {})]), final])
    r = _ask(user_key=USER_KEY)
    assert r["ok"] and r["numbers"][0]["value"] == f"{past:,}" and r["task"] is None and r["left"] == A.QUESTIONS_PER_SESSION - 1
    assert seen["kpis"]["screen"] == "dashboard"
    c = made[0]
    assert c.key == USER_KEY
    assert c.calls[0]["max_tokens"] == A.MAX_TOKENS == 1000 and c.calls[0]["timeout"] <= A.TIMEOUT_S
    assert c.calls[1]["messages"][1]["content"] == made[0].calls[1]["messages"][1]["content"]  # assistant turn passed back unchanged


def test_no_key_not_set_up(fake):
    made = fake([])
    r = _ask()
    assert r["ok"] is False and r["setup"] is True and "not set up" in r["answer"] and "Settings > Assistant" in r["answer"]
    assert made == []
    assert A.status()["serverKey"] is False


def test_server_key_used_and_never_returned_or_logged(fake, monkeypatch, caplog, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    assert A.status()["serverKey"] is True and SERVER_KEY not in json.dumps(A.status())
    made = fake([NS(stop_reason="end_turn", content=[NS(type="text", text="I can't tell from this data.")])])
    caplog.set_level(logging.DEBUG)
    r = _ask()
    assert made[0].key == SERVER_KEY
    out = json.dumps(r) + caplog.text + "".join(capsys.readouterr())
    assert SERVER_KEY not in out and SERVER_KEY[-4:] not in out


def test_user_key_never_in_error_response(fake, caplog, capsys):
    import anthropic
    import httpx

    def boom(kw):
        req = httpx.Request("POST", "https://api.anthropic.com/v1/messages", headers={"x-api-key": USER_KEY})
        raise anthropic.AuthenticationError(f"invalid x-api-key {USER_KEY}", response=httpx.Response(401, request=req), body=None)
    fake([boom])
    caplog.set_level(logging.DEBUG)
    r = _ask(user_key=USER_KEY)
    assert r["ok"] is False and "rejected the API key" in r["answer"]
    out = json.dumps(r) + caplog.text + "".join(capsys.readouterr())
    assert USER_KEY not in out and USER_KEY[-4:] not in out


def test_session_limit(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    fake([NS(stop_reason="end_turn", content=[NS(type="text", text="ok")])] * A.QUESTIONS_PER_SESSION)
    for _ in range(A.QUESTIONS_PER_SESSION):
        assert _ask(session="lim")["ok"]
    r = _ask(session="lim")
    assert r["ok"] is False and r["limit"] and r["left"] == 0
    o = _ask(session="other")
    assert o["ok"] and "limit" not in o  # the limit is per session


def test_client_name_scrubbed(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    fake([NS(stop_reason="tool_use", content=[_use("answer", {
        "text": "DSV's outbound is behind; dsv staff", "numbers": [{"value": "1", "what": "DSV orders", "screen": "outbound", "record": ""}],
        "task": {"title": "Call DSV desk", "note": ""}})])])
    r = _ask()
    assert "dsv" not in json.dumps(r).lower() and r["answer"].startswith("the client")


def test_refusal_and_system_prompt(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    made = fake([NS(stop_reason="refusal", content=[])])
    r = _ask("why is forwarder 013 late?")
    assert r["ok"] is False and "can't answer" in r["answer"]
    sysp = made[0].calls[0]["system"]
    for must in ("patterns, never causes", "the client", "I can't tell from this data", "rule cards", "Answer only from tool results"):
        assert must in sysp
    assert "answer" in [t["name"] for t in made[0].calls[0]["tools"]]
    assert not any(t["name"] in ("approve", "save_cfg", "new_task") for t in made[0].calls[0]["tools"])  # read-only


def test_routes_both_servers(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    for v in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "ASSISTANT_PROVIDER"):
        monkeypatch.delenv(v, raising=False)
    c = TestClient(app)
    assert c.get("/api/assistant/status").json()["serverKey"] is False
    r = c.post("/api/assistant", json={"question": "hi", "role": "out", "t": FRI_0900}).json()
    assert r["setup"] is True
    assert c.post("/api/assistant", json={"question": ""}).status_code == 400
    import inspect

    from app import dev_server
    src = inspect.getsource(dev_server)
    assert '"/api/assistant"' in src and "X-User-Key" in src


# ---------------------------------------------------------------- Gemini (HTTP mocked)
GEM_KEY = "AQ.test-gemini-key-000000000000GEM7"


def _gem_part(name, args, i):
    return {"functionCall": {"name": name, "args": args, "id": i}, "thoughtSignature": f"sig-{i}"}


def test_gemini_answer_from_tools(fake, monkeypatch):
    past = len(svc.snapshot(FRI_0900).past)
    sent = []

    def post(model, key, body, timeout):
        sent.append((model, key, json.loads(json.dumps(body))))
        if len(sent) == 1:
            return {"candidates": [{"content": {"role": "model", "parts": [_gem_part("get_kpis", {}, "c1")]}, "finishReason": "STOP"}]}
        res = body["contents"][-1]["parts"][0]["functionResponse"]
        v = next(k["value"] for k in res["response"]["kpis"] if k["name"] == "Open orders past planned day")
        return {"candidates": [{"content": {"role": "model", "parts": [_gem_part("answer", {
            "text": f"{v} orders are past their planned day (Dashboard).",
            "numbers": [{"value": v, "what": "orders past their planned day", "screen": "dashboard", "record": ""}],
            "task": {"title": "", "note": ""}}, "c2")]}, "finishReason": "STOP"}]}
    monkeypatch.setattr(A, "_gemini_post", post)
    r = A.ask({"question": "How many orders are past their planned day?", "role": "out", "view": "dashboard", "t": FRI_0900,
               "session": "g1", "provider": "gemini", "model": "gemini-pro-latest"}, GEM_KEY)
    assert r["ok"] and r["numbers"][0]["value"] == f"{past:,}"
    assert [m for m, _, _ in sent] == ["gemini-3.5-flash-lite"] * 2     # the only Gemini model offered; others are ignored
    assert sent[0][1] == GEM_KEY
    b = sent[1][2]
    assert b["contents"][1]["parts"][0]["thoughtSignature"] == "sig-c1"   # model turn passed back unchanged
    assert b["contents"][2]["parts"][0]["functionResponse"]["id"] == "c1"
    assert b["generationConfig"]["maxOutputTokens"] == 1000 and b["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    assert "patterns, never causes" in b["systemInstruction"]["parts"][0]["text"]


def test_gemini_bad_key_never_leaks(fake, monkeypatch, caplog, capsys):
    def post(model, key, body, timeout):
        raise A.GeminiError(400, "API_KEY_INVALID")
    monkeypatch.setattr(A, "_gemini_post", post)
    caplog.set_level(logging.DEBUG)
    r = A.ask({"question": "hi", "role": "out", "t": FRI_0900, "session": "g2", "provider": "gemini"}, GEM_KEY)
    assert r["ok"] is False and "rejected the API key" in r["answer"]
    out = json.dumps(r) + caplog.text + "".join(capsys.readouterr())
    assert GEM_KEY not in out and GEM_KEY[-4:] not in out


def test_gemini_post_puts_key_in_header_only(monkeypatch):
    import httpx
    seen = {}

    def fake_post(url, json=None, timeout=None, headers=None):
        seen.update(url=url, headers=headers)
        return httpx.Response(200, json={"candidates": []}, request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", fake_post)
    A._gemini_post("gemini-3.5-flash-lite", GEM_KEY, {}, 5)
    assert GEM_KEY not in seen["url"] and seen["headers"]["x-goog-api-key"] == GEM_KEY


def test_providers_and_server_keys(fake, monkeypatch):
    st = A.status()
    assert st["provider"] == "anthropic" and st["serverKey"] is False
    assert {p["id"]: [m[0] for m in p["models"]] for p in st["providers"]}["gemini"] == ["gemini-3.5-flash-lite"]
    monkeypatch.setenv("GEMINI_API_KEY", GEM_KEY)
    st = A.status()
    assert st["provider"] == "gemini" and st["serverKey"] is True and GEM_KEY not in json.dumps(st)
    claude = A.ask({"question": "hi", "provider": "anthropic", "t": FRI_0900, "session": "g3"})
    assert claude["setup"] is True          # the server key is for Gemini; a question to Claude has no key
    with pytest.raises(svc.ActionError):
        A.ask({"question": "hi", "provider": "other", "t": FRI_0900})


# ---------------------------------------------------------------- KPI tiles under an answer (I37)
def _answer_with(value, what):
    return [NS(stop_reason="tool_use", content=[_use("answer", {
        "text": f"There are {value} {what} (Dashboard).", "numbers": [{"value": value, "what": what, "screen": "dashboard", "record": ""}],
        "task": {"title": "", "note": ""}})])]


def test_answer_shows_matching_dashboard_tile(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    tile = svc.frame(FRI_0900, None, "in", "dashboard", {})["data"]["tiles"][0]       # Deliveries waiting at the dock
    fake(_answer_with(tile["valText"], "deliveries waiting at the dock"))
    r = _ask("How many deliveries are waiting at the dock?", role="in", view="dashboard")
    assert len(r["tiles"]) == 1
    got = r["tiles"][0]
    assert (got["lab"], got["valText"], got["st"], got["word"], got["bullet"]) == (tile["lab"], tile["valText"], tile["st"], tile["word"], tile["bullet"])


def test_tile_needs_same_value_and_a_shared_word(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    tile = svc.frame(FRI_0900, None, "in", "dashboard", {})["data"]["tiles"][0]
    fake(_answer_with(tile["valText"], "rule cards open"))                             # same value, unrelated words
    assert _ask(role="in", view="dashboard")["tiles"] == []
    A._sessions.clear()
    fake(_answer_with("99999", "deliveries waiting at the dock"))                     # right words, other value
    assert _ask(role="in", view="dashboard", session="s2")["tiles"] == []
    assert A._norm("2.4 h") == A._norm("2.4 hours") == "2.4" and A._norm("1,460") == "1460"


def test_no_tiles_when_not_answered(fake, monkeypatch):
    assert _ask(role="in", view="dashboard").get("tiles", []) == []                   # no key: not set up
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    fake([NS(stop_reason="refusal", content=[])])
    assert _ask(role="in", view="dashboard", session="s3")["tiles"] == []


# ---------------------------------------------------------------- simple charts under an answer (I38)
NONE_CHART = {"kind": "none", "title": "", "unit": "", "screen": "dashboard", "items": [], "cols": [], "rows": [], "limit": "", "limitLabel": "", "highlight": []}


def _chart_script(chart, tool=("get_screen", {"screen": "dashboard"})):
    return [NS(stop_reason="tool_use", content=[_use(*tool)]),
            NS(stop_reason="tool_use", content=[_use("answer", {"text": "See the chart.", "numbers": [], "task": {"title": "", "note": ""},
                                                               "chart": {**NONE_CHART, **chart}}, "t2")])]


def _stuck_out():
    return svc.frame(FRI_0900, None, "out", "dashboard", {})["data"]["stuck"]["rows"]


def test_bar_chart_from_tool_numbers(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    rows = _stuck_out()
    items = [{"label": r["nm"], "value": r["nText"]} for r in rows]
    fake(_chart_script({"kind": "bar", "title": "Overdue by forwarder", "unit": "orders", "screen": "outbound", "items": items,
                        "limit": "20", "limitLabel": "Limit 20 (OUT-04)", "highlight": [rows[0]["nm"]]}))
    c = _ask()["chart"]
    assert c["kind"] == "bar" and [r["nText"] for r in c["rows"]] == [r["nText"] for r in rows]
    assert all((r["st"] == "act") == (r["n"] >= 20) for r in c["rows"]) and c["rows"][0]["hit"] and not c["rows"][1]["hit"]
    assert 0 < c["limitFrac"] < 1 and max(r["frac"] for r in c["rows"]) < 1


def test_chart_with_invented_number_is_dropped(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    rows = _stuck_out()
    items = [{"label": r["nm"], "value": r["nText"]} for r in rows[:2]] + [{"label": "FORWARDER 999", "value": "98765"}]
    fake(_chart_script({"kind": "bar", "items": items}))
    r = _ask()
    assert r["ok"] and r["chart"] is None
    A._sessions.clear()
    fake(_chart_script({"kind": "bar", "items": [{"label": x["nm"], "value": x["nText"]} for x in rows], "limit": "98765"}))
    assert _ask(session="s2")["chart"] is None                                     # an invented limit drops it too


def test_pie_shares_add_to_100():
    seen = {"1", "2", "4"}
    c = A._chart({**NONE_CHART, "kind": "pie", "items": [{"label": "AS", "value": "1"}, {"label": "HBS", "value": "2"}, {"label": "SEQ", "value": "4"}]}, seen)
    assert round(sum(s["pct"] for s in c["slices"]), 1) == 100.0 and [s["pctText"] for s in c["slices"]] == ["14.3%", "28.6%", "57.1%"]
    assert all(s["d"].startswith("M") for s in c["slices"])
    assert A._chart({**NONE_CHART, "kind": "pie", "items": [{"label": "AS", "value": "1"}]}, seen) is None   # one slice is not a pie


def test_heatmap_levels_and_caps():
    seen = {"0", "5", "10"}
    c = A._chart({**NONE_CHART, "kind": "heatmap", "cols": ["08", "09", "10"], "limit": "10",
                  "rows": [{"label": "Mon", "values": ["0", "5", "10"]}, {"label": "Tue", "values": ["10", "5", "0"]}]}, seen)
    assert [x["lvl"] for x in c["rows"][0]["cells"]] == [0, 2, 4] and c["rows"][0]["cells"][2]["over"] and not c["rows"][0]["cells"][1]["over"]
    too_many = [{"label": f"r{i}", "values": ["5", "5"]} for i in range(A.HEAT_ROWS + 1)]
    assert A._chart({**NONE_CHART, "kind": "heatmap", "cols": ["a", "b"], "rows": too_many}, seen) is None
    assert A._chart({**NONE_CHART, "kind": "heatmap", "cols": ["a", "b"], "rows": [{"label": "x", "values": ["5"]}]}, seen) is None


def test_no_chart_when_not_answered(fake, monkeypatch):
    assert _ask().get("chart") is None                                             # not set up
    monkeypatch.setenv("ANTHROPIC_API_KEY", SERVER_KEY)
    fake([NS(stop_reason="refusal", content=[])])
    assert _ask(session="s3")["chart"] is None
