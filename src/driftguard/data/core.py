from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class FeatureSpec:
    name: str; kind: str = "float"; nullable: bool = False
    def validate(self, v):
        if v is None:
            if not self.nullable: raise ValueError(f"{self.name} not nullable")
            return None
        if self.kind=="float":
            v=float(v)
            if math.isnan(v) or math.isinf(v): raise ValueError(f"{self.name} NaN/Inf forbidden")
        return v

@dataclass(frozen=True)
class FeatureSchema:
    version: str; features: tuple[FeatureSpec,...]; target: str="label"; leakage_excluded: tuple[str,...]=()
    def validate_row(self,row):
        if self.target in row.get("features",{}): raise ValueError("target leakage in features")
        out={}
        for f in self.features:
            if f.name not in row["features"]: raise ValueError(f"missing {f.name}")
            out[f.name]=f.validate(row["features"][f.name])
        extra=set(row["features"])-{f.name for f in self.features}
        if extra: raise ValueError(f"unexpected features {extra}")
        return out

def chronological_split(rows, train_frac=0.6, val_frac=0.2):
    rows=sorted(rows,key=lambda r:r["event_time_rel_s"])
    n=len(rows); a=int(n*train_frac); b=a+int(n*val_frac)
    return rows[:a],rows[a:b],rows[b:]  # [start,end) by index; test untouched until Week 11

def assert_fit_split(fit_split_id, allowed=("train","validation")):
    if fit_split_id not in allowed: raise ValueError(f"leakage: fitted on {fit_split_id}")

def synthetic_fixture(n=300, seed=42, shift=0.0):
    """SYNTHETIC fixture — pipeline smoke test only, not empirical data."""
    rng=random.Random(seed); rows=[]
    for i in range(n):
        x=rng.gauss(shift,1); y=1 if x+rng.gauss(0,1)>0.5 else 0
        rows.append({"entity_id":f"syn-{i}","event_time_rel_s":float(i*60),
                     "features":{"x1":x,"x2":rng.gauss(0,1)},"label":y,"synthetic":True})
    return rows

def split_manifest(rows,train,val,test):
    import hashlib
    import json
    def h(part): return hashlib.sha256(json.dumps([r["entity_id"] for r in part]).encode()).hexdigest()[:16]
    return {"n":len(rows),"train":len(train),"validation":len(val),"test":len(test),
            "hashes":{"train":h(train),"validation":h(val),"test":h(test)},
            "boundaries_rel_s":[train[-1]["event_time_rel_s"] if train else None,val[-1]["event_time_rel_s"] if val else None]}
def purge_embargo(train,val,embargo_s=0):
    """Drop train rows within embargo_s before validation start (leakage safeguard)."""
    if not val or embargo_s<=0: return train
    cut=val[0]["event_time_rel_s"]-embargo_s
    return [r for r in train if r["event_time_rel_s"]<cut]
