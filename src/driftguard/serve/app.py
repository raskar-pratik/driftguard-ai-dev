from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class PredictionIn(BaseModel):
    schema_version: str = "0.3.1"
    request_id: str
    entity_id: str
    event_time_rel_s: float
    feature_schema_version: str = "synthetic-v1"
    features: dict[str, float | None]


def _payload_hash(body: PredictionIn) -> str:
    canonical = json.dumps(body.model_dump(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"error": {"code": code, "message": message}})


def create_app(db_path=None):
    path = db_path or os.environ.get("DRIFTGUARD_DB", "driftguard.db")
    model_info = None
    model = None
    model_dir = os.environ.get("DRIFTGUARD_MODEL_DIR")
    if model_dir:
        # Load only a trusted, locally generated native LightGBM model; no pickle loading.
        from lightgbm import Booster

        from driftguard.pipeline.release import FEATURES, file_hash
        directory = Path(model_dir)
        model_info = json.loads((directory / "metadata.json").read_text())
        if model_info["features"] != list(FEATURES) or file_hash(directory / "model.txt") != model_info["model_hash"]:
            raise ValueError("model schema or hash mismatch")
        model = Booster(model_file=str(directory / "model.txt"))
    db = sqlite3.connect(path, check_same_thread=False)
    lock = threading.Lock()
    db.execute(
        "CREATE TABLE IF NOT EXISTS predictions("
        "request_id TEXT PRIMARY KEY, entity_id TEXT, proba_positive REAL, payload TEXT)"
    )
    columns = {row[1] for row in db.execute("PRAGMA table_info(predictions)")}
    if "request_hash" not in columns:  # migrate Sprint 2 databases in place
        db.execute("ALTER TABLE predictions ADD COLUMN request_hash TEXT")
    db.commit()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        with lock:
            if not app.state.db_closed:
                db.close()
                app.state.db_closed = True

    app = FastAPI(title="DriftGuard AI", lifespan=lifespan)
    app.state.db_path = path
    app.state.db_closed = False

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        if app.state.db_closed:
            raise _error(503, "not_ready", "db closed")
        try:
            with lock:
                db.execute("SELECT 1")
        except sqlite3.Error:
            raise _error(503, "not_ready", "db unavailable") from None
        return {"status": "ready", "synthetic_fixture": model_info is None or model_info["scope"] != "real_validation", "db": "ok"}

    @app.post("/v1/predictions")
    def predict(body: PredictionIn):
        request_hash = _payload_hash(body)
        with lock:
            if app.state.db_closed:
                raise _error(503, "not_ready", "db closed")
            row = db.execute(
                "SELECT payload, request_hash FROM predictions WHERE request_id=?",
                (body.request_id,),
            ).fetchone()
            if row:
                if row[1] is not None and row[1] != request_hash:
                    raise _error(
                        409, "idempotency_conflict", "request_id reused with different payload"
                    )
                prev = json.loads(row[0])
                if prev["entity_id"] != body.entity_id:
                    raise _error(409, "idempotency_conflict", "request_id reused")
                return prev
            if model is not None:
                import numpy as np
                import pandas as pd
                if body.feature_schema_version != model_info["schema_version"] or set(body.features) != set(model_info["features"]):
                    raise _error(422, "invalid_features", "exact configured feature schema required")
                if any(v is not None and not math.isfinite(v) for v in body.features.values()):
                    raise _error(422, "invalid_features", "non-finite numeric features")
                x = pd.DataFrame([{k: body.features[k] if body.features[k] is not None else np.nan for k in model_info["features"]}])
                raw = float(model.predict(x)[0])
                method, cal = model_info["calibration_method"], model_info["calibration"]
                if method == "platt":
                    p = min(max(raw, 1e-6), 1-1e-6)
                    z = max(-700, min(700, cal["coef"] * math.log(p/(1-p)) + cal["intercept"]))
                    proba = 1/(1+math.exp(-z))
                elif method == "isotonic":
                    proba = float(np.interp(raw, cal["x"], cal["y"]))
                else:
                    proba = raw
                cutoff, model_version = model_info["threshold"], model_info["model_hash"][:16]
                synthetic = model_info["scope"] != "real_validation"
            else:
                x1 = body.features.get("x1")
                if x1 is None or not math.isfinite(x1):
                    raise _error(422, "invalid_features", "missing/invalid x1")
                proba = 1 / (1 + math.exp(-max(-700, min(700, x1))))
                cutoff, model_version, synthetic = 0.5, "synthetic-baseline-v0", True
            out = {
                "schema_version": "0.3.1",
                "request_id": body.request_id,
                "entity_id": body.entity_id,
                "model_version": model_version,
                "proba_positive": proba,
                "predicted_label": int(proba >= cutoff),
                "synthetic": synthetic,
                "threshold": cutoff,
                "warnings": [],
            }
            db.execute(
                "INSERT INTO predictions VALUES (?,?,?,?,?)",
                (body.request_id, body.entity_id, proba, json.dumps(out), request_hash),
            )
            db.commit()
            return out

    @app.get("/v1/monitoring/summary")
    def summary(threshold: float = 0.5):
        with lock:
            if app.state.db_closed:
                raise _error(503, "not_ready", "db closed")
            rows = db.execute(
                "SELECT proba_positive, payload FROM predictions ORDER BY request_id"
            ).fetchall()
        n = len(rows)
        avg = sum(r[0] for r in rows) / n if n else None
        return {
            "n_predictions": n,
            "avg_proba_positive": avg,
            "output_threshold": threshold,
            "alert": bool(avg is not None and avg > threshold),
            "synthetic": all(json.loads(r[1]).get("synthetic", True) for r in rows),
        }

    @app.get("/v1/experiments/summary")
    def experiments():
        # Fixed allow-list: only committed aggregates, no arbitrary filesystem path parameter.
        root = Path(__file__).resolve().parents[3] / "experiments"
        entries = {
            "baseline": ("baseline.json", "reported_real_validation"),
            "advanced": ("advanced.json", "reported_real_validation"),
            "expanded": ("expanded.json", "reported_real_validation"),
            "calibration_replay": ("calibration_replay.json", "reported_real_validation"),
            "replay_windows": ("replay_windows.json", "reported_real_validation"),
            "policy_comparison": ("policy_comparison.json", "illustrative_simulated_scenarios"),
        }
        result = {}
        for key, (filename, scope) in entries.items():
            try:
                result[key] = {"scope": scope, "records": json.loads((root / filename).read_text())}
            except (OSError, ValueError):
                result[key] = {"scope": scope, "records": None}
        generated_path = Path(os.environ.get("DRIFTGUARD_AGGREGATE_FILE", str(root / "generated" / "release.json")))
        try:
            if generated_path.stat().st_size > 20*1024*1024:
                raise ValueError("aggregate too large")
            data = json.loads(generated_path.read_text())
            if data.get("schema_version") != "rc-1" or data.get("final_test_sealed") is not True or data.get("scope") not in {"real_validation", "synthetic_smoke"}:
                raise ValueError("unrecognized aggregate")
            # Do not expose a file of arbitrary shape or raw rows in this route.
            result["generated"] = {"scope": data["scope"], "records": {
                k: data[k] for k in ("schema_version", "scope", "created_at_utc", "config_hash", "manifest_hash", "model_summary", "runs")}}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            result["generated"] = {"scope": "unavailable", "records": None}
        return {"final_test_sealed": True, "artifacts": result}

    return app


# Uvicorn entry point only; tests and callers should use create_app() with an
# isolated database so no state leaks between runs.
app = create_app(os.environ.get("DRIFTGUARD_DB", ":memory:"))
