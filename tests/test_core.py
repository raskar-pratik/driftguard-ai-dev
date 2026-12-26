import pytest

from driftguard.data.core import *
from driftguard.evaluate.metrics import *
from driftguard.models.baselines import LogisticBaseline, MajorityBaseline
from driftguard.monitoring.windows import *


def test_split_chronological():
    rows=synthetic_fixture(100); tr,va,te=chronological_split(rows)
    assert tr[-1]["event_time_rel_s"]<va[0]["event_time_rel_s"]<te[0]["event_time_rel_s"]
def test_leakage_guard():
    with pytest.raises(ValueError): assert_fit_split("test")
def test_schema_rejects_nan_and_target():
    s=FeatureSchema("v1",(FeatureSpec("x1"),))
    with pytest.raises(ValueError): s.validate_row({"features":{"x1":float("nan")}})
    with pytest.raises(ValueError): s.validate_row({"features":{"x1":1,"label":1}})
def test_baselines_and_metrics():
    rows=synthetic_fixture(300); tr,va,_=chronological_split(rows)
    y=[r["label"] for r in va]
    for m in [MajorityBaseline().fit(tr), LogisticBaseline().fit(tr,["x1","x2"])]:
        p=m.predict_proba(va); assert all(0<=x<=1 for x in p); assert auprc(y,p) is not None
    assert alert_precision(0,0) is None and event_recall(0,0) is None
def test_matching_and_duration():
    eps=[{"policy_episode_id":"e1","alert_time_rel_s":90.0},{"policy_episode_id":"e2","alert_time_rel_s":500.0}]
    evs=[{"event_id":"ev1","start_rel_s":100.0}]
    out,missed=match_episodes(eps,evs,50,50)
    assert out[0]["outcome"]=="true_alert" and out[0]["lead_time_s"]==10 and missed==[]
    assert monitored_duration_s([{"start_rel_s":0,"end_rel_s":100},{"start_rel_s":50,"end_rel_s":120}])==120
def test_api_idempotent(tmp_path):
    from fastapi.testclient import TestClient

    from driftguard.serve.app import create_app
    c=TestClient(create_app(str(tmp_path/"api.db"))); body={"request_id":"r1","entity_id":"syn-1","event_time_rel_s":0,"features":{"x1":0.5}}
    a=c.post("/v1/predictions",json=body); b=c.post("/v1/predictions",json=body)
    assert a.status_code==200 and a.json()==b.json() and c.get("/health").json()["status"]=="ok"
    changed={**body,"features":{"x1":0.6}}
    conflict=c.post("/v1/predictions",json=changed)
    assert conflict.status_code==409
    assert conflict.json()["detail"]["error"]["code"]=="idempotency_conflict"

def test_auprc_constant_is_prevalence():
    assert abs(auprc([1,0,1,0],[0.5]*4)-0.5)<1e-9
def test_matching_true_priority_and_late_missed():
    eps=[{"policy_episode_id":"e1","alert_time_rel_s":110.0}]
    evs=[{"event_id":"early","start_rel_s":100.0},{"event_id":"later","start_rel_s":130.0}]
    out,__missed=match_episodes(eps,evs,50,50)
    assert out[0]["outcome"]=="true_alert" and out[0]["matched_event_id"]=="later"
    out2,missed2=match_episodes(eps,evs[:1],50,50)
    assert out2[0]["outcome"]=="late_detection" and missed2==["early"]

def test_new_metrics_and_single_class():
    assert f1_score([1,0],[0.9,0.1])==1.0 and prevalence([1,0,0,0])==0.25
    assert calibration_error([1,0],[1.0,0.0])==0.0
    rows=[{"features":{"x1":0.0,"x2":0.0},"label":0}]*5
    assert LogisticBaseline().fit(rows,["x1","x2"]).predict_proba(rows)==[0.0]*5

def test_pending_latency_manifest_purge():
    from driftguard.data.core import (
        chronological_split,
        purge_embargo,
        split_manifest,
        synthetic_fixture,
    )
    from driftguard.monitoring.windows import match_episodes_v2, tumbling_windows
    eps=[{"policy_episode_id":"e1","alert_time_rel_s":150.0}]
    evs=[{"event_id":"v1","start_rel_s":100.0,"labels_mature":True},{"event_id":"v2","start_rel_s":200.0,"labels_mature":False}]
    out,_missed,pending=match_episodes_v2(eps,evs,50,100,label_maturity_rel_s=300)
    assert out[0]["outcome"]=="pending_labels" and pending==["v2"]
    assert tumbling_windows(synthetic_fixture(10),size=5,min_n=6)[0]["eligible"] is False
    rows=synthetic_fixture(100); tr,va,te=chronological_split(rows)
    assert split_manifest(rows,tr,va,te)["n"]==100
    assert len(purge_embargo(tr,va,embargo_s=10**9))==0

