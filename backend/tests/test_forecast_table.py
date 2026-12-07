"""I51: the pre-computed forecast table gives exactly what forecast() computes, and /api/frames?ts= loads simulated nows."""
import json
import random

from app import forecast as F
from app import forecast_table as FT
from app.i18n import wire

FRI_0900 = 20 * 1440 + 540


def test_table_is_up_to_date():
    assert FT.TABLE_FILE.exists(), "Build the forecast table: cd backend && python -m app.forecast_table"
    assert FT.table(), ("forecast.py, dataset.py or the data changed since the forecast table was built. "
                        "Rebuild it (a few minutes): cd backend && python -m app.forecast_table")


def test_table_matches_live_forecasts():
    tab = FT.table()
    keys = random.Random(51).sample(sorted(tab), 50)
    hook = F._table_lookup
    F._table_lookup = None
    try:
        for k in keys:
            assert json.dumps(wire(F.forecast(*k)), sort_keys=True) == json.dumps(wire(tab[k]), sort_keys=True), k
    finally:
        F._table_lookup = hook


def test_table_answer_is_a_fresh_dict():
    k = next(iter(FT.table()))
    a = F.forecast(*k)
    a["value"] = "changed"
    assert F.forecast(*k)["value"] != "changed"


def test_frames_by_simulated_now():
    from app import dev_server, service as svc
    ts = [FRI_0900 - 60, FRI_0900]
    one = [svc.frame(t, None, "out", "work", {}) for t in ts]
    got = svc.frames(FRI_0900, [], "out", "work", {}, ts)["frames"]
    assert [f["t"] for f in got] == ts and all(f["at"] is None for f in got) and got == one
    q = {"t": [str(FRI_0900)], "ts": [",".join(map(str, ts))], "role": ["out"], "view": ["work"]}
    assert [f["t"] for f in dev_server._get("/api/frames", q)["frames"]] == ts
    from fastapi.testclient import TestClient
    from app import main
    r = TestClient(main.app).get("/api/frames", params={"t": FRI_0900, "ts": ",".join(map(str, ts)), "role": "out", "view": "work",
                                          "obBy": "lane"})   # an optional value: uvicorn used to answer 500 to these
    assert r.status_code == 200 and [f["t"] for f in r.json()["frames"]] == ts
