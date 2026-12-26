"""Real-data baseline: majority + logistic, chronological partitions, test sealed."""
import argparse, json, time, resource
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss, precision_score, recall_score, f1_score, confusion_matrix
from driftguard.data.split import boundaries, assign, assert_allowed
def metrics(y,p):
    pred=(p>=0.5).astype(int)
    return {"auprc":float(average_precision_score(y,p)),"auroc":float(roc_auc_score(y,p)),"brier":float(brier_score_loss(y,p)),
    "precision":float(precision_score(y,pred,zero_division=0)),"recall":float(recall_score(y,pred,zero_division=0)),
    "f1":float(f1_score(y,pred,zero_division=0)),"prevalence":float(y.mean()),"confusion":confusion_matrix(y,pred).tolist(),"n":int(len(y))}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--seeds",default="42,43,44"); a=ap.parse_args()
    assert_allowed("train","fit"); assert_allowed("validation","threshold")
    t0=time.time()
    df=pd.read_csv("data/raw/train_transaction.csv",usecols=lambda c: c in ("TransactionID","isFraud","TransactionDT","TransactionAmt") or c.startswith(("card","addr","dist")))
    num=df.select_dtypes(include=[np.number]).columns.drop(["TransactionID","isFraud","TransactionDT"],errors="ignore").tolist()
    b=boundaries(df["TransactionDT"].tolist()); part=df["TransactionDT"].map(lambda t:assign(t,b))
    tr=df[part=="train"]; va=df[part=="validation"]
    results={"partitions":{k:int((part==k).sum()) for k in ["train","calibration","validation","test"]},"features":len(num),"runs":[]}
    for seed in [int(s) for s in a.seeds.split(",")]:
        prev=tr["isFraud"].mean(); maj=metrics(va["isFraud"].values,np.full(len(va),prev))
        m=make_pipeline(SimpleImputer(strategy="median"),StandardScaler(),LogisticRegression(max_iter=200,class_weight="balanced",random_state=seed))
        m.fit(tr[num],tr["isFraud"]); p=m.predict_proba(va[num])[:,1]; log=metrics(va["isFraud"].values,p)
        results["runs"].append({"seed":seed,"majority":maj,"logistic":log}); print(seed,log)
    results["runtime_s"]=round(time.time()-t0,1); results["peak_mem_mb"]=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    json.dump(results,open("experiments_baseline.json","w"),indent=1); print(json.dumps(results["partitions"]),results["runtime_s"],"s")
if __name__=="__main__": main()
