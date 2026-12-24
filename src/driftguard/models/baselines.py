from __future__ import annotations

from collections import Counter


class MajorityBaseline:
    def fit(self,rows):
        self.p_=Counter(r["label"] for r in rows).most_common(1)[0][0]
        self.rate_=sum(r["label"] for r in rows)/len(rows); return self
    def predict_proba(self,rows): return [self.rate_]*len(rows)
class LogisticBaseline:
    def __init__(self,seed=42): self.seed=seed
    def fit(self,rows,feature_names):
        from sklearn.linear_model import LogisticRegression
        self.names_=feature_names
        X=[[r["features"][f] for f in feature_names] for r in rows]; y=[r["label"] for r in rows]
        self.classes_=sorted(set(y))
        if len(self.classes_)<2: self.m_=None; self.const_=float(y[0]); return self
        self.m_=LogisticRegression(max_iter=1000,random_state=self.seed).fit(X,y); return self
    def predict_proba(self,rows):
        if self.m_ is None: return [self.const_]*len(rows)
        X=[[r["features"][f] for f in self.names_] for r in rows]
        idx=list(self.m_.classes_).index(1)
        return [float(p[idx]) for p in self.m_.predict_proba(X)]
