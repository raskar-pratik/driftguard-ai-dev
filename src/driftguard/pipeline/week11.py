"""One-shot final evaluation of frozen models. No training or tuning is permitted here.

An actual guide-approved Week 11 window and private, hash-bound approval record are
required. The preflight does not open the CSV; the execute path creates a receipt
before the first test feature or label can be parsed. A receipt is not a signature
or a cross-machine lock: academic custody of the one approved run is required.
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from driftguard.pipeline import release as r

SCENARIOS = ("natural", "covariate", "missingness", "confident_wrong")


def read(path):
    return json.loads(Path(path).read_text())


def instant(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("approval dates require explicit timezone")
    return result.astimezone(UTC)


def preflight(approval_path, manifest_path, aggregate_path, config_path, models_root, now=None):
    """Validate approval and artifacts without reading any dataset rows."""
    a, manifest, record, cfg = map(read, (approval_path, manifest_path, aggregate_path, config_path))
    required = ("approved_by", "approval_reference", "week11_start", "week11_end",
                "approved_at", "manifest_hash", "validation_sha256", "release_source_sha256",
                "evaluator_sha256", "protocol_hash", "model_metadata_sha256")
    if a.get("academic_week") != 11 or any(not a.get(k) for k in required):
        raise ValueError("genuine, complete Week 11 approval record required")
    now = now or datetime.now(UTC)
    start, end = instant(a["week11_start"]), instant(a["week11_end"])
    if not instant(a["approved_at"]) <= now or not start <= now < end:
        raise ValueError("outside the authorized Week 11 evaluation window")
    if (end-start).total_seconds() > 7*86400:
        raise ValueError("Week 11 approval window must not exceed seven days")
    body = {k: v for k, v in manifest.items() if k not in {"config_hash", "config_hash_v2"}}
    if (manifest.get("test_sealed_until") != "Week 11" or
            r.digest(body) != manifest["config_hash_v2"] or
            manifest["config_hash"] != manifest["config_hash_v2"] or
            a["manifest_hash"] != manifest["config_hash_v2"]):
        raise ValueError("manifest mismatch")
    if (record.get("scope") != "real_validation" or record.get("final_test_sealed") is not True or
            record.get("schema_version") != "rc-1" or
            r.file_hash(aggregate_path) != a["validation_sha256"] or
            record["manifest_hash"] != a["manifest_hash"] or
            record["dataset_sha256"] != manifest["dataset_sha256"]["train_transaction"]):
        raise ValueError("real validation provenance mismatch")
    if (r.file_hash(r.__file__) != a["release_source_sha256"] or
            record["source_sha256"] != a["release_source_sha256"] or
            r.file_hash(__file__) != a["evaluator_sha256"] or
            r.digest(cfg) != a["protocol_hash"] or record["config_hash"] != a["protocol_hash"] or
            record["protocol"] != cfg):
        raise ValueError("frozen code or protocol mismatch")
    runs = record["runs"]
    seeds = [run["seed"] for run in runs]
    if len(seeds) < 3 or len(set(seeds)) != len(seeds):
        raise ValueError("at least three unique frozen seeds required")
    if set(a["model_metadata_sha256"]) != {str(seed) for seed in seeds}:
        raise ValueError("approval must bind metadata for every frozen seed")
    artifacts = []
    for run in runs:
        seed = run["seed"]
        directory = Path(models_root) / str(seed)
        meta_path = directory / "metadata.json"
        model_path = directory / "model.txt"
        meta = read(meta_path)
        if (r.file_hash(meta_path) != a["model_metadata_sha256"][str(seed)] or
                meta["scope"] != "real_validation" or meta["features"] != list(r.FEATURES) or
                meta["seed"] != seed or meta["source_sha256"] != a["release_source_sha256"] or
                meta["config_hash"] != a["protocol_hash"] or meta["manifest_hash"] != a["manifest_hash"] or
                meta["threshold"] != run["threshold"] or meta["calibration_method"] != cfg["calibration"] or
                r.file_hash(model_path) != meta["model_hash"]):
            raise ValueError(f"frozen model provenance mismatch: seed {seed}")
        artifacts.append((run, meta, model_path))
    return a, manifest, record, cfg, artifacts


def calibrate(p, meta):
    method = meta["calibration_method"]
    cal = meta["calibration"]
    if method == "platt":
        z = np.clip(r.logit(p).ravel()*cal["coef"]+cal["intercept"], -700, 700)
        return 1/(1+np.exp(-z))
    if method == "isotonic":
        return np.interp(p, cal["x"], cal["y"])
    if method == "uncalibrated":
        return p
    raise ValueError("unsupported calibration")


def load_after_receipt(csv_path, manifest):
    # Membership and whole-file identity are checked before parsing features or labels.
    expected = manifest["dataset_sha256"]["train_transaction"]
    if r.file_hash(csv_path) != expected:
        raise ValueError("dataset SHA256 mismatch")
    meta = pd.read_csv(csv_path, usecols=list(r.META), dtype=dict.fromkeys(r.META, "int64"))
    part = r.metadata_split(meta, manifest)
    # Only frozen training-reference and test rows are parsed; no new model fitting.
    keep = np.isin(part, ["train", "test"])
    skip = set((np.flatnonzero(~keep)+1).tolist())
    dtype = {**dict.fromkeys(r.META, "int64"), **dict.fromkeys(r.FEATURES, "float32"), r.TARGET: "int8"}
    rows = pd.read_csv(csv_path, usecols=[*r.META, *r.FEATURES, r.TARGET],
                       skiprows=lambda i: i in skip, dtype=dtype)
    if (not np.array_equal(rows[list(r.META)].to_numpy(), meta.loc[keep, list(r.META)].to_numpy()) or
            not rows[r.TARGET].isin([0, 1]).all() or r.file_hash(csv_path) != expected):
        raise ValueError("data alignment, labels or identity failed")
    return rows.loc[part[keep] == "train"].copy(), rows.loc[part[keep] == "test"].copy()


def evaluate(train, test, cfg, artifacts):
    from lightgbm import Booster

    results = []
    for run, meta, model_path in artifacts:
        seed = run["seed"]
        model = Booster(model_file=str(model_path))
        p = calibrate(model.predict(test[list(r.FEATURES)]), meta)
        cutoff, floor = meta["threshold"], run["degradation_floor"]
        prior = float(train[r.TARGET].mean())
        result = {"seed": seed, "prediction": r.metric(test[r.TARGET].to_numpy(), p, cutoff),
                  "train_prior_baseline": r.metric(test[r.TARGET].to_numpy(), np.full(len(test), prior), cutoff),
                  "scenarios": {}}
        score_ref = float(calibrate(model.predict(train[list(r.FEATURES)]), meta).mean())
        for scenario in SCENARIOS:
            reference = r.Reference(train[list(r.FEATURES)].to_numpy(), seed, cfg["reference_sample_n"])
            rows = []
            for w, original in r.window_frames(test):
                g = r.intervention(original, scenario, seed+w)
                prob = calibrate(model.predict(g[list(r.FEATURES)]), meta)
                stat, mmd = reference.compare(g[list(r.FEATURES)].to_numpy())
                statistical = any((s["ks"] or 0)>cfg["ks"] or (s["psi"] or 0)>cfg["psi"] or
                                  s["missing_change"]>cfg["missing"] for s in stat) or mmd>cfg["mmd"]
                estimate = r.cbpe(prob, cutoff)
                actual = r.metric(g[r.TARGET].to_numpy(), prob, cutoff)
                performance = estimate["estimated_accuracy"] < floor
                rows.append({"window": w, "start_rel_s": int(g.TransactionDT.min()),
                             "end_rel_s": int(g.TransactionDT.max())+1, "eligible": len(g)>=cfg["min_n"],
                             "actual_metric": actual[cfg["metric_name"]], "metrics": actual,
                             "estimated_metric": estimate["estimated_accuracy"],
                             "fired": {"threshold": abs(float(prob.mean())-score_ref)>cfg["mean_score_delta"],
                                       "statistical": statistical, "performance": performance,
                                       "combined": statistical and performance}})
            events = r.events_from_windows(rows, floor, cfg)
            result["scenarios"][scenario] = {
                "scope": "natural_final_test" if scenario == "natural" else "controlled_simulation",
                "windows": rows, "events": events,
                "policies": {policy: r.score_policy(rows, events, policy, cfg) for policy in r.POLICIES}}
        results.append(result)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approval", required=True)
    parser.add_argument("--manifest", default="data/split_manifest.json")
    parser.add_argument("--aggregate", required=True)
    parser.add_argument("--config", default="configs/release.yaml")
    parser.add_argument("--models-root", required=True)
    parser.add_argument("--csv", default="data/raw/train_transaction.csv")
    parser.add_argument("--execute", action="store_true", help="one-shot execution, only inside approved Week 11")
    args = parser.parse_args(argv)
    a, manifest, _record, cfg, artifacts = preflight(args.approval, args.manifest, args.aggregate,
                                                    args.config, args.models_root)
    if not args.execute:
        print("Week 11 preflight passed; no dataset read and no test executed.")
        return
    output = Path("experiments/generated/week11")
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "execution-receipt.json"
    result_path = output / "final-result.json"
    if result_path.exists():
        raise FileExistsError("final result already exists; no rerun permitted")
    # Exclusive receipt BEFORE reading any CSV, deliberately retained on all failures.
    with receipt.open("x") as f:
        json.dump({"status": "started_no_automatic_retry", "started_at_utc": datetime.now(UTC).isoformat(),
                   "approval_sha256": r.file_hash(args.approval), "validation_sha256": a["validation_sha256"],
                   "manifest_hash": a["manifest_hash"]}, f, indent=2)
    train, test = load_after_receipt(args.csv, manifest)
    results = evaluate(train, test, cfg, artifacts)
    summary = {}
    for metric in ("auprc", "auroc", "brier", "ece", "f1", "precision", "recall"):
        values = [run["prediction"][metric] for run in results if run["prediction"][metric] is not None]
        summary[metric] = {"mean": float(np.mean(values)), "std_sample": float(np.std(values, ddof=1)) if len(values)>1 else None,
                           "n": len(values)} if values else None
    with result_path.open("x") as f:
        json.dump({"scope": "real_final_test", "completed_at_utc": datetime.now(UTC).isoformat(),
                   "approval_sha256": r.file_hash(args.approval), "validation_sha256": a["validation_sha256"],
                   "manifest_hash": a["manifest_hash"], "protocol_hash": a["protocol_hash"],
                   "n": len(test), "runs": results, "summary": summary}, f, indent=2, allow_nan=False)
    print("Final evaluation written privately; no retuning permitted.")


if __name__ == "__main__":
    main()
