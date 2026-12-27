"""Bounded synthetic in-process load probe; not a network or production benchmark."""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from driftguard.serve.app import create_app


def probe(requests: int, workers: int):
    with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(str(Path(tmp) / "probe.db"))) as client:
        def one(i):
            start = time.perf_counter()
            response = client.post("/v1/predictions", json={
                "request_id": f"probe-{i}", "entity_id": f"synthetic-{i}",
                "event_time_rel_s": i, "features": {"x1": 1.0},
            })
            return response.status_code, 1000*(time.perf_counter() - start)

        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(one, range(requests)))
        elapsed = time.perf_counter()-start
        timing = sorted(x[1] for x in results)
        summary = client.get("/v1/monitoring/summary").json()
        errors = sum(status != 200 for status, _ in results)
        if errors or summary["n_predictions"] != requests:
            raise RuntimeError("load probe failed request or persistence checks")
        return {"workers": workers, "requests": requests, "errors": errors,
                "persisted": summary["n_predictions"], "requests_per_second": requests/elapsed,
                "p50_ms": statistics.median(timing),
                "p95_ms": timing[max(0, (95*len(timing)+99)//100-1)], "elapsed_s": elapsed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=200)
    args = parser.parse_args()
    if not 20 <= args.requests <= 10000:
        parser.error("requests must be 20–10000")
    print(json.dumps({"scope": "synthetic_in_process", "python": platform.python_version(),
                      "platform": platform.system(), "results": [probe(args.requests, w) for w in [1, 4, 8]]}, indent=2))


if __name__ == "__main__":
    main()
