"""Isolated, authenticated score-telemetry monitoring service.

No fraud decisions, raw features, native model loading or outcome labels.
External scores require an operator-controlled calibration/model configuration.
The research pipeline and its alert-policy evaluation are separate.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import sqlite3
from contextlib import asynccontextmanager, contextmanager, closing
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)
    schema_version: Literal["runtime-v1"]
    scope: Literal["synthetic_smoke", "external_monitoring"]
    model_version: str = Field(pattern=r"^[A-Za-z0-9._-]{1,96}$")
    calibration_version: str = Field(pattern=r"^[A-Za-z0-9._-]{1,96}$")
    threshold: float = Field(ge=0, le=1)
    reference_mean: float = Field(ge=0, le=1)
    accuracy_floor: float = Field(ge=0, le=1)
    mean_delta: float = Field(gt=0, le=1)
    window_seconds: int = Field(ge=60, le=604800)
    min_n: int = Field(ge=2, le=1000000)
    max_records: int = Field(ge=2, le=10000000)


class Score(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    event_id: UUID
    model_version: str
    calibration_version: str
    event_time_rel_s: int = Field(strict=True, ge=0, le=3155760000)
    proba_positive: float = Field(strict=True, ge=0, le=1)


def digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def failure(code: str, status: int) -> HTTPException:
    return HTTPException(status, detail={"code": code})


class Boundary:
    """Authenticate all non-health routes; limit and validate the only write body."""

    def __init__(self, app, key: str):
        self.app = app
        self.expected = ("Bearer " + key).encode("ascii")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def headers_send(msg):
            if msg["type"] == "http.response.start":
                msg = {**msg, "headers": list(msg.get("headers", [])) + [
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"),
                ]}
            await send(msg)

        async def reject(status, code):
            await JSONResponse({"detail": {"code": code}}, status)(
                scope, receive, headers_send)

        headers = scope.get("headers", [])
        if scope["path"] not in {"/health", "/ready"}:
            supplied = [v for k, v in headers if k == b"authorization"]
            if len(supplied) != 1 or not hmac.compare_digest(supplied[0], self.expected):
                await reject(401, "unauthorized")
                return

        if scope["path"] == "/v1/telemetry" and scope["method"] == "POST":
            types = [v for k, v in headers if k == b"content-type"]
            if len(types) != 1 or types[0].split(b";")[0].strip().lower() != b"application/json":
                await reject(415, "json_required")
                return
            lengths = [v for k, v in headers if k == b"content-length"]
            try:
                length = int(lengths[0]) if lengths else None
                if len(lengths) > 1 or (length is not None and length < 0):
                    raise ValueError
            except ValueError:
                await reject(400, "invalid_length")
                return
            if length is not None and length > 4096:
                await reject(413, "body_too_large")
                return
            body = bytearray()
            while True:
                msg = await receive()
                if msg["type"] == "http.disconnect":
                    return
                body.extend(msg.get("body", b""))
                if len(body) > 4096:
                    await reject(413, "body_too_large")
                    return
                if not msg.get("more_body"):
                    break
            if length is not None and len(body) != length:
                await reject(400, "invalid_length")
                return
            delivered = False

            async def bounded_receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()

            await self.app(scope, bounded_receive, headers_send)
        else:
            await self.app(scope, receive, headers_send)


def create_app(policy: Policy, db_path: str, key: str) -> FastAPI:
    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("Require a 32-byte randomly generated hexadecimal credential")
    policy_hash = digest(policy.model_dump())
    if db_path == ":memory:":
        raise ValueError("Persistent database required")

    @contextmanager
    def connect():
        with closing(sqlite3.connect(db_path, timeout=5)) as db:
            db.execute("PRAGMA busy_timeout=5000")
            db.execute("PRAGMA synchronous=FULL")
            try:
                yield db
            except BaseException:
                db.rollback()
                raise

    @asynccontextmanager
    async def lifespan(_app):
        with connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, hash TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS windows (idx INTEGER PRIMARY KEY, "
                       "n INTEGER NOT NULL, sum_prob REAL NOT NULL, sum_correct REAL NOT NULL)")
            old = db.execute("SELECT value FROM meta WHERE key='policy'").fetchone()
            if old and old[0] != policy_hash:
                raise ValueError("Database policy mismatch; create a new deployment/database")
            db.execute("INSERT OR IGNORE INTO meta VALUES ('policy',?)", (policy_hash,))
            db.execute("INSERT OR IGNORE INTO meta VALUES ('count','0')")
            db.commit()
        yield

    app = FastAPI(title="DriftGuard isolated monitoring runtime", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(Boundary, key=key)

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, _exc: RequestValidationError):
        return JSONResponse({"detail": {"code": "invalid_payload"}}, 422)

    @app.exception_handler(sqlite3.Error)
    async def db_failure(_request: Request, _exc: sqlite3.Error):
        return JSONResponse({"detail": {"code": "storage_unavailable"}}, 503)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        with connect() as db:
            row = db.execute("SELECT value FROM meta WHERE key='policy'").fetchone()
            if row is None or row[0] != policy_hash:
                raise failure("not_ready", 503)
        return {"status": "ready"}

    @app.get("/v1/policy")
    def get_policy():
        return {"policy": policy.model_dump(), "policy_hash": policy_hash,
                "claim": "label-free signals only; calibration is an operator assumption"}

    @app.post("/v1/telemetry", status_code=202)
    def ingest(score: Score):
        if (score.model_version != policy.model_version
                or score.calibration_version != policy.calibration_version):
            raise failure("model_or_calibration_mismatch", 409)
        if not math.isfinite(score.proba_positive):
            raise failure("invalid_probability", 422)
        idx = score.event_time_rel_s // policy.window_seconds
        event_hash = digest(score.model_dump(mode="json"))
        p = score.proba_positive
        correct = p if p >= policy.threshold else 1 - p
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT hash FROM events WHERE id=?", (str(score.event_id),)).fetchone()
            if old:
                if old[0] != event_hash:
                    raise failure("idempotency_conflict", 409)
                return {"accepted": True, "duplicate": True, "window_index": idx}
            count = int(db.execute("SELECT value FROM meta WHERE key='count'").fetchone()[0])
            if count >= policy.max_records:
                raise failure("capacity_reached", 503)
            db.execute("INSERT INTO events VALUES (?,?)", (str(score.event_id), event_hash))
            db.execute("INSERT INTO windows VALUES (?,1,?,?) ON CONFLICT(idx) DO UPDATE SET "
                       "n=n+1,sum_prob=sum_prob+excluded.sum_prob,"
                       "sum_correct=sum_correct+excluded.sum_correct", (idx, p, correct))
            db.execute("UPDATE meta SET value=? WHERE key='count'", (str(count + 1),))
            db.commit()
        return {"accepted": True, "duplicate": False, "window_index": idx}

    def render(row):
        idx, n, sum_prob, sum_correct = row
        avg, estimate = sum_prob / n, sum_correct / n
        eligible = n >= policy.min_n
        return {"window_index": idx, "start_rel_s": idx * policy.window_seconds,
                "end_rel_s": (idx + 1) * policy.window_seconds, "n": n,
                "scope": policy.scope, "eligible": eligible, "window_status": "provisional",
                "mean_prob": avg if eligible else None,
                "estimated_accuracy": estimate if eligible else None,
                "mean_shift_signal": abs(avg-policy.reference_mean) > policy.mean_delta if eligible else None,
                "performance_signal": estimate < policy.accuracy_floor if eligible else None,
                "actual_accuracy": None, "ground_truth_event": None, "policy_hash": policy_hash}

    @app.get("/v1/windows")
    def windows():
        with connect() as db:
            rows = db.execute("SELECT idx,n,sum_prob,sum_correct FROM windows "
                              "ORDER BY idx DESC LIMIT 100").fetchall()
        return {"windows": [render(row) for row in rows], "scope": policy.scope,
                "note": "Provisional label-free signals; not scored alert episodes"}

    return app


def from_environment():
    # Fail closed: never import training, image or model libraries in this process.
    if os.environ.get("DRIFTGUARD_MODEL_DIR"):
        raise ValueError("Native model loading is forbidden in monitoring runtime")
    cfg = Path(os.environ["DRIFTGUARD_RUNTIME_CONFIG"])
    secret = Path(os.environ["DRIFTGUARD_RUNTIME_KEY_FILE"])
    if cfg.stat().st_size > 16384 or secret.stat().st_size > 1024:
        raise ValueError("Oversized config or key")
    return create_app(Policy.model_validate_json(cfg.read_text()),
                      os.environ["DRIFTGUARD_RUNTIME_DB"], secret.read_text().strip())
