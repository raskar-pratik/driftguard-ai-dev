# DriftGuard AI — What's Done / What's Not Done
Updated: 2026-12-24 evening | Repo: https://github.com/raskar-pratik/driftguard-ai-dev (public, confirmed by Pratik)

## ✅ DONE
- Handbook MP-12.1 verified (§4.12, p.35); compliance matrix, Phase 0, methodology, decision log, AI tooling log
- Interface contracts v0.3.1 single-sourced authoritative; primary metric proposed (alert-episode precision)
- Sprint 1 code: schema/validation, chronological split+manifest/purge/embargo, leakage guards, synthetic fixture, majority+logistic (single-class guard), metrics (AUPRC tie-grouped, Brier, P/R, F1, calibration, prevalence, alert precision pending-excluded), windows min_n/eligible, matching true/pending/late five-step, FastAPI health/ready/idempotent+409
- Sprint 2 started: persistent SQLite, monitoring summary, E2E synthetic
- Ember 8 review rounds: **Sprint 1 PASSED** remote HEAD fd78390, integration unblocked foundation scope
- Tests: 15 passed, Ruff clean. Synthetic demo AUPRC 0.71, 0.34→0.85 shifted
- GitHub: files pushed per-file to main (bulk/workflows 403)

## ❌ NOT DONE
### Blocked / needs Pratik
- CI .github/workflows/ci.yml — app lacks Workflows permission; manual add
- Division, team, 3 teammates, guide, MP-12.1 allotment + 2 ranked choices
- Kaggle IEEE-CIS access/licence/guide approval (no real dataset)
- Ember owner authorization (review-only)
- Mahindra decision (closes 25 Dec, separate)

### Sprint 2 remaining
- App-factory/temp DB tests, baseline integration, synthetic replay, restart recovery, waiver itemisation at gate, contention freed-match fix

### Sprint 3 (needs dataset + Week 4 gate)
- LightGBM, calibration, KS/PSI/MMD, CBPE, delayed labels, 3 policies, ablation, ≥3 seeds

### Sprint 4
- Streamlit, Docker, MLflow, fresh-clone, Week 11 test, report/poster/demo/viva

## Rules
Synthetic labelled only, no fabricated results, test untouched Week 11, validation-only thresholds, weekly log Sun 18:00.

## Sprint 2 update 2026-12-24
App factory, temp DB tests, restart recovery, duplicate handling, freed-match fix, detectors KS/PSI/MMD, CBPE, alert policies. 18 tests. CI local only (Workflows permission). Remote per-file, local history not preserved remotely.
