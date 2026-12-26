"""Validate actual guarded real aggregates through the API and Streamlit, locally only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from driftguard.pipeline import release as r
from driftguard.serve.app import create_app

ROOT = Path(__file__).resolve().parents[1]


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


SCENARIOS = {"natural", "covariate", "missingness", "confident_wrong"}
POLICY_FIELDS = {"episodes", "events", "true_alerts", "false_alarms", "late",
                 "missed_events", "pending", "precision", "recall",
                 "false_alarms_per_month", "meets_proposed_constraints",
                 "monitored_duration_s"}


def read_record(aggregate, allow_synthetic=False, config_path=None, manifest_path=None):
    """Check the complete provenance before constructing the application."""
    result = json.loads(aggregate.read_text())
    manifest = json.loads((manifest_path or ROOT / "data/split_manifest.json").read_text())
    cfg = json.loads((config_path or ROOT / "configs/release.yaml").read_text())
    scope = result["scope"]
    if (result["schema_version"] != "rc-1" or scope not in {"real_validation", "synthetic_smoke"}
            or result["final_test_sealed"] is not True):
        raise ValueError("guarded pre-final output required")
    if scope == "synthetic_smoke" and not allow_synthetic:
        raise ValueError("real pre-final validation output required")
    if result["source_sha256"] != r.file_hash(r.__file__):
        raise ValueError("runner provenance mismatch")
    if result["protocol"] != cfg or result["config_hash"] != r.digest(cfg):
        raise ValueError("protocol provenance mismatch")
    if scope == "real_validation":
        body = {k: v for k, v in manifest.items() if k not in {"config_hash", "config_hash_v2"}}
        if (manifest.get("test_sealed_until") != "Week 11"
                or manifest["config_hash"] != r.digest(body)
                or manifest["config_hash_v2"] != manifest["config_hash"]
                or result["manifest_hash"] != manifest["config_hash_v2"]
                or result["dataset_sha256"] != manifest["dataset_sha256"]["train_transaction"]):
            raise ValueError("manifest or data hash mismatch")
    elif result["manifest_hash"] is not None or result["dataset_sha256"] is not None:
        raise ValueError("synthetic output must not claim real data provenance")
    seeds = [run["seed"] for run in result["runs"]]
    if len(seeds) < 3 or any(type(seed) is not int for seed in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError("at least three distinct integer seeds required")
    for run in result["runs"]:
        if run["feature_names"] != list(r.FEATURES) or set(run["scenarios"]) != SCENARIOS:
            raise ValueError("missing scenario or frozen feature schema mismatch")
        for scenario, evidence in run["scenarios"].items():
            expected_scope = ("natural_replay" if scope == "real_validation" else "synthetic_natural") if scenario == "natural" else "controlled_simulation"
            if evidence["scope"] != expected_scope or set(evidence["policies"]) != set(r.POLICIES):
                raise ValueError("scenario scope or policy set mismatch")
            for policy in r.POLICIES:
                expected = r.score_policy(evidence["windows"], evidence["events"], policy, cfg)
                if evidence["policies"][policy] != expected:
                    raise ValueError("policy outcome/denominator consistency mismatch")
    return result


def assert_policy_table(tables, expected):
    """Compare all rendered policy cells, including nulls and constraints, not just counts."""
    for table in tables:
        frame = table.value
        if not hasattr(frame, "columns") or not ({"policy"} | POLICY_FIELDS) <= set(frame.columns):
            continue
        actual = frame.set_index("policy")
        if not actual.index.is_unique or set(actual.index) != set(expected):
            continue
        expected_frame = pd.DataFrame.from_dict(
            {p: {k: row[k] for k in POLICY_FIELDS} for p, row in expected.items()}, orient="index")
        expected_frame.index.name = "policy"
        pd.testing.assert_frame_equal(
            actual.loc[expected_frame.index, expected_frame.columns], expected_frame,
            check_dtype=False, check_exact=True,
        )
        return
    raise AssertionError("complete rendered policy table missing")


def verify(aggregate, allow_synthetic=False, config_path=None):
    aggregate = aggregate.resolve()
    result = read_record(aggregate, allow_synthetic, config_path)
    scope = result["scope"]
    seeds = [run["seed"] for run in result["runs"]]
    report = {"scope": scope + "_dashboard_verification", "aggregate_sha256": file_hash(aggregate),
              "source_sha256": result["source_sha256"], "manifest_hash": result["manifest_hash"],
              "config_hash": result["config_hash"], "seeds": seeds, "final_test_sealed": True,
              "verified_combinations": [], "created_at_utc": datetime.now(UTC).isoformat()}
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.dict(os.environ, {"DRIFTGUARD_AGGREGATE_FILE": str(aggregate)}),
        TestClient(create_app(str(Path(tmp) / "dashboard.db"))) as client,
    ):
        token = os.environ.get("DRIFTGUARD_API_KEY")
        headers = {"Authorization": "Bearer "+token} if token else {}
        response = client.get("/v1/experiments/summary", headers=headers)
        response.raise_for_status()
        actual = response.json()["artifacts"]["generated"]
        projection = {k: result[k] for k in ("schema_version", "scope", "created_at_utc",
                                             "config_hash", "manifest_hash", "model_summary", "runs")}
        if actual["scope"] != scope or actual["records"] != projection:
            raise AssertionError("API does not return the exact guarded run")

        def route(url, **_kwargs):
            from urllib.parse import urlsplit

            target = getattr(url, "full_url", url)
            r = client.get(urlsplit(target).path, headers=headers)
            r.raise_for_status()
            return BytesIO(r.content)

        with patch("urllib.request.urlopen", side_effect=route):
            dashboard = AppTest.from_file(str(ROOT / "dashboard/app.py")).run(timeout=40)
            if dashboard.exception or len(dashboard.get("tab")) != 7:
                raise AssertionError("dashboard did not render all seven panels")
            for i, run in enumerate(result["runs"]):
                dashboard.selectbox[0].set_value(i).run(timeout=40)
                for scenario, evidence in run["scenarios"].items():
                    dashboard.selectbox[1].set_value(scenario).run(timeout=40)
                    if dashboard.exception:
                        raise AssertionError(f"dashboard failed for seed {run['seed']}, {scenario}")
                    expected = evidence["policies"]
                    assert_policy_table(dashboard.dataframe, expected)
                    captions = [c.value for c in dashboard.get("caption")]
                    if not any(value.startswith(evidence["scope"] + " ·") for value in captions):
                        raise AssertionError("rendered scenario scope label missing")
                    report["verified_combinations"].append({"seed": run["seed"], "scenario": scenario,
                                                           "scope": evidence["scope"], "policies": len(expected)})
    report["panels"] = 7
    report["policy_fields_verified"] = sorted(POLICY_FIELDS)
    report["status"] = "pass"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/release.yaml")
    parser.add_argument("--allow-synthetic-smoke", action="store_true", help="CI only; evidence stays synthetic")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("refusing to overwrite evidence")
    report = verify(args.aggregate, args.allow_synthetic_smoke, args.config)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
