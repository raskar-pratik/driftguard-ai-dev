from __future__ import annotations

import math


def _check(y,p):
    if len(y)!=len(p) or not y: raise ValueError("empty/mismatched")
    if any(not (0<=x<=1) or math.isnan(x) for x in p): raise ValueError("proba out of [0,1]")
def auprc(y,p):
    _check(y,p); order=sorted(range(len(y)),key=lambda i:-p[i]); tp=fp=0; pos=sum(y)
    if pos==0: return None
    ap=0.0; prev_r=0.0; i=0
    while i<len(order):  # tie-grouped: constant scores => prevalence
        j=i
        while j<len(order) and p[order[j]]==p[order[i]]: j+=1
        tp+=sum(y[order[k]] for k in range(i,j)); fp+=(j-i)-sum(y[order[k]] for k in range(i,j))
        r=tp/pos; ap+=(r-prev_r)*(tp/(tp+fp)); prev_r=r; i=j
    return ap
def brier(y,p): _check(y,p); return sum((a-b)**2 for a,b in zip(y,p))/len(y)
def precision_recall(y,p,threshold=0.5):
    _check(y,p); tp=sum(1 for a,b in zip(y,p) if a and b>=threshold)
    fp=sum(1 for a,b in zip(y,p) if not a and b>=threshold); fn=sum(1 for a,b in zip(y,p) if a and b<threshold)
    return (tp/(tp+fp) if tp+fp else None, tp/(tp+fn) if tp+fn else None)
def alert_precision(true_eps,total_eps):
    return None if total_eps==0 else true_eps/total_eps  # zero alerts => undefined
def event_recall(matched,events):
    return None if events==0 else matched/events

def f1_score(y,p,threshold=0.5):
    pr,rc=precision_recall(y,p,threshold)
    if pr is None or rc is None or pr+rc==0: return None
    return 2*pr*rc/(pr+rc)
def prevalence(y):
    if not y or any(v not in (0,1) for v in y): raise ValueError("binary labels required")
    return sum(y)/len(y)
def calibration_error(y,p,bins=10):
    _check(y,p); total=0.0
    for b in range(bins):
        idx=[i for i in range(len(y)) if b/bins<=p[i]<(b+1)/bins or (b==bins-1 and p[i]==1.0)]
        if idx: total+=len(idx)/len(y)*abs(sum(y[i] for i in idx)/len(idx)-sum(p[i] for i in idx)/len(idx))
    return total

def alert_precision_from_outcomes(outcomes):
    scored=[o for o in outcomes if o["outcome"]!="pending_labels"]
    if not scored: return None
    return sum(1 for o in scored if o["outcome"]=="true_alert")/len(scored)
