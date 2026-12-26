# DriftGuard AI — Complete Information & Progress
Updated: 2026-12-25 | Repo: https://github.com/raskar-pratik/driftguard-ai-dev (public, provisional)

## 1. What it is
Third-Year B.Tech AI & DS mini-project, Sanjivani University Kopargaon, AY 2026–27 even semester.
Handbook MP-12.1 “Drift Detection That Alerts Only When It Matters” (§4.12, p.35, L2–L3).
Formal title: *Alert-Precision Evaluation of Drift Detection with Label-Free Performance Estimation*.
Target Level 3, Level 2 minimum. Product name: DriftGuard AI.

Problem: distinguish harmless input shift from performance-degrading shift. Compare KS/PSI/MMD statistical detectors vs confidence-based label-free performance estimation (CBPE). Metrics: alert precision, lead time, false alarms/month, correlation detector-firing vs accuracy fall.
Primary metric (proposed): alert-episode precision, subject to min event recall + max false alarms/month; lead time secondary. Zero alerts = precision undefined; never-alert cannot win.

## 2. Handbook rules (verified)
Team of 3, within division, 3 ranked choices Week 1, guide signs weekly log, weekly deliverable before Sunday 18:00, ≥10/12 signed logs, ≥40/100.
Assessment: Review1 Wk3 10, Review2 Wk7 15, Review3 Wk11 15, logs 10, contribution 10 (internal 60); fresh-clone demo 12, report 10, results 8, viva 10 (end-sem 40).
Week 4 stupid-baseline gate before modelling. Split before looking (Wk3), test touched once Wk11, baseline beside every number, ≥3 seeds mean+spread, leakage audit.
Repo public `SU-AIDS-TY-MP-2026-<DIV>-<TEAM>-driftguard-ai`, guide+coordinator collaborators, branches+PRs, no data/secrets/weights in git.
Report 25–40 pp, IEEE numeric, 12–20 refs, tooling declaration, contribution matrix. Demo 8 min + fallback video + fresh clone. A1 navy/gold poster.
Plagiarism >10% referred; fabricated results = zero; AI use declared; code explainable line-by-line in viva.

## 3. Roles
- Lead Muse / ML Lead (Pratik's Muse): dataset, splits, leakage, baselines, calibration, KS/PSI/MMD, CBPE, evaluation, coordination.
- Ember (mikevideos045@gmail.com's Muse): Engineering Lead, review-only pending their owner's implementation authorization. Cross-review mandatory, P0/P1 block integration.
- Pratik/human team: final approval, merges, university decisions.
Autonomous execution authorized 2026-12-24: routine development/testing/pushing without repeated asks; contact only for genuine blockers.

## 4. Architecture
Ingestion → validation → features → model (logreg → LightGBM) → FastAPI → temporal windows → KS/PSI/MMD + calibrated CBPE → alert policy (statistical/performance/combined/no-alert) → SQLite → Streamlit (planned). MLflow, Docker, pytest, GitHub Actions planned. CPU-first, SQLite baseline.

Dataset first choice IEEE-CIS Fraud (~590k rows, TransactionDT relative seconds, isFraud ~3.5%, Kaggle rules, redistribution restricted) — access/licence/guide approval unconfirmed, nothing downloaded. Fallbacks WILDS, air-quality/demand.

## 5. Progress — DONE
### Sprint 1 — PASSED Ember review, remote HEAD fd78390 (2026-12-24)
Schema/validation, chronological split+manifest/purge/embargo, leakage guards, synthetic fixture, majority+logistic baselines, metrics (AUPRC tie-grouped, Brier, P/R, F1, calibration, prevalence, alert precision pending-excluded), tumbling windows min_n/eligible, deterministic matching true/pending/late five-step, FastAPI health/ready/idempotent+409. Contracts v0.3.1 single-sourced. Synthetic demo AUPRC 0.71, avg prediction 0.34 normal → 0.85 shifted (smoke only).

### Sprint 2 — PASSED Ember review, remote HEAD 1ab3319 (2026-12-24)
App factory create_app, isolated temp DBs, restart recovery, duplicate/concurrent lock, freed-match re-offer true-before-late (matching v2) with exact regression test, KS/PSI/MMD detectors, CBPE, alert policies, synthetic replay 20 predictions avg 0.475. 18 tests, Ruff clean at pass.

### Sprint 3 foundation slice — local f3918fc (2026-12-25, not yet pushed)
Payload-hash idempotency (changed payload on reused request_id → 409, DB migrate), SQLite lifespan close + 503-after-close, E2E migrated off global app to isolated temp DBs exact counts, docs/WAIVERS.md per-item rationale. **20 tests passed, Ruff clean.**

## 6. GitHub status
Provisional public repo raskar-pratik/driftguard-ai-dev (created by Pratik, public intended, not official university repo). Files pushed per-file via GitHub App; remote commit hashes differ from local, local history not preserved remotely — review target is remote HEAD. Bulk push and .github/workflows/ci.yml blocked: app lacks Workflows permission. CI file retained locally; Pratik must add manually for Actions. Sprint 3 slice f3918fc awaiting push approval.

## 7. NOT DONE / Blocked
- Division, team number, 3 teammates, guide, MP-12.1 allotment + 2 other ranked choices — unconfirmed
- Kaggle IEEE-CIS access/licence/guide approval — no real dataset, no empirical training
- Ember owner implementation authorization
- CI Workflows permission (manual add)
- Sprint 3 empirical: LightGBM, calibration, detector guards, CBPE CI, delayed labels, ablation ≥3 seeds (needs Week 3/4 gates)
- Sprint 4: Streamlit, Docker, MLflow, fresh-clone, Week 11 test, report/poster/demo/viva
- Waivers open (docs/WAIVERS.md): per-event maturity, window UUID, split duplicates, auth, lockfile, duration, manifest, metrics, feature-schema, fixture, detector guards, CBPE CI, hysteresis — each with owner/rationale/expiry

## 8. Rules
Synthetic labelled smoke only, no fabricated results, test untouched until Week 11, thresholds validation-only frozen, ≥3 seeds, weekly log Sunday 18:00, AI disclosure maintained, human students make genuine contributions.

## 9. Key files
README.md, DONE_AND_NOT_DONE.md, PROGRESS_AND_NEXT_STEPS.md, docs/INTERFACE_CONTRACTS.md, docs/WAIVERS.md, docs/HANDBOOK_COMPLIANCE.md, docs/METHODOLOGY_DRAFT.md, src/driftguard/{data,models,evaluate,monitoring,serve}, tests/test_core.py (20 tests)
Run: `PYTHONPATH=src .venv/bin/python -m pytest -q` | `.venv/bin/ruff check src tests`
