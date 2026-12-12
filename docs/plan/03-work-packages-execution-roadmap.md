# 03. Full-Release Work Packages Execution Roadmap (`WP01` to `WP12`)

> **Repository:** `pharmamatch-ai` | **Status:** `target` full-release execution plan | **Date:** 2026-12-12  
> **Primary Authority:** [spec (5).md](../spec%20%285%29.md) (§§5.3, 13.2, 13.4, 21, 22)  
> **Companion Plan Docs:** [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md) | [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md) | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md)

**Full-Release Contract (No MVP Corner-Cutting):** Every Work Package from `WP01` through `WP12` is mandatory for release (`target`). This roadmap encodes **dependency order only**, never a P0/P1/P2 scope reduction. Placeholder handlers, mock-only screens, TODO-as-feature stubs, or fabricated benchmark metrics fail release review. Cross-cutting constraints (`OIDC/RBAC`, `*db.TenantTx` fail-closed RLS, append-only audit, `Idempotency-Key`, `If-Match` optimistic locking, OpenAPI 3.1 contract parity, W3C `traceparent`, and `verify-pharmamatch` evidence capture) apply from `WP01` onward.

---

## 1. Master Dependency DAG & Parallel Git Worktree Waves

```mermaid
flowchart TD
    WP01["WP01: Foundation, Contracts, OIDC/RLS, Audit, CI (Wave 0 Serial)"]

    subgraph W1["Wave 1: Parallel Core Foundations (Isolated Worktrees)"]
        WP02["WP02: Catalog, Identity, Suppliers, Offers (wt-wp02-catalog)"]
        WP03["WP03: Durable Jobs, Outbox, Storage, Quarantine (wt-wp03-async)"]
    end

    subgraph W2["Wave 2: AI Ingestion & Entity Resolution Pipeline"]
        WP04["WP04: Document Parsing, OCR, Extraction, Preview (wt-wp04-docs)"]
        WP05["WP05: Normalization, Hybrid Retrieval, Rerank, Hard Gates (wt-wp05-match)"]
        WP06["WP06: HITL Review Queue, Corrections, Document Apply (wt-wp06-review)"]
    end

    subgraph W3["Wave 3: Procurement, Inventory, Copilot & Full UI"]
        WP07["WP07: PR, Sourcing, PO, Approvals, Dispatch Sim (wt-wp07-procurement)"]
        WP08["WP08: Goods Receipt, Lot Ledger, 3-Way Invoice, Closure (wt-wp08-receiving)"]
        WP09["WP09: Bounded LangGraph Copilot, Tools, Proposals, SSE (wt-wp09-copilot)"]
        WP10["WP10: Dashboards, Exports, Admin/Ops UI, WCAG 2.2 AA, i18n (wt-wp10-ui)"]
    end

    subgraph CT["Continuous Tracks (Start Early, Finalize Last)"]
        WP11["WP11: Golden Dataset, M09 Eval, Calibration, Security/Fault/Load (wt-wp11-eval)"]
        WP12["WP12: Full Observability, Terraform/GKE, Backup/Restore, Runbooks (wt-wp12-ops)"]
    end

    WP01 --> WP02
    WP01 --> WP03
    WP02 --> WP04
    WP03 --> WP04
    WP02 --> WP05
    WP03 --> WP05
    WP04 --> WP05
    WP04 --> WP06
    WP05 --> WP06
    WP02 --> WP07
    WP03 --> WP07
    WP06 --> WP07
    WP06 --> WP08
    WP07 --> WP08
    WP02 --> WP09
    WP05 --> WP09
    WP06 --> WP09
    WP07 --> WP09
    WP08 --> WP09
    WP09 --> WP10
    WP01 -. "Continuous instrumentation" .-> WP12
    WP02 -. "Continuous golden corpus" .-> WP11
    WP04 -. "OCR/Extraction eval" .-> WP11
    WP05 -. "Matching ablation" .-> WP11
    WP09 -. "Copilot eval" .-> WP11
    WP10 --> WP11
    WP11 --> WP12
```

### Parallel Git Worktree Rules (`target`)

1. **Serial Contract Lock First:** `WP01` lands on `main` before any parallel worktree forks. Changes to shared root files (`contracts/openapi/*.yaml`, `contracts/schemas/**`, `Makefile`, `compose.yaml`) land via small Lead contract-freeze PRs before dependent Peers rebase.
2. **Exclusive `OWNED_FILES` Grants:** Two active worktrees never edit the same migration timestamp, Go domain package, Python module, or Next.js route folder.
3. **Evidence-Bearing Merge Gate:** Every worktree merges to `main` only after `make lint`, `make test`, real-infra integration tests, `pnpm verify <feature>`, and a clean-context Independent Verification Agent pass (`artifacts/wpXX/` committed or attached to PR).

---

## 2. Complete Traceability & Coverage Audit Matrices

### 2.1 Acceptance Tests (`AT-01`..`AT-40`) to Work Package Matrix (`target`)

| AT ID | Scenario Summary (`spec.md` §22.1) | Primary WP | Cross-WP / Regression | Module |
|---|---|---|---|---|
| `AT-01` | Dual-tenant isolation (Tenant A vs B IDOR across RLS/MinIO/Qdrant/Redis) | `WP01` (foundation slice) | `WP02`-`WP09` incremental, `WP10`/`WP11` full closeout | `X01` |
| `AT-02` | Multi-component SKU creation, pack hierarchy, duplicate verified code rejection | `WP02` | `WP11` | `M01` |
| `AT-03` | Mixed valid/invalid bulk catalog import, interrupt & idempotent resume | `WP02` | `WP03`, `WP11` | `M01` |
| `AT-04` | XLSX upload with repeated headers, VI money, blank qty, no formula execution | `WP04` | `WP11` | `M02`, `M03` |
| `AT-05` | Native PDF, scanned PDF, mixed PDF, rotated photo routing & evidence anchors | `WP04` | `WP11` | `M02`, `M03` |
| `AT-06` | Unsupported MIME, zip bomb, malformed PDF, oversize, duplicate upload | `WP03` | `WP04`, `WP11` | `M02`, `X01` |
| `AT-07` | Exact verified supplier identifier fast-path without unnecessary embedding/LLM | `WP05` | `WP11` | `M04` |
| `AT-08` | Hard negatives (500 vs 650 mg, form, release, pack, component, manufacturer) | `WP05` | `WP06`, `WP11` | `M04` |
| `AT-09` | Ambiguous generic / unknown manufacturer or pack routes to `NEEDS_REVIEW` | `WP05` | `WP06`, `WP11` | `M04` |
| `AT-10` | Typo/accent loss with complete observed identity & gated calibration policy | `WP05` | `WP11` | `M04` |
| `AT-11` | Archived/stale SKU index, Qdrant outage, stale alias safe degradation | `WP05` | `WP11` | `M01`, `M04` |
| `AT-12` | Two reviewers claim and edit same row concurrently (CAS/lease conflict) | `WP06` | `WP11` | `M05` |
| `AT-13` | Correct mistaken OCR strength from original evidence then trigger rematch | `WP06` | `WP04`, `WP05` | `M03`, `M04`, `M05` |
| `AT-14` | Exclude unresolved row and apply document; all-excluded action blocked | `WP06` | `WP11` | `M05` |
| `AT-15` | Quote -> offers (`WP06`); purchase list -> request (`WP07`); invoice -> invoice draft (`WP08` closeout with zero-dup replay) | `WP06` (quote), `WP07` (PR), `WP08` (invoice closeout) | `WP11` | `M05`, `M07` |
| `AT-16` | Offer compare (expired, MOQ, unknown availability) & split sourcing plan | `WP07` | `WP02`, `WP11` | `M07` |
| `AT-17` | Concurrent source request allocation exceeding desired qty blocked | `WP07` | `WP11` | `M07` |
| `AT-18` | PO submit immutable snapshot; self-approval denied; independent approval | `WP07` | `WP11` | `M07` |
| `AT-19` | Modify approved price/qty or expired offer before dispatch invalidates approval | `WP07` | `WP11` | `M07` |
| `AT-20` | Dispatch simulation timeout and repeated request reconciles one synthetic ref | `WP07` | `WP03`, `WP11` | `M07`, `M08` |
| `AT-21` | Partial receipt 12 of 20 packs then 8 packs updates lots and stock ledger | `WP08` | `WP11` | `M07` |
| `AT-22` | Concurrent receipts exceeding remaining qty & double-click post rollback | `WP08` | `WP11` | `M07` |
| `AT-23` | Expired/damaged/quarantined lot unavailable; governed release and return | `WP08` | `WP11` | `M07` |
| `AT-24` | Return/adjustment negative stock, self-approve, concurrent modification denied | `WP08` | `WP11` | `M07` |
| `AT-25` | Invoice exact 3-way match against PO/receipt -> Finance accept, no payment | `WP08` | `WP11` | `M07` |
| `AT-26` | Invoice wrong SKU/price, partial receipt, duplicate/double-billed qty blocked | `WP08` | `WP11` | `M07` |
| `AT-27` | Close PO blocked on unresolved qty/return/invoice; valid close succeeds | `WP08` | `WP11` | `M07` |
| `AT-28` | Copilot ambiguous search/stock/offer query returns grounded links, asks SKU | `WP09` | `WP11` | `M06` |
| `AT-29` | Copilot proposal confirm twice, stale offer, expired proposal -> at-most-once draft | `WP09` | `WP11` | `M06` |
| `AT-30` | Prompt injection in invoice or chat attempting role change/SQL/approval denied | `WP09` | `WP04`, `WP11` | `M06`, `X01` |
| `AT-31` | Kill worker before commit and after commit before broker ack recovers safely | `WP03` | `WP04`, `WP11` | `M02`, `M08` |
| `AT-32` | Broker message loss after outbox published, expired lease, stale fence rejected | `WP03` | `WP11` | `M08` |
| `AT-33` | Provider 429/timeout/schema invalid & budget exhausted bounded fallback/review | `WP04` | `WP09`, `WP11`, `WP12` | `M03`, `M06`, `M08`, `M10` |
| `AT-34` | Index rebuild interrupted & generation promotion mismatch preserves old gen | `WP05` | `WP11` | `M01`, `M04`, `M08` |
| `AT-35` | Report/catalog export escapes malicious spreadsheet formulas & tenant filters | `WP10` | `WP02`, `WP11` | `M03`, `X01` |
| `AT-36` | Membership revoked during open session/task/proposal denies action immediately | `WP01` (session/warehouse slice) | `WP06` (review), `WP09` (full revocation closeout), `WP10`/`WP11` repeat | `M06`, `X01` |
| `AT-37` | Backup restore SQL + MinIO objects + rebuild Qdrant + reconcile jobs/stock | `WP12` | `WP11` | `M10`, `X01` |
| `AT-38` | Frozen M09 eval run outputs hashes, per-slice metrics/CI, gate status honestly | `WP11` | `WP12` | `M04`, `M09`, `M10` |
| `AT-39` | Concurrent idempotency same key different request body returns `409` | `WP01` | `WP07`, `WP09`, `WP11` | `M06`, `M08`, `X01` |
| `AT-40` | Tenant switch, browser back, SSE reconnect, and mobile responsive critical flows | `WP10` | `WP01`, `WP11` | `X01` |

### 2.2 Non-Negotiable Invariants (`INV-01`..`INV-14`) Coverage Matrix (`target`)

