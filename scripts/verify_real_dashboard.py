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

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from driftguard.serve.app import create_app

ROOT = Path(__file__).resolve().parents[1]


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(aggregate, allow_synthetic=False):
    aggregate = aggregate.resolve()
    result = json.loads(aggregate.read_text())
    manifest = json.loads((ROOT / "data/split_manifest.json").read_text())
    runner = ROOT / "src/driftguard/pipeline/release.py"
    scope = result["scope"]
    if result["schema_version"] != "rc-1" or scope not in {"real_validation", "synthetic_smoke"} or not result["final_test_sealed"]:
        raise ValueError("guarded pre-final output required")
    if scope == "synthetic_smoke" and not allow_synthetic:
        raise ValueError("real pre-final validation output required")
    if result["source_sha256"] != file_hash(runner):
        raise ValueError("runner provenance mismatch")
    if scope == "real_validation":
        if result["manifest_hash"] != manifest["config_hash_v2"] or result["dataset_sha256"] != manifest["dataset_sha256"]["train_transaction"]:
            raise ValueError("manifest or data hash mismatch")
    elif result["manifest_hash"] is not None or result["dataset_sha256"] is not None:
        raise ValueError("synthetic output must not claim real data provenance")
    seeds = [run["seed"] for run in result["runs"]]
    if len(set(seeds)) < 3 or len(set(seeds)) != len(seeds):
        raise ValueError("at least three distinct seeds required")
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
        if actual["scope"] != scope or actual["records"]["runs"] != result["runs"]:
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
                    matched = False
                    for table in dashboard.dataframe:
                        frame = table.value
                        if not hasattr(frame, "columns") or not {"policy", "episodes", "events", "precision", "recall"} <= set(frame.columns):
                            continue
                        actual_rows = frame.set_index("policy")
                        if set(actual_rows.index) != set(expected):
                            continue
                        if all(int(actual_rows.loc[p, "episodes"]) == row["episodes"]
                               and int(actual_rows.loc[p, "events"]) == row["events"]
                               for p, row in expected.items()):
                            matched = True
                    if not matched:
                        raise AssertionError("rendered policy counts differ from aggregate")
                    report["verified_combinations"].append({"seed": run["seed"], "scenario": scenario,
                                                           "scope": evidence["scope"], "policies": len(expected)})
    report["panels"] = 7
    report["status"] = "pass"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-synthetic-smoke", action="store_true", help="CI only; evidence stays synthetic")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("refusing to overwrite evidence")
    report = verify(args.aggregate, args.allow_synthetic_smoke)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
