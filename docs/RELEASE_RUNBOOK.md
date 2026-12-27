# Release runbook and acceptance evidence

Base snapshot: 86c2f08. This implementation replaces the unsafe import-time legacy advanced/real/replay runners with a single explicit, immutable, pre-Week-11 command. The 38-feature list is the recorded TransactionAmt, addr, dist, four numeric card columns, C1-C14 and D1-D15 cohort. Actual model training/calibration is executed by the guarded runner. Source files and all original historical experiments are retained; legacy entry points delegate to the safe CLI.

## Muse execution (no human coding)
1. Fetch review branch and run `make setup; make lint; make test`. Record environment and exact commit; do not invent CI result.
2. `make train MODE=synthetic OUTPUT=experiments/generated/smoke.json` then `make eval OUTPUT=experiments/generated/smoke.json`.
3. On the environment with authorized IEEE-CIS data, run `make data MODE=real` then `make train MODE=real OUTPUT=experiments/generated/release.json`. If an output exists, use a new path and configure `DRIFTGUARD_AGGREGATE_FILE`. Do not delete the old record. No final test mode exists. Guide protocol approval remains a human gate; the bundled defaults are explicitly proposed.
4. Run `docker compose up --build -d --wait`, verify `/health`, `/ready`, `/v1/experiments/summary`, `/_stcore/health`; view dashboard in browser. Keep local-only ports. Report exact-host CI and container evidence. Export only safe aggregate records after verifying Kaggle terms and guide permission, never rows or weights.
5. Ember independently reviews the code, protocol and generated output. Record exact commit and observed evidence in PR. No self-approval. PR #1's earlier checks must not be described as latest revision checks; consolidate/supersede only after review.

## Evaluation limitations
- Proposed event metric is thresholded accuracy (CBPE's matching estimate); accuracy can obscure minority class degradation, so report AP/F1 alongside it and limit scientific claims. Estimate intervals cover conditional sampling uncertainty, not calibration failure. Report all undefined/zero-event cases. One-to-one episode matching counts true (before event) separately from late. Continuous firing is one episode. Simulated delay uses a fixed 7-day schedule; offline cutoff matures all evaluated labels. No claim of real-world label delay measurements or live production guarantees.
- First chronological validation window tunes prediction threshold; subsequent windows assess policies. Detector/alert thresholds are fixed proposed parameters, not externally approved or selected on final test. No further tuning on assessment output. Natural and controlled perturbation outcomes are distinct. Confidence/label changes may be undetectable by label-free methods.
- Feature distribution comparison uses bounded deterministic sampled reference/current points; MMD is a biased RBF sample statistic, not a formal hypothesis test. PSI bins cover out-of-range values and missingness is measured separately. No multiple-testing significance claim is made.
- The source file is hashed and membership validated; trusted local file must be kept immutable while running. Dataset ID is TransactionID, not a persistent customer ID. Entity identity leakage beyond available IDs must be acknowledged.
- API defaults to a synthetic fixture. Optional private native model export (`--model-dir models/local/release`) enables actual configured-model inference with schema and hash checks; real-data export must be generated in authorized environment. Dashboard is aggregate integration; no claim that local services are production-secure or that human academic gates have passed.

## Final checklist
- [ ] Exact latest-host CI + Docker pass (not old PR #1 evidence).
- [ ] Authorized real-data generated aggregate, reproduced by independent reviewer; protocol approval recorded.
- [ ] Natural and simulated results separated, policy comparison/ablation generated from records.
- [ ] Dashboard verified with real generated aggregate.
- [ ] Week 11 frozen test authorized and executed once under guide rules (not implemented here).
- [ ] Actual signed weekly logs, student contributions, official repository naming, report, poster, 8-minute live demo and fallback recording.
