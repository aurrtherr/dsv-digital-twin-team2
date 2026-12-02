"""UX fix 16b: text the backend writes, as a message key plus values, translated by the frontend.

A Msg is the English text (it is a str, so the rest of the backend, the tests and the assistant keep using it as
before) that also carries a key into frontend/src/locales/<lang>.json and the values to put in it. On the way out,
wire() turns every Msg into {"key": ..., "params": {...}}; the frontend (src/i18n.ts) translates it from the same files.
A rich Msg (RM) is a list of [text, bold] segments, like R(), and goes out with "rich": true.

Params are plain data or typed values the frontend formats in the person's language:
  numbers -> formatted with Intl;  D(day) -> "Fri 21 Aug";  DS(day) -> "Fri 21";  WD(day) -> "Fri";
  W(t) -> "Fri 21 Aug 09:00";  HM(t) -> "09:00";  F(x, n) -> x with n decimals;  a nested Msg -> translated.
Strings are never translated: rule IDs, forwarder and country codes, ASN, order and carton numbers stay as they are.
tests/test_i18n.py renders every Msg the screens send with en.json and checks it equals the English text here.
"""
from __future__ import annotations

from typing import Any


class Msg(str):
    """English text plus its message key and values."""

    def __new__(cls, key: str, text: str, /, **params: Any):
        s = super().__new__(cls, text)
        s.key, s.params = key, params
        return s

    def __reduce__(self):          # copy / deepcopy / pickle keep the key
        return (_msg, (self.key, str(self), self.params))


def _msg(key, text, params):
    return Msg(key, text, **params)


class RichMsg(list):
    """Rich text ([[text, bold], ...], as R() makes) plus its message key; the template marks bold parts with <b>."""

    def __init__(self, key: str, segs: list, /, **params: Any):
        super().__init__(segs)
        self.key, self.params = key, params

    def __reduce__(self):
        return (_rich, (self.key, list(self), self.params))


def _rich(key, segs, params):
    return RichMsg(key, segs, **params)


def M(key: str, text: str, /, **params: Any) -> Msg:
    return Msg(key, text, **params)


def RM(key: str, segs: list, /, **params: Any) -> RichMsg:
    return RichMsg(key, segs, **params)


# typed params (the frontend formats them in the person's language)
def D(day: int) -> dict:
    return {"d": int(day)}


def DS(day: int) -> dict:
    return {"ds": int(day)}


def WD(day: int) -> dict:
    return {"wd": int(day)}


def W(t) -> dict:
    return {"w": None if t is None else int(t)}


def HM(t) -> dict:
    return {"hm": int(t)}


def F(x: float, n: int = 1) -> dict:
    return {"f": float(x), "n": n}


def mwhen(t) -> Msg:
    """A time shown on its own ("Fri 21 Aug 09:00", or "—"), translated by the frontend."""
    from .fmt import when
    return Msg("common.v", when(t), v=W(t))


def mday(d: int) -> Msg:
    from .fmt import day_label
    return Msg("common.v", day_label(d), v=D(d))


def mdayn(d: int) -> Msg:
    from .fmt import day_n
    return Msg("common.v", day_n(d), v=DS(d))


def mmin(m: int) -> Msg:
    """A duration ("2 h 5 min")."""
    from .fmt import in_min
    return Msg("common.v", in_min(m), v={"m": int(m)})


def cat(*parts):
    """Parts of one sentence (messages or plain text) joined, each part still translated (UX fix 16b)."""
    parts = [p for p in parts if p != ""]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    rest = cat(*parts[1:])
    return Msg("proj.join2", parts[0] + rest, a=parts[0], b=rest)


def mwd(d: int) -> Msg:
    """A weekday on its own ("Mon")."""
    from .fmt import WD
    return Msg("common.v", WD[d % 7], v={"wd": int(d)})


# Names used at the call sites (D, F and W are taken by other things in some modules)
Day, DayS, WeekD, When, Hm, Fix = D, DS, WD, W, HM, F


def wire(obj: Any) -> Any:
    """Every Msg / RichMsg in obj (dicts, lists, tuples) as {"key", "params"[, "rich"]}; everything else unchanged."""
    if isinstance(obj, Msg):
        return {"key": obj.key, "params": {k: wire(v) for k, v in obj.params.items()}}
    if isinstance(obj, RichMsg):
        return {"key": obj.key, "params": {k: wire(v) for k, v in obj.params.items()}, "rich": True}
    if isinstance(obj, dict):
        return {k: wire(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [wire(v) for v in obj]
    return obj


def wired_route():
    """FastAPI route class whose endpoints return wire(result): messages leave as {key, params} (UX fix 16b)."""
    import functools
    import inspect
    from fastapi.routing import APIRoute

    def wrap(fn):
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def a(*args, **kw):
                return wire(await fn(*args, **kw))
            return a

        @functools.wraps(fn)
        def s(*args, **kw):
            return wire(fn(*args, **kw))
        return s

    class WireRoute(APIRoute):
        def __init__(self, path, endpoint, **kw):
            super().__init__(path, wrap(endpoint), **kw)
    return WireRoute


DISMISS = ["Already handled outside the twin", "Data issue, not a real problem", "Not a priority today", "Other"]


def reason_msg(r: str):
    """A dismiss reason from the dialog's list as a message (dialogs.dm.r0..r3); anything else stays as typed."""
    return M(f"dialogs.dm.r{DISMISS.index(r)}", r) if r in DISMISS else r


def task_text(x: dict, field: str):
    """A task's or proposal's card text (title, action, why, doer, done) in its message form when one was kept (UX fix 16b)."""
    m = (x.get("msg") or {}).get(field)
    return from_store(m) if m else x.get(field)


def to_store(m: Any) -> Any:
    """A Msg kept in the shared state (state.json): its key and values next to the English text, so it can be rebuilt."""
    if isinstance(m, Msg):
        return {"key": m.key, "params": {k: to_store(v) for k, v in m.params.items()}, "text": str(m)}
    return m


def from_store(v: Any) -> Any:
    """Undo to_store: a stored {"key", "params", "text"} becomes a Msg again; a plain string stays a string."""
    if isinstance(v, dict) and "key" in v and "text" in v:
        return Msg(v["key"], v["text"], **{k: from_store(x) for k, x in (v.get("params") or {}).items()})
    return v
