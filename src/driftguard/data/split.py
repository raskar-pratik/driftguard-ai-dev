"""Chronological split protocol — frozen before target-aware EDA.
Partitions by TransactionDT quantiles of row count: train 60%, calibration 10%, validation 15%, test 15% (sealed Week 11).
Ties: boundary is a time value; rows with time < boundary go earlier, >= later (deterministic, no tie splitting across boundary by index).
Purge: drop embargo_s before each boundary from earlier partition when embargo>0.
Leakage guard: fit/calibrate/threshold only on train/calibration/validation; test raises.
"""
from __future__ import annotations

import hashlib
import json

PARTITIONS=("train","calibration","validation","test")
FRACTIONS={"train":0.60,"calibration":0.10,"validation":0.15,"test":0.15}
def boundaries(times):
    s=sorted(times); n=len(s); out={}; acc=0.0
    for name in PARTITIONS[:-1]:
        acc+=FRACTIONS[name]; out[name]=s[min(n-1,int(n*acc))]
    return out
def assign(t,b):
    if t<b["train"]: return "train"
    if t<b["calibration"]: return "calibration"
    if t<b["validation"]: return "validation"
    return "test"
def manifest(times,ids,dataset_sha256=None,frozen_date=None):
    b=boundaries(times); counts={p:0 for p in PARTITIONS}; hashes={p:hashlib.sha256() for p in PARTITIONS}
    for t,i in sorted(zip(times,ids)):
        p=assign(t,b); counts[p]+=1; hashes[p].update(str(i).encode()+b"\n")
    cfg={"algorithm_version":"split-v2","embargo_s":0,"fractions":FRACTIONS,"boundaries_rel_s":b,"counts":counts,"id_hashes":{p:h.hexdigest() for p,h in hashes.items()},"test_sealed_until":"Week 11","dataset_sha256":dataset_sha256 or {},"frozen_date":frozen_date}
    _h=hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest(); cfg["config_hash_v2"]=_h; cfg["config_hash"]=_h
    return cfg
def assert_not_test(partition,purpose="fit"):
    if partition=="test": raise ValueError(f"leakage: test partition used for {purpose} before Week 11")
    if partition not in PARTITIONS: raise ValueError(f"unknown partition {partition}")

EMBARGO_S=0  # rationale: label delay undefined until guide approval; purge hook below, value in manifest
ALLOWED={ "fit":{"train"}, "preprocess":{"train"}, "calibrate":{"calibration"}, "threshold":{"validation"}, "evaluate":{"validation"} }
def assert_allowed(partition,purpose):
    if purpose not in ALLOWED: raise ValueError(f"unknown purpose {purpose}")
    if partition not in ALLOWED[purpose]: raise ValueError(f"leakage: {purpose} on {partition}, allowed {ALLOWED[purpose]}")
def purge(times,ids,boundary,embargo_s=EMBARGO_S):
    if embargo_s<=0: return times,ids
    pairs=[(t,i) for t,i in zip(times,ids) if t<boundary-embargo_s or t>=boundary]
    return [p[0] for p in pairs],[p[1] for p in pairs]