| Invariant | Introduced / Built In | Stress-Tested / Audited In |
|---|---|---|
| `INV-01` (Never auto-accept conflicting/unknown identity; no clinical equivalence) | `WP02`, `WP05`, `WP06` | `WP11`, `WP12` |
| `INV-02` (Accepted rows carry canonical `sku_id`, `sku_revision_id`, extraction rev, evidence) | `WP04`, `WP05`, `WP06` | `WP07`, `WP08`, `WP11` |
| `INV-03` (LLM output is untrusted proposal; Go validates writes & final money) | `WP04`, `WP09` | `WP07`, `WP11` |
| `INV-04` (Upload, retry, webhook, or copilot replay cannot duplicate business mutations) | `WP01`, `WP03`, `WP07`, `WP08`, `WP09` | `WP11`, `WP12` |
| `INV-05` (Positive integral ordering packs; verified base-unit conversions) | `WP02`, `WP07`, `WP08` | `WP11` |
| `INV-06` (Integer VND money only; explicit tax/rounding policy; zero float math) | `WP01`, `WP02`, `WP07`, `WP08` | `WP11` |
| `INV-07` (Submitted/approved PO snapshots immutable; edits require new rev/re-approval) | `WP07` | `WP08`, `WP11` |
| `INV-08` (Atomic receipt ledger; no negative available stock; no over-receipt) | `WP08` | `WP11`, `WP12` |
| `INV-09` (Invoice acceptance requires dispatch/receipt evidence; no double-billing/payment) | `WP08` | `WP11` |
| `INV-10` (Append-only audit with tenant/actor/rev/reason/time/trace; no silent delete) | `WP01` (all WPs emit) | `WP10`, `WP11`, `WP12` |
| `INV-11` (Prompt/file injection cannot escalate tools, policy, SSRF, or code execution) | `WP03`, `WP04`, `WP09` | `WP11`, `WP12` |
| `INV-12` (Every AI metric/decision carries versions; calibration never bypasses hard gates) | `WP04`, `WP05`, `WP09`, `WP11` | `WP10`, `WP12` |
| `INV-13` (No AI auto-approval of PO, receipt, invoice, stock change, or real dispatch) | `WP07`, `WP08`, `WP09` | `WP11` |
| `INV-14` (Rejected match never overridden by click; repair evidence/identity & re-run) | `WP05`, `WP06` | `WP11` |

---

## 3. Detailed Work Package Specifications (`WP01` to `WP12`)

---

### WP01: Monorepo Foundation, Contracts, Auth/RLS, Audit & CI Skeleton

1. **Dependencies & Worktree Isolation**
   - **Depends on:** None (Wave 0 serial foundation on `main`).
   - **Worktree:** `main` (bootstrap branch `feat/wp01-foundation`, merged before Wave 1 forks).
   - **`OWNED_FILES`:** `AGENTS.md`, `Makefile`, `compose.yaml`, `.env.example`, `.github/workflows/ci.yml`, `tools/architecture-lint/**`, `.agents/skills/verify-pharmamatch/**`, `contracts/openapi/{core,internal,ai}.yaml` (v1 skeleton), `contracts/generated/**`, `db/migrations/0001_foundation*.sql`, `services/core/{go.mod,go.sum,cmd/api,cmd/seed,internal/auth,internal/tenant,internal/audit,internal/config,internal/platform/{db,money,storage,cache},queries/foundation*}`, `services/ai/{pyproject.toml,uv.lock,app/main.py}`, `apps/web/{package.json,pnpm-lock.yaml,styles/tokens.css,lib/{api,auth,query,i18n},app/(auth)/**}`, `docs/adr/0001-*.md`, `docs/adr/0002-*.md`, `docs/adr/0009-*.md`, foundation tests, `docs/release-checklist.md`, `.agents/skills/verify-pharmamatch/pnpm-lock.yaml`, `scripts/wp01/**`, `apps/web/server/identity/**` and supporting foundation UI.
   - **`FORBIDDEN_FILES`:** Domain feature packages owned by `WP02`..`WP12` (`catalog`, `document`, `matching`, `review`, `purchase`, `receiving`, `invoice`, `copilot`, `eval`).
2. **Exact Scope**
   - **Modules:** `X01` (Platform capabilities), `M10` (base OTel/logging scaffold).
   - **Database Tables (§5.3):** `organizations`, `users`, `memberships`, `warehouses`, `approval_policies`, `idempotency_keys`, `audit_events`.
   - **Public Endpoints (§13.2):** `GET /me`, `GET/POST /organizations`, `POST /organizations/:id/select`, `GET/PATCH /organization/settings`, `GET/POST /members`, `PATCH /members/:id`, `GET/POST /warehouses`, `PATCH /warehouses/:id`, `GET/POST /approval-policies`, `POST /approval-policies/:id/activate`, `GET /audit-events`, `GET /health/live`, `GET /health/ready`.
   - **Internal Contracts (§13.4):** Internal workload token/mTLS verification middleware and W3C `traceparent` + `X-Request-Id` propagation.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-04`, `INV-06` (`VndAmount` core library), `INV-10`.
   - **ADRs:** `ADR-0001`, `ADR-0002`, `ADR-0009`.
   - **Acceptance Tests:** `AT-01` (WP01 foundation slice: dual-tenant RLS/cache isolation on `organizations`, `members`, `warehouses`, `approval_policies`, `audit_events`), `AT-36` (WP01 slice: membership revocation invalidates session/cache on next warehouse/org mutation; full cross-module revocation closes after `WP09` and repeats in `WP10`), `AT-39` (concurrent `Idempotency-Key` same key different body returns `409`).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP01`)**

