"""Timed synthetic network probe against deployed runtime, never a production SLO."""
import concurrent.futures
import json
import os
import statistics
import time
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

BASE = os.environ.get("DG_PROBE_URL", "http://127.0.0.1:8080")
KEY = Path(os.environ["DG_KEY_FILE"]).read_text().strip()
COUNT = 400


def request(path, data=None, auth=True):
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if auth:
        headers["Authorization"] = "Bearer " + KEY
    req = urllib.request.Request(BASE+path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


def send(i):
    p = {"event_id": str(uuid4()), "model_version": "fixture-v1", "calibration_version": "cal-v1",
         "event_time_rel_s": 61, "proba_positive": (i % 80)/100}
    t = time.perf_counter()
    status, body = request("/v1/telemetry", p)
    return status, body, (time.perf_counter()-t)*1000


assert request("/health", auth=False)[0] == 200
assert request("/ready", auth=False)[0] == 200
assert request("/v1/windows", auth=False)[0] == 401
assert request("/v1/policy")[1]["policy"]["scope"] == "synthetic_smoke"
before = request("/v1/windows")[1]["windows"]
n_before = next((r["n"] for r in before if r["window_index"] == 1), 0)
start = time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    output = list(pool.map(send, range(COUNT)))
elapsed = time.perf_counter()-start
assert all(x[0]==202 and not x[1]["duplicate"] for x in output), "unexpected responses"
row = next(r for r in request("/v1/windows")[1]["windows"] if r["window_index"] == 1)
assert row["n"] == n_before+COUNT and row["actual_accuracy"] is None
times = sorted(x[2] for x in output)
print(json.dumps({"scope":"synthetic_smoke", "requests":COUNT,"concurrent_clients":8,
                  "errors":0,"throughput_req_s":round(COUNT/elapsed,2),
                  "p50_ms":round(statistics.median(times),2),
                  "p95_ms":round(times[int(0.95*len(times))-1],2),
                  "total_persisted_window_n":row["n"]}, indent=2))
