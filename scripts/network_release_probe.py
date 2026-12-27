"""Loopback-only synthetic HTTP verification; intentionally not a production SLA."""
from __future__ import annotations

import argparse
import http.client
import json
import os
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor


def call(path, payload=None, *, auth=True, raw=None, port=8000):
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + os.environ["DRIFTGUARD_API_KEY"]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    start = time.perf_counter()
    try:
        data = raw if raw is not None else None if payload is None else json.dumps(payload)
        conn.request("GET" if data is None else "POST", path, body=data, headers=headers)
        res = conn.getresponse()
        body = res.read()
        return res.status, json.loads(body), dict(res.getheaders()), 1000*(time.perf_counter()-start)
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--requests", type=int, default=250)
    args = parser.parse_args()
    if not 20 <= args.requests <= 1000:
        parser.error("20–1000 requests per concurrency tier")
    if len(os.environ.get("DRIFTGUARD_API_KEY", "")) < 32:
        parser.error("an ephemeral local API key is required")
    prefix = uuid.uuid4().hex
    def request(path, payload=None, **kwargs):
        return call(path, payload, port=args.port, **kwargs)

    def body(i):
        return {"request_id": f"{prefix}-{i}", "entity_id": f"synthetic-{i}",
                "event_time_rel_s": i, "features": {"x1": 0.7}}

    path = "/v1/predictions"
    summary = "/v1/monitoring/summary"
    assert request("/health", auth=False)[0] == 200
    assert request("/ready", auth=False)[1]["synthetic_fixture"] is True
    assert request(summary, auth=False)[0] == 401
    assert request(path, body(0), auth=False)[0] == 401
    status, baseline, headers, _ = request(summary)
    assert status == 200 and headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-store"
    assert headers["referrer-policy"] == "no-referrer"
    assert request(path, raw=b"x" * 65537)[0] == 413
    assert request(path, raw=b'{"features":{"x1":NaN}}')[0] == 422
    assert request(path, {**body(0), "feature_schema_version": "unknown"})[0] == 422
    original = request(path, body(0))
    assert original[0] == 200 and original[1]["synthetic"] is True
    assert request(path, body(0))[1] == original[1]
    assert request(path, {**body(0), "entity_id": "conflict"})[0] == 409
    results = []
    for tier, workers in enumerate((1, 4, 8, 16), start=1):
        def one(i, tier=tier):
            return request(path, body(tier*args.requests+i))
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            responses = list(pool.map(one, range(args.requests)))
        elapsed = time.perf_counter() - start
        errors = sum(r[0] != 200 for r in responses)
        durations = sorted(r[3] for r in responses)
        results.append({"workers": workers, "requests": args.requests, "errors": errors,
                        "requests_per_second": round(args.requests/elapsed, 2),
                        "p50_ms": round(statistics.median(durations), 2),
                        "p95_ms": round(durations[(95*len(durations)+99)//100-1], 2)})
        if errors:
            raise RuntimeError(f"{workers} workers: {errors} errors")
    end = request(summary)[1]
    persisted = end["n_predictions"] - baseline["n_predictions"]
    if persisted != 4*args.requests+1:
        raise RuntimeError("persistence or idempotency count mismatch")
    print(json.dumps({"scope": "synthetic_loopback_http", "checks": {
        "auth": "pass", "headers": "pass", "payload_limit": "pass", "malformed_json": "pass",
        "schema": "pass", "idempotency": "pass", "persistence": "pass"},
        "persisted": persisted, "results": results, "production_certified": False}, indent=2))


if __name__ == "__main__":
    main()