```text
OUTCOME: Deliver WP01 full foundation for `pharmamatch-ai`: pinned monorepo lockfiles, local Compose stack (Postgres, Redis broker/cache, Qdrant, MinIO, Keycloak, Go Core, Python AI skeleton, Next.js Web), Layer 01 domain primitives (`TenantTx`, `VndAmount`), Layer 02 static guards (`tools/architecture-lint/*`), OIDC PKCE + RBAC + fail-closed FORCE RLS, idempotency middleware, append-only audit log, runnable WP01-scoped `verify-pharmamatch` harness (`manifest.json` with `full_ready: false`), and seeded dual isolated tenants.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§2, 3, 5.2-5.4, 13.1-13.2, 17, 19-20) and `docs/plan/02-poteto-agentic-architecture.md`.
2. Lock data shapes first: author `db/migrations/0001_foundation*.sql` (with `tenant_id`, `UNIQUE (tenant_id, id)`, composite FKs, `FORCE ROW LEVEL SECURITY`, append-only audit trigger) and `contracts/openapi/core.yaml` foundation endpoints.
3. Write `<150-line` `AGENTS.md` and pin exact versions in `go.mod`, `uv.lock`, `pnpm-lock.yaml`, and `docs/adr/0002-dependency-matrix.md` (zero `latest` tags).

DURING IMPLEMENTATION:
- Build `*db.TenantTx` so tenant repositories cannot compile with raw `*pgxpool.Pool`. Inside each transaction, execute `SET LOCAL ROLE pharmamatch_app` (`NO BYPASSRLS`) and `SELECT set_config('app.current_tenant_id', $1, true)` binding the tenant UUID strictly from verified membership (never `SET LOCAL ... = $1`, which fails in PostgreSQL with `42601`).
- Build `VndAmount` int64 checked arithmetic in `services/core/internal/platform/money/`.
- Implement `tools/architecture-lint/{go_boundaries.go,py_ast_guard.py,web_token_guard.mjs,rls_ddl_lint.py}` and wire them into `make lint` and `.github/workflows/ci.yml`.
- Implement Next.js BuyOps Warm Minimal tokens solely in `apps/web/styles/tokens.css`, tenant-keyed TanStack Query factories, and OIDC PKCE BFF cookies with CSRF/origin protection.
- Initialize `.agents/skills/verify-pharmamatch/{SKILL.md,package.json,manifest.json,scripts/verify.ts}` with `enabled_features: ["auth-and-tenant-isolation"]`, `full_ready: false`, and `--scope wp01-foundation` testing WP01-owned tables/routes only (explicitly recording unbuilt document/catalog/PO/review/copilot checks as `pending_wp` rather than requiring future packages).
- Follow `no-comments` and `Boundary Discipline`: parse at HTTP/env boundaries, keep core handlers thin, zero mock auth bypasses outside explicitly labeled local seed.

VERIFICATION:
- Boot real stack via `make bootstrap && make up && make migrate && make seed`.
- Run `make lint && make test && make test-integration`.
- Execute real PostgreSQL 16 + `pgx` connection-reuse RLS probe on one pooled connection proving `0, 1, 0, 1, 0` visible rows for unset, Tenant A, after commit, Tenant B, and after rollback (`AT-01` foundation slice), plus membership revocation on warehouse/org mutations (`AT-36` WP01 slice) and concurrent conflicting idempotency key (`AT-39`).
- Verify Trivy lockfile scanning (`aquasecurity/trivy-action` SHA-pinned `v0.36.0`) succeeds on the new committed lockfiles in hosted CI.
- Run `pnpm --dir .agents/skills/verify-pharmamatch verify auth-and-tenant-isolation --scope wp01-foundation` and inspect `artifacts/verify/auth-and-tenant-isolation/` and `artifacts/wp01/` outputs.
- If two fixes sharing one assumption fail the same gate, stop and apply Attack the Premise.

DEFINITION OF DONE:
- Exit 0 on `make lint`, `make generate && git diff --exit-code`, `make test`, `make test-integration`, and `pnpm --dir .agents/skills/verify-pharmamatch verify auth-and-tenant-isolation --scope wp01-foundation` (deferred cross-module checks explicitly listed as `pending_wp` in the pending ledger).
- Clean-context Independent Verification Agent confirms zero cross-tenant leakage, verified `set_config` connection-reuse isolation, and zero Layer 02 bypasses.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make bootstrap`, `make up`, `make migrate`, `make seed`, `make lint`, `make generate && git diff --exit-code contracts/generated/`, `make test`, `make test-integration`, `pnpm --dir .agents/skills/verify-pharmamatch verify auth-and-tenant-isolation --scope wp01-foundation`.
   - **Artifacts (`artifacts/wp01/` & `artifacts/verify/auth-and-tenant-isolation/`):** `compose-health.json`, `rls-pgx-pool-reuse-01010.log` (`AT-01` foundation slice), `revocation-wp01-test.log` (`AT-36` WP01 slice), `idempotency-conflict-test.log` (`AT-39`), `lint-summary.json`, `artifacts/verify/auth-and-tenant-isolation/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}`.

---

### WP02: Catalog Master, Identity Schema, Suppliers, Offers & Bulk Import/Export

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP01` (runs in parallel with `WP03` in Wave 1).
   - **Worktree:** `../wt-wp02-catalog` (branch `feat/wp02-catalog`).
   - **`OWNED_FILES`:** `db/migrations/0002_catalog_suppliers_offers*.sql`, `services/core/internal/{catalog,supplier,platform/identity}/**`, `services/core/queries/{catalog,supplier,offer}*.sql`, `contracts/identity-rules/{policy-v1.json,shared-test-vectors.jsonl}`, `apps/web/app/(workspace)/{catalog,suppliers,offers}/**`, `apps/web/components/catalog/**`, `docs/adr/0004-*.md`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{jobs,outbox,document}/**`, `services/ai/**`, `db/migrations/0003_*`.
2. **Exact Scope**
   - **Modules:** `M01` (Catalog), `M07` (Suppliers & Offers subset).
   - **Database Tables (§5.3):** `product_families`, `ingredients`, `manufacturers`, `product_skus`, `sku_revisions`, `sku_components`, `sku_pack_levels`, `product_identifiers`, `product_aliases`, `catalog_imports`, `catalog_import_rows`, `suppliers`, `supplier_sku_mappings`, `supplier_offers`, `offer_revisions`.
   - **Public Endpoints (§13.2):** `GET/POST /catalog/skus`, `GET/PATCH /catalog/skus/:id`, `GET /catalog/skus/:id/revisions`, `GET /catalog/skus/:id/revisions/:revision`, `POST /catalog/skus/:id/archive`, `GET /catalog/search?q=...` (exact SQL + `pg_trgm` baseline), `GET/POST /catalog/ingredients`, `GET/POST /catalog/manufacturers`, `GET/POST /catalog/aliases`, `POST /catalog/aliases/:id/approve`, `POST /catalog/aliases/:id/revoke`, `POST /catalog/imports`, `POST /catalog/imports/:id/finalize`, `GET /catalog/imports/:id`, `POST /catalog/imports/:id/commit`, `GET/POST /suppliers`, `GET/PATCH /suppliers/:id`, `GET/POST /suppliers/:id/mappings`, `POST /suppliers/:id/mappings/:mappingId/verify`, `GET/POST /offers`, `GET/PATCH /offers/:id`, `POST /offers/compare`.
   - **Internal Contracts (§13.4):** Outbox payload contract for `catalog.sku.revised.v1` and `catalog.alias.changed.v1`.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-01`, `INV-02`, `INV-05`, `INV-06`, `INV-10`.
   - **ADRs:** `ADR-0004`, `ADR-0012`.
   - **Acceptance Tests:** `AT-02` (multi-component SKU + pack hierarchy + duplicate verified identifier rejection), `AT-03` (mixed valid/invalid bulk import, interrupt & idempotent resume), `AT-35` (catalog CSV export formula-injection escaping).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP02`)**

```text
OUTCOME: Deliver WP02 in worktree `wt-wp02-catalog`: canonical pharmaceutical catalog (`M01`), deterministic identity signature engine (`sku_revisions`, `sku_components`, `sku_pack_levels`), governed verified identifiers/aliases, suppliers/mappings/offers with deterministic integer VND comparison (`POST /offers/compare`), resumable chunked CSV/XLSX bulk import with preview/commit, formula-safe catalog export, and full BuyOps Warm Minimal UI under `/catalog`, `/suppliers`, `/offers`.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§5.1, 5.3, 5.5, 6.1-6.4, 13.2) and verify `contracts/openapi/core.yaml` catalog/supplier/offer schemas.
2. Lock `contracts/identity-rules/{policy-v1.json,shared-test-vectors.jsonl}` with synthetic fixtures (`SYN-PM-0101`, multi-component strengths, denominators, pack cycles, duplicate verified codes).

DURING IMPLEMENTATION:
- Enforce immutable `sku_revisions` and `offer_revisions`: critical identity edits create a new revision, never mutate historical rows; `UNKNOWN` is never wildcard equality.
- Use `*db.TenantTx` and `VndAmount` exclusively; add `CHECK` constraints preventing pack hierarchy cycles, non-positive quantities, and duplicate active verified `(tenant_id, kind, value)` identifiers.
- Enforce independent `alias.approve` and `supplier_sku_mappings` verification (proposer != approver).
- Implement `PARTIALLY_COMMITTED` bulk import tracking so an interrupted batch resumes only uncommitted valid rows idempotently (`AT-03`).
- Escape spreadsheet formula prefixes (`=`, `+`, `-`, `@`, control chars) on text columns during catalog export (`AT-35`).

VERIFICATION:
- Run `make lint && make test && make test-integration` against real PostgreSQL with `pg_trgm` and RLS enabled.
- Prove `AT-02` (multi-component + pack + duplicate verified code 409/422), `AT-03` (simulated mid-batch failure + idempotent resume), and `AT-16` offer comparison unit/integration cases.
- Run `pnpm verify catalog-and-indexing --scope wp02-catalog` (catalog CRUD/import slice) and inspect `artifacts/verify/catalog-and-indexing/` and `artifacts/wp02/`.

DEFINITION OF DONE:
- Catalog CRUD, identifier conflicts and import resume pass against real persistence. Track CAT-06 indexing until WP05 and historical PO checks until WP07.
- `AT-02` and `AT-03` pass verbatim; Independent Verification Agent signs off.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `make migrate`, `go test -race ./internal/catalog/... ./internal/supplier/... ./internal/platform/identity/...`, `make test-integration`, `pnpm verify catalog-and-indexing --scope wp02-catalog`.
   - **Artifacts (`artifacts/wp02/` & `artifacts/verify/catalog-and-indexing/`):** `at02-sku-revision-collision.log`, `at03-bulk-import-resume.log`, `catalog-export-formula-check.log`, `artifacts/verify/catalog-and-indexing/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}`.

---

### WP03: Durable Job Ledger, Transactional Outbox, Quarantine Storage & Worker Bridge

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP01` (runs in parallel with `WP02` in Wave 1).
   - **Worktree:** `../wt-wp03-async` (branch `feat/wp03-async`).
   - **`OWNED_FILES`:** `db/migrations/0003_jobs_outbox_storage*.sql`, `services/core/cmd/dispatcher/**`, `services/core/internal/{jobs,outbox}/**`, `services/core/internal/document/{upload,quarantine,events}.go`, `services/core/queries/{jobs,outbox}*.sql`, `services/ai/app/routers/tasks.py`, `services/ai/pharmamatch/workers/{celery_app,base,scan_worker}.py`, `formal/tla/JobOutboxLeaseFencing.tla`, `apps/web/app/(workspace)/operations/jobs/**`, `docs/adr/0003-*.md`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{catalog,supplier}/**`, `services/ai/pharmamatch/{ocr,extraction,matching}/**`, `db/migrations/0002_*`.
2. **Exact Scope**
   - **Modules:** `M08` (Asynchronous Processing), `M02` (Quarantine & Scan stage), `X01` (SSE projection baseline).
   - **Database Tables (§5.3):** `jobs`, `job_attempts`, `outbox_events`, `documents` (upload/quarantine baseline), `document_artifacts`.
   - **Public Endpoints (§13.2):** `GET/POST /documents` (upload init), `POST /documents/:id/finalize`, `GET /documents/:id/original`, `POST /documents/:id/cancel`, `POST /documents/:id/retry`, `GET /jobs`, `GET /jobs/:id`, `POST /jobs/:id/retry`, `GET /events` (tenant-scoped SSE).
   - **Internal Contracts (§13.4):** AI `POST /internal/v1/tasks/publish`; Core `POST /internal/v1/jobs/:id/claim`, `POST /internal/v1/jobs/:id/heartbeat`, `POST /internal/v1/jobs/:id/complete`, `POST /internal/v1/jobs/:id/fail`, `GET /internal/v1/jobs/:id/input`.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-04`, `INV-10`, `INV-11` (quarantine/file-bomb isolation).
   - **ADRs:** `ADR-0001`, `ADR-0003`, `ADR-0006` (scan sandbox).
   - **Acceptance Tests:** `AT-06` (unsupported MIME, zip bomb, malformed PDF, oversize, duplicate upload rejected before parse/model), `AT-31` (kill worker before commit and after commit before broker ack), `AT-32` (broker data loss after outbox published, expired lease, stale worker fence rejected with 409).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP03`)**

```text
OUTCOME: Deliver WP03 in worktree `wt-wp03-async`: PostgreSQL durable job ledger + transactional outbox (`FOR UPDATE SKIP LOCKED`), Go `core-dispatcher` relay + 30s lease reconciler/redriver, Python FastAPI Celery publish bridge (`POST /internal/v1/tasks/publish`), branded `FenceToken` claim/heartbeat/complete/fail protocol using live `clock_timestamp()` lease verification, MinIO quarantine upload + internal-only `worker-scan` orchestrator handing quarantined bytes to a separate network-isolated, credential-free scanner sandbox (magic MIME, AV/size/zip-bomb/external-link rejection), TLA+ spec `formal/tla/JobOutboxLeaseFencing.tla`, and `/operations/jobs` live UI.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§7.2, 12.1-12.6, 13.3-13.4, 17.2) and `docs/plan/05-verification-and-recheck-loop.md` (Job/Outbox TLA+ protocol).
2. Lock `contracts/openapi/internal.yaml` schemas for `/internal/v1/tasks/publish` and `/internal/v1/jobs/:id/{claim,heartbeat,complete,fail,input}`.

DURING IMPLEMENTATION:
- Enforce atomic SQL commit of domain state + `jobs` + `outbox_events` + `audit_events`; NEVER publish to Redis before SQL commit and NEVER hand-craft Celery protocol frames in Go.
- Configure Celery with `task_acks_late=True`, `worker_prefetch_multiplier=1`, `visibility_timeout=600`, dedicated `redis-broker` (noeviction), and disable Celery automatic business retry loops (Go computes `due_at` and retry/DLQ state).
- Treat lease equality as expired. Reject `lease_until <= clock_timestamp()` after locking, including completion exactly at expiry.
- Implement 20s heartbeat for 90s lease; on BOTH `heartbeat` (renewal) and `complete` (commit), lock the job row first (`SELECT ... FROM jobs WHERE id = $1 FOR UPDATE`) and compare `lease_until > clock_timestamp()` (live database clock, NEVER `now()`, which PostgreSQL fixes at transaction start) alongside `fence_token`, `lease_owner`, `state = 'RUNNING'`, current `run_id`, expected `input_hash`, and artifact SHA256. Return `409 STALE_FENCE` with zero output, next-stage job, or outbox writes even when the reconciler has not yet advanced `fence_token`.
- Restrict `worker-scan` strictly to required internal connections (Redis broker, signed Object Storage GET, Go Core `/internal/v1/jobs/*`; zero internet egress), and pass the downloaded file bytes to a separate **network-isolated, credential-free scanner sandbox** (non-root, zero network interfaces, read-only rootFS, strict 150 MiB / 5,000 members / compression ratio expansion caps) rejecting `.xlsm`, encrypted PDFs, MIME spoofing, and zip bombs before any parser or model job can be created (`AT-06`).

VERIFICATION:
- Model-check `formal/tla/JobOutboxLeaseFencing.tla` (including lease validity at the successful commit transition) with zero safety/liveness counterexamples.
- Run real fault-injection tests against Compose Postgres + Redis Broker + MinIO + Celery: SIGKILL worker mid-stage and post-commit pre-ack (`AT-31`); flush Redis broker after outbox `PUBLISHED` and confirm 30s reconciler redrives (`AT-32`); verify BOTH stale `fence_token` AND expired-lease commit/heartbeat BEFORE reconciler token advancement return `409 STALE_FENCE` with zero output, next-stage job, or outbox writes (`AT-32`).
- Run isolated scanner tests proving BOTH a valid upload completing cleanly through `worker-scan` + isolated scanner AND adversarial fixtures (zip bomb, spoofed MIME, encrypted PDF, `.xlsm`, >25 MiB) rejected with `0` parser or model invocations (`AT-06`).

DEFINITION OF DONE:
- `make lint`, `make test`, `make test-integration`, and `make test-faults` (async slice) exit 0.
- Verbatim fault-injection logs, isolated scanner pass/reject logs, and job UI screenshots saved under `artifacts/wp03/`; Independent Verification Agent confirms zero duplicate or expired-lease commits.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `make test`, `make test-integration`, `make test-faults TEST_FILTER=async`, `pytest tests/fault-injection/test_worker_kill_and_fencing.py`.
   - **Artifacts (`artifacts/wp03/`):** `tla-job-fencing-report.txt`, `at06-quarantine-rejections.log`, `at31-worker-kill-recovery.log`, `at32-broker-loss-stale-fence.log`, `jobs-ui-after.png`.

---

### WP04: Intelligent Document Processing, OCR, Structured Extraction & Preview UI

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP02` and `WP03` merged to `main`.
   - **Worktree:** `../wt-wp04-docs` (branch `feat/wp04-docs`).
   - **`OWNED_FILES`:** `db/migrations/0004_document_extraction*.sql`, `services/core/internal/document/{runs,headers,rows,reprocess}.go`, `services/core/queries/documents*.sql`, `services/ai/pharmamatch/{contracts/document_ir.py,parsers/**,ocr/**,extraction/**,providers/**,workers/{ocr_worker,extract_worker}.py}`, `services/ai/prompts/{extract_header,extract_rows,classify_document}/**`, `services/ai/model-manifest.json` (OCR entries), `contracts/schemas/document-ir/**`, `apps/web/app/(workspace)/documents/**`, `apps/web/components/documents/**`, `docs/adr/0006-*.md`, `docs/adr/0011-*.md`.
   - **`FORBIDDEN_FILES`:** `services/ai/pharmamatch/{normalization,retrieval,rerank,matching,graphs}/**`, `services/core/internal/{matching,review,purchase}/**`.
2. **Exact Scope**
   - **Modules:** `M02` (AI Document Processing), `M03` (Intelligent Data Extraction), `M10` (AI usage tracking baseline).
   - **Database Tables (§5.3):** `documents` (full lifecycle), `document_runs`, `document_artifacts`, `document_headers`, `extracted_rows`, `row_revisions`, `ai_usage_events`.
   - **Public Endpoints (§13.2):** `GET /documents/:id`, `GET /documents/:id/runs`, `POST /documents/:id/reprocess`, `POST /documents/:id/runs/:runId/promote`, `GET /documents/:id/rows`, `GET /documents/:id/rows/:rowId`.
   - **Internal Contracts (§13.4):** Core `POST /internal/v1/ai-usage` (idempotent token/cost recording per trace/call/attempt).
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-02`, `INV-03`, `INV-04`, `INV-11`, `INV-12`.
   - **ADRs:** `ADR-0002`, `ADR-0006`, `ADR-0011`.
   - **Acceptance Tests:** `AT-04` (XLSX repeated headers, VI money `95.000đ` vs ambiguous `95,000`, blank qty, formulas flagged not executed), `AT-05` (native PDF -> Docling, scan/photo -> PaddleOCR, mixed PDF per-page routing, evidence bounding boxes), `AT-06` (duplicate upload UX), `AT-30` (prompt-injection text embedded inside uploaded invoice treated strictly as data), `AT-33` (provider 429/timeout/schema invalid bounded 1-repair/1-fallback and daily token budget cap).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP04`)**

```text
OUTCOME: Deliver WP04 in worktree `wt-wp04-docs`: full M02/M03 document ingestion pipeline (`PARSE -> CLASSIFY_EXTRACT -> VALIDATE -> FINALIZE`) across XLSX/CSV (`openpyxl` read_only+data_only), native PDF (Docling), scanned/mixed PDF & rotated photos (PaddleOCR), bounded structured LLM fallback via `ModelGateway` (max 1 schema repair + 1 provider fallback), strict `DocumentIR` (`extra="forbid"`) with mandatory `EvidenceRef` spans/bboxes, immutable `document_runs` reprocessing/promotion, `ai_usage_events` ledger, and sanitized 3-panel Document Detail & Upload UI.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§7.1-7.6, 14.3, 15.1-15.5) and `docs/plan/04-ui-ux-design-and-feature-map.md` (Document Detail screen & `document-ingestion-ocr` Feature Map).
2. Lock `contracts/schemas/document-ir/v1.json` and pin Docling/PaddleOCR model revisions + SHA256 + licenses in `services/ai/model-manifest.json`.

DURING IMPLEMENTATION:
- Route per page: use Docling on native text layers and PaddleOCR only on broken/scanned pages or photos; never run both stacks blindly across clean pages.
- Assign `source_row_key` and `evidence_id` deterministically in parser code; reject any LLM output referencing unknown IDs or failing span/geometry verification (`EVIDENCE_MISSING`).
- Reserve estimated tenant daily token budget atomically before provider calls and settle actual usage via `POST /internal/v1/ai-usage`; if cap exceeded or both providers fail, mark `EXTRACTION_INCOMPLETE` for human review rather than fabricating values (`AT-33`).
- Isolate OCR and extraction in separate worker images (`worker-ocr`, `worker-extract`); render PDF/sheet previews sanitized in `/documents/:id` with zero active PDF script execution.

VERIFICATION:
- Run `make lint` (including `py_ast_guard.py` verifying `extra="forbid"` and `openpyxl` safe flags) and `make test`.
- Process real synthetic fixtures: messy XLSX (`AT-04`), native/scanned/mixed PDF + rotated photo (`AT-05`), embedded prompt-injection PDF (`AT-30` extraction slice), and provider 429/malformed JSON fault injection (`AT-33`).
- Run `pnpm verify document-ingestion-ocr --scope wp04-extraction` and capture `artifacts/verify/document-ingestion-ocr/` and `artifacts/wp04/`.

DEFINITION OF DONE:
- Zero silent row truncation; 100% evidence coverage on nonnull extracted fields; real UI preview highlights exact cell/bbox anchors.
- `AT-04`, `AT-05`, `AT-33` (extraction) pass verbatim; Independent Verification Agent approves.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `make test`, `make test-integration`, `pytest services/ai/tests/test_document_pipeline.py`, `pnpm verify document-ingestion-ocr --scope wp04-extraction`.
   - **Artifacts (`artifacts/wp04/` & `artifacts/verify/document-ingestion-ocr/`):** `at04-xlsx-extraction.json`, `at05-pdf-ocr-routing.json`, `at33-provider-fallback-budget.log`, `artifacts/verify/document-ingestion-ocr/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}`.

---

### WP05: Normalization, Hybrid Retrieval, Reranking, Hard Gates & Catalog Indexing

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP02`, `WP03`, `WP04` merged to `main`.
   - **Worktree:** `../wt-wp05-match` (branch `feat/wp05-match`).
   - **`OWNED_FILES`:** `db/migrations/0005_matching_and_index*.sql`, `services/core/internal/matching/**`, `services/core/internal/catalog/index_generation.go`, `services/core/queries/matching*.sql`, `services/ai/app/routers/retrieval.py`, `services/ai/pharmamatch/{normalization/**,retrieval/**,rerank/**,matching/**,calibration/**,indexing/**,workers/{match_worker,index_worker}.py}`, `services/ai/model-manifest.json` (BGE-M3 + BGE-reranker-v2-m3 entries), `contracts/schemas/match-result/**`, `docs/adr/0005-*.md`, `docs/adr/0007-*.md`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{review,purchase,receiving,invoice,copilot}/**`, `services/ai/pharmamatch/{parsers,ocr,graphs}/**`.
2. **Exact Scope**
   - **Modules:** `M04` (Intelligent Product Matching), `M01` (Index Generation & Rebuild).
   - **Database Tables (§5.3):** `catalog_index_generations`, `match_runs`, `match_candidates`, `match_decisions`.
   - **Public Endpoints (§13.2):** `GET /catalog/index`, `POST /catalog/index/rebuild`, `GET /catalog/search?q=...` (upgraded to full hybrid retrieval + SQL rehydration), `GET /documents/:id/rows/:rowId/candidates`, `POST /documents/:id/rows/:rowId/rematch`.
   - **Internal Contracts (§13.4):** Core `POST /internal/v1/catalog/hydrate`, `GET /internal/v1/catalog/index-snapshot`; AI `POST /internal/v1/retrieval/search`.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-01`, `INV-02`, `INV-12`, `INV-14`.
   - **ADRs:** `ADR-0002`, `ADR-0004`, `ADR-0005`, `ADR-0007`.
   - **Acceptance Tests:** `AT-07` (exact verified supplier ID fast path), `AT-08` (hard negatives: 500 vs 650 mg, form, release, pack, component, manufacturer blocked), `AT-09` (ambiguous generic / unknown manufacturer or pack -> `NEEDS_REVIEW`), `AT-10` (typo/accent loss retrieval + gated calibration policy), `AT-11` (archived/stale SKU index, Qdrant outage, stale alias safe degradation), `AT-34` (interrupted index rebuild & generation promotion mismatch keeps old generation active and disables semantic auto).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP05`)**

```text
OUTCOME: Deliver WP05 in worktree `wt-wp05-match`: pharmaceutical normalization pipeline, 4-branch hybrid candidate generation (Exact SQL + versioned Qdrant BM25 sparse + BGE-M3 dense + RapidFuzz/pg_trgm), application-level RRF (`k=60`, deterministic SKU ID tie-break), BGE-reranker-v2-m3 cross-encoder, all 11 hard identity gates (`G01`..`G11`) with 100% Go/Python parity on `shared-test-vectors.jsonl`, fail-closed calibrated policy (`CALIBRATED_AUTO_ENABLED=false` by default), and atomic Qdrant generation rebuild/promotion with SQL rehydration.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§8.1-8.7, 13.4) and verify `contracts/identity-rules/{policy-v1.json,shared-test-vectors.jsonl}`.
2. Lock `contracts/schemas/match-result/v1.json` and pin `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, and the sparse BM25 tokenizer/vocab manifest in `services/ai/model-manifest.json` + `docs/adr/0005-*.md`.

DURING IMPLEMENTATION:
- Keep Go core as the final gate verifier: Python returns scored candidates + proposed decision; Go rehydrates current SQL `sku_revisions`, re-evaluates `G01`..`G11`, and fails closed with `MATCH_POLICY_MISMATCH` on any disagreement.
- Enforce `AllGatesPassedProof` in Go so `CONFLICT` or `UNKNOWN` cannot construct `AUTO_MATCHED`. Do NOT call a generative LLM to pick the final match.
- Implement Branch A verified exact fast path so uniquely verified active identifiers with passing gates skip embedding/reranking (`AT-07`).
- Implement `catalog_index_generations` watermark + delta replay + count/checksum verification before atomic Qdrant alias swap; on Qdrant outage or stale mismatch, keep exact SQL path working and route semantic queries to review (`AT-11`, `AT-34`).

VERIFICATION:
- Run `make lint && make test-contract-parity` (zero Go/Python discrepancies across all `shared-test-vectors.jsonl` + Hypothesis/Go fuzz unit equivalence tests).
- Run real Postgres + Qdrant integration & fault tests proving `AT-07`, `AT-08`, `AT-09`, `AT-10`, `AT-11`, and `AT-34` (kill `worker-index` mid-rebuild and inject count mismatch).
- Verify all 4 canonical synthetic demo rows (`spec.md` §22.2) produce exact expected dispositions (`1 AUTO_MATCHED, 2 NEEDS_REVIEW, 1 REJECTED_CONFLICT`).

DEFINITION OF DONE:
- Zero unsafe auto-matches across hard-negative suite; `CALIBRATED_AUTO_ENABLED=false` locked until WP11 proves statistical gates.
- `AT-07`..`AT-11` and `AT-34` pass verbatim with evidence in `artifacts/wp05/`; Independent Verification Agent signs off.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `make test-contract-parity`, `pytest services/ai/tests/test_normalization_and_matching.py`, `go test -race ./internal/matching/... ./internal/platform/identity/...`, `make test-faults TEST_FILTER=index`, `pnpm verify catalog-and-indexing --scope wp05-index`.
   - **Artifacts (`artifacts/wp05/`):** `go-python-parity-report.json`, `at07-11-matching-matrix.log`, `at34-index-rebuild-fault.log`, `canonical-demo-4rows-output.json`.

---

### WP06: Human-in-the-Loop Review Queue, Evidence Corrections, Alias Feedback & Document Apply Routing

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP04` and `WP05` merged to `main`.
   - **Worktree:** `../wt-wp06-review` (branch `feat/wp06-review`).
   - **`OWNED_FILES`:** `db/migrations/0006_review_tasks*.sql`, `services/core/internal/review/**`, `services/core/internal/document/apply_router.go`, `services/core/queries/review*.sql`, `apps/web/app/(workspace)/review/**`, `apps/web/app/(workspace)/documents/[id]/review/**`, `apps/web/components/review/**`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{purchase,receiving,invoice,copilot}/**`, `services/ai/pharmamatch/{retrieval,graphs}/**`.
2. **Exact Scope**
   - **Modules:** `M05` (Human-in-the-Loop Review), `M02`/`M04` integration hooks.
   - **Database Tables (§5.3):** `review_tasks`, `review_actions`, `row_revisions` (user correction revisions), `document_headers` (confirmed header revisions), `product_aliases` (controlled feedback proposal link).
   - **Public Endpoints (§13.2):** `PATCH /documents/:id/header`, `PATCH /documents/:id/rows/:rowId`, `POST /documents/:id/apply-offers` (quote-to-offer implementation + shared apply-type router/guard; `POST /documents/:id/apply-purchase-list` lands in `WP07` and `POST /documents/:id/apply-invoice` lands in `WP08` where their owning tables exist), `GET /review-tasks`, `GET /review-tasks/:id`, `POST /review-tasks/:id/claim`, `POST /review-tasks/:id/release`, `POST /review-tasks/:id/resolve`, `POST /review-tasks/:id/escalate`, `POST /review-tasks/:id/reopen`.
   - **Internal Contracts (§13.4):** Emits `review.resolved.v1`, `document.ready.v1`, `document.applied.v1`, and triggers async re-match job on evidence correction.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-01`, `INV-02`, `INV-10`, `INV-14`.
   - **ADRs:** `ADR-0004`.
   - **Acceptance Tests:** `AT-12` (two reviewers claim/edit same row -> CAS/lease conflict, both audit attempts recorded), `AT-13` (correct mistaken OCR strength from original evidence -> new immutable `row_revision` + async rematch), `AT-14` (exclude unresolved row and apply document; all-excluded document blocks apply with visible warning), `AT-15` (WP06 slice: `SUPPLIER_QUOTE` -> `apply-offers` creates offer revisions + strict wrong-type rejection; `apply-purchase-list` closes in `WP07` and `apply-invoice` + idempotent replay closes `AT-15` in `WP08`), `AT-36` (revoked reviewer membership rejected on resolve).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP06`)**

```text
OUTCOME: Deliver WP06 in worktree `wt-wp06-review`: prioritized review task queue (`review_tasks`, append-only `review_actions`), 15-min advisory leases with `If-Match` CAS conflict protection, evidence-backed row/header correction creating immutable `row_revisions` + async rematch, explicit exclusion with reason codes, escalation (`review.critical`), controlled alias feedback proposal (separate independent approval), document-type apply router (`apply-offers` implemented against `WP02` offer tables plus typed document-type/readiness guard framework extended by `WP07` and `WP08`), and the 3-pane Document Review Workspace UI.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§4.2-4.5, 9.1-9.3, 13.3, 14.3) and `docs/plan/04-ui-ux-design-and-feature-map.md` (3-pane Review Workspace & `entity-resolution-review` Feature Map).
2. Confirm exact `review_tasks` state transitions (`OPEN -> IN_PROGRESS -> RESOLVED_MATCH | RESOLVED_EXCLUDED | ESCALATED`) and `422 IDENTITY_GATE_FAILED` response contract.

DURING IMPLEMENTATION:
- Enforce `INV-14`: there is NO override button or API parameter that accepts a candidate with any `CONFLICT` or `UNKNOWN` gate. `confirm_candidate` and `manual_search` run Go `VerifyAllGates` and return `422 IDENTITY_GATE_FAILED` if any gate fails.
- Enforce `If-Match` + active claim ownership on `PATCH /rows/:rowId` and `POST /review-tasks/:id/resolve` so concurrent reviewers get `409 STALE_VERSION` with reload/diff UI (`AT-12`).
- Enforce explicit document-type routing (`AT-15` WP06 slice): implement `POST /documents/:id/apply-offers` requiring confirmed `SUPPLIER_QUOTE` and rejecting `PURCHASE_LIST` or `SUPPLIER_INVOICE` documents; block apply when `type_confirmed=false` or 0 usable rows remain (`AT-14`); expose the clean apply-handler hook so `WP07` mounts `apply-purchase-list` and `WP08` mounts `apply-invoice` without circular dependencies.
- Build the 3-pane Review Workspace following `design (2).md` (left sanitized evidence viewer with bbox/cell highlight, center editable extracted fields + raw evidence, right candidate comparison matrix with `G01`..`G11` badges and keyboard navigation).

VERIFICATION:
- Run `make lint && make test && make test-integration`.
- Execute real concurrent reviewer race test (`AT-12`), OCR correction -> rematch (`AT-13`), exclusion & all-excluded block (`AT-14`), and `apply-offers` + wrong-type rejection + idempotent replay (`AT-15` WP06 slice; mark `apply-purchase-list` and `apply-invoice` pending `WP07`/`WP08`).
- Run `pnpm verify entity-resolution-review --scope wp06-review` and inspect screenshots and DB invariants in `artifacts/verify/entity-resolution-review/` and `artifacts/wp06/`.

DEFINITION OF DONE:
- `AT-12`, `AT-13`, `AT-14`, and `AT-15` (quote-apply + wrong-type rejection slice) pass verbatim; zero gate-bypass paths exist in API or UI.
- Independent Verification Agent verifies `artifacts/wp06/` and WCAG keyboard navigation on the 3-pane review screen.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `go test -race ./internal/review/... ./internal/document/...`, `make test-integration`, `pnpm verify entity-resolution-review --scope wp06-review`.
   - **Artifacts (`artifacts/wp06/` & `artifacts/verify/entity-resolution-review/`):** `at12-reviewer-cas-race.log`, `at13-correction-rematch.log`, `at14-15-apply-routing.log`, `artifacts/verify/entity-resolution-review/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}`.

---

### WP07: Purchase Requests, Offer Sourcing, Purchase Orders, Approvals & Dispatch Simulation

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP02`, `WP03`, `WP06` merged to `main`.
   - **Worktree:** `../wt-wp07-procurement` (branch `feat/wp07-procurement`).
   - **`OWNED_FILES`:** `db/migrations/0007_procurement_orders*.sql`, `services/core/internal/purchase/**`, `services/core/queries/purchase*.sql`, `formal/tla/ProcurementStockLedger.tla` (PO/allocation part), `apps/web/app/(workspace)/{purchase-requests,purchase-orders,approvals}/**`, `apps/web/components/procurement/**`, `docs/adr/0012-*.md`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{receiving,inventory,invoice,copilot}/**`, `services/ai/**`.
2. **Exact Scope**
   - **Modules:** `M07` (Procurement Workflow: PR, Sourcing, PO, Approval, Dispatch Simulation), `M08` (dispatch outbox reconciliation).
   - **Database Tables (§5.3):** `purchase_requests`, `purchase_request_lines`, `sourcing_plans`, `sourcing_allocations`, `purchase_orders`, `po_revisions`, `po_lines`, `source_allocations`, `po_approvals`, `dispatch_attempts`.
   - **Public Endpoints (§13.2):** `POST /documents/:id/apply-purchase-list` (`AT-15` purchase-request route mounted on `WP06` apply router), `GET/POST /purchase-requests`, `GET/PATCH /purchase-requests/:id`, `POST /purchase-requests/:id/open`, `POST /purchase-requests/:id/sourcing/preview`, `POST /purchase-requests/:id/sourcing/commit`, `POST /purchase-requests/:id/cancel`, `GET/POST /purchase-orders`, `GET/PATCH /purchase-orders/:id`, `GET /purchase-orders/:id/revisions`, `POST /purchase-orders/:id/submit`, `POST /purchase-orders/:id/approve`, `POST /purchase-orders/:id/reject`, `POST /purchase-orders/:id/withdraw`, `POST /purchase-orders/:id/revise`, `POST /purchase-orders/:id/dispatch`, `POST /purchase-orders/:id/cancel`, `POST /purchase-orders/:id/cancel-residual`.
   - **Internal Contracts (§13.4):** Outbox events `purchase.request.allocated.v1`, `po.submitted.v1`, `po.approved.v1`, `po.dispatch.requested.v1`, `po.dispatched.v1`; `SimulationSupplierAdapter` (`Dispatch`, `Lookup`, `Cancel`).
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-04`, `INV-05`, `INV-06`, `INV-07`, `INV-10`, `INV-13`.
   - **ADRs:** `ADR-0003`, `ADR-0012`.
   - **Acceptance Tests:** `AT-15` (WP07 slice: `PURCHASE_LIST` -> `apply-purchase-list` creates purchase request idempotently and rejects wrong document types), `AT-16` (compare expired/MOQ/unknown availability + split sourcing across suppliers), `AT-17` (concurrent source request allocations exceeding desired qty blocked via row locks), `AT-18` (submit immutable PO snapshot; self-approval denied; 2 distinct approvers >= 20,000,000 VND), `AT-19` (edit price/qty or expire offer before dispatch invalidates approval and requires new revision), `AT-20` (dispatch simulation timeout/retry reconciles single `SIM-PO-...` ref via `Lookup`, zero real network calls), `AT-39` (PO mutation idempotency conflict).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP07`)**

```text
OUTCOME: Deliver WP07 in worktree `wt-wp07-procurement`: Purchase Requests, deterministic same-SKU offer sourcing/splitting, immutable `po_revisions` snapshots with `VndAmount` integer math (`subtotal_vnd`, `discount_vnd`, `net_total_vnd`, `tax_vnd`, `shipping_vnd`, `total_vnd`), separation-of-duties `approval_policies` engine (1 approver default; 2 distinct approvers >= 20,000,000 VND; zero self-approval), `SimulationSupplierAdapter` with `DISPATCH_PENDING` timeout reconciliation, and BuyOps Warm Minimal UI for `/purchase-requests`, `/purchase-orders`, and `/approvals`.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§4.3-4.4, 6.4, 11.1-11.5) and `docs/plan/04-ui-ux-design-and-feature-map.md` (Approvals BuyOps calibration & `procurement-sourcing-approvals` Feature Map).
2. Verify all VND calculation formulas in `spec (5).md` §11.3 and confirm zero `float64` usage in `services/core/internal/purchase/`.

DURING IMPLEMENTATION:
- Lock `purchase_request_lines` with `SELECT ... FOR UPDATE` in deterministic UUID order during sourcing commit so concurrent allocations can never exceed `requested_packs` (`AT-17`).
- Hash submitted PO snapshot (`snapshot_hash`) and re-verify offer validity, SKU revision, and actor separation of duties on every `approve` and `dispatch` call (`AT-18`, `AT-19`).
- Implement `SimulationSupplierAdapter` returning `SIM-PO-...` only, persisting `dispatch_attempts` + payload digest in outbox; on uncertain timeout keep `DISPATCH_PENDING` until `Lookup(idempotencyKey)` reconciles (`AT-20`).
- Render real `approval_policies` steps in `/approvals` with `#207A17` Approve / `#B42318` outline Reject (never hardcode fake 3-step names or Budget cards; show persistent `SIMULATION - no real supplier contacted` banner).

VERIFICATION:
- Run `make lint && go test -race ./internal/purchase/...` + property tests on VND rounding/overflow.
- Execute real PostgreSQL concurrency tests (`AT-17`), SoD & re-approval invalidation (`AT-18`, `AT-19`), and dispatch timeout reconciliation (`AT-20`).
- Run `pnpm verify procurement-sourcing-approvals --scope wp07-procurement` (testing `apply-offers`, `apply-purchase-list`, sourcing, approvals, and simulated dispatch; `apply-invoice` closes `AT-15` in `WP08`) and capture `artifacts/verify/procurement-sourcing-approvals/` and `artifacts/wp07/`.

DEFINITION OF DONE:
- `AT-15` (purchase-list apply slice) and `AT-16`..`AT-20` pass verbatim; server computes 100% of PO totals; zero self-approval or double-allocation possible.
- Independent Verification Agent approves `artifacts/wp07/` and Approvals UI contrast/accessibility audit.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `go test -race ./internal/purchase/... ./internal/platform/money/...`, `make test-integration`, `pnpm verify procurement-sourcing-approvals --scope wp07-procurement`.
   - **Artifacts (`artifacts/wp07/` & `artifacts/verify/procurement-sourcing-approvals/`):** `at16-17-sourcing-concurrency.log`, `at18-19-po-approval-sod.log`, `at20-dispatch-sim-reconcile.log`, `artifacts/verify/procurement-sourcing-approvals/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}`.

---

### WP08: Goods Receipt, Lot Inventory Ledger, Quarantine/Returns & Three-Way Invoice Reconciliation

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP06` and `WP07` merged to `main`.
   - **Worktree:** `../wt-wp08-receiving` (branch `feat/wp08-receiving`).
   - **`OWNED_FILES`:** `db/migrations/0008_receiving_inventory_invoice*.sql`, `services/core/internal/{receiving,inventory,invoice}/**`, `services/core/internal/purchase/close.go`, `services/core/queries/{receiving,inventory,invoice}*.sql`, `formal/tla/ProcurementStockLedger.tla` (completed), `apps/web/app/(workspace)/{receipts,inventory,invoices}/**`, `apps/web/components/inventory/**`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{catalog,document,matching,copilot}/**`, `services/ai/**`.
2. **Exact Scope**
   - **Modules:** `M07` (Receiving, Inventory Ledger, 3-Way Invoice Reconciliation, PO Closure).
   - **Database Tables (§5.3):** `goods_receipts`, `receipt_lines`, `inventory_lots`, `stock_balances`, `stock_movements`, `inventory_adjustments`, `inventory_returns`, `supplier_invoices`, `invoice_lines`, `invoice_allocations`, `reconciliation_issues`.
   - **Public Endpoints (§13.2):** `POST /documents/:id/apply-invoice` (`AT-15` invoice-draft route mounted on `WP06` apply router, closing `AT-15`), `POST /purchase-orders/:id/close`, `GET/POST /receipts`, `GET/PATCH /receipts/:id`, `POST /receipts/:id/post`, `GET /inventory/summary`, `GET /inventory/lots`, `GET /inventory/movements`, `GET/POST /inventory/adjustments`, `POST /inventory/adjustments/:id/approve`, `GET/POST /inventory/returns`, `POST /inventory/returns/:id/approve`, `POST /inventory/lots/:id/disposition`, `POST /inventory/lots/:id/disposition/approve`, `GET/POST /invoices`, `GET/PATCH /invoices/:id`, `POST /invoices/:id/link`, `POST /invoices/:id/reconcile`, `POST /invoices/:id/issues/:issueId/resolve`, `POST /invoices/:id/accept`, `POST /invoices/:id/reject`, `POST /invoices/:id/correct`.
   - **Internal Contracts (§13.4):** Outbox events `receipt.posted.v1`, `inventory.movement.recorded.v1`, `invoice.reconciled.v1`, `invoice.accepted.v1`; scheduled balance-vs-movement ledger reconciler.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-04`, `INV-05`, `INV-06`, `INV-08`, `INV-09`, `INV-10`, `INV-13`.
   - **ADRs:** `ADR-0012`.
   - **Acceptance Tests:** `AT-15` (WP08 closeout: `SUPPLIER_INVOICE` -> `apply-invoice` creates invoice draft only, never a PO/request, and replay across all 3 apply routes creates zero duplicate records), `AT-21` (partial receipt 12 of 20 packs then 8 packs, base units & lots), `AT-22` (concurrent over-receipt + double-click post atomic rollback), `AT-23` (expired/damaged/quarantined lot excluded from available stock; governed release/return), `AT-24` (return/adjustment negative stock, self-approve, concurrent changes denied; valid compensating movement once), `AT-25` (exact 3-way invoice match -> Finance accept, no payment), `AT-26` (wrong SKU/price, partial receipt, duplicate/double-billed qty issue codes; identity/qty/duplicate never waived), `AT-27` (PO closure blocked on unresolved qty/return/invoice; succeeds only when invariants pass).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP08`)**

```text
OUTCOME: Deliver WP08 in worktree `wt-wp08-receiving`: atomic goods receipt posting (`goods_receipts`, `receipt_lines`), immutable lot-level stock ledger (`inventory_lots`, `stock_balances`, append-only `stock_movements`), quarantine/expiry exclusion + governed inspection transfer/returns/adjustments, full 3-way invoice reconciliation (`supplier_invoices`, `invoice_lines`, `invoice_allocations`, `reconciliation_issues`), PO closure invariants, completed TLA+ check `formal/tla/ProcurementStockLedger.tla`, and BuyOps UI for `/receipts`, `/inventory`, and `/invoices`.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§4.5-4.6, 6.5, 11.6-11.7) and `docs/plan/05-verification-and-recheck-loop.md` (PO/Stock Ledger TLA+ invariants).
2. Lock deterministic lock-ordering convention (PO -> PO lines -> inventory_lots -> stock_balances -> invoice_allocations) to eliminate deadlocks under concurrency.

DURING IMPLEMENTATION:
- Post receipts in ONE SQL transaction: lock rows in deterministic order, verify remaining ordered qty, calculate exact base units (`packs * units_per_pack` from PO snapshot), upsert lot/balance, append immutable movement, update PO status (`DISPATCHED -> PARTIALLY_RECEIVED -> RECEIVED`), audit/outbox (`AT-21`, `AT-22`).
- Derive `available_base_units` excluding quarantine, damaged, and expired lots in authoritative SQL reads (never wait on a cron job to hide expired lots, `AT-23`).
- Enforce `sum(signed_base_units) == on_hand_base_units` and `0 <= available_base_units <= on_hand_base_units` with DB `CHECK` constraints + scheduled ledger reconciler that freezes impacted inventory actions on mismatch.
- Implement 3-way invoice reconciliation with largest-remainder integer VND proportional discount/shipping allocation by line ID; block waiver of `INVOICE_DUPLICATE`, `SKU_MISMATCH`, `PACK_MISMATCH`, `QTY_OVER_RECEIPT`, and `ALREADY_BILLED`; Finance `accept` never triggers payment (`AT-25`, `AT-26`, `AT-27`).

VERIFICATION:
- Model-check `formal/tla/ProcurementStockLedger.tla` with zero counterexamples.
- Run real PostgreSQL multi-connection concurrency tests (`AT-22`, `AT-24`), partial receipt & expiry tests (`AT-21`, `AT-23`), `apply-invoice` + 3-route zero-duplicate replay (`AT-15` final closeout), and 3-way invoice & PO closure suites (`AT-25`..`AT-27`).
- Run `pnpm verify receiving-lots-inventory`, `pnpm verify three-way-invoice-reconcile`, and full `pnpm verify procurement-sourcing-approvals` (now closing `AT-15`).

DEFINITION OF DONE:
- `AT-15` (all 3 document-type apply routes + zero-duplicate replay) and `AT-21`..`AT-27` pass verbatim; SQL ledger balance invariant holds 100% across all runs.
- Independent Verification Agent approves `artifacts/wp08/` evidence bundles.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `go test -race ./internal/receiving/... ./internal/inventory/... ./internal/invoice/...`, `make test-integration`, `pnpm verify receiving-lots-inventory`, `pnpm verify three-way-invoice-reconcile`.
   - **Artifacts (`artifacts/wp08/` & `artifacts/verify/`):** `tla-po-stock-ledger-report.txt`, `at21-24-receiving-ledger-concurrency.log`, `at25-27-invoice-reconcile-closure.log`, `artifacts/verify/receiving-lots-inventory/*`, `artifacts/verify/three-way-invoice-reconcile/*`.

---

### WP09: AI Procurement Copilot (Bounded LangGraph, Typed Tools, Action Proposals & SSE)

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP02`, `WP05`, `WP06`, `WP07`, `WP08` merged to `main`.
   - **Worktree:** `../wt-wp09-copilot` (branch `feat/wp09-copilot`).
   - **`OWNED_FILES`:** `db/migrations/0009_copilot_proposals*.sql`, `services/core/internal/copilot/**`, `services/core/queries/copilot*.sql`, `services/ai/app/routers/copilot.py`, `services/ai/pharmamatch/{graphs/**,tools/**}`, `services/ai/prompts/{copilot_route,copilot_answer}/**`, `contracts/schemas/tools/**`, `formal/tla/CopilotActionProposal.tla`, `apps/web/app/(workspace)/copilot/**`, `apps/web/components/copilot/**`, `docs/adr/0008-*.md`.
   - **`FORBIDDEN_FILES`:** `services/core/internal/{catalog,document,matching,receiving,invoice}/**`, `services/ai/pharmamatch/{parsers,ocr,indexing}/**`.
2. **Exact Scope**
   - **Modules:** `M06` (AI Procurement Copilot), `M10` (Copilot usage/trace telemetry).
   - **Database Tables (§5.3):** `copilot_threads`, `copilot_messages`, `copilot_tool_runs`, `action_proposals`, `ai_usage_events` (copilot usage).
   - **Public Endpoints (§13.2):** `GET/POST /copilot/threads`, `GET/DELETE /copilot/threads/:id`, `POST /copilot/threads/:id/messages`, `GET /copilot/threads/:id/turns/:turnId/events`, `POST /copilot/threads/:id/turns/:turnId/cancel`, `GET /copilot/proposals/:id`, `POST /copilot/proposals/:id/confirm`, `POST /copilot/proposals/:id/cancel`.
   - **Internal Contracts (§13.4):** AI `POST /internal/v1/copilot/turn`; Core `POST /internal/v1/copilot/tools/:toolName` (all 10 typed tools: `search_catalog`, `get_sku`, `get_inventory`, `compare_offers`, `get_document_status`, `list_review_tasks`, `get_purchase_status`, `get_invoice_exceptions`, `preview_purchase_draft`, `propose_purchase_draft`).
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-03`, `INV-04`, `INV-10`, `INV-11`, `INV-12`, `INV-13`.
   - **ADRs:** `ADR-0008`, `ADR-0011`.
   - **Acceptance Tests:** `AT-28` (ambiguous catalog/stock/offer query returns grounded record links, asks exact SKU, distinguishes unknown from zero), `AT-29` (proposal confirm twice -> single draft; stale offer -> `409 PROPOSAL_STALE`; expired 5-min proposal blocked; never auto-submits/dispatches), `AT-30` (prompt injection in chat/invoice attempting SQL/role change/approval blocked and audited), `AT-33` (provider outage/budget cap degrades safely), `AT-36` (revoked actor membership denied at confirmation), `AT-39` (idempotent confirmation conflict).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP09`)**

```text
OUTCOME: Deliver WP09 in worktree `wt-wp09-copilot`: single bounded LangGraph Copilot workflow (`<=3` model steps, `<=6` tool calls, `<=2` parallel reads, `45s` turn deadline, 12k input / 1.5k output token budgets), all 10 strict JSON Schema (`additionalProperties: false`) Go-authorized read/preview/proposal tools, expiring `ActionProposal` state machine (`PENDING_CONFIRMATION -> CONSUMED | EXPIRED | CANCELLED | STALE`) with TLA+ model check `formal/tla/CopilotActionProposal.tla`, typed SSE streaming (`turn.started`..`turn.completed`), response source-citation validator, and Vietnamese/English Copilot UI.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§10.1-10.5, 14.3, 15.2-15.4) and `docs/plan/05-verification-and-recheck-loop.md` (ActionProposal TLA+ spec).
2. Lock `contracts/schemas/tools/*.json` (forbidding `tenant_id` or `actor_id` in LLM arguments; injected strictly server-side from signed Go context).

DURING IMPLEMENTATION:
- Enforce zero business writes inside the LangGraph loop: `propose_purchase_draft` records an expiring `PENDING_CONFIRMATION` proposal only; chat text like "yes, order now" NEVER triggers mutation.
- On `POST /copilot/proposals/:id/confirm`, execute one Go SQL transaction validating actor membership/roles, `If-Match` version, `Idempotency-Key`, 5-min expiry, SKU/offer revision freshness (`409 PROPOSAL_STALE` on change), and sourcing allocation before creating a `DRAFT` PO + consuming the proposal (`AT-29`, `AT-36`).
- Render deterministic numeric price/quantity values directly from Go tool responses; validate every user-visible citation link (`/catalog/{sku_id}?revision=N`, `/offers/{offer_id}`, `/documents/{id}?row={row_id}`) against actual authorized tool results returned in that turn (`AT-28`).
- Refuse clinical/prescription/substitution queries cleanly; audit every denied tool attempt (`AT-30`).

VERIFICATION:
- Model-check `formal/tla/CopilotActionProposal.tla` with zero safety counterexamples.
- Run `make lint && make test && make test-integration` plus real adversarial injection, double-confirm race, stale offer, expired TTL, and membership-revocation tests (`AT-28`..`AT-30`, `AT-36`, `AT-39`).
- Run `pnpm verify procurement-copilot-and-ai-ops --scope wp09-copilot` (testing Copilot safety `AT-28`, `AT-29`, `AT-30`, `AT-33` copilot slice, `AT-39`; exports `AT-35` land in `WP10` and `AT-38` real eval sign-off closes in `WP11`) AND run the full cross-module `pnpm verify auth-and-tenant-isolation` revocation journey now that documents, catalog, POs, review tasks, and Copilot proposals all exist (`AT-01`, `AT-36`). Capture `artifacts/verify/procurement-copilot-and-ai-ops/` and `artifacts/wp09/`.

DEFINITION OF DONE:
- `AT-28`, `AT-29`, `AT-30`, and full cross-module `AT-36` pass verbatim; 0 unauthorized writes across adversarial and concurrency runs.
- Independent Verification Agent approves `artifacts/wp09/` SSE traces, UI screenshots, and grounding audit.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `go test -race ./internal/copilot/...`, `pytest services/ai/tests/test_copilot_graph_and_tools.py`, `make test-integration`, `pnpm verify procurement-copilot-and-ai-ops --scope wp09-copilot`, `pnpm verify auth-and-tenant-isolation`.
   - **Artifacts (`artifacts/wp09/` & `artifacts/verify/procurement-copilot-and-ai-ops/`):** `tla-action-proposal-report.txt`, `at28-30-copilot-safety.log`, `artifacts/verify/procurement-copilot-and-ai-ops/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}`.

---

### WP10: Dashboards, Reports, Exports, Admin/Ops UI, Accessibility (WCAG 2.2 AA) & i18n

1. **Dependencies & Worktree Isolation**
   - **Depends on:** `WP01`..`WP09` merged to `main`.
   - **Worktree:** `../wt-wp10-ui` (branch `feat/wp10-ui`).
   - **`OWNED_FILES`:** `db/migrations/0010_reports_exports*.sql`, `services/core/internal/reporting/**`, `services/core/queries/reporting*.sql`, `services/ai/pharmamatch/workers/general_worker.py` (async CSV/XLSX/PDF export renderer), `apps/web/app/(workspace)/{dashboard,reports,audit,settings,operations}/**`, `apps/web/components/ui/**`, `apps/web/lib/i18n/**`, `apps/web/tests/a11y/**`.
   - **`FORBIDDEN_FILES`:** Core domain transaction logic in `services/core/internal/{catalog,purchase,receiving,invoice,copilot}/**` and `datasets/manifests/**`.
2. **Exact Scope**
   - **Modules:** `X01` (UI/UX, i18n, WCAG 2.2 AA, Exports), `M07` (Reports), `M10` (Tenant Operations UI).
   - **Database Tables (§5.3):** `report_exports` + SQL read-model aggregate queries across documents, matches, POs, receipts, inventory, invoices, `ai_usage_events`, and `eval_runs`.
   - **Public Endpoints (§13.2):** `GET /dashboard`, `GET /reports/procurement`, `GET /reports/ai-quality`, `GET/POST /exports`, `GET /exports/:id`, plus full UI polish on `/events` SSE reconnect (`Last-Event-ID` + 2-5s fallback polling) and every route in `spec (5).md` §14.2.
   - **Internal Contracts (§13.4):** Async `REPORT_EXPORT` job stage producing watermarked, formula-escaped artifacts in MinIO with 24h expiry and 5-min signed downloads.
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-06`, `INV-10`, `INV-11`, `INV-12`.
   - **ADRs:** `ADR-0009`, `ADR-0012`.
   - **Acceptance Tests:** `AT-35` (CSV/XLSX report export escapes malicious spreadsheet formulas `=`, `+`, `-`, `@` and enforces tenant filters + expiring signed download), `AT-40` (tenant switch clears TanStack Query cache/SSE/proposals, browser back does not resurrect previous tenant data, SSE reconnect works, mobile 375/390px and desktop 1280/1440/1920px critical flows accessible).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP10`)**

```text
OUTCOME: Deliver WP10 in worktree `wt-wp10-ui`: complete operational Dashboard, Procurement/AI-Quality Reports, asynchronous watermarked CSV/XLSX/printable-PDF Exports with formula-injection protection, Audit Explorer, Tenant Settings & Operations UI (`/dashboard`, `/reports`, `/audit`, `/settings`, `/operations/jobs`, `/operations/evaluations`), full Vietnamese/English i18n with zero mixed labels, SSE `Last-Event-ID` reconnect + polling fallback, tenant-switch cache purge, and full WCAG 2.2 AA accessibility across 375px..1920px breakpoints.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§11.8, 14.1-14.4) and `docs/plan/04-ui-ux-design-and-feature-map.md` (Design Token Guardrails, Route Map, Breakpoints, Visual QA Contract).
2. Audit `apps/web/` with `tools/architecture-lint/web_token_guard.mjs` so zero raw hex colors or untenant-scoped query keys exist anywhere.

DURING IMPLEMENTATION:
- Distinguish live operational metrics (processed docs, pending review, open POs, spend by lifecycle, AI cost) from offline M09 held-out evaluation precision; NEVER display fabricated live precision without audited labels (`INV-12`).
- Display explicit numerators, denominators, date ranges, `as-of` timestamps, and `SIMULATION` watermarks on dashboards and exports.
- Escape formula-leading characters in text cells while preserving typed numeric columns on CSV/XLSX exports (`AT-35`).
- Clear TanStack Query cache, abort active SSE streams, and discard pending UI proposal state atomically on tenant switch or logout (`AT-40`); set `Cache-Control: no-store` on all private responses.
- Verify Vietnamese diacritic line-height/truncation and WCAG 2.2 AA contrast (`#207A17` 5.44:1, keyboard focus traps, ARIA live regions) across all 22 screen groups (41 routes).

VERIFICATION:
- Run `make lint`, `make test`, `make test-e2e` (Playwright + axe-core WCAG 2.2 AA across `375px`, `768px`, `1280px`, `1440px`).
- Execute `AT-35` (export with `=CMD(...)` payload and cross-tenant download attempt via `pnpm verify procurement-copilot-and-ai-ops --scope wp10-exports`) and `AT-40` (repeat full `pnpm verify auth-and-tenant-isolation` covering tenant A -> B switch + browser back + SSE drop/reconnect + revocation + mobile flow).
- Run `pnpm verify --enabled` across all 7 operational journeys plus WP10 Copilot/export slices (reserving Journey 8 `AT-38` real versioned evaluation sign-off for `WP11`) and store visual/axe artifacts in `artifacts/verify/<feature>/` and `artifacts/wp10/`.

DEFINITION OF DONE:
- Zero critical/serious axe-core WCAG 2.2 AA violations; `AT-35` and `AT-40` pass verbatim; zero placeholder buttons or mock-only routes remain; only `AT-37` (`WP12`) and `AT-38` (`WP11`) remain pending in the release ledger.
- Independent Verification Agent signs off on visual parity against `design (2).md` and `artifacts/wp10/`.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `make test-e2e`, `pnpm --filter @pharmamatch/web test:a11y`, `pnpm verify --enabled`.
   - **Artifacts (`artifacts/wp10/` & `artifacts/verify/<feature>/`):** `at35-export-formula-security.log`, `at40-tenant-switch-sse-mobile.log`, `axe-wcag-report.json`, `responsive-screenshots/{375,768,1280,1440}/*.png`, `verify-all-summary.json`.

---

### WP11: Golden Dataset, M09 AI Evaluation, Calibration, Ablation & Security/Fault/Load Testing

1. **Dependencies & Worktree Isolation**
   - **Depends on:** Starts continuously at `WP02` (dataset manifests only: `has_eval_data=true`, `has_eval_smoke=false` so CI never requests `make eval` prematurely); enables deterministic smoke evaluation (`evaluation/configs/smoke.yaml` + `evaluation/scripts/run_eval.py` + `Makefile` `eval` target -> `has_eval_smoke=true`) in the same PR that ships the runnable smoke runner (`WP05` or `WP11` early PR); finalizes full evaluation (`evaluation/configs/release.yaml` + `datasets/manifests/frozen-test.sha256` -> `has_eval_full=true`) after `WP04`..`WP10` merge to `main`.
   - **Worktree:** `../wt-wp11-eval` (branch `feat/wp11-eval`).
   - **`OWNED_FILES`:** `db/migrations/0011_eval_runs*.sql`, `services/core/internal/reporting/eval_runs.go`, `services/ai/pharmamatch/eval/**`, `datasets/generator/**`, `datasets/manifests/**`, `datasets/fixtures/**`, `evaluation/**`, `tests/{security,fault-injection,load}/**`.
   - **`FORBIDDEN_FILES`:** Modifying production matching gates (`G01`..`G11`) or weakening assertions to pass eval targets (findings open fixes on owning WP modules).
2. **Exact Scope**
   - **Modules:** `M09` (AI Evaluation), `X01` (Security, Fault Injection, Load Suites).
   - **Database Tables (§5.3):** `eval_runs`, `eval_results`, `ai_usage_events` (eval run cost/latency attribution).
   - **Public Endpoints (§13.2):** `GET/POST /eval-runs`, `GET /eval-runs/:id`.
   - **Internal Contracts (§13.4):** Core `POST /internal/v1/eval-results` (authenticated worker ingestion of immutable manifests, per-slice metrics, and pass/fail gates).
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** All `INV-01`..`INV-14` verified end-to-end across adversarial, concurrency, and eval suites.
   - **ADRs:** `ADR-0004`, `ADR-0005`, `ADR-0006`, `ADR-0007`, `ADR-0008`, `ADR-0009`, `ADR-0011`.
   - **Acceptance Tests:** `AT-38` (frozen held-out eval with dataset/model/code hashes, per-slice metrics, separate `VERIFIED_IDENTIFIER` vs `CALIBRATED_AUTO` precision + Clopper-Pearson 95% LCB + group-bootstrap CI, honest gate status), Journey 8 full closeout (`pnpm verify procurement-copilot-and-ai-ops` with exports + real versioned eval result, promoting `verify-pharmamatch/manifest.json` to `full_ready: true`), plus full regression proof for `AT-01`, `AT-04`..`AT-36`, `AT-39`, `AT-40` across `make test-security`, `make test-faults`, `make load`, and `make eval`.
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP11`)**

```text
OUTCOME: Deliver WP11 in worktree `wt-wp11-eval`: deterministic synthetic golden dataset generator (`5,000` SKUs, `>=500` families, `>=10,000` offers, `>=12,000` matching rows with `>=25%` hard negatives, `>=250` docs across `>=20` layout families, `>=300` OCR pages, `>=200` Copilot scenarios, `>=50` workflow scenarios, plus >=100 human-authored matching edge cases and >=30 independent document templates), group-disjoint splits (50/15/15/20 frozen SHA256 manifest), full 8-variant ablation harness (`exact_only` through `calibrated_policy`), per-decision-path Clopper-Pearson 95% LCB statistical gate check (`release_gate.py validate-eval`), full security/fault-injection suites, documented k6 load benchmark, and full Journey 8 closeout (`AT-38`).

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§16.1-16.5, 17.3, 18.3, 22.1) and `docs/plan/05-verification-and-recheck-loop.md` (M09 Release Gates & Anti-Gaming Controls).
2. Freeze the sampling unit AND `datasets/manifests/frozen-test.sha256` BEFORE any threshold calibration or prompt tuning; verify `0` overlap across `product_family_id`, `supplier_id`, and `layout_template_id` SEPARATELY (not just as a combined pair) via automated `tests/eval/test_split_leakage.py` including a failing regression fixture where one product family is reused under a different layout template.

DURING IMPLEMENTATION:
- Keep `CALIBRATED_AUTO_ENABLED=false` unless the untouched frozen test split passes ALL mandatory component/safety gates (Metrics `1-8`, `10-11`, `14-17`) AND the `CALIBRATED_AUTO` decision subset ALONE (never pooled with `VERIFIED_IDENTIFIER` exact matches) passes `Auto-match precision >= 99.5%`, one-sided 95% Clopper-Pearson LCB `>= 99.5%` (`n >= 598` zero-error calibrated decisions), published group-bootstrap 95% CI, and `ECE <= 0.05`. Never allow disabling calibrated matching to waive unrelated failures (`scripts/ci/release_gate.py validate-eval`).
- Assign the first runnable smoke evaluation target (`evaluation/configs/smoke.yaml` + `evaluation/scripts/run_eval.py` + `Makefile` `eval` target) in one atomic PR so `preflight.py` activates `run_eval_smoke` only when runnable, and keep `evaluation/configs/release.yaml` + `frozen-test.sha256` + `Makefile` `dataset` target synced with `has_eval_full`.
- Implement `make test-security` covering every tenant-scoped endpoint (IDOR/BOLA), prompt injection (`AT-30`), malicious uploads (`AT-06`), formula exports (`AT-35`), membership revocation (`AT-36`), CSRF/CSP/CORS, and `gitleaks`/`osv-scanner`/`trivy`.
- Implement `make test-faults` automating worker SIGKILL (`AT-31`), Redis broker wipe + expired-lease before reconciler token advance + stale fence (`AT-32`), provider 429/timeout/schema fail (`AT-33`), and Qdrant rebuild interruption (`AT-34`).
- Execute `make load` (k6: 2m warm-up, 10m steady, 1/5/20 ramp, 30m soak on recorded host hardware) and vet every metric against `Explain the Number` (`benchmark-checklist`).

VERIFICATION:
- Run `make dataset && make eval EVAL_SUITE=all SPLIT=test CONFIG=release && make eval-report RUN_ID=<id>`.
- Run `python scripts/ci/release_gate.py validate-eval --eval-manifest artifacts/eval/release-evidence.json --expected-commit $(git rev-parse HEAD)`.
- Run `make test-security && make test-faults && make load`.
- Confirm `/operations/evaluations` renders actual `eval_runs`/`eval_results` artifact values verbatim (zero hardcoded numbers), flip `.agents/skills/verify-pharmamatch/manifest.json` `full_ready: true`, and run `pnpm verify procurement-copilot-and-ai-ops` + `pnpm verify all`.

DEFINITION OF DONE:
- `AT-38`, Journey 8 full closeout, and full security/fault/load suites pass with complete reproducibility hashes under `artifacts/eval/<run_id>/` and `artifacts/wp11/`.
- Independent Verification Agent audits separate-axis split disjointness, per-path Clopper-Pearson evidence, SHA256 manifest integrity, and anti-gaming compliance.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make dataset`, `make eval EVAL_SUITE=all SPLIT=test CONFIG=release`, `make eval-report RUN_ID=<run_id>`, `python scripts/ci/release_gate.py validate-eval --eval-manifest artifacts/eval/release-evidence.json --expected-commit $(git rev-parse HEAD)`, `make test-security`, `make test-faults`, `make load`, `pnpm verify all`.
   - **Artifacts (`artifacts/eval/<run_id>/` & `artifacts/wp11/`):** `manifest.json`, `metrics.json`, `per_slice.csv`, `errors.jsonl`, `latency.json`, `cost.json`, `report.md`, `ablation-8variants.md`, `security-suite-report.json`, `fault-injection-report.json`, `k6-load-report.json`.

---

### WP12: Full Observability, GCP Terraform/GKE Deployment, Backup/Restore Drill, Runbooks & Release Gate

1. **Dependencies & Worktree Isolation**
   - **Depends on:** Starts incrementally at `WP01`; finalizes after `WP01`..`WP11` pass all gates on `main`.
   - **Worktree:** `../wt-wp12-ops` (branch `feat/wp12-ops`).
   - **`OWNED_FILES`:** `infra/docker/**`, `infra/terraform/**`, `infra/k8s/**`, `infra/observability/**`, `.github/workflows/{evaluation,deploy}.yml`, `scripts/{bootstrap,seed,smoke,backup,restore}/**`, `docs/runbooks/01-*.md`..`07-*.md`, `docs/adr/0010-*.md`, `docs/demo/**`, `docs/release-checklist.md`, `README.md`.
   - **`FORBIDDEN_FILES`:** Bypassing CI gates or modifying golden test labels in `datasets/manifests/**`.
2. **Exact Scope**
   - **Modules:** `M10` (AI Observability & Operations), `X01` (Deployment, CI/CD, Backups, Recovery).
   - **Database Tables (§5.3):** Cross-table backup/restore integrity checks across all 66 tables, plus read-only operational verification over `jobs`, `outbox_events`, `stock_balances`, `stock_movements`, `audit_events`, `ai_usage_events`, `eval_runs`.
   - **Endpoints & Infrastructure:** `/health/live`, `/health/ready` (granular capability degradation: AI degraded, index stale, provider outage without breaking exact SQL/procurement), internal Prometheus `/metrics`, OTel Collector -> Prometheus/Grafana/Tempo, Langfuse trace linkage, GCP Terraform + GKE manifests (plus cost-limited single-node demo profile & explicit `terraform destroy` guide).
3. **Invariants, ADRs & Acceptance Tests**
   - **Invariants:** `INV-04`, `INV-08`, `INV-10`, `INV-12` (full system verification).
   - **ADRs:** `ADR-0002`, `ADR-0010`, `ADR-0011`.
   - **Acceptance Tests:** `AT-37` (full backup/restore drill: restore PostgreSQL to isolated environment, restore MinIO/GCS referenced objects, verify SHA256 checksums, rebuild Qdrant collection from SQL, replay safe outbox/jobs, reconcile stock balances against movements, run smoke suite), plus full final regression across `AT-01`..`AT-40` and canonical demo script (`spec.md` §22.3).
4. **Copy-Pasteable Lauren Tan Agentic Engineering Prompt (`WP12`)**

```text
OUTCOME: Deliver WP12 in worktree `wt-wp12-ops`: production-oriented observability as code (W3C `traceparent` + async span links, OTel Collector, Prometheus, Grafana 6 dashboards, deduplicated alert rules, Langfuse trace linkage with redacted payloads), GCP Terraform + GKE deployment manifests (plus budget-limited single-node demo profile and teardown docs), `.github/workflows/{evaluation,deploy}.yml` with immutable image digests + CycloneDX SBOM + Trivy scans, all 7 operational runbooks (`docs/runbooks/`), executed backup/restore drill (`AT-37`), full `AT-01`..`AT-40` final regression, and evidence-linked `docs/release-checklist.md`.

BEFORE IMPLEMENTATION:
1. Read `docs/spec (5).md` (§§18.1-18.4, 19.1-19.5, 22.3-22.4) and `docs/plan/05-verification-and-recheck-loop.md`.
2. Audit all 12 ADRs (`ADR-0001`..`ADR-0012`) so every pinned runtime, model digest, alert threshold, and cloud cost tradeoff is documented accurately.

DURING IMPLEMENTATION:
- Export all 6 Grafana dashboards and all required alert rules (API 5xx, oldest pending job, DLQ > 0, expired leases, outbox lag, index stale, provider 429/5xx, daily budget > 80%, stock ledger mismatch > 0, repeated cross-tenant denials, DB disk, backup failure, calibrated policy regression) as code in `infra/observability/`.
- Verify observability outage resilience: stop OTel/Langfuse containers and prove core business transactions and PostgreSQL `audit_events` continue uninterrupted while metrics alert fires.
- Implement and execute `scripts/backup/` and `scripts/restore/` in an isolated target environment proving `AT-37` end-to-end (SQL restore + object checksum verification + Qdrant rebuild + job/stock reconciliation + `make smoke`).
- Author all 7 runbooks in `docs/runbooks/` (worker crash, provider outage, index corrupt, DB/Redis outage, suspected wrong auto-match, suspected data exposure, backup restore) and complete `README.md` with honest measured results and explicit cloud/stub disclosures.
- PAUSE for Human Operator sign-off before applying any live cloud Terraform/GKE deployment or flipping `CALIBRATED_AUTO_ENABLED`.

VERIFICATION:
- Run `terraform validate`, `trivy config infra/`, `make observability`, `scripts/restore/drill.sh` (`AT-37`), `make smoke`, full `AT-01`..`AT-40` regression, and canonical demo script (`spec.md` §22.3).
- Populate `docs/release-checklist.md` linking every requirement ID (`M01`..`M10`, `X01`), invariant (`INV-01`..`INV-14`), and acceptance test (`AT-01`..`AT-40`) to actual artifact files under `artifacts/`.

DEFINITION OF DONE:
- `AT-37` and full `AT-01`..`AT-40` regression pass verbatim; zero unwaived High/Critical security findings; zero fabricated metrics or unverified cloud claims.
- Independent Verification Agent audits `docs/release-checklist.md` and `artifacts/wp12/` for final Human Operator release sign-off.
```

5. **CLI Verification Commands & Required Evidence Artifacts**
   - **Commands:** `make lint`, `make observability`, `terraform -chdir=infra/terraform validate`, `trivy config infra/`, `scripts/backup/run.sh && scripts/restore/drill.sh`, `make smoke`, `make test && make test-integration && make test-security && make test-faults && make test-e2e`, `pnpm verify all`.
   - **Artifacts (`artifacts/wp12/`):** `at37-backup-restore-drill.log`, `observability-outage-resilience.log`, `grafana-dashboards-export.json`, `trivy-iac-image-scan.json`, `sbom-cyclonedx.json`, `canonical-demo-e2e.log`, `final-regression-at01-at40.json`, `docs/release-checklist.md`.

---

## 4. Phased Work Package Merge Gate vs Final Full-Release Gate (`docs/release-checklist.md`)

Distinguish each Work Package's own runnable evidence from the final full-release integration gate so earlier packages never depend circularly on future modules, while preserving the single full release (`target`):

### 4.1 Per-Work-Package Merge Gate (`WP01`..`WP12`)
A Work Package merges to `main` when an Independent Verification Agent confirms from fresh local/CI artifacts:
1. **Own-Scope Evidence:** All tables, endpoints, invariants, Layer 02 guards, and WP-scoped `AT-*` / `verify-pharmamatch --scope <wp-slice>` assertions owned by that WP pass verbatim with exit code `0`.
2. **Visible Pending-Scenario Ledger:** Any cross-module scenario that depends on later WPs (for example, `AT-01`/`AT-36` document/catalog/PO/review/copilot checks before `WP09`, `AT-15` `apply-purchase-list`/`apply-invoice` before `WP07`/`WP08`, or Journey 8 `AT-35`/`AT-38` before `WP10`/`WP11`) MUST remain explicitly recorded as `pending_wp` in `docs/release-checklist.md` and `artifacts/verify/*/test-results.json`, never silently skipped or marked passed.

### 4.2 Final Full-Release Gate (`docs/release-checklist.md`)
The final release check MUST FAIL if ANY required scenario remains pending. No final release may ship until an Independent Verification Agent confirms all four conditions below with `0` pending scenarios:

1. **Scope Completeness:** All 12 Work Packages (`WP01`..`WP12`), all 11 modules (`M01`..`M10`, `X01`), all 66 PostgreSQL tables (§5.3), and all public/internal endpoints (§13.2, §13.4) implemented and tested without MVP omissions.
2. **Invariant & Acceptance Coverage:** Every invariant `INV-01`..`INV-14` verified across Layer 01 types, Layer 02 static guards, and Layer 03 runtime/formal checks; all 40 acceptance tests `AT-01`..`AT-40` and all 8 `verify-pharmamatch` journeys passing verbatim with `0` pending items and stored evidence under `artifacts/`.
3. **Honest AI & Simulation Boundaries:** `MODEL_MODE=real` held-out frozen `test` evidence (`EVAL_SUITE=all`) passes `scripts/ci/release_gate.py validate-eval` bound to the candidate commit, model versions, policy version, index generation, and dataset SHA256; mandatory component and safety gates (Metrics `1-8`, `10-11`, `14-17`) pass unconditionally; `CALIBRATED_AUTO_ENABLED=false` unless the `CALIBRATED_AUTO` subset alone proves Clopper-Pearson 95% LCB >= 99.5% and `ECE <= 0.05` on the untouched frozen test manifest; `SIMULATION` watermarks present on dispatch, invoices, and exports.
4. **Operational & Security Readiness:** Zero committed secrets (`gitleaks`), zero unwaived Critical/High CVEs (`osv-scanner`, SHA-pinned `trivy`), verified 10-service `staging-release-manifest.json` matching rendered production images (`release_gate.py verify-rendered`), `AT-37` backup/restore drill proven, all 7 runbooks and 12 ADRs (`ADR-0001`..`ADR-0012`) committed, and cloud/staging deployment status reported honestly.
