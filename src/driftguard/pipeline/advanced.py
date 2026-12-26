import json,time,numpy as np,pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss
import sys; sys.path.insert(0,'src')
from driftguard.data.split import boundaries,assign
df=pd.read_csv("data/raw/train_transaction.csv",usecols=lambda c:c in("TransactionID","isFraud","TransactionDT","TransactionAmt") or c.startswith(("card","addr","dist")))
num=df.select_dtypes(include=[np.number]).columns.drop(["TransactionID","isFraud","TransactionDT"]).tolist()
b=boundaries(df.TransactionDT.tolist()); part=df.TransactionDT.map(lambda t:assign(t,b))
tr,ca,va=df[part=="train"],df[part=="calibration"],df[part=="validation"]
def met(y,p): return {"auprc":round(float(average_precision_score(y,p)),4),"auroc":round(float(roc_auc_score(y,p)),4),"brier":round(float(brier_score_loss(y,p)),4)}
out={}
for name,make in [("logistic",lambda s:make_pipeline(SimpleImputer(strategy="median"),StandardScaler(),LogisticRegression(max_iter=200,class_weight="balanced",random_state=s))),
 ("lightgbm",lambda s:LGBMClassifier(n_estimators=300,learning_rate=0.05,num_leaves=31,class_weight="balanced",random_state=s,verbose=-1,n_jobs=2))]:
 for seed in (42,43,44):
  m=make(seed); m.fit(tr[num],tr.isFraud)
  pc=m.predict_proba(ca[num])[:,1]; pv=m.predict_proba(va[num])[:,1]
  iso=IsotonicRegression(out_of_bounds="clip").fit(pc,ca.isFraud)
  out[f"{name}_{seed}"]={"uncal":met(va.isFraud,pv),"isotonic":met(va.isFraud,iso.predict(pv))}
  print(name,seed,out[f"{name}_{seed}"])
json.dump(out,open("experiments/advanced.json","w"),indent=1)
