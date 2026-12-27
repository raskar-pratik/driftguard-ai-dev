"""Isolated runtime tests: explicit synthetic score fixtures, no research dependencies."""
import concurrent.futures
import sqlite3
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from runtime_api import Policy, create_app

KEY = "a" * 64  # synthetic test fixture only
AUTH = {"Authorization": "Bearer " + KEY}
POLICY = Policy(schema_version="runtime-v1", scope="synthetic_smoke", model_version="fixture-v1",
                calibration_version="cal-v1", threshold=0.5, reference_mean=0.2,
                accuracy_floor=0.8, mean_delta=0.2, window_seconds=60, min_n=2, max_records=100)


def score(**kw):
    return {"event_id": str(uuid4()), "model_version": "fixture-v1", "calibration_version": "cal-v1",
            "event_time_rel_s": 61, "proba_positive": 0.6, **kw}


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "runtime.db")
        self.app = create_app(POLICY, self.path, KEY)
        self.ctx = TestClient(self.app)
        self.client = self.ctx.__enter__()

    def tearDown(self):
        self.ctx.__exit__(None, None, None)
        self.tmp.cleanup()

    def post(self, p):
        return self.client.post("/v1/telemetry", json=p, headers=AUTH)

    def test_auth_and_no_model_upload(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/ready").status_code, 200)
        self.assertEqual(self.client.get("/v1/windows").status_code, 401)
        self.assertEqual(self.client.get("/v1/windows", headers={"Authorization": "Bearer wrong"}).status_code, 401)
        self.assertEqual(self.client.get("/v1/windows", headers=[("Authorization", "Bearer "+KEY), ("Authorization", "Bearer "+KEY)]).status_code, 401)
        self.assertEqual(self.client.post("/v1/predictions", json=score(), headers=AUTH).status_code, 404)
        self.assertEqual(self.client.get("/docs", headers=AUTH).status_code, 404)
        with self.assertRaises(ValueError):
            create_app(POLICY, self.path, "short")

    def test_body_and_validation(self):
        self.assertEqual(self.client.post("/v1/telemetry", content=b"x"*5000,
            headers={**AUTH,"Content-Type":"application/json"}).status_code, 413)
        self.assertEqual(self.client.post("/v1/telemetry", content=b"x", headers=AUTH).status_code, 415)
        for bad in [score(proba_positive=-1), score(proba_positive="0.5"), score(event_time_rel_s=-1),
                    score(raw_features={"x": 1}), score(event_id="not-id")]:
            response = self.post(bad)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {"detail":{"code":"invalid_payload"}})
        self.assertEqual(self.post(score(model_version="unknown")).status_code, 409)

    def test_aggregate_and_scopes(self):
        self.assertEqual(self.post(score(proba_positive=0.6)).status_code, 202)
        row = self.client.get("/v1/windows", headers=AUTH).json()["windows"][0]
        self.assertFalse(row["eligible"])
        self.assertIsNone(row["estimated_accuracy"])
        self.assertEqual(self.post(score(proba_positive=0.2)).status_code, 202)
        row = self.client.get("/v1/windows", headers=AUTH).json()["windows"][0]
        self.assertEqual(row["n"], 2)
        self.assertAlmostEqual(row["mean_prob"], 0.4)
        self.assertAlmostEqual(row["estimated_accuracy"], 0.7)
        self.assertTrue(row["performance_signal"])
        self.assertIsNone(row["actual_accuracy"])
        self.assertEqual(row["scope"], "synthetic_smoke")

    def test_concurrent_idempotency(self):
        p = score()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(self.post, [p]*24))
        self.assertTrue(all(r.status_code==202 for r in responses))
        self.assertEqual(sum(not r.json()["duplicate"] for r in responses), 1)
        self.assertEqual(self.post({**p,"proba_positive":0.7}).status_code, 409)
        row = self.client.get("/v1/windows", headers=AUTH).json()["windows"][0]
        self.assertEqual(row["n"], 1)

    def test_restart_and_policy_binding(self):
        self.post(score())
        with TestClient(create_app(POLICY, self.path, KEY)) as restarted:
            self.assertEqual(restarted.get("/v1/windows", headers=AUTH).json()["windows"][0]["n"],1)
        with self.assertRaises(ValueError):
            with TestClient(create_app(POLICY.model_copy(update={"threshold":0.7}), self.path, KEY)):
                pass

    def test_quota_and_backup_restore(self):
        path = str(Path(self.tmp.name)/"quota.db")
        capped = POLICY.model_copy(update={"max_records":2})
        p = score()
        with TestClient(create_app(capped,path,KEY)) as client:
            for q in [p,score()]:
                self.assertEqual(client.post("/v1/telemetry",json=q,headers=AUTH).status_code,202)
            self.assertEqual(client.post("/v1/telemetry",json=score(),headers=AUTH).status_code,503)
            self.assertTrue(client.post("/v1/telemetry",json=p,headers=AUTH).json()["duplicate"])
        backup = str(Path(self.tmp.name)/"restored.db")
        src, dst = sqlite3.connect(path), sqlite3.connect(backup)
        try: src.backup(dst)
        finally: src.close(); dst.close()
        with TestClient(create_app(capped,backup,KEY)) as restored:
            self.assertEqual(restored.get("/v1/windows",headers=AUTH).json()["windows"][0]["n"],2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
