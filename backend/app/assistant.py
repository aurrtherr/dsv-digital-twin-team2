"""Ask Dymos: an assistant that explains the twin from the twin's own data (UX fix 15).

It answers from read-only tools only (the current screen's data, rules and limits, KPIs, projections from forecast.py,
order or ASN lookup), quotes the numbers with the screen they come from, describes patterns and never causes, points to
rule cards instead of inventing recommendations, and calls the client "the client". It cannot approve cards or change
settings; it may draft a task that the person clicks to create.

Key: ANTHROPIC_API_KEY from the environment, or a key the browser sends for one request (X-User-Key). A key is used for
that call only: never stored, logged or returned.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from typing import Any

from . import service as svc
from .fmt import hhmm, when

MODEL = os.environ.get("ASSISTANT_MODEL", "claude-sonnet-5-5")
MAX_TOKENS = 600                 # per answer
TIMEOUT_S = 30.0                 # the whole answer, all tool rounds included
MAX_ROUNDS = 5
QUESTIONS_PER_SESSION = 20
RESULT_MAX = 12000               # characters per tool result sent to the model
SCREENS = ("dashboard", "priorities", "shift", "atrisk", "tasks", "outbound", "inbound", "trace", "activity", "trends", "whatif", "checks", "rules")
# Models that accept the server-side refusal fallback ("default" form): a declined answer is retried on a suitable model
FALLBACK_MODELS = ("claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1")

_sessions: dict[str, int] = {}
_lock = threading.Lock()

SYSTEM = """You are Ask Dymos, the assistant inside a digital twin of one week in a warehouse (17–24 Aug, replayed hour by hour).
You explain what the twin shows; you do not run the warehouse.

