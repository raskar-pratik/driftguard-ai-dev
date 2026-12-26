# Final release verification — pre-final, 27 December 2026 IST

## Verified local loopback HTTP result

A real Uvicorn process on Linux was exercised with synthetic fixtures only.
Bearer auth, security headers, 64 KiB limit, malformed JSON and wrong schema
rejection, idempotency and exact persistence all passed. This is not a
production-scale benchmark. The local environment differs from the locked CI
dependencies. Docker and dependency scanning must be verified at the exact
latest commit.

| Concurrent clients | Requests | Errors | Requests/s | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---:|
| 1 | 250 | 0 | 220.49 | 3.48 | 9.2 |
| 4 | 250 | 0 | 239.11 | 13.63 | 36.44 |
| 8 | 250 | 0 | 366.65 | 14.43 | 47.95 |
| 16 | 250 | 0 | 235.24 | 56.9 | 134.21 |


1001 unique synthetic predictions persisted (1000 load requests plus the
idempotency probe). No real customer transactions or official test data used.

## Cross-review findings (not independent sign-off on author-owned code)

- Release protocol is still proposed: accuracy-based CBPE is not an estimator
  of AUPRC. On imbalanced fraud, validate cost-aware degradation and document
  sensitivity; do not advertise a performance-policy winner from the
  earlier illustrative policy fixture.
- The current real training CLI saves only the first model seed. The final gate
  requires exact frozen native models and calibration for all three seeds.
- The real validation aggregate has not been available in this workspace.
  Historical public summaries are not evidence that the current dashboard
  rendered the private release artifact. Run the real verifier with the
  private artifact, verify the aggregate/source/manifest hashes.
- The public repo is provisional; confidential identifiers, raw data,
  credentials and private models must not be published. Independent review
  and academic guide acceptance remain separate from automated tests.
- SQLite single worker, optional bearer, loopback-only deployment and
  unauthenticated dashboard visits limit production use. Production
  certification requires defined SLOs, topology, representative workload,
  security assessment, recovery and privacy controls. No certification claimed.

## Week 11 and academic pack

The Week 11 gate has five passing fixture tests (approval incomplete, dates
early/late, artifact tampering, synthetic validation aggregate rejected, valid
fixture preflight without opening a CSV). Actual test remains untouched.
See WEEK11_FINAL_GATE.md. The academic pack remains a pre-final version until
real aggregate/dashboard verification, signed logs, and official final test.
