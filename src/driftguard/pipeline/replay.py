"""Chronological replay: actual model, KS/PSI/CBPE from real validation windows + simulated shifts."""
import json,numpy as np,pandas as pd,sys
sys.path.insert(0,'src')
from lightgbm import LGBMClassifier
from scipy.stats import ks_2samp
from sklearn.metrics import average_precision_score
from driftguard.data.split import boundaries,assign
def psi(a,b,bins=10):
 qs=np.quantile(a,np.linspace(0,1,bins+1)); qs[0]-=1e-9; qs[-1]+=1e-9
 pa=np.histogram(a,qs)[0]/len(a)+1e-6; pb=np.histogram(b,qs)[0]/len(b)+1e-6
 return float(np.sum((pb-pa)*np.log(pb/pa)))
def main():
 cols=lambda c:c in("isFraud","TransactionDT") or c.startswith(("TransactionAmt","addr","dist","C","D")) or c in("card1","card2","card3","card5")
 df=pd.read_csv("data/raw/train_transaction.csv",usecols=cols,dtype=np.float32)
 num=[c for c in df.columns if c not in("isFraud","TransactionDT")]
 b=boundaries(df.TransactionDT.tolist()); part=df.TransactionDT.map(lambda t:assign(t,b))
 tr,va=df[part=="train"],df[part=="validation"].copy()
 m=LGBMClassifier(n_estimators=300,learning_rate=0.05,num_leaves=31,class_weight="balanced",random_state=42,verbose=-1,n_jobs=2)
 m.fit(tr[num],tr.isFraud)
 ref=tr["TransactionAmt"].dropna().values
 va["w"]=(va.TransactionDT//(7*86400)).astype(int)
 rows=[]
 for w,g in va.groupby("w"):
  p=m.predict_proba(g[num])[:,1]
  rows.append({"window":int(w),"n":len(g),"prev":round(float(g.isFraud.mean()),4),
   "auprc":round(float(average_precision_score(g.isFraud,p)),4),
   "ks_amt":round(float(ks_2samp(ref,g.TransactionAmt.dropna()).statistic),4),
   "psi_amt":round(psi(ref,g.TransactionAmt.dropna().values),4),
   "mean_prob":round(float(p.mean()),4)})
 print(rows)
 json.dump(rows,open("experiments/replay_windows.json","w"),indent=1)
if __name__=="__main__": main()