Rules:
- Answer only from tool results. Never use outside knowledge about warehouses, companies or the data.
- Give the numbers you use, each with the screen it comes from (for example "313 overdue orders, Outbound").
- Describe patterns, never causes. Do not write "because", "due to" or "the cause is". If asked why, say what the data shows and that the cause cannot be told from this data.
- Recommendations come only from the rule cards (Priorities or the screen's cards). Point to the card by its rule ID; never invent a recommendation.
- Call the company that owns the data "the client". Never name it.
- If the tools cannot answer, say plainly: "I can't tell from this data."
- Projections are "projected" and "usual", never "will". Say how sure a projection is when the tool gives a range.
- Keep answers short: at most 120 words.
- You cannot approve cards, change settings or create tasks. You may draft one task for the person to create.
- Always finish by calling the `answer` tool with your final text, the numbers you used and where they come from."""

TOOLS = [
    {"name": "get_screen", "description": "The data one screen shows to this role at the current replay time and filters: tiles, "
     "charts, lists and the rule cards raised for it. Use it first for questions about a screen.",
     "input_schema": {"type": "object", "properties": {"screen": {"type": "string", "enum": list(SCREENS)}},
                      "required": ["screen"], "additionalProperties": False}, "strict": True},
    {"name": "get_rules", "description": "Every rule (ID, what it watches, its limit, who owns it) and the current alert limits from Settings.",
     "input_schema": {"type": "object", "properties": {}, "additionalProperties": False}, "strict": True},
    {"name": "get_kpis", "description": "This role's KPI tiles (value, comparison with usual or target) at the replay time.",
     "input_schema": {"type": "object", "properties": {}, "additionalProperties": False}, "strict": True},
    {"name": "get_projection", "description": "A projection from the twin's forecast engine for one measure to a time today: value, "
     "range, the method used and how often past ranges held. Measures: handed (orders handed over today), past (open orders past "
     "their planned day), due (orders planned today still open), packed (% of today's open orders packed), ontime (% of today's "
     "orders on time), dock (deliveries at the dock), inusual (% of today's receipts within usual time), issues (open data "
     "issues), lines (inbound + outbound lines today).",
     "input_schema": {"type": "object", "properties": {
         "measure": {"type": "string", "enum": ["handed", "past", "due", "packed", "ontime", "dock", "inusual", "issues", "lines"]},
         "at": {"type": "string", "description": "Target time today, 'HH:MM' or 'midnight'."}},
         "required": ["measure", "at"], "additionalProperties": False}, "strict": True},
    {"name": "lookup", "description": "Look up one order key or ASN number and return its record (dates, status, lines, cartons).",
     "input_schema": {"type": "object", "properties": {"number": {"type": "string"}}, "required": ["number"],
                      "additionalProperties": False}, "strict": True},
    {"name": "answer", "description": "Your final answer. Call it once, last.",
     "input_schema": {"type": "object", "properties": {
         "text": {"type": "string", "description": "The answer, at most 120 words."},
         "numbers": {"type": "array", "description": "Every number the answer uses.", "items": {"type": "object", "properties": {
             "value": {"type": "string"}, "what": {"type": "string"},
             "screen": {"type": "string", "enum": list(SCREENS) + ["settings"]},
             "record": {"type": "string", "description": "Order key or ASN, if the number is about one record; else empty."}},
             "required": ["value", "what", "screen", "record"], "additionalProperties": False}},
         "task": {"type": "object", "description": "Optional draft task for the person to create; empty title for none.",
                  "properties": {"title": {"type": "string"}, "note": {"type": "string"}},
                  "required": ["title", "note"], "additionalProperties": False}},
         "required": ["text", "numbers", "task"], "additionalProperties": False}, "strict": True},
]

_CLIENT = re.compile(r"\bdsv(?:[’']s)?\b", re.I)


def scrub(text: str) -> str:
    """The client-name check: replace any mention of the client's name with "the client"."""
    return _CLIENT.sub("the client", text or "")


# ---------------------------------------------------------------- read-only tools
def _compact(x: Any, depth: int = 0, cap: int = 15) -> Any:
    """Trim a screen payload for the model: drop chart geometry, keep the words and numbers, cut long lists."""
    drop = {"hover", "band", "grid", "bars", "frac", "now", "x0", "x1", "pos", "aria", "proj", "actual", "usual", "ticks", "rows" if depth > 4 else ""}
    if isinstance(x, dict):
        return {k: _compact(v, depth + 1, cap) for k, v in x.items() if k not in drop and not k.endswith("Frac") and v not in (None, "", [], {})}
    if isinstance(x, list):
        out = [_compact(v, depth + 1, cap) for v in x[:cap]]
        return out + ([f"… {len(x) - cap} more"] if len(x) > cap else [])
    if isinstance(x, float):
        return round(x, 1)
    return x


def tool_get_screen(ctx: dict, screen: str) -> dict:
    if screen not in SCREENS:
        return {"error": "No such screen."}
    data = svc.frame(ctx["t"], ctx.get("at"), ctx["role"], screen, ctx.get("params") or {})["data"]
    for cap in (15, 8, 4, 2):      # shorter lists until it fits the tool-result budget, so the JSON stays whole
        out = {"screen": screen, "at": when(ctx.get("at") or ctx["t"]), "data": _compact(data, 0, cap)}
        if len(json.dumps(out, ensure_ascii=False)) <= RESULT_MAX:
            break
    return out


def tool_get_rules(ctx: dict) -> dict:
    data = svc.frame(ctx["t"], ctx.get("at"), ctx["role"], "rules", {})["data"]
    st = svc.frame(ctx["t"], None, ctx["role"], "settings", {})["data"]
    return {"rules": _compact(data), "screen": "rules",
            "limits": [{"limit": r["lab"], "value": r["value"], "unit": r["unit"], "usedBy": r["rule"], "default": r["def"], "changed": r["changed"]}
                       for r in st["rows"]],
            "tasksGoTo": [{"rule": r["rule"], "team": r["nowText"], "changed": r["changed"]} for r in st.get("teams", [])]}


def tool_get_kpis(ctx: dict) -> dict:
    d = svc.frame(ctx["t"], ctx.get("at"), ctx["role"], "dashboard", ctx.get("params") or {})["data"]
    return {"screen": "dashboard", "kpis": [{"name": k["lab"], "value": k.get("valText") or k.get("nText"), "status": k["word"], "comparison": k["cmp"]} for k in d["tiles"]]}


def tool_get_projection(ctx: dict, measure: str, at: str) -> dict:
    from .forecast import MEASURES, forecast, text
    if measure not in MEASURES:
        return {"error": "Unknown measure."}
    t = int(ctx.get("at") or ctx["t"])
    day = t // 1440
    if at.strip().lower() == "midnight":
        T = (day + 1) * 1440
    else:
        try:
            h, m = (int(x) for x in at.strip().split(":"))
            T = day * 1440 + h * 60 + m
        except ValueError:
            return {"error": "Give the time as HH:MM or midnight."}
    f = forecast(measure, t, T)
    if f["value"] is None:
        return {"measure": MEASURES[measure][0], "result": f["method"]}
    return {"measure": MEASURES[measure][0], "at": f["at"], "made at": hhmm(t), "result" if f.get("done") else "projected": text(f),
            "method": f["method"], "lowConfidence": bool(f.get("lowConf")), "screen": "dashboard"}


def tool_lookup(ctx: dict, number: str) -> dict:
    hit = svc.get_lookup(number)
    if not hit.get("kind"):
        return {"error": hit.get("msg") or "No order or ASN with that number."}
    t, at, role = ctx["t"], ctx.get("at"), ctx["role"]
    rec = svc.get_order(hit["i"], t, at, role) if hit["kind"] == "order" else svc.get_asn(hit["i"], t, at, role)
    return {"kind": hit["kind"], "record": _compact(rec), "screen": "outbound" if hit["kind"] == "order" else "inbound"}


def run_tool(ctx: dict, name: str, args: dict) -> dict:
    try:
        if name == "get_screen":
            return tool_get_screen(ctx, args.get("screen", ""))
        if name == "get_rules":
            return tool_get_rules(ctx)
        if name == "get_kpis":
            return tool_get_kpis(ctx)
        if name == "get_projection":
            return tool_get_projection(ctx, args.get("measure", ""), args.get("at", ""))
        if name == "lookup":
            return tool_lookup(ctx, str(args.get("number", "")))
    except svc.ActionError as e:
        return {"error": str(e)}
    return {"error": f"Unknown tool {name}."}


# ---------------------------------------------------------------- the call to the provider
def has_server_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())


