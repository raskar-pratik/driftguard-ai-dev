# Demonstration rehearsal & viva (draft)

8-minute script: 0:00-2:00 explain problem, dataset and chronological evaluation. Explain the 35.7% historical validation AP decline and why amount-only drift statistics cannot establish alert performance. 2:00-6:00 show `/health`, `/v1/experiments/summary`, dashboard's scope badge, generated calibration, scenario windows, actual/estimated accuracy, policy alert/event counts and selected episode outcome. Generate a synthetic-safe smoke output in advance; replay authorized real validation only where the dataset is present. 6:00-8:00 show headline validation model table, actual generated policy comparison, failure case and constraints. Do not stage a false production alert or call synthetic evidence real. Record an 8-minute fallback video from the working application, not a mockup.

## Viva prompts and short answers
1. Why AUPRC? It describes positive-class ranking in imbalanced fraud classification; prevalence is the prior-only reference. It is not alert precision.
2. Why chronological split? Random split can leak future patterns. Frozen time boundaries and ID hashes are verified before loading features; test rows are skipped.
3. What is TransactionDT? Relative seconds, not an absolute calendar date.
4. Why separate calibration? The model is trained on train, calibration learns probability reliability on a separate partition; assessment follows the threshold-tuning window.
5. Why compare Brier? It measures squared probability error, not accuracy. Lower is better; compare with prior-only.
6. KS versus PSI? KS is a maximum CDF difference, PSI is binned distribution shift; population shifts may not degrade performance.
7. What is MMD? Sample kernel distribution discrepancy; a multivariate reference/current signal. Sample limit controls quadratic kernel cost.
8. What does CBPE estimate? Expected thresholded confusion/accuracy using calibrated probabilities; interval conditional on calibration and sampling assumptions.
9. Can CBPE catch all concept drift? No. Confidence may remain high while labels change, yielding confident-but-wrong estimates.
10. How are real and simulated shifts differentiated? Explicit scopes and scenario configurations, never mix illustrative scenarios with empirical replay.
11. How are alert outcomes measured? Deduplicate continuous firing, one-to-one events per policy, true before event, late after onset, false unmatched; counts plus denominators.
12. What is false alarm/month? False unmatched episodes divided by eligible monitoring duration, scaled to 30 days of relative time.
13. Why no alert is not a win? Precision undefined with zero alerts and recall zero if events exist. Report constraints and counts.
14. What is a limitation of AP decline? Prevalence changes impact AP and only amount KS/PSI was measured historically, so causes and all-detector failure cannot be inferred.
15. What distinguishes Level 3? Served working interface, monitoring, tests, documented failure modes and ablation, subject to academic approval.
16. What has AI contributed? Disclose Muse/ChatGPT generated code/review/test/doc drafts. Humans must explain and verify work and commit actual contributions.
17. Which metrics come from final test? None yet. Week 11 requires frozen protocol and authorized single evaluation.
