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

## Additional schemas
- ModelMetadata: model_version(str), feature_schema_version(str), trained_split_id(str), calibration_method(str|null)
- FeatureSchema: version(str), features[{name,kind,nullable}], target(str), leakage_excluded[str]
- ReferenceProfile: reference_profile_id, model_version, frozen statistics per feature, psi_bins, mmd_bandwidth
- DriftResult: detector(str), statistic(float), threshold(float), fired(bool), window_id
- PerformanceEstimate: estimator(str), estimated_metric(float), ci_low/high(float|null), provenance
- LabelSnapshot: event_id, coverage(float), labels_mature(bool), snapshot_time_rel_s (append-only)
- AlertFiring: alert_firing_id, policy_episode_id, incident_group_id(display-only)
- ExperimentRecord: experiment_id, protocol_id, seed_set[int] (>=3), config_hash, metrics (undefined=null+reason)
- RevisionRow: supersedes_id, revision(int)
Protocol record fields: protocol_id, version, baseline, metric_direction, boundaries [start,end) inclusive start, eligibility, config_hash.
Pending ordering five steps: (1) true mature, (2) pending plausible-true, (3) pending plausible-late, (4) late mature, (5) false alarm; one-to-one pending assignment with pending_event_id.
Waivers add: window duration filtering, split manifest hash scope, API version/output/envelope, metrics residue, feature-schema enforcement, fixture ID reuse — deferred Sprint 2/3 with rationale: non-blocking for Sprint 1 foundation, tracked in DONE_AND_NOT_DONE.md.
PredictionOut extra: calibration_method(str|null), threshold(float), latency_ms(float|null), warnings[str].
AlertEpisode extra: policy_id, severity, status, evidence, dedup_key, created_at_utc.
DegradationEvent extra: window_ids, baseline_metric, delta, status.
Waivers itemised: each deferred item rationale=non-blocking Sprint1, expiry=Sprint2/3 gate, tracked DONE_AND_NOT_DONE.md. E2E state-dependence waived until app-factory refactor Sprint2.

## Types/nullability (all schemas)
Required fields non-null unless marked |null. IDs str UUID. Times float rel_s / str UTC. Probabilities float [0,1]. Counts int>=0.
Horizon inclusivity: true window [start-horizon, start), late window [start, start+late_horizon], pending plausible range [start-horizon, start+late_horizon].
Single EvaluationProtocol record (authoritative, supersedes earlier duplicates): protocol_id, version, horizon_s, late_horizon_s, delta, floor, D, coverage_C, baseline, metric_direction, min_recall, max_false_alarms_per_month, month_convention, eligibility, config_hash.
Per-item waivers: (1) per-event maturity — global now, expiry Sprint3; (2) window UUID/status — Sprint2; (3) split duplicates — Sprint2; (4) API auth/payload-hash — Sprint2; (5) lockfile — Sprint2; (6) CI — repo-owner Workflows permission; (7) E2E state — app-factory Sprint2. Each rationale: non-blocking Sprint1 foundation.
