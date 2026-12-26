# DriftGuard AI — All Progress: Done / Not Done
Updated: 2026-12-26 | Repo: https://github.com/raskar-pratik/driftguard-ai-dev (public, provisional)
Local HEAD 9bdd132 | 23 tests passed, Ruff clean | Synthetic scope only, no empirical claims

## ✅ DONE
### Foundation
- Handbook MP-12.1 verified (§4.12 p.35 L2–L3), compliance matrix, Phase 0, methodology, decision log, AI tooling log
- Contracts v0.3.1 single-sourced, primary metric alert-episode precision proposed
- DRIFTGUARD_COMPLETE.md, WAIVERS.md per-item register

### Sprint 1 — PASSED Ember, remote fd78390 (24 Dec)
Schema/validation, chronological split+manifest/purge/embargo, leakage guards, synthetic fixture, majority+logistic baselines, metrics (AUPRC tie-grouped, Brier, P/R, F1, calibration, alert precision pending-excluded), windows, matching five-step, FastAPI health/ready/idempotent

### Sprint 2 — PASSED Ember, remote 1ab3319 (24 Dec)
App factory, temp DBs, restart recovery, duplicate lock, freed-match v2 true-before-late, KS/PSI/MMD, CBPE, alert policies, synthetic replay

### Sprint 3 — PASSED Ember, remote d412179 (26 Dec)
Payload-hash idempotency 409, SQLite lifecycle 503-after-close, E2E isolation, waiver register, detector guards, CBPE CI95, personal email removed from public docs, 409/503 endpoint tests

## ❌ NOT DONE
### Blocked / needs Pratik
- Division, team, 3 teammates, guide, MP-12.1 allotment + 2 ranked choices
- Kaggle IEEE-CIS access/licence/guide approval — no dataset, no empirical training
- CI .github/workflows/ci.yml manual add (Workflows permission)
- Git history rewrite decision (removed email remains in history)
- Ember owner implementation authorization (review-only)

### P1 debt (next gate)
Window UUID/hysteresis expiry, contract/WAIVERS single-source, PSI ±inf bins JSON-safe, MMD bandwidth/bounds, CBPE CI wording, import-time global app, doc staleness

### Sprint 4 / empirical (needs Week 3/4 gates)
LightGBM, calibration, delayed labels, ablation ≥3 seeds, Streamlit, Docker, MLflow, fresh-clone, Week 11 test, report/poster/demo/viva

## Rules
Synthetic labelled only, no fabricated results, test untouched Week 11, validation-only thresholds, weekly log Sun 18:00.
