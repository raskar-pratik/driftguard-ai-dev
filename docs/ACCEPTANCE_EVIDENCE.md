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


## 27 December 2026 — direct verification update (supersedes prior status)

- Scientific source revision **cd3198e359f8039fded1f0a96b79f29ce319d3bf** (PR #3). ChatGPT reproduced and corrected the missing-week continuity defect; protocol bumped to rc-v2-proposed; historical outputs retained. Hosted [correction workflow](https://github.com/raskar-pratik/driftguard-ai-dev/actions/runs/52053651021) passed **51 tests** (1 warning), Ruff, three seeds × four synthetic scenarios, guarded dashboard and Docker health. Published only after successful checks. Real validation from rc-v1 is not interchangeable with rc-v2. No sealed-test data was read.
- [Isolated runtime audit](https://github.com/raskar-pratik/driftguard-ai-dev/actions/runs/52053293439) PASS: exact 42caeb8 API source, no Streamlit/Pillow or LightGBM/pipeline installed, pinned current pip, strict scan of every installed Python package, authenticated non-root read-only Docker API and synthetic network probes. This is an isolated demonstration build, not a clean audit or deployable certification of the full research environment. API source unchanged in cd3198e.
- [Endurance and recovery](https://github.com/raskar-pratik/driftguard-ai-dev/actions/runs/52037046921) PASS on 42caeb8: 4,002 records persisted through restart; zero load errors, peak 897.7 req/s (8 concurrent workers), p95 18.69 ms at that tier. Synthetic service only.
- Full research dependency audit remains blocked by Pillow CVE-2026-137940 and LightGBM CVE-2026-92786; do not waive or suppress findings. No public live deployment.
- Guarded real-data dashboard and all-seed freeze: pending licensed training CSV on the original participant account; the actual rc-v2 real aggregate has not been generated in this environment. Historical committed aggregates are not the new validation run. No second competition entry or unlicensed mirror.
- Academic export: pre-final 28-page A4 report and A1 poster prepared. Official identifiers, signatures, signed logs, strict real evidence and official Week 11 results remain pending.
- Review: ChatGPT's direct technical review is not an independent Ember approval. No external agent contacted during this update. No production-scale or university certification claimed; retain main unchanged until genuine gates pass.
