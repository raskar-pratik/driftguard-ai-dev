# Interface Contracts v0.3.1 (authoritative, single-sourced)
schema_version="0.3.1"; UUID ids; lowercase enums; probabilities float[0,1]; required non-null unless |null; error {"error":{"code":str,"message":str}}.
Time: UTC ISO-8601 separate from event_time_rel_s float (relative, never calendar). Immutable append-only; revisions supersede.
Thresholds validation-only frozen+config_hash; fit_split_id in {train,validation}.

## Schemas (one definition each)
PredictionIn: request_id str, entity_id str, event_time_rel_s float, feature_schema_version str, features dict[str,float] (NaN/Inf rejected)
PredictionOut: request_id, entity_id, model_version str, proba_positive float, predicted_label int, synthetic bool, calibration_method str|null, threshold float, latency_ms float|null, warnings list[str]
ModelMetadata: model_version, feature_schema_version, trained_split_id, calibration_method str|null
FeatureSchema: version, features list[{name str,kind str,nullable bool}], target str, leakage_excluded list[str]
ReferenceProfile: reference_profile_id, model_version, frozen_stats dict[str,{mean float,std float}], psi_bins list[float], mmd_bandwidth float
MonitoringWindow: window_id, start_rel_s float, end_rel_s float [start,end), n int, eligible bool (n>=min_n), rows list[dict]
DriftResult: detector str, statistic float, threshold float, fired bool, window_id str
PerformanceEstimate: estimator str, estimated_metric float, ci_low float|null, ci_high float|null, provenance str
LabelSnapshot: event_id, coverage float, labels_mature bool, snapshot_time_rel_s float (append-only)
AlertEpisode: policy_episode_id, policy_id str, alert_time_rel_s float, matched_event_id str|null, pending_event_id str|null, outcome enum{true_alert,late_detection,false_alarm,pending_labels}, lead_time_s float|null, detection_latency_s float|null, severity enum{low,medium,high}, status enum{open,closed}, evidence dict, dedup_key str, created_at_utc str
AlertFiring: alert_firing_id, policy_episode_id, incident_group_id str (display-only)
DegradationEvent: event_id, start_rel_s float, labels_mature bool, window_ids list[str], baseline_metric float, delta float, status enum{pending,mature,closed}
ExperimentRecord: experiment_id, protocol_id, seed_set list[int] (>=3), config_hash str, metrics dict[str,float|null]
RevisionRow: supersedes_id str, revision int

## EvaluationProtocol (single record)
protocol_id, version, approved_by str, frozen_at_utc str, matching_algorithm_version str, horizon_s float, late_horizon_s float, delta float, floor float, D int, coverage_C float, baseline str, metric_direction enum{higher_better,lower_better}, min_recall float, max_false_alarms_per_month float, month_convention str, eligibility str (eligible windows only, min_n), config_hash str. No scoring without protocol_id.

## Matching (five steps, boundaries)
True [start-horizon,start); late [start,start+late]; pending plausible [start-horizon,start+late].
Order: 1 true mature, 2 pending plausible-true, 3 pending plausible-late, 4 late mature, 5 false alarm. One-to-one per policy, deterministic earliest; pending contention: earliest alert_time then policy_episode_id claims pending event; freed mature match re-offered true-before-late; matching_algorithm_version=v2. Pending excluded from denominators (alert_precision_from_outcomes). Missed=no true alert (early-recall). Zero alerts precision undefined; zero events recall undefined.

## Waivers (owner ML_LEAD unless noted)
9 duration filtering Sprint2; 10 manifest scope Sprint2; 11 API envelope Sprint2; 12 metrics residue Sprint2; 13 feature-schema enforcement Sprint2; 14 fixture reuse Sprint2. Each: rationale specific item non-blocking foundation, expiry as stated.
1 per-event maturity (global now) expiry Sprint3; 2 window UUID/status Sprint2; 3 split duplicates Sprint2; 4 API auth/payload-hash Sprint2; 5 lockfile Sprint2; 6 CI owner Pratik, Workflows permission; 7 E2E state-dependence, app-factory Sprint2; 8 monitoring summary non-scoring synthetic only.

Sprint2 re-waivers owner ML_LEAD expiry Sprint3 rationale foundation-only: window UUID, split duplicates, auth/payload-hash, lockfile, duration, manifest, envelope, metrics, feature-schema, fixture, detector guards, CBPE CI, policy hysteresis.

Update 2026-12-25: per-item waiver rationale now in docs/WAIVERS.md. Resolved: payload-hash idempotency (409 on changed payload, legacy DB migration), E2E global-app migration (isolated create_app DBs), SQLite lifespan close, error envelope on prediction/ready/summary. Auth remains waived (local synthetic only).