def test_pending_episode_not_false_alarm():
    from driftguard.monitoring.windows import match_episodes_v2
    out,_,_=match_episodes_v2([{"policy_episode_id":"e9","alert_time_rel_s":190.0}],
        [{"event_id":"v2","start_rel_s":200.0,"labels_mature":False}],50,100)
    assert out[0]["outcome"]=="pending_labels"

def test_sprint2_e2e_replay(tmp_path):
    from fastapi.testclient import TestClient

    from driftguard.data.core import synthetic_fixture
    from driftguard.serve.app import create_app
    c=TestClient(create_app(str(tmp_path/"e2e.db")))
    for i,r in enumerate(synthetic_fixture(20,seed=7,shift=2.0)):
        resp=c.post("/v1/predictions",json={"request_id":f"e2e-{i}","entity_id":r["entity_id"],"event_time_rel_s":r["event_time_rel_s"],"features":r["features"]})
        assert resp.status_code==200 and resp.json()["synthetic"] is True
    s=c.get("/v1/monitoring/summary").json()
    assert s["n_predictions"]==20 and s["alert"] is True
    assert c.get("/ready").json()["db"]=="ok"

def test_precision_excludes_pending():
    from driftguard.evaluate.metrics import alert_precision_from_outcomes
    assert alert_precision_from_outcomes([{"outcome":"true_alert"},{"outcome":"pending_labels"}])==1.0
    assert alert_precision_from_outcomes([{"outcome":"pending_labels"}]) is None

def test_pending_priority_over_late():
    from driftguard.monitoring.windows import match_episodes_v2
    out,_,_=match_episodes_v2([{"policy_episode_id":"e1","alert_time_rel_s":150.0}],
        [{"event_id":"m","start_rel_s":100.0,"labels_mature":True},{"event_id":"p","start_rel_s":180.0,"labels_mature":False}],50,100)
    assert out[0]["outcome"]=="pending_labels" and out[0]["pending_event_id"]=="p"

def test_pending_late_window():
    from driftguard.monitoring.windows import match_episodes_v2
    out,_,_=match_episodes_v2([{"policy_episode_id":"e1","alert_time_rel_s":250.0}],
        [{"event_id":"p","start_rel_s":200.0,"labels_mature":False}],50,100)
    assert out[0]["outcome"]=="pending_labels"

def test_detectors_cbpe():
    import numpy as np

    from driftguard.monitoring.detectors import alert_policy, cbpe, ks, mmd, psi
    rng=np.random.default_rng(0); ref=rng.normal(0,1,500); cur=rng.normal(2,1,500)
    assert ks(ref,cur)["fired"] and psi(ref,cur)["fired"] and mmd(ref[:100],cur[:100])["statistic"]>0
    assert abs(cbpe([0.9,0.1])["estimated_accuracy"]-0.9)<1e-9
    assert alert_policy("combined",True,0.5,0.8) and not alert_policy("no_alert",True)
def test_app_factory_restart(tmp_path):
    from fastapi.testclient import TestClient

    from driftguard.serve.app import create_app
    db=str(tmp_path/"t.db"); c=TestClient(create_app(db))
    body={"request_id":"r1","entity_id":"e1","event_time_rel_s":0,"features":{"x1":2}}
    assert c.post("/v1/predictions",json=body).status_code==200
    assert c.post("/v1/predictions",json=body).json()["request_id"]=="r1"  # duplicate idempotent
    c2=TestClient(create_app(db))  # restart recovery
    assert c2.get("/v1/monitoring/summary").json()["n_predictions"]==1
def test_freed_match():
    from driftguard.monitoring.windows import match_episodes_v2
    eps=[{"policy_episode_id":"a","alert_time_rel_s":105},{"policy_episode_id":"b","alert_time_rel_s":108}]
    evs=[{"event_id":"m","start_rel_s":100,"labels_mature":True},{"event_id":"p","start_rel_s":110,"labels_mature":False}]
    out,_missed,_pend=match_episodes_v2(eps,evs,20,20)
    # a claims pending (freed m), b re-offered m as late
    b=next(o for o in out if o["policy_episode_id"]=="b"); assert b["outcome"]=="late_detection" and b["matched_event_id"]=="m"

def test_sqlite_lifecycle_closes_on_shutdown(tmp_path):
    from fastapi.testclient import TestClient

    from driftguard.serve.app import create_app
    app=create_app(str(tmp_path/"life.db"))
    with TestClient(app) as c:
        assert c.get("/ready").json()["db"]=="ok"
    assert app.state.db_closed is True

