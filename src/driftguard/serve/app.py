from __future__ import annotations

import json
import math
import os
import sqlite3
import threading

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class PredictionIn(BaseModel):
    schema_version:str="0.3.1"; request_id:str; entity_id:str; event_time_rel_s:float
    feature_schema_version:str="synthetic-v1"; features:dict[str,float]
def create_app(db_path=None):
    db=sqlite3.connect(db_path or os.environ.get("DRIFTGUARD_DB","driftguard.db"),check_same_thread=False)
    lock=threading.Lock()
    db.execute("CREATE TABLE IF NOT EXISTS predictions(request_id TEXT PRIMARY KEY,entity_id TEXT,proba_positive REAL,payload TEXT)"); db.commit()
    app=FastAPI(title="DriftGuard AI")
    @app.get("/health")
    def health(): return {"status":"ok"}
    @app.get("/ready")
    def ready():
        try: db.execute("SELECT 1"); return {"status":"ready","synthetic_fixture":True,"db":"ok"}
        except sqlite3.Error: raise HTTPException(503,{"error":{"code":"not_ready","message":"db unavailable"}})
    @app.post("/v1/predictions")
    def predict(body:PredictionIn):
        with lock:
            row=db.execute("SELECT payload FROM predictions WHERE request_id=?",(body.request_id,)).fetchone()
            if row:
                prev=json.loads(row[0])
                if prev["entity_id"]!=body.entity_id: raise HTTPException(409,{"error":{"code":"idempotency_conflict","message":"request_id reused"}})
                return prev
            if "x1" not in body.features or not math.isfinite(body.features["x1"]): raise HTTPException(422,"missing/invalid x1")
            proba=1/(1+math.exp(-body.features["x1"]))  # baseline logistic smoke, synthetic labelled
            out={"schema_version":"0.3.1","request_id":body.request_id,"entity_id":body.entity_id,"model_version":"synthetic-baseline-v0","proba_positive":proba,"predicted_label":int(proba>=0.5),"synthetic":True,"threshold":0.5,"warnings":[]}
            db.execute("INSERT INTO predictions VALUES (?,?,?,?)",(body.request_id,body.entity_id,proba,json.dumps(out))); db.commit(); return out
    @app.get("/v1/monitoring/summary")
    def summary(threshold:float=0.5):
        rows=db.execute("SELECT proba_positive FROM predictions ORDER BY request_id").fetchall()
        n=len(rows); avg=sum(r[0] for r in rows)/n if n else None
        return {"n_predictions":n,"avg_proba_positive":avg,"output_threshold":threshold,"alert":bool(avg is not None and avg>threshold),"synthetic":True}
    return app
app=create_app(os.environ.get("DRIFTGUARD_DB",":memory:"))
