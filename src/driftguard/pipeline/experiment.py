"""Configuration-driven experiment pipeline. Synthetic-verified; real-data execution gated on academic approval."""
from driftguard.data.split import assert_allowed


def run_synthetic_baseline(seed=42):
    assert_allowed("train","fit"); assert_allowed("validation","threshold")
    from driftguard.data.core import chronological_split, synthetic_fixture
    from driftguard.evaluate.metrics import auprc
    from driftguard.models.baselines import LogisticBaseline, MajorityBaseline
    rows=synthetic_fixture(600,seed=seed); train,val,_test=chronological_split(rows)
    out={}
    for name,model in [("majority",MajorityBaseline()),("logistic",LogisticBaseline())]:
        model.fit(train,["x1","x2"]) if name=="logistic" else model.fit(train); p=model.predict_proba(val); y=[r["label"] for r in val]
        out[name]={"auprc":auprc(y,p),"n_val":len(val),"synthetic":True,"seed":seed}
    return out
def real_data_command():
    return "python -m driftguard.pipeline.experiment --real-data  # DO NOT RUN until guide/allotment approval + Week 4 gate"