def test_legacy_db_migrates_request_hash(tmp_path):
    import json
    import sqlite3

    from fastapi.testclient import TestClient

    from driftguard.serve.app import create_app
    db_path=str(tmp_path/"legacy.db")
    legacy=sqlite3.connect(db_path)
    legacy.execute("CREATE TABLE predictions(request_id TEXT PRIMARY KEY,entity_id TEXT,proba_positive REAL,payload TEXT)")
    legacy.execute("INSERT INTO predictions VALUES (?,?,?,?)",
        ("old-1","e1",0.5,json.dumps({"request_id":"old-1","entity_id":"e1"})))
    legacy.commit(); legacy.close()
    c=TestClient(create_app(db_path))
    body={"request_id":"new-1","entity_id":"e1","event_time_rel_s":0,"features":{"x1":0.0}}
    assert c.post("/v1/predictions",json=body).status_code==200
    assert c.get("/v1/monitoring/summary").json()["n_predictions"]==2

def test_detector_input_guards():
    import pytest

    from driftguard.monitoring.detectors import cbpe, ks, mmd, psi
    for fn in (ks, psi, mmd):
        with pytest.raises(ValueError):
            fn([], [1.0])
        with pytest.raises(ValueError):
            fn([1.0, float("nan")], [1.0])
        with pytest.raises(ValueError):
            fn([[1.0, 2.0]], [1.0])
    with pytest.raises(ValueError):
        psi([1.0, 2.0], [1.0], bins=1)
    with pytest.raises(ValueError):
        mmd([1.0], [2.0], bandwidth=0)
    with pytest.raises(ValueError):
        cbpe([0.5, 1.2])
    with pytest.raises(ValueError):
        cbpe([])
    # Constant reference: PSI must not crash on duplicate quantile edges.
    assert psi([1.0] * 50, [1.0] * 50)["statistic"] < 1e-9
    assert psi([1.0] * 50, [2.0] * 50)["fired"]

def test_cbpe_ci95_hand_checked():
    import math

    from driftguard.monitoring.detectors import cbpe
    out = cbpe([0.9, 0.1])  # q=[0.9,0.9], var=(0.09+0.09)/4, se=sqrt(.045)
    half = 1.96 * math.sqrt(0.045)
    assert abs(out["estimated_accuracy"] - 0.9) < 1e-9
    assert abs(out["estimated_accuracy_ci95"][0] - (0.9 - half)) < 1e-9
    assert out["estimated_accuracy_ci95"][1] == 1.0  # clipped
    assert out["n"] == 2

def test_409_changed_payload_and_503_close(tmp_path):
    from fastapi.testclient import TestClient

    from driftguard.serve.app import create_app
    c=TestClient(create_app(str(tmp_path/"t.db")),raise_server_exceptions=False)
    b={"request_id":"r1","entity_id":"e1","event_time_rel_s":0,"features":{"x1":1}}
    assert c.post("/v1/predictions",json=b).status_code==200
    b2=dict(b,features={"x1":2})
    assert c.post("/v1/predictions",json=b2).status_code==409
    with TestClient(create_app(str(tmp_path/"u.db")),raise_server_exceptions=False) as c2:
        assert c2.get("/ready").status_code==200
    assert c2.get("/ready").status_code==503

def test_split_protocol_and_leakage_guard():
    from driftguard.data.split import assert_not_test, assign, boundaries, manifest
    times=list(range(1000)); ids=list(range(1000))
    m=manifest(times,ids)
    assert sum(m["counts"].values())==1000 and m["counts"]["test"]>0 and len(m["config_hash"])==64
    assert manifest(times,ids)["config_hash"]==m["config_hash"]  # deterministic
    b=boundaries(times); assert assign(0,b)=="train" and assign(999,b)=="test"
    import pytest
    with pytest.raises(ValueError): assert_not_test("test","threshold selection")
    assert_not_test("validation","threshold selection")

def test_purpose_matrix_and_purge():
    import pytest

    from driftguard.data.split import assert_allowed, purge
    assert_allowed("train","fit"); assert_allowed("calibration","calibrate"); assert_allowed("validation","threshold")
    for part,purp in [("test","fit"),("validation","fit"),("train","threshold"),("test","evaluate")]:
        with pytest.raises(ValueError): assert_allowed(part,purp)
    t,_i=purge([0,90,99,100,110],[0,1,2,3,4],100,embargo_s=10); assert t==[0,100,110]

def test_synthetic_pipeline():
    from driftguard.pipeline.experiment import run_synthetic_baseline
    r=run_synthetic_baseline(1); assert r["logistic"]["synthetic"] and 0<=r["logistic"]["auprc"]<=1

def test_manifest_v2_reproducible():
    from driftguard.data.split import manifest
    m=manifest(list(range(100)),list(range(100)))
    assert m["algorithm_version"]=="split-v2" and m["embargo_s"]==0 and len(m["config_hash_v2"])==64

def test_manifest_regeneration_equality():
    from driftguard.data.split import manifest
    a=manifest(list(range(100)),list(range(100)),{"x":"abc"},"2026-12-26")
    b=manifest(list(range(100)),list(range(100)),{"x":"abc"},"2026-12-26")
    assert a==b and a["config_hash"]==a["config_hash_v2"]
