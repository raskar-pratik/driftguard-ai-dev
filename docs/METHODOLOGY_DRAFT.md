# Experimental Methodology — DRAFT (Phase 0, ML_LEAD)
Dataset candidate IEEE-CIS (access/licence/guide approval pending). TransactionDT = relative seconds.
Splits: chronological train/validation/test by event_time_rel_s, boundaries recorded before target-aware EDA; test untouched until Week 11; preprocessing/calibration/thresholds fitted on train/validation only; duplicate/entity leakage audit.
Baselines: majority, logistic regression, LightGBM default; monitoring: threshold, statistical (KS/PSI/MMD), performance-estimation (CBPE primary, ATC comparator), combined if justified.
Calibration: held-out calibration partition (Platt/isotonic compared on validation), Brier + ECE.
Scenarios: stable, harmless covariate shift, prevalence shift, missingness shift, performance-degrading shift, simulated concept shift (labelled simulated), delayed labels (simulated schedules labelled).
Metrics: see INTERFACE_CONTRACTS v0.3 metric families. Primary alert-episode precision w/ recall + false-alarms/month constraints. >=3 seeds.
Failure case required: confident-but-wrong under concept drift — CBPE expected to fail; report, do not hide.
