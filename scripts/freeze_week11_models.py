"""Reproduce and freeze all validation seed artifacts; never evaluate the test."""
from __future__ import annotations

import argparse
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from verify_real_dashboard import read_record

from driftguard.pipeline import release as r

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_ROOT = ROOT / "models/local"


def stable(run):
    """All scientific outputs, excluding only machine-dependent timing."""
    return {k: v for k, v in run.items() if k not in {"training_runtime_s", "inference_ms_per_row"}}


def freeze(aggregate, csv_path, manifest_path, config_path, output):
    record = read_record(aggregate, False, config_path, manifest_path)
    cfg = record["protocol"]
    if (platform.python_version() != record["python"] or
            any(version(name) != value for name, value in record["library_versions"].items())):
        raise ValueError("reproduce the recorded Python and dependency versions first")
    if record["fit_partitions"] != {
        "model": "train", "calibration": "calibration", "threshold": "first_validation_window"
    }:
        raise ValueError("unexpected fitting scope")
    output = output.resolve()
    if not output.is_relative_to(PRIVATE_ROOT.resolve()) or output == PRIVATE_ROOT.resolve():
        raise ValueError("freeze artifacts only below models/local (Git-ignored)")
    if output.exists():
        raise FileExistsError("refusing to overwrite or retry an existing freeze directory")
    parts, manifest = r.load_real(csv_path, manifest_path)
    if manifest["config_hash_v2"] != record["manifest_hash"]:
        raise ValueError("frozen manifest changed")
    output.mkdir(parents=True, exist_ok=False)
    metadata_hashes = {}
    for expected in record["runs"]:
        seed = expected["seed"]
        destination = output / str(seed)
        actual = r.run(parts, "real", seed, cfg, destination, record["manifest_hash"])
        if stable(expected) != stable(actual):
            raise ValueError(f"validation reproduction mismatch for seed {seed}; do not use partial freeze")
        meta = json.loads((destination / "metadata.json").read_text())
        if r.file_hash(destination / "model.txt") != meta["model_hash"]:
            raise ValueError(f"model hash mismatch for seed {seed}")
        metadata_hashes[str(seed)] = r.file_hash(destination / "metadata.json")
    receipt = {"status": "all_validation_models_frozen_not_approved_for_test",
               "created_at_utc": datetime.now(UTC).isoformat(),
               "validation_sha256": r.file_hash(aggregate), "manifest_hash": record["manifest_hash"],
               "protocol_hash": record["config_hash"], "release_source_sha256": record["source_sha256"],
               "model_metadata_sha256": metadata_hashes, "final_test_sealed": True}
    with (output / "freeze-receipt.json").open("x") as f:
        json.dump(receipt, f, indent=2, allow_nan=False)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregate", type=Path, required=True)
    parser.add_argument("--csv", type=Path, default=ROOT / "data/raw/train_transaction.csv")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/split_manifest.json")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/release.yaml")
    parser.add_argument("--output", type=Path, default=PRIVATE_ROOT / "week11")
    args = parser.parse_args()
    receipt = freeze(args.aggregate, args.csv, args.manifest, args.config, args.output)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
