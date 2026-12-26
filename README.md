# DriftGuard AI
**MP-12.1 — Alert-Precision Evaluation of Drift Detection with Label-Free Performance Estimation.** Sanjivani University, TY B.Tech AI & DS. Provisional development repository; official team metadata/guide signatures are not fabricated.

The system studies whether performance-aware monitoring can suppress harmless drift alarms without missing harmful model degradation. IEEE-CIS is a chronological, imbalanced fraud-classification case study. TransactionDT is relative seconds, not a calendar timestamp.

## Evidence available before final test

| Reported validation model | AP / AUPRC | AUROC | Brier |
|---|---:|---:|---:|
| Train prior | 0.0343 | 0.500 | 0.0332 |
| Logistic (9 features) | 0.0907 | 0.6736 | 0.2130 |
| LightGBM (9 features) | 0.1479 | 0.7725 | 0.1413 |
| LightGBM (38 features) | 0.4684 | 0.8869 | 0.0805 |
| Expanded isotonic (reported) | not compared here | — | 0.0237 |
| Expanded Platt (reported) | 0.4678 (one seed) | — | 0.0246 |

These are historical committed aggregate results, not newly reproduced by the guarded release runner. The 5-week historical replay AP falls from 0.5960 to 0.3832; TransactionAmt KS/PSI statistics remain small. This does **not** establish that all detectors miss the decline. The six historical simulated scenario summaries are illustrative only, not an actual episode-level evaluation. The new runner writes separately scoped, reproducible aggregates; no real-data rerun is claimed until its output exists.

## Reproduce the release

Python 3.12. Linux/macOS or Windows WSL for Make targets. Install the pinned dependencies in a clean virtual environment. Test partition access is not available through the runner.

```sh
make setup
make test
make lint
make train MODE=synthetic OUTPUT=experiments/generated/smoke.json
make eval OUTPUT=experiments/generated/smoke.json
```

`synthetic` is generated-data smoke evidence only. CI runs it with three explicit seeds, without any IEEE-CIS data. For an authorized, already downloaded IEEE-CIS `train_transaction.csv` at `data/raw/`:

```sh
make data MODE=real
make train MODE=real OUTPUT=experiments/generated/release.json
make eval OUTPUT=experiments/generated/release.json
```

The loader verifies SHA256 and frozen split-v2 membership with ID/time metadata only, then skips sealed rows before parsing features or labels. It checks every partition count and ID hash. `configs/release.yaml` uses the JSON-compatible YAML subset; the protocol is proposed, not fabricated guide approval. The first validation window tunes prediction threshold, subsequent windows assess policies. Calibration is fit only on the calibration partition. The runner reports proposed-protocol accuracy-based CBPE alongside AP/F1/prevalence, actual same-metric accuracy, seed variance, policy counts and false alarms per equivalent 30-day month. Label delay is simulated; natural and perturbed streams are explicitly distinguished. It refuses to overwrite output records. No dataset, model weights, or row-level predictions are uploaded.

```sh
mkdir -p experiments/generated models/local
docker compose up --build -d --wait
# Dashboard http://127.0.0.1:8501 ; API http://127.0.0.1:8000/docs
# Stop: docker compose down
```

The API serves historical aggregate files under explicit evidence scopes and the optional local generated aggregate at `experiments/generated/release.json` (mount is read-only). By default the prediction endpoint remains a labelled synthetic demo. To serve the actual local trained classifier, run the release CLI with `--model-dir models/local/release` and set `DRIFTGUARD_MODEL_DIR=/model-store/release` before Docker Compose up (for local uvicorn use an absolute local model path). Files are ignored by Git; native LightGBM model hash and exact 38-feature schema are verified on load, and selected calibration and threshold are applied. Synthetic exports stay labelled synthetic. Only trusted locally generated artifacts should be loaded. For a local non-Docker run use `make serve` and `.venv/bin/streamlit run dashboard/app.py` in a separate shell. Do not expose the app publicly without authentication and security review.

## Remaining acceptance gates

Authorized real-data rerun of new code, review of proposed evaluation protocol and CBPE limitations, independent exact-commit review, hosted CI/Docker result, official Week 11 test gate and academic deliverables with genuine human signatures. The expanded model's existing scores and historical replay are prior reported evidence; never replace the untouched final test with validation results. See `docs/RELEASE_RUNBOOK.md` and `reports/ACADEMIC_DRAFT.md`.
