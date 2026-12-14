# PharmaMatch AI

Synthetic B2B pharmaceutical procurement workspace implementing multi-tenant isolation, catalog and identifier management, quarantined document ingestion, OCR and structured extraction, hybrid lexical/vector matching with 11 deterministic identity gates, human-in-the-loop review, split sourcing, SoD approvals, simulated supplier dispatch, receiving, lot/expiry inventory ledgers, three-way invoice reconciliation, and a bounded LangGraph procurement Copilot.

## Non-Negotiable Architecture & Safety Boundaries

- **Authoritative Write Boundary:** Go Core (`services/core`) owns all business writes, RBAC, append-only audit logs, transactional outbox dispatch, and integer VND money math. Web and Python services have zero direct business DB access.
- **Tenant Isolation:** PostgreSQL 16 `FORCE ROW LEVEL SECURITY` across all tenant-scoped tables via `*db.TenantTx` with `SET LOCAL ROLE pharmamatch_app`, composite tenant foreign keys, and `0` `BYPASSRLS` application roles.
- **Deterministic Identity Safety:** Hybrid semantic/lexical candidates never auto-match unless explicitly calibrated and enabled (`MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false` by default). All 11 identity gates (`G01`–`G11`) enforce dosage/strength/form/route/release/pack/manufacturer safety rules in both Go and Python.
- **Human-Confirmed Simulation Only:** Synthetic data only. Dispatch uses `SimulationSupplierAdapter` (`SIM-PO-*`); invoice acceptance records zero real payments; Copilot mutations require an explicit user-confirmed `ActionProposal` with expiry, version precondition, and server re-validation.

## Repository Layout

- `services/core/`: Go transactional API server, outbox dispatcher/reconciler, receiving/inventory/invoicing, Copilot tool gateway, and sqlc queries.
- `services/ai/` runs FastAPI, Celery scan, extraction, matching and indexing tasks, and a bounded LangGraph Copilot. The [model manifest](services/ai/model-manifest.json) lists the stub adapters. An image with no trusted OCR text requires review. Local tests make no claim about trained model accuracy.
- `apps/web/`: Next.js BuyOps App Router BFF + UI keeping OIDC tokens strictly server-side.
- `contracts/`: Authoritative OpenAPI 3.1 contracts (`core.yaml`, `internal.yaml`, `ai.yaml`), JSON schemas, event schemas, `G01`–`G11` parity vectors, and generated Go/Python/TypeScript clients.
- `db/migrations/` contains schema migrations through `0013`, including the tenant audit timeline index.
- `infra/`: Hardened 10-service release Dockerfiles (`infra/docker/`), Kustomize overlays (`infra/k8s/`), OpenTelemetry/Prometheus/Grafana observability (`infra/observability/`), and Terraform modules (`infra/terraform/`).
- `evaluation/` & `datasets/` & `data/`: M09 evaluation runner, statistical release gates (`scripts/ci/release_gate.py`), synthetic dataset generators, and dbt/Airflow warehouse pipeline.
- `docs/`: [Specification](docs/spec%20(5).md), [Design System](docs/design%20(2).md), [ADRs](docs/adr/), [Operational Runbooks](docs/runbooks/), [Release Checklist](docs/release-checklist.md), and [Planning Suite](docs/plan/README.md).

## Quickstart & Verification

Use Docker Compose v2, Go 1.27.5, Python 3.12, uv, Node 22.14 or newer, Corepack and Make. Bootstrap installs the pinned pnpm dependencies and Chromium. Use [the local demonstration guide](docs/demo/README.md) for service addresses, synthetic roles, data provenance and evidence.

```mermaid
flowchart LR
  Browser --> Web[Next.js BFF]
  Web --> Identity[Keycloak]
  Web --> Core[Go Core]
  Core --> PG[(PostgreSQL with RLS)]
  Core --> Objects[MinIO]
  Dispatcher[Go dispatcher] --> PG
  Dispatcher --> AI[FastAPI]
  AI --> Broker[Redis broker]
  Broker --> Workers[Celery]
  Workers --> Core
  Workers --> Qdrant
  Core --> AI
```

```bash
make bootstrap
make up
make migrate
make seed
make health
```

Run verification suites against the healthy local synthetic stack (`MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`):

```bash
make lint
make test
make test-contract
make test-integration
make test-security
make test-faults
make test-e2e
make smoke
make dp-lint dp-test
python scripts/ci/verify_plan_and_cicd.py
```

Stop the local stack when finished:

```bash
make down
```
