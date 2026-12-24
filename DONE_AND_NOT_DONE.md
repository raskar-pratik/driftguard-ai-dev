# DriftGuard AI — What's Done / What's Not Done
Updated: 2026-12-24 | Repo: https://github.com/raskar-pratik/driftguard-ai-dev (public, confirmed by Pratik)

## ✅ DONE
- Handbook MP-12.1 verified (§4.12, p.35); compliance matrix, Phase 0, methodology, decision log, AI tooling log
- Interface contracts v0.3 + v0.3.1 amendments; primary metric proposed (alert-episode precision)
- Sprint 1 code: feature schema/validation, chronological split, leakage guards, synthetic fixture, majority + logistic baselines, metrics (AUPRC tie-grouped, Brier, P/R, F1, calibration, prevalence, alert precision/recall), tumbling windows, deterministic per-policy event matching (true-before-late), FastAPI health/ready/idempotent prediction + payload-conflict 409
- Ember review: 3 P0 bugs found and FIXED; some P1s fixed (metrics, single-class, idempotency conflict)
- Tests: 9 passed, Ruff clean
- Live synthetic demo run: AUPRC 0.71, avg prediction 0.34 normal → 0.85 shifted
- GitHub: 30/31 files pushed to driftguard-ai-dev main

## ❌ NOT DONE
### Blocked / needs Pratik
- CI workflow file (.github/workflows/ci.yml) — GitHub app lacks Workflows permission; add manually or skip
- Division, team number, 3 teammates, guide, MP-12.1 allotment + 2 other ranked choices
- Kaggle IEEE-CIS access / licence / guide approval (no real dataset yet)
- Ember owner authorization for implementation (review-only)
- Mahindra decision (closes 25 Dec)

### Code remaining (Sprint 1 P1s)
- Contracts consolidation into single source of truth
- Pending labels, detection latency, lead-vs-maturity in matching
- Window eligibility/min_n, split manifest/purge/embargo
- Persistent idempotency, real readiness, error envelope, reproducible lockfile
- Ember re-review of fixes

### Sprint 2 (not started)
- Baseline + API integration, synthetic replay, output-threshold monitoring, SQLite persistence, restart recovery, E2E tests

### Sprint 3 (not started, needs dataset + Week 4 gate)
- LightGBM, calibration, KS/PSI/MMD detectors, CBPE performance estimation, delayed labels, 3 alert policies, ablation

### Sprint 4 (not started)
- Streamlit dashboard, Docker Compose, MLflow, fresh-clone test, Week 11 frozen test, report/poster/demo/viva

## Rules
Synthetic = labelled smoke only, no fabricated results, test untouched until Week 11, thresholds validation-only, ≥3 seeds, weekly log Sunday 18:00.
