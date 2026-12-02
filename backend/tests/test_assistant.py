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
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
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
    assert c.calls[0]["max_tokens"] == A.MAX_TOKENS == 600 and c.calls[0]["timeout"] <= A.TIMEOUT_S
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
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = TestClient(app)
    assert c.get("/api/assistant/status").json()["serverKey"] is False
    r = c.post("/api/assistant", json={"question": "hi", "role": "out", "t": FRI_0900}).json()
    assert r["setup"] is True
    assert c.post("/api/assistant", json={"question": ""}).status_code == 400
    import inspect

    from app import dev_server
    src = inspect.getsource(dev_server)
    assert '"/api/assistant"' in src and "X-User-Key" in src
