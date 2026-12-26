from __future__ import annotations

import math

import numpy as np
from scipy import stats


def _as_finite_1d(values, name: str) -> np.ndarray:
    """Return values as a non-empty, finite, 1-D float array or raise ValueError."""
    try:
        arr = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if arr.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if arr.size == 0:
        raise ValueError(f"{name} must not be empty")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must contain only finite values")
    return arr


def _check_threshold(threshold: float, name: str = "threshold") -> float:
    try:
        value = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return value


def ks(ref, cur, threshold=0.2):
    ref = _as_finite_1d(ref, "ref")
    cur = _as_finite_1d(cur, "cur")
    threshold = _check_threshold(threshold)
    s = float(stats.ks_2samp(ref, cur).statistic)
    return {"detector": "ks", "statistic": s, "threshold": threshold, "fired": s > threshold}


def psi(ref, cur, bins=10, threshold=0.2):
    ref = _as_finite_1d(ref, "ref")
    cur = _as_finite_1d(cur, "cur")
    threshold = _check_threshold(threshold)
    if isinstance(bins, bool) or not isinstance(bins, (int, np.integer)) or bins < 2:
        raise ValueError("bins must be an integer >= 2")
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1))
    edges = np.unique(edges)
    if edges.size == 1:
        edges = np.array([-np.inf, np.nextafter(edges[0], np.inf), np.inf])
    else:
        edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref)
    c = np.histogram(cur, edges)[0] / len(cur)
    r = np.clip(r, 1e-6, None)
    c = np.clip(c, 1e-6, None)
    s = float(np.sum((c - r) * np.log(c / r)))
    return {
        "detector": "psi",
        "statistic": s,
        "threshold": threshold,
        "fired": s > threshold,
        "psi_bins": edges.tolist(),
    }


def mmd(ref, cur, bandwidth=None, threshold=0.1):
    ref = _as_finite_1d(ref, "ref").reshape(-1, 1)
    cur = _as_finite_1d(cur, "cur").reshape(-1, 1)
    threshold = _check_threshold(threshold)
    if bandwidth is None:
        sample = ref[: min(200, len(ref))]
        bw = float(np.median(np.linalg.norm(sample - ref[0], axis=1)) or 1.0)
    else:
        try:
            bw = float(bandwidth)
        except (TypeError, ValueError) as exc:
            raise ValueError("bandwidth must be numeric") from exc
        if not math.isfinite(bw) or bw <= 0:
            raise ValueError("bandwidth must be finite and positive")

    def k(a, b):
        d = ((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)
        return np.exp(-d / (2 * bw * bw))

    s = float(k(ref, ref).mean() + k(cur, cur).mean() - 2 * k(ref, cur).mean())
    return {
        "detector": "mmd",
        "statistic": s,
        "threshold": threshold,
        "fired": s > threshold,
        "mmd_bandwidth": bw,
    }


def cbpe(probas, threshold=0.5):
    """CBPE: expected confusion from calibrated probas.

    Returns estimated accuracy/precision/recall plus a normal-approximation
    95% interval for estimated accuracy. Var(acc) = sum(q_i (1-q_i)) / n^2
    where q_i is the probability the thresholded prediction is correct.
    Captures sampling uncertainty only, not miscalibration.
    """
    p = _as_finite_1d(probas, "probas")
    if np.any((p < 0) | (p > 1)):
        raise ValueError("probas must lie in [0, 1]")
    try:
        threshold = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValueError("threshold must be numeric") from exc
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must lie in [0, 1]")
    pred = p >= threshold
    tp = float(p[pred].sum())
    fp = float((1 - p[pred]).sum())
    fn = float(p[~pred].sum())
    tn = float((1 - p[~pred]).sum())
    accuracy = (tp + tn) / len(p)
    q = np.where(pred, p, 1 - p)
    se = float(np.sqrt(np.sum(q * (1 - q))) / len(p))
    half = 1.96 * se
    return {
        "estimator": "cbpe",
        "estimated_accuracy": accuracy,
        "estimated_accuracy_ci95": [max(0.0, accuracy - half), min(1.0, accuracy + half)],
        "estimated_precision": tp / (tp + fp) if tp + fp else None,
        "estimated_recall": tp / (tp + fn) if tp + fn else None,
        "n": len(p),
        "provenance": "calibrated probas",
    }


def alert_policy(name, drift_fired, est_metric=None, floor=None):
    if name == "statistical":
        return bool(drift_fired)
    if name == "performance":
        return est_metric is not None and floor is not None and est_metric < floor
    if name == "combined":
        return (
            bool(drift_fired)
            and est_metric is not None
            and floor is not None
            and est_metric < floor
        )
    if name == "no_alert":
        return False
    raise ValueError(name)
