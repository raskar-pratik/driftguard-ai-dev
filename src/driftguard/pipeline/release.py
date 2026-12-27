"""Guarded pre-Week-11 training and policy replay. No final-test mode exists."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist, pdist
from scipy.stats import ks_2samp
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, roc_auc_score

from driftguard.data.split import PARTITIONS, assert_allowed
from driftguard.monitoring.detectors import cbpe

FEATURES = ("TransactionAmt", "addr1", "addr2", "dist1", "dist2", "card1", "card2",
            "card3", "card5", *(f"C{i}" for i in range(1, 15)),
            *(f"D{i}" for i in range(1, 16)))
META = ("TransactionID", "TransactionDT")
TARGET = "isFraud"
WEEK = 7 * 86400
POLICIES = ("threshold", "statistical", "performance", "combined")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def metadata_split(meta, manifest):
    """Validate frozen membership using ID/time only, never sealed labels or features."""
    if manifest["algorithm_version"] != "split-v2" or manifest["embargo_s"] != 0:
        raise ValueError("unsupported manifest version or embargo; require explicit migration")
    body = {k: v for k, v in manifest.items() if k not in {"config_hash", "config_hash_v2"}}
    if digest(body) != manifest["config_hash_v2"] or manifest["config_hash"] != digest(body):
        raise ValueError("manifest hash mismatch")
    if meta.isna().any().any() or meta.TransactionID.duplicated().any():
        raise ValueError("invalid or duplicate metadata")
    b = manifest["boundaries_rel_s"]
    edges = [b[k] for k in PARTITIONS[:-1]]
    if edges != sorted(set(edges)):
        raise ValueError("non-increasing boundaries")
    part = np.array(PARTITIONS)[np.searchsorted(edges, meta.TransactionDT.to_numpy(), side="right")]
    for name in PARTITIONS:
        members = meta.loc[part == name].sort_values(["TransactionDT", "TransactionID"])
        h = hashlib.sha256()
        for entity in members.TransactionID:
            h.update(f"{int(entity)}\n".encode())
        if len(members) != manifest["counts"][name] or h.hexdigest() != manifest["id_hashes"][name]:
            raise ValueError(f"frozen membership mismatch: {name}")
    return part


def load_real(csv_path, manifest_path):
    manifest = json.loads(Path(manifest_path).read_text())
    if file_hash(csv_path) != manifest["dataset_sha256"]["train_transaction"]:
        raise ValueError("dataset SHA256 mismatch")
    meta = pd.read_csv(csv_path, usecols=list(META), dtype={k: "int64" for k in META})
    part = metadata_split(meta, manifest)
    # Only authorized rows are parsed for feature and target values. CSV header is row zero.
    skip = set((np.flatnonzero(part == "test") + 1).tolist())
    cols = list(META) + [TARGET, *FEATURES]
    dtype = {**{k: "float32" for k in FEATURES}, **{k: "int64" for k in META}, TARGET: "int8"}
    rows = pd.read_csv(csv_path, usecols=cols, skiprows=lambda i: i in skip, dtype=dtype)
    allowed = part != "test"
    if not np.array_equal(rows.loc[:, list(META)].to_numpy(), meta.loc[allowed, list(META)].to_numpy()):
        raise ValueError("authorized rows do not align with frozen metadata")
    if not rows[TARGET].isin([0, 1]).all():
        raise ValueError("invalid binary labels")
    # Rehash detects accidental changes between passes; local Kaggle dataset is trusted input.
    if file_hash(csv_path) != manifest["dataset_sha256"]["train_transaction"]:
        raise ValueError("dataset changed during load")
    return {k: rows.loc[part[allowed] == k].copy() for k in PARTITIONS[:-1]}, manifest


def synthetic_parts(seed):
    """Generated records for CI; never mixed with IEEE-CIS evidence."""
    rng = np.random.default_rng(seed)
    out = {}
    pos = 0
    for name, n in (("train", 800), ("calibration", 400), ("validation", 1200)):
        x = rng.normal(size=(n, len(FEATURES))).astype("float32")
        p = 1 / (1 + np.exp(-(1.8 * x[:, 0] - 1.4 * x[:, 1] - 1.3)))
        y = rng.binomial(1, p)
        frame = pd.DataFrame(x, columns=FEATURES)
        frame[TARGET] = y
        frame["TransactionID"] = np.arange(pos, pos+n)
        frame["TransactionDT"] = np.arange(pos, pos+n) * (WEEK // 200)
        out[name] = frame
        pos += n
    return out


def metric(y, p, threshold):
    pred = p >= threshold
    bins = np.minimum((p*10).astype(int), 9)
    ece = sum(float(np.mean(bins == i))*abs(float(np.mean(p[bins == i]))-float(np.mean(y[bins == i]))) for i in range(10) if (bins == i).any())
    return {"n": len(y), "positives": int(np.sum(y)), "prevalence": float(np.mean(y)),
            "auprc": float(average_precision_score(y, p)) if len(np.unique(y)) == 2 else None,
            "auroc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
            "brier": float(brier_score_loss(y, p)), "ece": ece, "accuracy": float(np.mean(pred == y)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "precision": float(np.sum(pred & (y == 1)) / np.sum(pred)) if pred.any() else None,
            "recall": float(np.sum(pred & (y == 1)) / np.sum(y)) if np.sum(y) else None}


def make_model(mode, seed):
    from lightgbm import LGBMClassifier
    return LGBMClassifier(n_estimators=40 if mode == "synthetic" else 300, learning_rate=0.05, num_leaves=31,
                          class_weight="balanced", random_state=seed, verbosity=-1, n_jobs=2)


def logit(p):
    p = np.clip(p, 1e-6, 1-1e-6)
    return np.log(p/(1-p)).reshape(-1, 1)


def fit_calibration(p, y):
    assert_allowed("calibration", "calibrate")
    platt = LogisticRegression().fit(logit(p), y)
    iso = IsotonicRegression(out_of_bounds="clip").fit(p, y)
    calibration = {"platt": {"coef": float(platt.coef_[0, 0]), "intercept": float(platt.intercept_[0])},
                   "isotonic": {"x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()}}
    return {"uncalibrated": lambda x: x, "platt": lambda x: platt.predict_proba(logit(x))[:, 1],
            "isotonic": iso.predict}, calibration


def window_frames(frame):
    return [(int(w), g.copy()) for w, g in frame.groupby(frame.TransactionDT // WEEK, sort=True)]


def psi_fixed(ref, cur):
    a, b = ref[np.isfinite(ref)], cur[np.isfinite(cur)]
    if not len(a) or not len(b):
        return None
    edges = np.unique(np.quantile(a, np.linspace(0, 1, 11)))
    interior = edges[1:-1] if len(edges) > 1 else edges
    bins = np.r_[-np.inf, interior, np.inf]
    r = np.histogram(a, bins)[0].astype(float) + 0.5
    c = np.histogram(b, bins)[0].astype(float) + 0.5
    r, c = r/r.sum(), c/c.sum()
    return float(np.sum((c-r)*np.log(c/r)))


class Reference:
    def __init__(self, x, seed, limit=256):
        self.rng = np.random.default_rng(seed)
        self.limit = limit
        self.x = self.sample(x)
        self.median = np.nan_to_num(np.nanmedian(self.x, axis=0))
        self.scale = np.nan_to_num(np.nanstd(self.x, axis=0), nan=1.0)
        self.scale = np.where(self.scale > 1e-8, self.scale, 1)
        self.z = self.normalize(self.x)
        self.bandwidth = max(float(np.median(pdist(self.z))), 1e-6)

    def sample(self, x):
        return x[self.rng.choice(len(x), min(len(x), self.limit), replace=False)]

    def normalize(self, x):
        return np.clip((np.where(np.isfinite(x), x, self.median)-self.median)/self.scale, -20, 20)

    def compare(self, x):
        cur = self.sample(x)
        stats = []
        for i, feature in enumerate(FEATURES):
            a, b = self.x[:, i], cur[:, i]
            af, bf = a[np.isfinite(a)], b[np.isfinite(b)]
            stats.append({"feature": feature,
                          "ks": float(ks_2samp(af, bf).statistic) if len(af) and len(bf) else None,
                          "psi": psi_fixed(a, b),
                          "missing_change": abs(float(np.mean(~np.isfinite(a))-np.mean(~np.isfinite(b))))})
        z = self.normalize(cur)
        def kernel(a, b):
            return np.exp(-cdist(a, b, "sqeuclidean")/(2*self.bandwidth**2)).mean()
        mmd = max(0.0, float(kernel(self.z, self.z)+kernel(z, z)-2*kernel(self.z, z)))
        return stats, mmd


def intervention(frame, scenario, seed):
    """Controlled perturbations applied to actual records, not to reported statistics."""
    out = frame.copy()
    rng = np.random.default_rng(seed)
    if scenario == "missingness":
        mask = rng.random((len(out), 9)) < 0.35
        for i, name in enumerate(FEATURES[:9]):
            out.loc[mask[:, i], name] = np.nan
    elif scenario == "covariate":
        # Preserving labels does not guarantee harmlessness; assess actual metric.
        out["TransactionAmt"] = out["TransactionAmt"]*2
    elif scenario == "confident_wrong":
        # Label relation changes, input distribution remains unchanged.
        mask = rng.random(len(out)) < 0.3
        out.loc[mask, TARGET] = 1-out.loc[mask, TARGET]
    elif scenario != "natural":
        raise ValueError("unknown scenario")
    return out


def protocol():
    # Fixed defaults proposed for validation; do not claim guide pre-approval.
    return {"version": "rc-v2-proposed", "metric_name": "accuracy", "delta": 0.04,
            "consecutive": 2, "min_n": 100, "horizon_s": 2*WEEK, "late_horizon_s": WEEK,
            "label_delay_s": WEEK, "equivalent_month_s": 30*86400,
            "ks": 0.20, "psi": 0.25, "mmd": 0.10, "missing": 0.15,
            "mean_score_delta": 0.08, "min_event_recall": 0.5, "max_false_alarms_month": 2.0,
            "reference_sample_n": 256, "calibration": "platt", "threshold_grid": [0.1, 0.2, 0.3, 0.4, 0.5],
            "label_schedule_simulated": True, "approved_by": None}


def window_gap(previous, current):
    """A missing weekly window terminates continuity; duplicates/order errors fail closed."""
    if previous is None:
        return False
    if current <= previous:
        raise ValueError("window indices must be strictly increasing")
    return current != previous + 1


def events_from_windows(rows, floor, cfg):
    events, run = [], []
    previous = None
    for row in rows:
        if window_gap(previous, row["window"]):
            run = []
        previous = row["window"]
        if row["eligible"] and row["actual_metric"] < floor:
            run.append(row)
        else:
            run = []
        if len(run) == cfg["consecutive"]:
            events.append({"event_id": f"event-{run[0]['window']}",
                           "start_rel_s": run[0]["start_rel_s"],
                           "label_mature_rel_s": row["end_rel_s"] + cfg["label_delay_s"],
                           "status": "confirmed_offline"})
    return events


def score_policy(rows, events, policy, cfg):
    # Continuous alert firing becomes a single episode; a gap closes/reopens it.
    episodes, active = [], False
    previous = None
    for row in rows:
        if window_gap(previous, row["window"]):
            active = False
        previous = row["window"]
        fired = row["eligible"] and row["fired"][policy]
        if fired and not active:
            episodes.append({"episode_id": f"{policy}-{row['window']}",
                             "alert_time_rel_s": row["end_rel_s"]})
        active = fired
    used, outcomes = set(), []
    # True-before-late matching across all episodes, deterministic and independent per policy.
    for category in ("true_alert", "late_detection"):
        for ep in episodes:
            if any(o["episode_id"] == ep["episode_id"] for o in outcomes):
                continue
            t = ep["alert_time_rel_s"]
            for e in events:
                s = e["start_rel_s"]
                ok = s-cfg["horizon_s"] <= t < s if category == "true_alert" else s <= t <= s+cfg["late_horizon_s"]
                if e["event_id"] not in used and ok:
                    used.add(e["event_id"])
                    outcomes.append({**ep, "event_id": e["event_id"], "outcome": category,
                                     "lead_time_s": s-t if category == "true_alert" else None,
                                     "latency_s": t-s if category == "late_detection" else None,
                                     "lead_to_maturity_s": e["label_mature_rel_s"]-t})
                    break
    done = {o["episode_id"] for o in outcomes}
    # Post-replay labels are all matured by explicit observation cutoff. No pending events in this offline run.
    outcomes += [{**ep, "event_id": None, "outcome": "false_alarm"} for ep in episodes if ep["episode_id"] not in done]
    tp = sum(o["outcome"] == "true_alert" for o in outcomes)
    late = sum(o["outcome"] == "late_detection" for o in outcomes)
    fp = sum(o["outcome"] == "false_alarm" for o in outcomes)
    duration = sum(r["end_rel_s"]-r["start_rel_s"] for r in rows if r["eligible"])
    recall = tp/len(events) if events else None
    fa_month = fp*cfg["equivalent_month_s"]/duration if duration else None
    return {"episodes": len(episodes), "events": len(events), "true_alerts": tp, "false_alarms": fp,
            "late": late, "missed_events": len(events)-tp-late, "pending": 0,
            "precision": tp/len(episodes) if episodes else None,
            "recall": recall,
            "false_alarms_per_month": fa_month,
            "meets_proposed_constraints": bool(episodes and recall is not None and fa_month is not None and recall>=cfg["min_event_recall"] and fa_month<=cfg["max_false_alarms_month"]) ,
            "monitored_duration_s": duration, "outcomes": outcomes}


def run(parts, mode, seed, cfg, model_dir=None, manifest_hash=None):
    for name, purpose in (("train", "fit"), ("calibration", "calibrate"), ("validation", "evaluate")):
        assert_allowed(name, purpose)
    if set(parts) != {"train", "calibration", "validation"}:
        raise ValueError("unexpected partitions")
    train, cal, val = (parts[k] for k in ("train", "calibration", "validation"))
    model = make_model(mode, seed)
    started = time.perf_counter()
    model.fit(train[list(FEATURES)], train[TARGET])
    train_s = time.perf_counter()-started
    cal_p = model.predict_proba(cal[list(FEATURES)])[:, 1]
    calibrators, calibration = fit_calibration(cal_p, cal[TARGET].to_numpy())
    windows = window_frames(val)
    if len(windows) < 3:
        raise ValueError("need at least 3 chronological validation windows")
    # First window used for threshold selection; disjoint subsequent windows assess policies.
    tune = windows[0][1]
    selected = calibrators[cfg["calibration"]]
    tune_p = selected(model.predict_proba(tune[list(FEATURES)])[:, 1])
    assert_allowed("validation", "threshold")
    threshold = max(cfg["threshold_grid"], key=lambda x: f1_score(tune[TARGET], tune_p >= x, zero_division=0))
    floor = metric(tune[TARGET].to_numpy(), tune_p, threshold)[cfg["metric_name"]]-cfg["delta"]
    assess = pd.concat([g for _, g in windows[1:]])
    start = time.perf_counter()
    raw = model.predict_proba(assess[list(FEATURES)])[:, 1]
    inference_ms = 1000*(time.perf_counter()-start)/len(assess)
    compare = {k: metric(assess[TARGET].to_numpy(), fn(raw), threshold) for k, fn in calibrators.items()}
    prior = float(train[TARGET].mean())
    compare["train_prior"] = metric(assess[TARGET].to_numpy(), np.full(len(assess), prior), threshold)
    score_ref = float(selected(model.predict_proba(train[list(FEATURES)])[:, 1]).mean())
    scenarios = {}
    for scenario in ("natural", "covariate", "missingness", "confident_wrong"):
        ref = Reference(train[list(FEATURES)].to_numpy(), seed, cfg["reference_sample_n"])
        rows = []
        for w, g in windows[1:]:
            g = intervention(g, scenario, seed+w)
            p = selected(model.predict_proba(g[list(FEATURES)])[:, 1])
            stat, mmd = ref.compare(g[list(FEATURES)].to_numpy())
            statistical = any((s["ks"] or 0)>cfg["ks"] or (s["psi"] or 0)>cfg["psi"] or s["missing_change"]>cfg["missing"] for s in stat) or mmd>cfg["mmd"]
            estimate = cbpe(p, threshold)
            actual = metric(g[TARGET].to_numpy(), p, threshold)
            performance = estimate["estimated_accuracy"] < floor
            rows.append({"window": w, "start_rel_s": int(g.TransactionDT.min()),
                         "end_rel_s": int(g.TransactionDT.max())+1, "eligible": len(g)>=cfg["min_n"],
                         "actual_metric": actual["accuracy"], "metrics": actual,
                         "estimated_metric": estimate["estimated_accuracy"],
                         "ci_sampling_only": estimate["estimated_accuracy_ci95"],
                         "mean_prob": float(p.mean()), "features": stat, "mmd": mmd,
                         "fired": {"threshold": abs(float(p.mean())-score_ref)>cfg["mean_score_delta"],
                                   "statistical": statistical, "performance": performance,
                                   "combined": statistical and performance}})
        events = events_from_windows(rows, floor, cfg)
        eligible = [r for r in rows if r["eligible"]]
        errors = [r["estimated_metric"]-r["actual_metric"] for r in eligible]
        firing = np.array([float(r["fired"]["statistical"]) for r in eligible])
        falls = np.array([float(r["actual_metric"] < floor) for r in eligible])
        correlation = float(np.corrcoef(firing, falls)[0, 1]) if len(eligible)>1 and np.std(firing)>0 and np.std(falls)>0 else None
        scenarios[scenario] = {"scope": ("natural_replay" if mode == "real" else "synthetic_natural") if scenario == "natural" else "controlled_simulation",
                               "statistical_firing_vs_accuracy_fall_correlation": correlation,
                               "windows": rows, "events": events, "observation_cutoff_rel_s": rows[-1]["end_rel_s"]+cfg["label_delay_s"],
                               "estimate_mae": float(np.mean(np.abs(errors))) if errors else None,
                               "estimate_bias": float(np.mean(errors)) if errors else None,
                               "ci_coverage": float(np.mean([r["ci_sampling_only"][0]<=r["actual_metric"]<=r["ci_sampling_only"][1] for r in eligible])) if eligible else None,
                               "policies": {p: score_policy(rows, events, p, cfg) for p in POLICIES}}
    if model_dir is not None:
        directory = Path(model_dir)
        directory.mkdir(parents=True, exist_ok=False)
        model.booster_.save_model(str(directory / "model.txt"))
        metadata = {"schema_version": "ieee-cis-38-v1", "scope": "real_validation" if mode == "real" else "synthetic_smoke", "features": list(FEATURES), "model_hash": file_hash(directory / "model.txt"), "calibration_method": cfg["calibration"], "calibration": calibration.get(cfg["calibration"]), "threshold": threshold, "seed": seed, "manifest_hash": manifest_hash, "config_hash": digest(cfg), "source_sha256": file_hash(__file__)}
        (directory / "metadata.json").write_text(json.dumps(metadata, indent=2, allow_nan=False))
    return {"seed": seed, "training_runtime_s": train_s, "inference_ms_per_row": inference_ms,
            "feature_names": list(FEATURES), "threshold": threshold, "degradation_floor": floor,
            "tuning_window": windows[0][0], "comparison": compare, "scenarios": scenarios}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("synthetic", "real"), required=True)
    parser.add_argument("--csv", default="data/raw/train_transaction.csv")
    parser.add_argument("--manifest", default="data/split_manifest.json")
    parser.add_argument("--output", required=True, help="new immutable JSON file")
    parser.add_argument("--model-dir", help="optional new local private directory for first-seed native model + calibration")
    parser.add_argument("--config", default="configs/release.yaml", help="JSON-compatible YAML protocol")
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43, 44])
    args = parser.parse_args(argv)
    cfg = json.loads(Path(args.config).read_text())
    if set(cfg) != set(protocol()) or cfg["metric_name"] != "accuracy" or cfg["consecutive"] < 1:
        raise ValueError("unsupported protocol configuration")
    if len(set(args.seeds)) != len(args.seeds) or len(args.seeds) < 3:
        parser.error("at least three distinct seeds required")
    path = Path(args.output)
    if path.exists():
        raise FileExistsError("refusing to overwrite an experiment record")
    if args.mode == "real":
        parts, manifest = load_real(args.csv, args.manifest)
    else:
        manifest = None
    started = time.perf_counter()
    if args.model_dir and Path(args.model_dir).exists():
        raise FileExistsError("refusing to overwrite a model directory")
    runs = [run(parts if manifest else synthetic_parts(seed), args.mode, seed, cfg, args.model_dir if i == 0 else None, manifest["config_hash_v2"] if manifest else None) for i, seed in enumerate(args.seeds)]
    from importlib.metadata import version
    libs = {k: version(k) for k in ("numpy", "pandas", "scipy", "scikit-learn")}
    libs["lightgbm"] = version("lightgbm")
    summary = {}
    for variant in runs[0]["comparison"]:
        summary[variant] = {}
        for name in ("auprc", "auroc", "brier", "ece", "f1"):
            values = [r["comparison"][variant][name] for r in runs if r["comparison"][variant][name] is not None]
            summary[variant][name] = {"mean": float(np.mean(values)), "std_sample": float(np.std(values, ddof=1)) if len(values)>1 else None, "n": len(values)} if values else None
    record = {"schema_version": "rc-1", "scope": "real_validation" if manifest else "synthetic_smoke",
              "final_test_sealed": True, "model": "lightgbm", "model_parameters": {"n_estimators": 300 if manifest else 40, "learning_rate": 0.05, "num_leaves": 31, "class_weight": "balanced", "n_jobs": 2}, "fit_partitions": {"model": "train", "calibration": "calibration", "threshold": "first_validation_window"},
              "created_at_utc": datetime.now(UTC).isoformat(), "protocol": cfg, "config_hash": digest(cfg),
              "source_sha256": file_hash(__file__), "manifest_hash": manifest["config_hash_v2"] if manifest else None,
              "dataset_sha256": manifest["dataset_sha256"]["train_transaction"] if manifest else None,
              "library_versions": libs, "python": platform.python_version(), "runs": runs, "model_summary": summary,
              "runtime_s": time.perf_counter()-started}
    import resource
    record["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024**2 if platform.system() == "Darwin" else 1024)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(record, f, indent=2, allow_nan=False)
    print(f"wrote {record['scope']} aggregate: {path}")


if __name__ == "__main__":
    main()
