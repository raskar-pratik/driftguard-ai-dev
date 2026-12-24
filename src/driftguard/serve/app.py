from __future__ import annotations

import json
import sqlite3

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app=FastAPI(title="DriftGuard AI (provisional)")
_db=sqlite3.connect(":memory:",check_same_thread=False)
_db.execute("CREATE TABLE predictions(request_id TEXT PRIMARY KEY, entity_id TEXT, proba_positive REAL, payload TEXT)")
class PredictionIn(BaseModel):
    schema_version: str="0.3.1"; request_id: str; entity_id: str
    event_time_rel_s: float; feature_schema_version: str="synthetic-v1"
    features: dict[str,float]
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/ready")
def ready(): return {"status":"ready","synthetic_fixture":True}
@app.post("/v1/predictions")
def predict(body: PredictionIn):
    row=_db.execute("SELECT payload FROM predictions WHERE request_id=?",(body.request_id,)).fetchone()
    if row:
        prev=json.loads(row[0])
        if prev["entity_id"]!=body.entity_id: raise HTTPException(409,{"error":{"code":"idempotency_conflict","message":"request_id reused with different payload"}})
        return prev  # idempotent replay
    if "x1" not in body.features: raise HTTPException(422,"missing x1")
    import math
    proba=1/(1+math.exp(-body.features["x1"]))  # synthetic smoke model, labelled
    out={"schema_version":"0.3.1","request_id":body.request_id,"entity_id":body.entity_id,
         "model_version":"synthetic-smoke-v0","proba_positive":proba,
         "predicted_label":int(proba>=0.5),"synthetic":True}
    _db.execute("INSERT INTO predictions VALUES (?,?,?,?)",(body.request_id,body.entity_id,proba,json.dumps(out)))
    _db.commit(); return out
