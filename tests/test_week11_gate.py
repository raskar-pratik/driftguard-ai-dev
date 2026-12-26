"""Synthetic approval fixtures test gate behavior only, not final test evaluation."""
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from driftguard.pipeline import release, week11


class Week11GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.manifest, self.aggregate, self.config, self.approval = (
            root / name for name in ("manifest.json", "validation.json", "config.json", "approval.json"))
        self.models = root / "models"
        self.now = datetime(2030, 1, 3, tzinfo=UTC)
        cfg = release.protocol()
        self.config.write_text(json.dumps(cfg))
        manifest = {"test_sealed_until": "Week 11", "dataset_sha256": {"train_transaction": "fixture"}}
        manifest["config_hash_v2"] = manifest["config_hash"] = release.digest(manifest)
        self.manifest.write_text(json.dumps(manifest))
        record = {"scope": "real_validation", "final_test_sealed": True, "schema_version": "rc-1",
                  "manifest_hash": manifest["config_hash"], "dataset_sha256": "fixture",
                  "source_sha256": release.file_hash(release.__file__), "config_hash": release.digest(cfg),
                  "protocol": cfg, "runs": [{"seed": seed, "threshold": 0.3} for seed in (42, 43, 44)]}
        self.aggregate.write_text(json.dumps(record))
        approval = {"academic_week": 11, "approved_by": "TEST FIXTURE ONLY", "approval_reference": "TEST",
                    "week11_start": "2030-01-01T00:00:00+00:00", "week11_end": "2030-01-08T00:00:00+00:00",
                    "approved_at": "2030-01-01T00:00:00+00:00", "manifest_hash": manifest["config_hash"],
                    "validation_sha256": release.file_hash(self.aggregate), "release_source_sha256": record["source_sha256"],
                    "evaluator_sha256": release.file_hash(week11.__file__), "protocol_hash": record["config_hash"],
                    "model_metadata_sha256": {}}
        for seed in (42, 43, 44):
            d = self.models / str(seed)
            d.mkdir(parents=True)
            (d / "model.txt").write_text("fixture, not executable")
            meta = {"scope": "real_validation", "features": list(release.FEATURES), "seed": seed,
                    "source_sha256": record["source_sha256"], "config_hash": record["config_hash"],
                    "manifest_hash": record["manifest_hash"], "threshold": 0.3, "calibration_method": "platt",
                    "model_hash": release.file_hash(d / "model.txt")}
            (d / "metadata.json").write_text(json.dumps(meta))
            approval["model_metadata_sha256"][str(seed)] = release.file_hash(d / "metadata.json")
        self.approval.write_text(json.dumps(approval))

    def preflight(self, now=None):
        return week11.preflight(self.approval, self.manifest, self.aggregate, self.config, self.models, now or self.now)

    def test_fixture_preflight_no_csv(self):
        self.assertEqual(len(self.preflight()[-1]), 3)

    def test_early_and_late_gate(self):
        for time in (datetime(2029, 12, 31, tzinfo=UTC), datetime(2030, 1, 8, tzinfo=UTC)):
            with self.assertRaisesRegex(ValueError, "outside"):
                self.preflight(time)

    def test_tampered_artifact(self):
        (self.models / "42" / "model.txt").write_text("tampered")
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.preflight()

    def test_synthetic_aggregate_rejected(self):
        record = json.loads(self.aggregate.read_text())
        record["scope"] = "synthetic_smoke"
        self.aggregate.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "validation provenance"):
            self.preflight()

    def test_approval_incomplete(self):
        self.approval.write_text('{"academic_week":11}')
        with self.assertRaisesRegex(ValueError, "approval record"):
            self.preflight()
