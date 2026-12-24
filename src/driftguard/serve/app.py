from __future__ import annotations

import json
import os
import sqlite3

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app=FastAPI(title="DriftGuard AI (provisional)")
_db=sqlite3.connect(os.environ.get("DRIFTGUARD_DB","driftguard.db"),check_same_thread=False)
_db.execute("CREATE TABLE IF NOT EXISTS predictions(request_id TEXT PRIMARY KEY, entity_id TEXT, proba_positive REAL, payload TEXT)")
class PredictionIn(BaseModel):
    schema_version: str="0.3.1"; request_id: str; entity_id: str
    event_time_rel_s: float; feature_schema_version: str="synthetic-v1"
    features: dict[str,float]
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/ready")
def ready():
    try: _db.execute("SELECT 1"); return {"status":"ready","synthetic_fixture":True,"db":"ok"}
    except sqlite3.Error: raise HTTPException(503,{"error":{"code":"not_ready","message":"db unavailable"}})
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

@app.get("/v1/monitoring/summary")
def monitoring_summary(threshold: float=0.5):
    rows=_db.execute("SELECT proba_positive FROM predictions").fetchall()
    n=len(rows); avg=sum(r[0] for r in rows)/n if n else None
    return {"n_predictions":n,"avg_proba_positive":avg,"output_threshold":threshold,
            "alert":bool(avg is not None and avg>threshold),"synthetic":True}
