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
def test_api_idempotent():
    from fastapi.testclient import TestClient

    from driftguard.serve.app import app
    c=TestClient(app); body={"request_id":"r1","entity_id":"syn-1","event_time_rel_s":0,"features":{"x1":0.5}}
    a=c.post("/v1/predictions",json=body); b=c.post("/v1/predictions",json=body)
    assert a.status_code==200 and a.json()==b.json() and c.get("/health").json()["status"]=="ok"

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

def test_sprint2_e2e_replay():
    import os
    os.environ["DRIFTGUARD_DB"]=":memory:"
    from fastapi.testclient import TestClient

    from driftguard.data.core import synthetic_fixture
    from driftguard.serve.app import app
    c=TestClient(app)
    for i,r in enumerate(synthetic_fixture(20,seed=7,shift=2.0)):
        resp=c.post("/v1/predictions",json={"request_id":f"e2e-{i}","entity_id":r["entity_id"],"event_time_rel_s":r["event_time_rel_s"],"features":r["features"]})
        assert resp.status_code==200 and resp.json()["synthetic"] is True
    s=c.get("/v1/monitoring/summary").json()
    assert s["n_predictions"]>=20 and s["alert"] is True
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
