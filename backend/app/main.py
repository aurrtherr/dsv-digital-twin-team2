"""FastAPI app: the HTTP layer over service.py.

Run (from backend/):  uvicorn app.main:app --reload --port 8000
API docs:             http://localhost:8000/docs
"""
from typing import Any, Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import assistant
from . import service as svc
from .i18n import wire, wired_route

app = FastAPI(title="Warehouse Twin API", version="1.0.0",
              description="Backend for the warehouse digital twin prototype (SUTD 40.318, Team 2). Replay of one week of the client’s data.")
app.router.route_class = wired_route()   # UX fix 16b: every message goes out as {key, params}
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _wrap(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except svc.ActionError as e:
        raise HTTPException(status_code=400, detail=wire(e.args[0]) if e.args else str(e))   # UX fix 16b: a message the frontend translates


# ---------------------------------------------------------------- read
@app.get("/api/health")
def health() -> dict:
    from .dataset import get_dataset
    D = get_dataset()
    return {"ok": True, "orders": D.n_orders, "asns": len(D.asns), "cartons": len(D.cartons)}


@app.get("/api/meta")
def meta() -> dict:
    return svc.meta()


@app.get("/api/frame")
def frame(t: int, role: str = "out", view: str = "shift", at: Optional[int] = None,
          obBy: Optional[str] = None, obSel: Optional[str] = None, obCap: Optional[int] = None, arSel: Optional[str] = None,
          traceQ: Optional[str] = None, trWk: bool = False, wi: int = 20, acH: Optional[int] = None, tlPast: Optional[str] = None, tlNext: Optional[str] = None,
          inZone: Optional[str] = None, trF: Optional[str] = None, trSel: Optional[str] = None) -> dict:
    params = {"obBy": obBy, "obSel": obSel, "obCap": obCap, "arSel": arSel, "traceQ": traceQ, "trWk": trWk, "wi": wi, "acH": acH,
              "tlPast": tlPast, "tlNext": tlNext, "inZone": inZone, "trF": trF, "trSel": trSel}
    return svc.frame(t, at, role, view, params)


@app.get("/api/frames")
def frames(t: int, ats: str = "", role: str = "out", view: str = "shift",
           obBy: Optional[str] = None, obSel: Optional[str] = None, obCap: Optional[int] = None, arSel: Optional[str] = None,
           traceQ: Optional[str] = None, trWk: bool = False, wi: int = 20, acH: Optional[int] = None, tlPast: Optional[str] = None, tlNext: Optional[str] = None,
          inZone: Optional[str] = None, trF: Optional[str] = None, trSel: Optional[str] = None, ts: str = "") -> dict:
    """Several hours of one screen at once (ats = comma-separated times, "now" for now), for pre-loading the timeline.
    ts = comma-separated simulated nows instead (I51), for pre-loading the whole week of the clock slider."""
    params = {"obBy": obBy, "obSel": obSel, "obCap": obCap, "arSel": arSel, "traceQ": traceQ, "trWk": trWk, "wi": wi, "acH": acH,
              "tlPast": tlPast, "tlNext": tlNext, "inZone": inZone, "trF": trF, "trSel": trSel}
    try:
        return svc.frames(t, svc.parse_ats(ats), role, view, params, svc.parse_ts(ts))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/order/{i}")
def order(i: int, t: int, role: str = "out", at: Optional[int] = None) -> dict:
    return _wrap(svc.get_order, i, t, at, role)


@app.get("/api/asn/{i}")
def asn(i: int, t: int, role: str = "out", at: Optional[int] = None) -> dict:
    return _wrap(svc.get_asn, i, t, at, role)


@app.get("/api/lookup")
def lookup(q: str = Query(..., min_length=1)) -> dict:
    return svc.get_lookup(q)


@app.get("/api/whatif")
def whatif(wi: str = "0", prev: int = 0) -> dict:
    return svc.get_whatif(wi, prev)


# ---------------------------------------------------------------- demo log-in
class LoginIn(BaseModel):
    name: str
    password: str


@app.post("/api/login")
def login(b: LoginIn) -> dict:
    from .demo_users import check_login
    user = check_login(b.name, b.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Name or password not recognised.")
    return user


# ---------------------------------------------------------------- actions
class Base(BaseModel):
    t: int
    role: str


class ApproveIn(Base):
    key: str
    assign: list[str]
    due: Optional[int] = None
    note: str = ""


class DismissIn(Base):
    key: str
    reason: str
    details: str = ""


class ProposeIn(Base):
    key: str


class TickIn(Base):
    id: str
    part: str
    done: bool = True


class TaskIn(Base):
    title: str
    assign: list[str]
    due: Optional[int] = None
    note: str = ""
    link: str = ""   # optional order or ASN number


class TaskEditIn(Base):
    id: str
    due: Optional[int] = None
    clearDue: bool = False
    assign: Optional[list[str]] = None
    note: str = ""


class TaskIdIn(Base):
    id: str


class CfgIn(Base):
    values: dict[str, Any] = Field(default_factory=dict)


class UndoIn(BaseModel):
    token: dict[str, Any]


@app.post("/api/actions/approve")
def approve(b: ApproveIn) -> dict:
    return _wrap(svc.approve, b.t, b.role, b.key, b.assign, b.due, b.note)


@app.post("/api/actions/dismiss")
def dismiss(b: DismissIn) -> dict:
    return _wrap(svc.dismiss, b.t, b.role, b.key, b.reason, b.details)


@app.post("/api/actions/propose")
def propose(b: ProposeIn) -> dict:
    return _wrap(svc.propose, b.t, b.role, b.key)


@app.post("/api/actions/tick")
def tick(b: TickIn) -> dict:
    return _wrap(svc.tick, b.t, b.role, b.id, b.part, b.done)


@app.post("/api/actions/task")
def task(b: TaskIn) -> dict:
    return _wrap(svc.new_task, b.t, b.role, b.title, b.assign, b.due, b.note, b.link)


@app.post("/api/actions/task-edit")
def task_edit(b: TaskEditIn) -> dict:
    return _wrap(svc.edit_task, b.t, b.role, b.id, b.due, b.assign, b.note, b.clearDue)


@app.post("/api/actions/task-cancel")
def task_cancel(b: TaskIdIn) -> dict:
    return _wrap(svc.cancel_task, b.t, b.role, b.id)


@app.post("/api/actions/seed")
def seed(b: Base) -> dict:
    return _wrap(svc.seed, b.t, b.role)


@app.post("/api/actions/cfg")
def cfg(b: CfgIn) -> dict:
    return _wrap(svc.save_cfg, b.t, b.role, b.values)


@app.post("/api/actions/cfg-reset")
def cfg_reset(b: Base) -> dict:
    return _wrap(svc.reset_cfg, b.t, b.role)


@app.post("/api/actions/undo")
def undo(b: UndoIn) -> dict:
    return _wrap(svc.undo, b.token)


@app.get("/api/assistant/status")
def assistant_status(view: str = "dashboard", role: str = "out") -> dict:
    return assistant.status(view, role)


@app.post("/api/assistant")
def assistant_ask(b: dict[str, Any], x_user_key: Optional[str] = Header(default=None)) -> dict:
    """Ask Dymos (UX fix 15). A key in X-User-Key is used for this request only: never stored, logged or returned."""
    return _wrap(assistant.ask, b, x_user_key)


@app.post("/api/actions/reset")
def reset() -> dict:
    return svc.reset_demo()
