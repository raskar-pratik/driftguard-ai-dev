# DriftGuard AI — Waiver Register

Updated 2026-12-26 (Sprint 3 detector-guard slice). Owner ML_LEAD unless noted.
A waiver means the item is consciously deferred, not forgotten: each row states
why it does not block the current scope, what would make it blocking, and when
it expires. Synthetic-fixture scope only — no empirical claims rest on these.

| # | Item | Status | Why non-blocking now | Becomes blocking when | Expiry |
|---|------|--------|----------------------|-----------------------|--------|
| 1 | Per-event label maturity (global maturity time) | Open | Matching logic is validated on synthetic events with a single maturity horizon; no real label-delay distribution exists yet | Real dataset with per-event label arrival is used for scoring | Sprint 3 empirical gate |
| 2 | Window UUID / status fields | Open | Windows are deterministic tumbling slices recomputed from rows; identity is positional in tests | Windows are persisted or referenced across restarts | Sprint 3 |
| 3 | Split duplicate-entity handling | Open | Synthetic fixture has unique entities per row; purge/embargo already guards time leakage | Real data may repeat entities across splits | Week 3 dataset gate |
| 4a | API payload-hash idempotency | **Resolved 2026-12-25** | — | — | — |
| 4b | API authentication | Open | Local synthetic demo only; no network exposure, no real data | Any shared/hosted deployment | Before deployment |
| 5 | Reproducible lockfile from pyproject | Open | requirements.lock.txt pins resolved versions used in tests | Fresh-clone / CI reproducibility is graded | Sprint 4 fresh-clone test |
| 6 | CI workflow file on GitHub | Open, owner Pratik | Local Ruff + pytest run clean; GitHub App lacks Workflows permission | Actions CI is required as evidence | When owner adds `.github/workflows/ci.yml` |
| 7 | E2E state-dependence / global app | **Resolved 2026-12-25** | Tests now use `create_app(tmp_path)` with isolated DBs and exact counts | — | — |
| 8 | Monitoring summary non-scoring | Open | Summary is a labelled synthetic smoke signal, never an evaluation metric | It is presented as a result | Never for scoring; label stays |
| 9 | Duration filtering in matching | Open | Monitored-duration union is tested; filtering variants await protocol parameters | Evaluation protocol is frozen | Protocol freeze |
| 10 | Split manifest scope | Open | Manifest records n and split boundaries for synthetic runs | Real dataset provenance must be auditable | Week 3 dataset gate |
| 11 | API error envelope | **Resolved 2026-12-25** for prediction/ready/summary paths | — | — | — |
| 12 | Metrics residue (extra metrics) | Open | Primary metrics (AUPRC, Brier, P/R, F1, calibration, alert precision) are implemented and tested | Protocol requires a metric not yet implemented | Protocol freeze |
| 13 | Feature-schema enforcement at API | Open | API validates the synthetic `x1` feature and rejects non-finite values | Real feature schema is frozen | Week 4 baseline gate |
| 14 | Fixture reuse across tests | Open | Fixtures are seeded and labelled synthetic; no result depends on them | Any empirical claim | Never for empirical use |
| 15 | Detector input guards | **Resolved 2026-12-26** | KS/PSI/MMD/CBPE reject empty, non-finite, non-1D and out-of-range inputs; constant-reference PSI handled | — | — |
| 16 | CBPE confidence interval | **Resolved 2026-12-26** | Normal-approx 95% CI for estimated accuracy, hand-checked; captures sampling uncertainty, not miscalibration | — | — |
| 17 | Alert-policy hysteresis | Open | Stateless policies validated; hysteresis needs episode persistence design | Policies run over persisted episodes | Sprint 3 |

## Resolved in this slice (2026-12-25)

- Payload-hash idempotency: same `request_id` with a different payload now
  returns 409 `idempotency_conflict`; Sprint 2 databases migrate in place
  (legacy rows keep the entity check).
- SQLite lifecycle: the app closes its database on shutdown via lifespan;
  `/ready`, predictions and summary return 503 once closed.
- E2E isolation: no test uses the module-global app; replay asserts exactly
  20 predictions in its own temporary database.
- Error envelope: invalid features now return the contract
  `{"error": {"code", "message"}}` shape instead of a bare string.
