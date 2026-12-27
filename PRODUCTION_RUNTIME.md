# Production engineering: isolated telemetry candidate

**Scope**: authenticated, bounded score telemetry and provisional label-free signals,
not fraud decisions, not a production-certified system. This is separate from the
research model, Streamlit dashboard and alert-policy evaluation. The running service
never imports LightGBM, Pillow, Streamlit, NumPy, pandas, or the research pipeline.
No client-supplied model, image, raw features, identity, or label is accepted.
A trusted external predictor supplies its already-calibrated probability, model
version and calibration version. The operator must establish calibration suitability.
No event precision or actual accuracy can be inferred from these signals.

The research lock/audit continues unchanged. Known reported findings are Pillow
13.0.0 (CVE-2026-137940), LightGBM 4.7.0 (CVE-2026-92786). Excluding them from
this distinct runtime does not fix or clear the research environment.

## Private staging
Configure a private policy JSON, following the example in the command below.
Use an approved frozen policy for external monitoring; the following *synthetic*
values are for smoke testing only. Use a different database/volume per policy.

```sh
umask 077
mkdir -p /tmp/dg-runtime-private
python - <<'PY'
import json,secrets
from pathlib import Path
d=Path('/tmp/dg-runtime-private')
(d/'api-key').write_text(secrets.token_hex(32))
(d/'policy.json').write_text(json.dumps({
  'schema_version':'runtime-v1','scope':'synthetic_smoke','model_version':'fixture-v1',
  'calibration_version':'cal-v1','threshold':0.5,'reference_mean':0.2,
  'accuracy_floor':0.8,'mean_delta':0.2,'window_seconds':60,'min_n':2,'max_records':10000
}))
PY
export DG_POLICY_FILE=/tmp/dg-runtime-private/policy.json
export DG_KEY_FILE=/tmp/dg-runtime-private/api-key
# The runtime UID 10001 must have read access to these protected files.
# Arrange access via your platform's approved secret-mount mechanism; never commit them.
docker compose -f compose.runtime.yml up --build -d --wait
python runtime_probe.py
docker compose -f compose.runtime.yml restart monitoring
curl --fail http://127.0.0.1:8080/ready
```

Credential is mandatory, passed via mounted file, and checked in constant time.
The service binds loopback on the host; only /health and /ready are anonymously
available. Use a separately authenticated TLS gateway with request/time/rate
limits and monitoring before any organizational deployment. No public deployment
is authorized by this runbook.

Database stores UUID and idempotency digest plus aggregate counters, not raw
feature/label or individual probability records. Accepted events are append-only,
aggregates are provisional, with no watermark/final window semantics. An explicit
record quota stops ingestion rather than silently deleting evidence. Monitor
disk capacity, database integrity and quota. SQLite serializes writers; scale out
only after designing shared durable storage and load testing the actual workload.
Use SQLite's online backup API and verify restored counts, policy hash, and
idempotency before replacing data; retain encrypted backups per approved retention.
Do not use docker compose down -v to shut down a real dataset.

## Release gates
- Fresh hosted test and Docker runtime audit must pass.
- Full upstream research audit stays visible; never suppress CVEs.
- Verify representative external predictor integration, version, calibration and
  authorized data processing before real-use rollout.
- Verify TLS, identity/permissions, key rotation, operational monitoring, OS image
  scanning, supply-chain provenance, disaster recovery and workload capacity in
  the actual deployment environment with authorized independent assessment.
- Keep Week 11 test sealed. This code does not access training/test data.

No certification, financial decision authorization, SLA, or real-data deployment
is claimed by the synthetic network and unit probes.
