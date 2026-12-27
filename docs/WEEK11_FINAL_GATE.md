# Week 11 final evaluation — prepared, NOT executed

Handbook §2.4: the held-out split is touched once, in Week 11. Do not
interpret a development sprint number as the academic calendar. The current
training CSV remains private; the last 88,581 rows are still sealed.

Before official Week 11:
- Review the exact validation aggregate, same-source three seeds, protocol,
  metric/cost suitability, model comparison, alert matching and report.
- Obtain the guide's actual approval, decide the actual Week 11 start/end
  with a timezone, and preserve the approval reference. The script cannot
  authenticate a human signature. No placeholders are approvals.
- Freeze the approved protocol and validation-only selection. Ensure the
  private frozen model directories `models/local/week11/42`, `43`, `44`
  have native LightGBM model.txt and metadata.json from matching source,
  manifest, config and seed. The existing release CLI saves the first
  seed only. Reproduce every recorded seed privately (no test features or
  labels) with the helper below. It requires exact recorded dependency
  versions, refuses output outside Git-ignored models/local, and verifies
  all scientific outputs against the prior validation record (excluding
  runtime measurements only). Do not treat a partial directory as frozen;
  only use a complete freeze receipt. The receipt does not confer approval.
- Freeze the exact evaluator and artifact SHA256 values. No early EDA,
  threshold adjustment, model fitting, or calibration on final partition.

Pre-final preparation, with the authorized private validation aggregate:

```sh
PYTHONPATH=src python scripts/freeze_week11_models.py \
  --aggregate experiments/generated/release.json
```

Private, genuine approval JSON keys (do not commit):
`academic_week=11`, `approved_by`, `approval_reference`, `approved_at`,
`week11_start`, `week11_end` (all ISO-8601 with timezone), `manifest_hash`,
`validation_sha256`, `release_source_sha256`, `evaluator_sha256`,
`protocol_hash`, `model_metadata_sha256` (map seed strings to hashes).
This binds the approved protocol separately from its historical proposed status.

In the actual academic Week 11, from repository root:

```sh
PYTHONPATH=src python -m driftguard.pipeline.week11 \
  --approval reports/private/week11-approval.json \
  --aggregate experiments/generated/release.json \
  --models-root models/local/week11
```

The default operation checks artifacts only; it never opens the CSV. If all
checks pass, the exact same command with `--execute` runs the one-shot evaluation
against the frozen split, with frozen models/calibration/thresholds and policy
protocol. It recreates the deterministic monitoring reference from train only.
The output includes model metrics and a training-prior baseline, natural
replay and clearly labelled controlled simulations, and policy outcomes per
seed. There is no test-time fitting or threshold selection. The final report
must keep prediction, estimation and policy metrics distinct.

A private exclusive execution receipt is created before the first CSV read.
An interrupted run deliberately retains the receipt — do not delete it or
automatically retry. A human guide must determine the proper academic handling
of a failed run; single-machine filesystem safeguards do not enforce custody
across arbitrary copies. The current implementation is tested with fixtures
only, not a real sealed dataset. The academic final evaluation is pending.

Scientific acceptance gate: the current release protocol uses accuracy for
CBPE and degradation events, a weak proxy for imbalanced fraud. Report exact
validation recall/AUPRC/calibration, investigate a cost-aware criterion and
obtain explicit approval before freezing. Do not claim that accuracy-based
CBPE detects AUPRC degradation. Existing controlled simulations and natural
replay must be separately labelled. 
