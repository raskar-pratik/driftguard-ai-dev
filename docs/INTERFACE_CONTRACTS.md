# Interface Contracts v0.3.1 (authoritative, consolidated)
Supersedes all earlier drafts. No superseded fields remain.

## Global rules
schema_version="0.3.1"; UUID ids; lowercase enums; probabilities in [0,1]; explicit nullability; error envelope {"error":{"code":str,"message":str}}.
Time: system UTC ISO-8601 separate from dataset event_time_rel_s (relative seconds, never calendar).
Domain-neutral: entity_id, proba_positive, positive_label_name. Immutable append-only records; revisions supersede, never mutate.
Thresholds validation-only, frozen with version + config_hash. fit_split_id leakage guard (train/validation only).

## Schemas
- PredictionIn: schema_version, request_id, entity_id, event_time_rel_s, feature_schema_version, features{str:float} (NaN/Inf rejected)
- PredictionOut: schema_version, request_id, entity_id, model_version, proba_positive, predicted_label, synthetic(bool)
- MonitoringWindow: window_id, start_rel_s, end_rel_s [start,end), n, eligible (n>=min_n), rows
- AlertEpisode (per policy): policy_episode_id, alert_time_rel_s, matched_event_id|null, outcome in {true_alert,late_detection,false_alarm,pending_labels}, lead_time_s|null, detection_latency_s|null
- DegradationEvent: event_id, start_rel_s, labels_mature(bool)
- EvaluationProtocol (immutable, required before scoring): horizon_s, late_horizon_s, delta/floor, D, coverage C, min_recall, max_false_alarms_per_month, month convention

## Matching semantics
Deterministic greedy earliest-eligible, true-before-late priority, one-to-one per policy.
Pending: episode whose only plausible match is a pending (immature-label) event => pending_labels, excluded from precision denominators (enforced by alert_precision excluding pending outcomes). Late detections separate, not true. Missed = events with no true alert (early-recall definition).
Zero alerts => precision undefined (not 1.0); zero events => recall undefined; never-alert cannot win.

## Waivers/deferrals (P1)
Deferred to Sprint 2/3: per-event maturity time (global used now), window UUID/status, split equal-timestamp/duplicate-entity checks, API payload-hash/auth, monitoring-summary alert semantics = non-scoring synthetic convenience only, lockfile reproducibility, CI (Workflows permission blocker, repo-owner authorization).
