# DriftGuard AI — acceptance evidence register

Date: 2026-12-27 IST. MP-12.1, handbook section 4.12, p. 35. Provisional release branch, not a production certification or university acceptance certificate.

## Verified implementation evidence

- Source revision cfea8af: strict dashboard evidence verifier and three-seed freeze helper. Integration run [52014784955](https://github.com/raskar-pratik/driftguard-ai-dev/actions/runs/52014784955) passed 46 tests (one warning), full Ruff lint, and synthetic-only dashboard verification. No real data or model artifacts were used in hosted CI. The preceding lint failure was corrected before promotion.
- Previous revision 2bf321b: ordinary [CI and Docker](https://github.com/raskar-pratik/driftguard-ai-dev/actions/runs/52009540518) passed. [Release evidence](https://github.com/raskar-pratik/driftguard-ai-dev/actions/runs/52009540471) verified authenticated loopback network and the historical validation dashboard; dependency audit failed. A fresh workflow run is required for this documentation revision.
- Historical reported IEEE-CIS validation: 88,581 observations; expanded LightGBM AUPRC 0.4678–0.4688 across seeds 42/43/44. These historical records are not the latest guarded aggregate or final test results.

## Open acceptance gates

| Gate | Evidence still required |
| --- | --- |
| Latest real-data dashboard | Private guarded aggregate generated from matching runner, frozen manifest and protocol; verify all three seeds and four scenarios, full policy tables and scope labels. |
| Dependency security | Automated audit runs on pinned dependencies. Pillow 13.0.0 CVE-2026-137940 and LightGBM 4.7.0 CVE-2026-92786 remain open; no advisory suppression. The attempted Pillow 13.1.0 install was unavailable in the hosted package registry. Keep local/authenticated demo mode, no untrusted uploads or native models. |
| Independent approval | Actual Ember review of exact release revision and private validation evidence. No self-approval. |
| Academic report/poster | Pre-final report and A1 poster are drafted; regenerate from the guarded aggregate and append genuine official metadata, signatures and Week 11 results only when available. |
| Production scale | No certification claimed. A representative deployment, measured capacity/SLO, resilience and security acceptance by an authorized reviewer are required. Local synthetic load measurements are not an SLA. |
| Week 11 | Sealed. Reproduce all frozen model artifacts from permitted validation data, receive actual guide protocol/official calendar approval, then perform one evaluation with a retained receipt. |

## Muse / ML lead action (private licensed workspace)

Use the existing licensed Kaggle training file (no competition test file or sealed chronological test features or labels). Reuse a hash-matching aggregate or regenerate a new immutable output by the guarded release CLI. From the repository root:

    PYTHONPATH=src python scripts/verify_real_dashboard.py --aggregate experiments/generated/release.json --output reports/private/dashboard_verification.json
    PYTHONPATH=src python scripts/freeze_week11_models.py --aggregate experiments/generated/release.json

A freeze receipt is evidence of validation reproduction, not authorization for final test. If scientific outputs or versions differ, stop and preserve both records; do not silently change thresholds. Share only approved, privacy-safe aggregate summaries/hashes and review results. Never commit raw dataset, model directory, raw predictions, or private artifacts. Check docs/WEEK11_FINAL_GATE.md before final evaluation. The proposed accuracy-based CBPE protocol does not establish detection of AUPRC degradation; review minority-class/cost-aware suitability and genuine constraints before approval. Do not claim Level 3 acceptance from a synthetic smoke or historical dashboard.

## Decision

Keep main unchanged until the latest real evidence, independent review and academic gates pass. No fabricated test, signature, certification, or approval.
