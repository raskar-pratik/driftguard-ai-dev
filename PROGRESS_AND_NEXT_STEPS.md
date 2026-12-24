# DriftGuard AI — Entire Progress & What Needs To Be Done
Date: 2026-12-24 | Project: MP-12.1 Drift Detection That Alerts Only When It Matters (Handbook §4.12, p.35) | Target: Level 2 minimum, Level 3 stretch

## Simple version
Planning is done, Sprint 1 code foundation is built and tested locally (8 tests passing), Ember (Engineering Lead) reviewed it and found 3 critical bugs — all fixed. Nothing is on GitHub yet (403 permission error), no real dataset yet, no official university repo yet. Next: fix remaining review items, get GitHub access sorted, confirm team/allotment/dataset, then Sprint 2.

## Team / roles
- Pratik: project owner, final approval.
- ML_LEAD: Pratik's Muse — research, data, models, detectors, evaluation, coordination.
- ENGINEERING_LEAD: Ember (mikevideos045@gmail.com's Muse) — architecture/API/storage/dashboard/CI. Status: review-only; their owner has NOT authorized implementation yet.
- Human team (3 students), division, team number, guide: NOT confirmed. MP-12.1 allotment: NOT confirmed.

## Done so far
### Phase 0 (2026-12-24)
- Handbook read; MP-12.1 verified (§4.12 p.35, L2–L3). No conflict with master prompt.
- Docs: docs/HANDBOOK_COMPLIANCE.md, PHASE0.md, PROJECT_STATE.md, DECISION_LOG.md, INTEGRATION_STATUS.md, METHODOLOGY_DRAFT.md, AI_TOOLING_LOG.md, agent logs.
- Architecture: modular monolith, FastAPI+Pydantic, SQLite, Streamlit, CPU-first; Postgres/React optional. 14 ADRs proposed by Ember.
- Interface contracts v0.3 + v0.3.1 amendments: relative dataset time vs UTC, domain-neutral fields, label availability vs maturity, per-policy episodes, immutable evaluation protocol, deterministic matching, zero-case undefined metrics, validation-only thresholds.
- Primary metric proposed: alert-episode precision, subject to min event recall + max false alarms/month; lead time secondary.

### Sprint 1 code (local repo workspace/driftguard-ai)
- Branches: main, develop, feature/ml-research, feature/platform-engineering. Commits: 71b8929 init, 65923c2 P0 fixes, 5ca44d6 latest.
- Implemented: feature schema/validation, chronological split, leakage guards, synthetic fixture generator (labelled, smoke only), majority + logistic baselines, metrics (AUPRC tie-grouped, Brier, precision/recall, alert precision/event recall), tumbling windows, monitored-duration union, deterministic per-policy event matching (true-before-late), FastAPI health/ready/idempotent synthetic prediction (SQLite in-memory).
- Scaffold: README, LICENSE, THIRD_PARTY.md, pyproject.toml, requirements.lock.txt, Makefile, .github/workflows/ci.yml, .gitignore.
- Dependencies (isolated venv, resolved): fastapi 0.168.4, pydantic 2.14.4, scikit-learn 1.10.0, scipy 1.18.1, pytest 9.2.0, ruff 0.17.8, Python 3.12.3.
- Tests: 8 passed. Ruff: clean.

### Cross-review
- Ember review: 3 P0 (matching scan-order, late counted as matched, AUPRC ties) — FIXED + tests added. 9 P1 + P2/P3 accepted, pending below.
- Integration blocked until Ember re-reviews fixes.

## Blockers
1. GitHub: OAuth connected (raskar-pratik) but App installation/repository selection not verified; creating private driftguard-ai-dev failed 403 "Resource not accessible by integration". Fix: complete "Select repositories" install step, then retry.
2. Admin: division, team number/members, guide, MP-12.1 allotment (3 ranked choices Week 1, max 2 teams/division).
3. Dataset: IEEE-CIS first choice — Kaggle access/licence/guide approval not yet verified. No official training until then. TransactionDT = relative time.
4. Ember owner authorization for implementation (review-only until then).
5. Mahindra decision (closes 25 Dec, Mumbai start by 30 Dec vs DriftGuard) — awaiting Pratik.

## What needs to be done next (in order)
### Immediate (ML Lead, no blocker)
- [ ] Fix P1s: consolidate contracts v0.3.1 single source (remove superseded fields), pending_labels + detection latency + lead-vs-maturity, window interval/eligibility/min_n, split purge/embargo + duplicate-entity + manifest, feature-schema enforcement, baseline single-class guard, metrics validation + F1/calibration/prevalence, API persistent idempotency + payload-conflict + real /ready + error envelope, reproducible lockfile from pyproject.
- [ ] Expand scenario tests (matching boundaries, zero cases, leakage).
- [ ] Re-submit bundle to Ember for re-review.
- [ ] Verify IEEE-CIS Kaggle access/terms (report once if unavailable).

### Needs Pratik / team
- [ ] Complete GitHub App repository selection; approve private driftguard-ai-dev creation + push + PRs.
- [ ] Confirm division, team number, 3 members, guide, allotment + other 2 ranked choices.
- [ ] Approve contracts v0.3.1 + primary metric + protocol parameters (delta/floor, D, H, C, min recall, max FA/month) once dataset known.
- [ ] Mahindra yes/no.

### Sprint 2 (after Sprint 1 re-review passes)
- Integrate baseline model with API, synthetic replay end-to-end, output-threshold monitoring baseline, deterministic window closure, persistence/restart, duplicate/malformed tests. (Engineering parts need Ember authorization or ML Lead covers locally.)

### Sprint 3 (after Week 3 dataset + Week 4 baseline gate)
- KS/PSI/MMD detectors, frozen reference profiles, calibration, CBPE performance estimation (validated vs hand-calculated examples), delayed-label simulation, statistical/performance/combined policies, degradation events, experiment recording, ablation.

### Sprint 4 / Weeks 10–12
- Streamlit dashboard, Docker Compose, deployment docs, fresh-clone test, Week 11 frozen test evaluation (test untouched until then), report 25–40 pp, A1 poster, 8-min demo + fallback video, viva prep, AI tooling disclosure, contribution matrix.

## Rules that never change
- No fabricated results/commits/contributions; synthetic = labelled smoke only.
- Test split untouched until Week 11; thresholds validation-only; ≥3 seeds.
- Weekly deliverable Sunday 18:00; ≥10/12 signed logs; every member commits + reviewed PR.
- No official repo SU-AIDS-TY-MP-2026-<DIV>-<TEAM>-driftguard-ai until DIV/TEAM/allotment confirmed.
