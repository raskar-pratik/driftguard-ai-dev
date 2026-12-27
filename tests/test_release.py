import importlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from driftguard.data.split import manifest
from driftguard.pipeline.release import (
    FEATURES,
    file_hash,
    load_real,
    main,
    psi_fixed,
    score_policy,
)
from driftguard.serve.app import create_app


def fixture_files(tmp_path):
    times = list(range(100))
    ids = list(range(200, 300))
    records = pd.DataFrame({"TransactionID": ids, "TransactionDT": times, "isFraud": [i % 2 for i in times]}, dtype=object)
    for feature in FEATURES:
        records[feature] = pd.Series([0.5]*len(records), dtype=object)
    # A target-aware full parse would fail. The sealed portion must be skipped entirely.
    records.loc[85:, "isFraud"] = "sealed"
    records.loc[85:, "TransactionAmt"] = "sealed"
    csv_path = tmp_path / "source.csv"
    records.to_csv(csv_path, index=False)
    m = manifest(times, ids, {"train_transaction": file_hash(csv_path)}, "2026-12-26")
    mf = tmp_path / "manifest.json"
    mf.write_text(json.dumps(m))
    return csv_path, mf


def test_frozen_loader_does_not_parse_sealed_rows(tmp_path):
    csv, mf = fixture_files(tmp_path)
    parts, _ = load_real(csv, mf)
    assert set(parts) == {"train", "calibration", "validation"}
    assert sum(map(len, parts.values())) == 85
    assert len(FEATURES) == 38
    assert parts["validation"].TransactionDT.max() == 84


def test_frozen_loader_rejects_hash_and_manifest_tampering(tmp_path):
    csv, mf = fixture_files(tmp_path)
    m = json.loads(mf.read_text())
    m["boundaries_rel_s"]["train"] += 1
    mf.write_text(json.dumps(m))
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        load_real(csv, mf)
    with csv.open("a") as f:
        f.write("tampering\n")
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        load_real(csv, mf)


def test_import_safe_legacy_entrypoints(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("advanced", "real", "replay"):
        importlib.import_module(f"driftguard.pipeline.{name}")
    assert not list(tmp_path.iterdir())


def test_psi_counts_outside_reference_range():
    assert psi_fixed(np.arange(100), np.arange(100)+1000) > 1
    assert psi_fixed(np.ones(10), np.ones(10)) == 0


def test_policy_denominators_and_true_before_late():
    cfg = {"horizon_s": 5, "late_horizon_s": 5, "equivalent_month_s": 30, "min_event_recall": 0.5, "max_false_alarms_month": 2.0}
    rows = [{"window": 1, "start_rel_s": 1, "end_rel_s": 4, "eligible": True, "fired": {"combined": True}},
            {"window": 2, "start_rel_s": 4, "end_rel_s": 8, "eligible": True, "fired": {"combined": True}}]
    events = [{"event_id": "one", "start_rel_s": 5, "label_mature_rel_s": 10}]
    scored = score_policy(rows, events, "combined", cfg)
    assert scored["episodes"] == 1 and scored["precision"] == scored["recall"] == 1
    no_event = score_policy(rows, [], "combined", cfg)
    assert no_event["recall"] is None and no_event["false_alarms"] == 1
    rows[0]["fired"]["combined"] = rows[1]["fired"]["combined"] = False
    assert score_policy(rows, events, "combined", cfg)["precision"] is None


def test_release_synthetic_and_api(tmp_path, monkeypatch):
    output = tmp_path / "generated.json"
    model_dir = tmp_path / "model"
    main(["--mode", "synthetic", "--output", str(output), "--model-dir", str(model_dir)])
    data = json.loads(output.read_text())
    assert data["scope"] == "synthetic_smoke" and data["final_test_sealed"]
    assert len(data["runs"]) == 3
    assert len(data["runs"][0]["scenarios"]) == 4
    assert data["runs"][0]["scenarios"]["confident_wrong"]["scope"] == "controlled_simulation"
    with pytest.raises(FileExistsError):
        main(["--mode", "synthetic", "--output", str(output)])
    monkeypatch.setenv("DRIFTGUARD_AGGREGATE_FILE", str(output))
    with TestClient(create_app(str(tmp_path / "api.db"))) as client:
        response = client.get("/v1/experiments/summary")
        assert response.status_code == 200
        artifacts = response.json()["artifacts"]
        assert artifacts["generated"]["scope"] == "synthetic_smoke"
        assert artifacts["policy_comparison"]["scope"] == "illustrative_simulated_scenarios"
        assert len(artifacts["replay_windows"]["records"]) == 5
        # Streamlit executes against the actual local API response, not invented values.
        from io import BytesIO
        from unittest.mock import patch

        from streamlit.testing.v1 import AppTest

        def route(url, **kwargs):
            path = url.split(":8000", 1)[-1]
            return BytesIO(client.get(path).content)
        with patch("urllib.request.urlopen", side_effect=route):
            dashboard = AppTest.from_file(str(Path("dashboard/app.py").resolve())).run(timeout=30)
        assert not dashboard.exception
    monkeypatch.setenv("DRIFTGUARD_MODEL_DIR", str(model_dir))
    with TestClient(create_app(str(tmp_path / "trained.db"))) as client:
        body = {"request_id": "generated-01", "entity_id": "fixture", "event_time_rel_s": 10,
                "feature_schema_version": "ieee-cis-38-v1", "features": {x: 0.0 for x in FEATURES}}
        prediction = client.post("/v1/predictions", json=body)
        assert prediction.status_code == 200
        assert prediction.json()["synthetic"] is True and prediction.json()["model_version"] != "synthetic-baseline-v0"
        body["features"].pop(FEATURES[0])
        body["request_id"] = "bad-schema"
        assert client.post("/v1/predictions", json=body).status_code == 422
