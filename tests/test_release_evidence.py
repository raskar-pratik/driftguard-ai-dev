"""All fixtures in this file are synthetic; they never establish real acceptance."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from driftguard.pipeline import release as r


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(Path("scripts").resolve()))
    return importlib.import_module("verify_real_dashboard"), importlib.import_module("freeze_week11_models")


@pytest.fixture
def synthetic_record(tmp_path):
    cfg = json.loads(Path("configs/release.yaml").read_text())
    windows = [{"window": 0, "start_rel_s": 0, "end_rel_s": 100, "eligible": True,
                "fired": dict.fromkeys(r.POLICIES, False)}]
    events = []
    scenarios = {name: {"scope": "synthetic_natural" if name == "natural" else "controlled_simulation",
                        "windows": windows, "events": events,
                        "policies": {p: r.score_policy(windows, events, p, cfg) for p in r.POLICIES}}
                 for name in ("natural", "covariate", "missingness", "confident_wrong")}
    record = {"schema_version": "rc-1", "scope": "synthetic_smoke", "final_test_sealed": True,
              "source_sha256": r.file_hash(r.__file__), "protocol": cfg, "config_hash": r.digest(cfg),
              "manifest_hash": None, "dataset_sha256": None,
              "runs": [{"seed": seed, "feature_names": list(r.FEATURES), "scenarios": scenarios}
                       for seed in (42, 43, 44)]}
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps(record))
    return path, record


def test_provenance_rejects_wrong_config_and_missing_scenario(modules, synthetic_record):
    verifier, _ = modules
    path, record = synthetic_record
    assert verifier.read_record(path, True)["scope"] == "synthetic_smoke"
    with pytest.raises(ValueError, match="real pre-final"):
        verifier.read_record(path)
    record["config_hash"] = "wrong"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="protocol"):
        verifier.read_record(path, True)
    record["config_hash"] = r.digest(record["protocol"])
    record["runs"][0]["scenarios"].pop("natural")
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="scenario"):
        verifier.read_record(path, True)


def test_policy_accounting_and_render_tampering(modules, synthetic_record):
    verifier, _ = modules
    path, record = synthetic_record
    policy = record["runs"][0]["scenarios"]["natural"]["policies"]
    frame = pd.DataFrame([{"policy": p, **{k: row[k] for k in verifier.POLICY_FIELDS}}
                          for p, row in policy.items()])
    verifier.assert_policy_table([SimpleNamespace(value=frame)], policy)
    frame.loc[frame.policy == "combined", "precision"] = 1.0
    with pytest.raises(AssertionError):
        verifier.assert_policy_table([SimpleNamespace(value=frame)], policy)
    policy["combined"]["precision"] = 1.0
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="denominator"):
        verifier.read_record(path, True)


def test_freeze_refuses_synthetic_before_data_read(modules, synthetic_record, tmp_path, monkeypatch):
    _, freezer = modules
    path, _ = synthetic_record

    def forbidden(*_args):
        raise AssertionError("CSV must not be opened")

    monkeypatch.setattr(r, "load_real", forbidden)
    with pytest.raises(ValueError, match="real pre-final"):
        freezer.freeze(path, tmp_path / "missing.csv", Path("data/split_manifest.json"),
                       Path("configs/release.yaml"), tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_freeze_comparison_excludes_only_timing(modules):
    _, freezer = modules
    first = {"seed": 42, "threshold": 0.3, "training_runtime_s": 1, "inference_ms_per_row": 0.2}
    second = {**first, "training_runtime_s": 100, "inference_ms_per_row": 2}
    assert freezer.stable(first) == freezer.stable(second)
    second["threshold"] = 0.2
    assert freezer.stable(first) != freezer.stable(second)