# Suggested questions per screen (UX fix 15b); the Dashboard and Priorities also differ per role
SUGGEST: dict[str, list[str]] = {
    "dashboard:out": ["How many orders are past their planned day?", "Which forwarder should I call first?", "Will we clear today's orders by 18:00?"],
    "dashboard:in": ["How many deliveries are waiting at the dock?", "What share of today's receipts were within usual time?", "Which ASN has waited longest?"],
    "dashboard:plan": ["How many orders planned today are still open?", "What is projected to be open at the 18:00 cut-off?", "Which lane has the most late orders?"],
    "dashboard:mgr": ["How is on-time this week against the target?", "Which rule cards are open now?", "What is projected for orders past their planned day at 18:00?"],
    "dashboard:dq": ["How many data issues are open?", "Which check has the most issues?", "Is the number of data issues projected to change by 18:00?"],
    "priorities": ["Which card should I act on first?", "Why is forwarder 013 late?", "What does the top card ask me to do?"],
    "tasks": ["Which of my tasks are overdue?", "Who has the most open tasks?", "Draft a task for the top card."],
    "outbound": ["Which forwarder should I call first?", "How many orders are not packed?", "Why is forwarder 013 late?"],
    "inbound": ["How many deliveries are at the dock?", "Which ASN has waited longest?", "Where is today's stock going (putaway zone)?"],
    "trace": ["Where is this order now?", "Is this order late against its planned day?", "Which carton went out last?"],
    "activity": ["What was the busiest hour today?", "How many lines were done in the last 3 hours?", "How does today compare with usual?"],
    "trends": ["Which day of the week had the worst on-time?", "Which forwarder is late most often?", "Was this week better than usual?"],
    "whatif": ["How many people would the busiest day need?", "What does +20% volume mean for staffing?", "Which day is the busiest?"],
    "checks": ["How many data issues are open?", "Which check finds the most issues?", "What does DQ-01 check?"],
    "rules": ["What does OUT-01 watch and what is its limit?", "Which rules belong to my role?", "Which limits were changed from the default?"],
    "settings": ["Which limits were changed from the default?", "What is the on-time target?", "Who do OUT-01 tasks go to?"],
}


def suggestions(view: str, role: str) -> list[str]:
    return SUGGEST.get(f"{view}:{role}") or SUGGEST.get(view) or SUGGEST[f"dashboard:{role}" if f"dashboard:{role}" in SUGGEST else "dashboard:out"]


def status(view: str = "dashboard", role: str = "out") -> dict:
    return {"serverKey": has_server_key(), "model": MODEL, "perSession": QUESTIONS_PER_SESSION, "suggest": suggestions(view, role)}


def _client(key: str):
    import anthropic
    return anthropic.Anthropic(api_key=key, max_retries=0)


def _not_set_up() -> dict:
    return {"ok": False, "setup": True, "answer": "Ask Dymos is not set up yet: no API key. The team can set ANTHROPIC_API_KEY on the "
            "server, or you can paste your own key in Settings > Assistant (kept in this browser only).", "numbers": [], "task": None}


