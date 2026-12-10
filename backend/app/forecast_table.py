"""Pre-computed forecasts (I51): every answer of forecast.forecast() the screens ask for, worked out once.

forecast(key, t, T) depends only on the committed data (not on tasks, actions or settings), and it is ~95% of the
time a new hour takes. With this table the server (also the free online one: little CPU, 512 MB) builds any hour of
the week in tens of milliseconds, so the browser can load the whole week behind the loading page.

Rebuild after changing forecast.py, dataset.py or the data (takes a few minutes):

    cd backend && python -m app.forecast_table

The file keeps a hash of those sources. If they changed since the build, the table is ignored (answers stay correct,
the server is just slower) and tests/test_forecast_table.py says to rebuild it.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from .i18n import Msg, RichMsg

HERE = Path(__file__).parent
TABLE_FILE = HERE / "data" / "forecast_table.json.gz"
SOURCES = [HERE / "forecast.py", HERE / "dataset.py", HERE / "data" / "twin_data.json"]
FORMAT = 1
log = logging.getLogger(__name__)

Key = tuple[str, int, int, bool]


def source_hash() -> str:
    h = hashlib.sha256()
    for p in SOURCES:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


# ---------------------------------------------------------------- JSON with messages and tuples kept
def _enc(o: Any) -> Any:
    if isinstance(o, Msg):
        return {"$m": [o.key, str(o), {k: _enc(v) for k, v in o.params.items()}]}
    if isinstance(o, RichMsg):
        return {"$r": [o.key, [_enc(v) for v in o], {k: _enc(v) for k, v in o.params.items()}]}
    if isinstance(o, dict):
        return {k: _enc(v) for k, v in o.items()}
    if isinstance(o, tuple):
        return {"$t": [_enc(v) for v in o]}
    if isinstance(o, list):
        return [_enc(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    return o


def _dec(o: Any) -> Any:
    if isinstance(o, dict):
        if len(o) == 1:
            (k, v), = o.items()
            if k == "$m":
                return Msg(v[0], v[1], **{a: _dec(b) for a, b in v[2].items()})
            if k == "$r":
                return RichMsg(v[0], [_dec(x) for x in v[1]], **{a: _dec(b) for a, b in v[2].items()})
            if k == "$t":
                return tuple(_dec(x) for x in v)
        return {k: _dec(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_dec(v) for v in o]
    return o


# ---------------------------------------------------------------- read
@lru_cache(maxsize=1)
def table() -> dict[Key, dict]:
    """The table, or {} when the file is missing or was built from other sources."""
    try:
        with gzip.open(TABLE_FILE, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return {}
    if doc.get("format") != FORMAT or doc.get("hash") != source_hash():
        log.warning("forecast_table.json.gz is out of date: forecasts are computed live. Rebuild: python -m app.forecast_table")
        return {}
    return {(k, int(t), int(T), bool(ob)): _dec(v) for k, t, T, ob, v in doc["rows"]}


def lookup(key: str, t: int, T: int, only_before: bool) -> dict | None:
    hit = table().get((key, t, T, only_before))
    return dict(hit) if hit is not None else None   # a fresh dict each call, like forecast() itself


# ---------------------------------------------------------------- build
DEFAULT_PARAMS = {"tlPast": "yday", "tlNext": "mid", "obBy": "lane", "obCap": 15, "traceQ": "0000031762", "trWk": True,
                  "wi": 0, "acH": 3, "trF": "16-23|all|||A"}   # the frontend's defaults (DEFAULT_UI in App.tsx)


def build(path: Path = TABLE_FILE) -> int:
    """Record every forecast() answer while building each screen, role and hour of the week on an empty demo state."""
    from . import forecast as F
    from . import state
    from .dataset import T0, T1
    from .engine import ROLES
    from .screens import VIEWS
    from . import service as svc

    keys: set[Key] = set()

    def rec(key: str, t: int, T: int, only_before: bool) -> None:
        keys.add((key, t, T, only_before))
        return None                                        # not in the table: forecast() computes it live

    old_store, old_hook = state._store, F._table_lookup
    with tempfile.TemporaryDirectory() as tmp:
        state._store = state.Store(Path(tmp) / "state.json")   # default limits, no tasks: never the local state.json
        F._table_lookup = rec
        try:
            a = time.time()
            for h in range(T0, T1 + 1, 60):
                for role in ROLES:
                    for view in VIEWS:
                        svc.frame(h, None, role, view, DEFAULT_PARAMS)
                print(f"\r{(h - T0) // 60 + 1}/{(T1 - T0) // 60 + 1} hours, {len(keys)} forecasts, {time.time() - a:.0f} s", end="", flush=True)
            print()
            F._table_lookup = None
            rows = {k: F.forecast(*k) for k in sorted(keys)}   # already in forecast.py's own caches: fast
        finally:
            state._store, F._table_lookup = old_store, old_hook
    doc = {"format": FORMAT, "hash": source_hash(),
           "rows": [[k[0], k[1], k[2], k[3], _enc(v)] for k, v in rows.items()]}
    data = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    path.write_bytes(gzip.compress(data, mtime=0))   # mtime 0: the same table gives the same bytes
    table.cache_clear()
    return len(rows)


if __name__ == "__main__":
    n = build()
    print(f"Wrote {n} forecasts to {TABLE_FILE} ({TABLE_FILE.stat().st_size / 1e6:.1f} MB)")
