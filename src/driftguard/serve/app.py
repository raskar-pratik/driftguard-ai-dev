from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class PredictionIn(BaseModel):
    schema_version: str = "0.3.1"
    request_id: str
    entity_id: str
    event_time_rel_s: float
    feature_schema_version: str = "synthetic-v1"
    features: dict[str, float]


def _payload_hash(body: PredictionIn) -> str:
    canonical = json.dumps(body.model_dump(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"error": {"code": code, "message": message}})


def create_app(db_path=None):
    path = db_path or os.environ.get("DRIFTGUARD_DB", "driftguard.db")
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
        return {"status": "ready", "synthetic_fixture": True, "db": "ok"}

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
            if "x1" not in body.features or not math.isfinite(body.features["x1"]):
                raise _error(422, "invalid_features", "missing/invalid x1")
            proba = 1 / (1 + math.exp(-body.features["x1"]))
            out = {
                "schema_version": "0.3.1",
                "request_id": body.request_id,
                "entity_id": body.entity_id,
                "model_version": "synthetic-baseline-v0",
                "proba_positive": proba,
                "predicted_label": int(proba >= 0.5),
                "synthetic": True,
                "threshold": 0.5,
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
                "SELECT proba_positive FROM predictions ORDER BY request_id"
            ).fetchall()
        n = len(rows)
        avg = sum(r[0] for r in rows) / n if n else None
        return {
            "n_predictions": n,
            "avg_proba_positive": avg,
            "output_threshold": threshold,
            "alert": bool(avg is not None and avg > threshold),
            "synthetic": True,
        }

    return app


# Uvicorn entry point only; tests and callers should use create_app() with an
# isolated database so no state leaks between runs.
app = create_app(os.environ.get("DRIFTGUARD_DB", ":memory:"))
