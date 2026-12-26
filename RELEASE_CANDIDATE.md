# DriftGuard AI — Release Candidate
MP-12.1, Sanjivani University. Test sealed Week 11.
## Verified results
Baseline majority AUPRC 0.0343; logistic 0.0907; LightGBM 9-feat 0.148; expanded 38-feat 0.468 AUROC 0.887; isotonic Brier 0.0237, Platt 0.0246.
Replay AUPRC 0.596→0.383 over validation weeks; KS/PSI low — statistical detectors miss degradation, performance-aware needed.
Simulated policy: combined precision 1.0 recall 0.667; confident-wrong missed by all.
## System
FastAPI+SQLite+Streamlit+Docker+CI(PR#1). 28 tests.
## Remaining academic gates
Week 11 test, signed logs, report/poster/demo/viva with human team, official repo naming.