def ask(body: dict, user_key: str | None = None) -> dict:
    """One question. body: question, role, view, t, at, params (filters), session. Never returns or logs a key."""
    q = str(body.get("question") or "").strip()[:500]
    if not q:
        raise svc.ActionError("Ask a question first.")
    key = (user_key or "").strip() or os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        return _not_set_up()
    sess = str(body.get("session") or "anon")[:64]
    with _lock:
        used = _sessions.get(sess, 0)
        if used >= QUESTIONS_PER_SESSION:
            return {"ok": False, "limit": True, "answer": f"That is the limit of {QUESTIONS_PER_SESSION} questions for this session. "
                    "Reload the page to start a new one.", "numbers": [], "task": None, "left": 0}
        _sessions[sess] = used + 1
    ctx = {"role": body.get("role") or "out", "t": int(body.get("t") or svc.T0), "at": body.get("at"),
           "params": body.get("params") or {}, "view": body.get("view") or "dashboard"}
    ctx["t"] = svc._clamp_t(ctx["t"])
    try:
        out = _loop(key, ctx, q)
    except Exception as e:  # noqa: BLE001 - never pass provider errors (or anything holding the key) to the page
        out = {"ok": False, "answer": _error_text(e), "numbers": [], "task": None}
    out["left"] = QUESTIONS_PER_SESSION - used - 1
    out["answer"] = scrub(out.get("answer", ""))
    for n in out.get("numbers", []):
        n["what"] = scrub(n.get("what", ""))
    if out.get("task"):
        out["task"] = {k: scrub(v) for k, v in out["task"].items()}
    return out


def _error_text(e: Exception) -> str:
    import anthropic
    if isinstance(e, anthropic.AuthenticationError):
        return "The AI provider rejected the API key. Check the key in Settings > Assistant or on the server."
    if isinstance(e, (anthropic.APITimeoutError, TimeoutError)):
        return "The answer took longer than 30 seconds, so it was stopped. Try a shorter question."
    if isinstance(e, anthropic.RateLimitError):
        return "The AI provider is busy (rate limit). Try again in a minute."
    if isinstance(e, anthropic.APIConnectionError):
        return "Could not reach the AI provider. Check the connection and try again."
    if isinstance(e, anthropic.APIStatusError):
        return f"The AI provider returned an error ({e.status_code}). Try again later."
    return "Something went wrong while answering. Try again."


def _loop(key: str, ctx: dict, q: str) -> dict:
    client = _client(key)
    t_show = ctx.get("at") or ctx["t"]
    intro = (f"Context: role {ctx['role']}, screen {ctx['view']}, replay time {when(t_show)}"
             + (f", filters {json.dumps(ctx['params'], ensure_ascii=False)}" if ctx["params"] else "") + f".\n\nQuestion: {q}")
    messages: list = [{"role": "user", "content": intro}]
    deadline = time.monotonic() + TIMEOUT_S
    consulted: list[dict] = []
    extra: dict[str, Any] = {}
    if MODEL in FALLBACK_MODELS:
        extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    for _ in range(MAX_ROUNDS):
        left = deadline - time.monotonic()
        if left <= 1:
            raise TimeoutError
        r = client.beta.messages.create(model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages,
                                        output_config={"effort": "low"}, timeout=left, **extra)
        if r.stop_reason == "refusal":
            return {"ok": False, "answer": "I can't answer that one. Try asking about a screen, a rule or a number in the twin.",
                    "numbers": [], "task": None}
        calls = [b for b in r.content if getattr(b, "type", "") == "tool_use"]
        fin = next((b for b in calls if b.name == "answer"), None)
        if fin is not None:
            a = fin.input if isinstance(fin.input, dict) else json.loads(fin.input)
            task = a.get("task") or {}
            return {"ok": True, "answer": a.get("text", ""), "numbers": [n for n in a.get("numbers", []) if n.get("value")],
                    "task": task if task.get("title") else None, "consulted": consulted}
        if not calls:                                   # plain text instead of the answer tool
            txt = " ".join(b.text for b in r.content if getattr(b, "type", "") == "text").strip()
            return {"ok": True, "answer": txt or "I can't tell from this data.", "numbers": [], "task": None, "consulted": consulted,
                    **({"cut": True} if r.stop_reason == "max_tokens" else {})}
        messages.append({"role": "assistant", "content": r.content})
        results = []
        for b in calls:
            args = b.input if isinstance(b.input, dict) else json.loads(b.input)
            res = run_tool(ctx, b.name, args)
            consulted.append({"tool": b.name, **({"screen": args["screen"]} if b.name == "get_screen" else {}),
                              **({"record": args["number"]} if b.name == "lookup" else {})})
            body = json.dumps(res, ensure_ascii=False)
            if len(body) > RESULT_MAX:   # never send cut-off JSON
                body = json.dumps({"error": "This result is too long; ask about one screen or record."})
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": body,
                            **({"is_error": True} if "error" in res else {})})
        messages.append({"role": "user", "content": results})
    return {"ok": True, "answer": "I can't tell from this data within the time allowed.", "numbers": [], "task": None, "consulted": consulted}
