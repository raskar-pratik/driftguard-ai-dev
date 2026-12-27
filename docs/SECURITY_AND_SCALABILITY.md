# Security and scalability boundary

This release is a **local academic / portfolio demonstration**, not an approved
fraud-production service. The default Compose bindings are loopback-only.
Do not expose Streamlit, Swagger, or the API directly to the internet.

Controls: non-root container; read-only artifact mounts; no raw Kaggle data or
model weights under Git; native model file hash check; strict bounded request
schema and 64 KiB streaming body limit; sanitized validation errors;
no-store/nosniff response headers; optional constant-time bearer verification
for all /v1 routes; SQLite parameterized queries, WAL and five-second busy
timeout; single-process idempotency; SQL aggregation avoids an unbounded
Python list; separate real/synthetic counts and no mixed-scope alert.
Uvicorn's concurrency limit (32) is overload protection, not a throughput SLA.

Set a locally generated random 32+ ASCII character secret in
`DRIFTGUARD_API_KEY` before starting both services if authentication is
needed. The dashboard forwards this server-side to the API. **This does not
authenticate dashboard visitors.** Do not put credentials in Git, screenshots,
reports, or examples. Health/readiness remain unauthenticated and reveal only
status. Keep model and aggregate files trusted and local: a hash proves
consistency, not artifact authorship. Historical aggregates are public
research summaries; all newly generated data-derived artifacts remain local
until explicitly reviewed for allowed publication.

The architecture intentionally uses a single Uvicorn worker and a local SQLite
database. WAL supports read/write coordination, but not a distributed writer
or horizontally scaled deployment. The database grows with predictions;
production requires retention, access controls, migrations, backup/restore,
durability testing, privacy review, TLS plus authentication at the reverse
proxy for dashboard and API, a secrets manager, audited authorization, and
a multi-worker database/queue architecture. Test and benchmark the intended
hardware with representative traffic before stating a capacity or SLA.
No CVE-free, penetration-test, or production-readiness claim is made.

## Executed local evidence (26 December 2026)

This environment used Linux CPython 3.12.16, FastAPI 0.141.1, Starlette 1.6.0,
Pydantic 2.13.4 and HTTPX 0.28.1, rather than the exact GitHub CI lock.
Three targeted security regression functions passed using TestClient.
The following synthetic in-process probe persisted every request.
These results measure local HTTPX/ASGI/SQLite request overhead, not a
network, Docker, real LightGBM, or distributed production benchmark.

| Concurrent clients | Requests | Persisted | Errors | Requests/s | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 200 | 200 | 0 | 322.4 | 2.65 | 6.10 |
| 4 | 200 | 200 | 0 | 250.1 | 13.68 | 28.86 |
| 8 | 200 | 200 | 0 | 264.6 | 28.46 | 58.11 |

Reproduce from repository root with `PYTHONPATH=src python scripts/local_load_probe.py`;
PowerShell: set `$env:PYTHONPATH="src"` first. Treat these numbers as
a single run, not a guaranteed capacity. The increasing tail latency and
single-worker SQLite design are reasons **not** to claim production scale.
