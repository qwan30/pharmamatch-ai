# WP12 Handoff: Observability, Hardened Images, Backup/DR, Security, and Release Gates


> Evidence note: Missing historical run artifacts are marked explicitly below. Historical measurements are not re-certified by the current audit.

Branch: `feat/full-release-wp03-wp12` (WP12 additions in working tree past `4465bbd`)
Runbooks: [docs/runbooks/](../runbooks/01-worker-crash-restart.md) (`01` through `07`)

## Delivered Scope
- **Observability Stack & Telemetry (`infra/observability/`, `services/core/internal/platform/telemetry/`, `services/ai/pharmamatch/observability.py`):**
  - OpenTelemetry Collector with privacy/redaction transforms, Prometheus scrape + alert rules (`alerts/rules.yaml`), Tempo tracing, Alertmanager -> `operator-log`, and 6 provisioned Grafana dashboards (`dashboards/*.json`).
  - Core `/metrics` listener on `keycloak:9191` (`PM_METRICS_TENANTS` per-org FORCE RLS snapshots) and non-blocking async OTLP exporters tolerant to collector outages.
- **Container Hardening & Infrastructure (`infra/docker/`, `infra/k8s/`, `infra/terraform/`, `.github/workflows/`):**
  - 10 non-root multi-stage runtime Dockerfiles (`web` UID/GID `1000:1000`, 9 backend/worker services `65534:65534`), Kustomize base + `staging` / `production-demo` overlays (`kubectl kustomize` clean), Terraform GCP/GKE definitions (`tf-init` verified), and fail-closed CI/release gates (`preflight.py`, `release_gate.py`, `verify_plan_and_cicd.py`).
- **Backup, Disaster Recovery & Smoke (`scripts/backup/run.py`, `scripts/restore/drill.py`, `scripts/smoke/run.py`):**
  - PostgreSQL + MinIO checksummed capture and isolated Compose restore drill verifying schema/RLS, zero stock discrepancy, Qdrant per-tenant index rebuild, and broker job redrive (`AT-37`).
- **Operations Documentation (`docs/runbooks/01..07`, root `README.md`):**
  - Complete 7 operational runbooks covering worker crashes, provider rate limits/outages, stale/corrupt indexes, DB/Redis outages, suspected unsafe auto-match, suspected exposure, and backup/restore (`AT-37`).

## Measured Verification Evidence
- Post-Pagination Same-Revision Suites (same-rev-quality.log (artifact unavailable in the current checkout), same-rev-integration.log (artifact unavailable in the current checkout), same-rev-security.log (artifact unavailable in the current checkout), same-rev-faults.log (artifact unavailable in the current checkout), same-rev-data.log (artifact unavailable in the current checkout)): All passed exit `0` (`94` AI, `105` Web, `12` contract, Go `-race`, `9` security + `12` subtests, `3` faults, `226` data tests).
- Catalog Index Resync & Smoke (after-review.json (artifact unavailable in the current checkout), same-rev-smoke.json (artifact unavailable in the current checkout)): Tenant A rebuilt to `gen-128` (`538/538` SKUs `ACTIVE`, `stale: false`), Tenant B `gen-26` (`25/25` `ACTIVE`, `stale: false`), `54` dead-letter jobs preserved cleanly with stage/code counts, and `same-rev-smoke.json` all `true`.
- All 10 Release Images (release-images-latest/summary.json (artifact unavailable in the current checkout)): Built from `infra/docker/*.Dockerfile` on current workspace (`52s`) and verified non-root (`1000:1000` / `65534:65534`).
- Observability (obs-snapshot-tests.log (artifact unavailable in the current checkout), obs-snapshot.json (artifact unavailable in the current checkout)): `10/10` unit tests PASS; `9/9` Prometheus targets `up`; `6` dashboards / `37` panel queries checked; `trace_redaction`, `readiness`, and `application_metrics` `passed`; Core/AI `/health/ready` returned HTTP `200` while observability stack stopped. Honestly records `5` `panels_without_series` (`Copilot p95 time to first token`, `Retrieval p95 duration`, `Policy safety regression · 1 means unsafe`, `Firing alerts`, `Failed trace exports per minute`).
- Backup/Restore Drill (`AT-37`, 1add9554c2884607a800da7883c10c32.json (artifact unavailable in the current checkout), 103178eb40194ef3b038e27ea4969c72.json (artifact unavailable in the current checkout)): Both drills passed (`70` `forced_rls` tables, `unsafe_roles: 0`, `unbalanced_stock: 0`, `redriven_jobs: 2`, `objects_verified: 1145` / `1364`, `pending: []`).
- Security & CI Gates (osv-latest.log (artifact unavailable in the current checkout), plan-latest.log (artifact unavailable in the current checkout), preflight-live.err (artifact unavailable in the current checkout)): `osv-scanner` `0` CVEs across 5 lockfiles (`873` packages); `gitleaks` dir checks `exit=0` across all 20 tracked source dirs; `verify_plan_and_cicd.py` `7/7` PASS (`original-inputs.sha256` `4/4` intact); `release_gate.py self-test` `14/14` PASS; `preflight.py --strict-release` fails closed ONLY on missing `AT-38` / `full_ready=false` / `has_eval_full=false`.
- Independent review artifact is unavailable in the current checkout, so no current PASS claim is made. See [OPEN_BLOCKERS.md](../../artifacts/productionization/OPEN_BLOCKERS.md).

## Pending External Gates
- `AT-38` real-provider / human-labeled frozen evaluation + `full_ready: true` promotion.
- External Langfuse trace ingest verification, manual WCAG 2.2 AA audit, hosted GitHub Actions `ci-verdict` on pushed SHA, and authorized cloud GCP/GKE deployment.
