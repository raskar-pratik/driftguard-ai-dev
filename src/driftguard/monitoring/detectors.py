from __future__ import annotations

import numpy as np
from scipy import stats


def ks(ref,cur,threshold=0.2):
    s=float(stats.ks_2samp(ref,cur).statistic); return {"detector":"ks","statistic":s,"threshold":threshold,"fired":s>threshold}
def psi(ref,cur,bins=10,threshold=0.2):
    edges=np.quantile(ref,np.linspace(0,1,bins+1)); edges[0],edges[-1]=-np.inf,np.inf
    r=np.histogram(ref,edges)[0]/len(ref); c=np.histogram(cur,edges)[0]/len(cur)
    r=np.clip(r,1e-6,None); c=np.clip(c,1e-6,None); s=float(np.sum((c-r)*np.log(c/r)))
    return {"detector":"psi","statistic":s,"threshold":threshold,"fired":s>threshold,"psi_bins":edges.tolist()}
def mmd(ref,cur,bandwidth=None,threshold=0.1):
    ref=np.asarray(ref,float).reshape(len(ref),-1); cur=np.asarray(cur,float).reshape(len(cur),-1)
    bw=bandwidth or float(np.median(np.linalg.norm(ref[:min(200,len(ref))]-ref[0],axis=1)) or 1.0)
    def k(a,b):
        d=((a[:,None,:]-b[None,:,:])**2).sum(-1); return np.exp(-d/(2*bw*bw))
    s=float(k(ref,ref).mean()+k(cur,cur).mean()-2*k(ref,cur).mean())
    return {"detector":"mmd","statistic":s,"threshold":threshold,"fired":s>threshold,"mmd_bandwidth":bw}
def cbpe(probas,threshold=0.5):
    """CBPE: expected confusion from calibrated probas. Returns est accuracy/precision/recall."""
    p=np.asarray(probas,float); pred=p>=threshold
    tp=float(p[pred].sum()); fp=float((1-p[pred]).sum()); fn=float(p[~pred].sum()); tn=float((1-p[~pred]).sum())
    return {"estimator":"cbpe","estimated_accuracy":(tp+tn)/len(p) if len(p) else None,
      "estimated_precision":tp/(tp+fp) if tp+fp else None,"estimated_recall":tp/(tp+fn) if tp+fn else None,"provenance":"calibrated probas"}
def alert_policy(name,drift_fired,est_metric=None,floor=None):
    if name=="statistical": return bool(drift_fired)
    if name=="performance": return est_metric is not None and floor is not None and est_metric<floor
    if name=="combined": return bool(drift_fired) and est_metric is not None and floor is not None and est_metric<floor
    if name=="no_alert": return False
    raise ValueError(name)
