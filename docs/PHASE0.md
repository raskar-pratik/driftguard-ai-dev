# Phase 0 — Handbook Compliance and Project Initialization
Date: 2026-12-24. Status: IN PROGRESS (blocked on team/allotment info).

## Verified handbook facts
- MP-12.1, §4.12, printed p.35, L2–L3, formal title as in prompt — confirmed verbatim in PDF.
- Problem: distinguish harmless input shift from performance-degrading shift; compare KS/PSI/MMD vs confidence-based label-free performance estimation; metrics = alert precision, lead time, false alarms/month.
- Datasets named: WILDS, IEEE-CIS fraud over time, air-quality/demand spanning disruption.
- Stack named: Python, Evidently or NannyML, river, scikit-learn, MLflow, Grafana, Docker.
- Assessment, 12-week plan, repo layout/rules, report/demo: as in prompt §12–13, verified §§1.4, 2.2, 3.1–3.5. No material conflict found between prompt and handbook.
- Minor prompt additions beyond handbook (not conflicts): FastAPI/Streamlit/SQLite/PSI-threshold baseline — handbook allows equivalent substitutions with reason in synopsis (Part IV intro).
- Standing baselines (§5.2): majority-class, logistic regression, gradient boosting default; monitoring: no-alert/threshold, statistical drift, performance-estimation, combined.

## Environment inspected (this workspace, not team laptops)
- Linux x86_64, Python 3.12.3, 4 vCPU, ~7.8 GiB RAM, 147G free disk, no GPU confirmed.
- GitHub OAuth connected as raskar-pratik (2026-12-24); repository selection/access NOT yet verified — select repos via install link sent in chat.
- No existing driftguard repository found under raskar-pratik; no local driftguard folder before Phase 0.

## Preliminary architecture
Ingestion → validation → features → model (logreg → LightGBM) → FastAPI serve → temporal windows → KS/PSI/MMD + calibrated confidence performance estimation → alert policy (statistical / performance / combined) → SQLite records → Streamlit dashboard. MLflow registry, Docker Compose, pytest, GitHub Actions. CPU-first.

## Dataset feasibility (preliminary, unverified access)
1. IEEE-CIS Fraud (Kaggle): ~590k labelled train rows, TransactionDT is relative seconds (not calendar), isFraud ~3.5%. Needs Kaggle account + competition rules acceptance; redistribution restricted — do not commit data. Feasible on CPU with feature subset. FIRST CHOICE subject to access+guide approval.
2. WILDS: several benchmarks large / image-heavy; tabular options limited; download/licence per benchmark. Fallback only if a tabular temporal split fits.
3. Air quality/demand (e.g. OpenAQ / UCI): open licences, real timestamps, but classification label must be constructed (e.g. exceedance) — weaker ground truth for performance estimation.
Decision rule: secure by Week 3; if IEEE-CIS access fails, substitute comparable timestamped classification set and document.

## Scope / non-goals
In: one dataset, one model family comparison, 3 statistical detectors + threshold baseline, calibrated confidence estimation, 3 alert policies, controlled shift scenarios (labelled simulated where injected), dashboard/API, Docker, tests.
Out: real banking data/decisions, autonomous retraining, multi-model fleet, Kubernetes, mandatory LLM.

## 12-week plan
As prompt §12, aligned to handbook §2.2 deliverables and Sunday 18:00 pushes. Week 4 baseline gate is hard.

## Critical risks / approvals needed
- Allotment not confirmed; 2-team cap; team size/division/guide unknown → repo name cannot be created correctly yet.
- IEEE-CIS access/licence; class imbalance → AUPRC primary; confidence estimation fails under concept drift (must report).
- Alert-event definition must be pre-registered before test evaluation; thresholds tuned on validation only.
- Every member must commit + reviewed PR; AI use logged; viva explainability.

## Proposed repository structure
As prompt §10, name `SU-AIDS-TY-MP-2026-<DIV>-<TEAM>-driftguard-ai` once DIV/TEAM confirmed.
