from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from driftguard.serve.app import create_app


def body(request_id="req"):
    return {"request_id": request_id, "entity_id": "demo",
            "event_time_rel_s": 1.0, "features": {"x1": 1.0}}


def test_optional_auth_and_headers(tmp_path, monkeypatch):
    monkeypatch.setenv("DRIFTGUARD_API_KEY", "test-only-not-a-credential-" + "X"*32)
    token = "Bearer " + "test-only-not-a-credential-" + "X"*32
    with TestClient(create_app(str(tmp_path/"db"))) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/v1/predictions", json=body()).status_code == 401
        response = client.post("/v1/predictions", json=body(), headers={"Authorization": token})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"


def test_bounded_payload_and_validation(tmp_path):
    with TestClient(create_app(str(tmp_path/"db"))) as client:
        assert client.post("/v1/predictions", content=b"x"*65537).status_code == 413
        # No declared content length: actual streamed bytes must also be bounded.
        assert client.post("/v1/predictions", content=iter([b"x"*40000, b"x"*30000])).status_code == 413
        invalid = '{"request_id":"req","entity_id":"demo","event_time_rel_s":NaN,"features":{"x1":1}}'
        assert client.post("/v1/predictions", content=invalid, headers={"content-type": "application/json"}).status_code == 422
        assert client.post("/v1/predictions", json={**body(), "unexpected": True}).status_code == 422
        assert client.post("/v1/predictions", json={**body(), "request_id": "x"*129}).status_code == 422
        assert client.get("/v1/monitoring/summary?threshold=1.5").status_code == 422


def test_parallel_idempotency_and_aggregate(tmp_path):
    with TestClient(create_app(str(tmp_path/"db"))) as client:
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(lambda _: client.post("/v1/predictions", json=body()), range(32)))
        assert all(r.status_code == 200 for r in responses)
        assert all(r.json() == responses[0].json() for r in responses)
        result = client.get("/v1/monitoring/summary").json()
        assert result["n_predictions"] == 1 and result["scope"] == "synthetic_smoke"
        assert result["n_real"] == 0 and result["n_synthetic"] == 1
