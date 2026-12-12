# 00: Master Executive Plan for PharmaMatch AI

> **Project:** `pharmamatch-ai` (Intelligent Document Processing, Pharmaceutical Entity Resolution & Auditable B2B Procurement Platform)
> **Phase:** Planning & CI/CD Foundation (no application code written yet; local 7-gate CI/CD validators pass, hosted green CI requires a passing GitHub Actions `ci-verdict` run on the pushed revision)
> **Evidence Labels:** `measured` = observed directly from local files, live crawls, or command runs; `inferred` = architectural derivation; `target` = specification acceptance threshold not yet benchmarked on code.

---

## 1. Executive Thesis & Strategic Positioning

Applying for the **Applied AI Engineer** role at **Buymed (`thuocsi.vn`)** requires proving far more than prompt wrapping or a basic RAG chatbot. Live job postings (`measured`, 2026-12-12) state that Buymed serves **35,000+ pharmacies, clinics, and hospitals** across Vietnam and Southeast Asia, seeks Applied AI engineers to build **Python/FastAPI AI services** (OCR, document processing, product matching, LLM/RAG workflows) integrating with existing **Golang backends and Next.js frontends**, lists technologies such as **PostgreSQL, Redis, Qdrant, Kubernetes, and GCP** among examples of desirable experience, and evaluates candidates on *"3+ years of professional software development experience, including hands-on AI application development or substantial equivalent production project experience."* `PharmaMatch AI` selects PostgreSQL RLS, Redis/Celery, Qdrant, LangGraph, and GCP/GKE/Terraform as deliberate **project architecture choices** aligned with those role and desirable-experience signals rather than claiming them as verified internal Buymed infrastructure.

`PharmaMatch AI` is engineered to satisfy that *"substantial equivalent production project experience"* bar by uniting four pillars:

1. **Exact Domain Fit (`Buymed` B2B Pharma Supply Chain):** Solves real pharmaceutical procurement bottlenecks (messy multi-sheet quotes, scanned invoices, Vietnamese/English drug name fragmentation, exact SKU entity resolution where a `500 mg` vs `650 mg` mistake is unsafe, multi-supplier offer comparison, lot/expiry receiving, and three-way invoice reconciliation) using 100% synthetic data (`spec (5).md` §0).
2. **Production Polyglot Architecture:** Go modular transactional core (`core-api` + `core-dispatcher`) owns multi-tenant RLS persistence, integer VND math, idempotency, outbox/lease fencing, and approvals; Python (`ai-api` + isolated Celery workers) owns Docling/PaddleOCR, BGE-M3 dense/sparse retrieval, reranking, LangGraph bounded workflows, and M09 statistical evaluation; Next.js App Router + BuyOps Warm Minimal design system owns human-in-the-loop operational review.
3. **Environment Engineering (Lauren Tan Poteto 5-Layer Pyramid):** Instead of relying on fragile prompts and manual line-by-line review, the repository makes invalid states unrepresentable (`Layer 01`), replaces prose reminders with static/contract/architecture CI checks (`Layer 02`), verifies features via real runtime Feature Maps + formal/property invariants + statistical AI evals (`Layer 03`), keeps `AGENTS.md` lean (`Layer 04`), and reserves human review for high-consequence boundaries (`Layer 05`).
4. **OpenClaw-Inspired CI/CD Foundation (Installed Today):** Smart `preflight.py` diff and manifest scoping, draft-aware PR cancellation, `main` parity-slot coalescing, least-privilege `permissions: { contents: read }`, fork-PR secret isolation, single `ci-verdict` branch-protection aggregator, M09 evaluation regression workflow, immutable digest + SBOM/provenance deploy pipeline, and a scheduled Verification Factory.

---

## 2. Hard Scope Lock & Non-Goals

### 2.1 Current Deliverable Scope (Now)
- **In Scope Now (`measured`):** Buymed intelligence synthesis, complete planning & verification suite in `docs/plan/`, SHA-pinned OpenClaw-inspired `.github/workflows/` + `.github/dependabot.yml` + `.github/CODEOWNERS`, runnable `scripts/ci/{preflight.py,release_gate.py,verify_plan_and_cicd.py,original-inputs.sha256}`, and multi-pass audit verification.
- **Explicitly Deferred Until Next Execution Phase:** Application code (`apps/web`, `services/core`, `services/ai`, `contracts/`, `db/migrations/`, `datasets/`, `infra/terraform/`).

### 2.2 Full-Release Product Scope Lock (`WP01`-`WP12`, No MVP Corner-Cutting)
Per `spec (5).md` §0 and §21, all 11 modules (`M01`-`M10` + `X01`) and 12 Work Packages (`WP01`-`WP12`) constitute one full release. Work packages define dependency ordering, never permission to skip security, evaluation, receiving, or invoice reconciliation.

**Explicit Product Non-Goals (`spec (5).md` §1.4):**
- No public consumer marketplace, B2C storefront, or patient accounts.
- No clinical prescribing, dosage advice, drug-interaction checking, or clinical therapeutic substitution (matching means **identical commercial SKU** only).
- No real supplier EDI, real emails/webhooks to external vendors, real payment gateways, credit lending, or legal/tax filing compliance claims.
- No copying of Buymed or BuyOps logos, internal hostnames, or proprietary catalog/pricing records.

---

## 3. System Topology & Authority Boundaries

```mermaid
flowchart TB
    Browser["Browser (Next.js App Router + BuyOps Tokens)"] --> BFF["Next.js Web / BFF (apps/web)"]
    BFF --> CoreAPI["Go Core API (services/core/cmd/api)"]
    CoreAPI --> PG["PostgreSQL + pg_trgm + Force RLS"]
    CoreAPI --> Obj["Object Storage (MinIO / GCS Quarantine & Artifacts)"]
    CoreAPI --> Cache["Redis Cache (Tenant-Scoped Read Cache)"]
    CoreAPI -->|"Internal Signed RPC"| AIAPI["FastAPI AI Service (services/ai)"]
    AIAPI --> Qdrant["Qdrant (Dense + Sparse Vectors, Tenant-Filtered)"]
    AIAPI --> Gateway["Model Gateway (OpenAI / Gemini / Stub + Budget Cap)"]
    AIAPI -->|"Authorized Read Tools"| CoreAPI
    Dispatcher["Go Outbox Dispatcher & Reconciler"] --> PG
    Dispatcher -->|"Publish Bridge"| AIAPI
    AIAPI --> Broker["Redis Broker (Dedicated, No Eviction)"]
    Broker --> Workers["Isolated Celery Workers (scan, ocr, extract, match, index, general)"]
    Workers --> Obj
    Workers --> Qdrant
    Workers --> Gateway
    Workers -->|"Claim Lease / Heartbeat / Fenced Commit"| CoreAPI
    CoreAPI --> OTel["OTel Collector -> Prometheus / Grafana / Tempo"]
    AIAPI --> OTel
    AIAPI --> Langfuse["Langfuse AI Traces & Eval Runs"]
```

**Core Ownership Invariant (`inferred` from `ADR-0001` & `ADR-0003`):**
- **Go Core** is the sole writer to PostgreSQL business tables.
- **Python AI & Workers** compute untrusted proposals and commit results strictly via fenced internal Go Core APIs (`POST /internal/v1/jobs/:id/complete`).
- **Qdrant** is a rebuildable projection; every retrieved candidate ID is rehydrated and verified against PostgreSQL before any decision (`INV-02`).

---

## 4. Complete Module & Scope Inventory (`M01`-`M10`, `X01`)

| Module ID | Name | Primary Owner | Key Acceptance Scenarios (`target`) | Plan Deep-Dive |
|---|---|---|---|---|
| `M01` | Pharmaceutical Product Catalog | Go Core + Web | `AT-02`, `AT-03`, `AT-11`, `AT-34` | [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) |
| `M02` | AI Document Processing | Python Workers (`scan`, `ocr`) | `AT-04`, `AT-05`, `AT-06`, `AT-31` | [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) |
| `M03` | Intelligent Data Extraction | Python (`extract`) + Schemas | `AT-04`, `AT-05`, `AT-13`, `AT-33` | [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) |
| `M04` | Intelligent Product Matching | Python (`match`) + Go Gate Verifier | `AT-07`..`AT-11`, `AT-13`, `AT-34`, `AT-38` | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md) |
| `M05` | Human-in-the-Loop Review | Go Core + Next.js 3-Pane UI | `AT-12`..`AT-15` | [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md) |
| `M06` | AI Procurement Copilot | LangGraph + Go Typed Read Tools | `AT-28`..`AT-30`, `AT-36`, `AT-39` | [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) |
| `M07` | Procurement, Receiving & Invoice | Go Core Transactional Engine | `AT-15`..`AT-27` | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md) |
| `M08` | Asynchronous Processing | Go Outbox + Redis/Celery + Leases | `AT-20`, `AT-31`..`AT-34`, `AT-39` | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md) |
| `M09` | AI Evaluation & Golden Dataset | Python Eval Harness + CI Gate | `AT-38` | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md) |
| `M10` | AI Observability & Operations | OTel + Langfuse + Prometheus + Runbooks | Operational SLOs & Alerts | [06-cicd-and-devops-blueprint.md](./06-cicd-and-devops-blueprint.md) |
| `X01` | Platform, Multi-Tenant RLS & CI/CD | Go Auth/RLS + GitHub Actions + GCP | `AT-01`, `AT-35`..`AT-37`, `AT-40` | [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md), [06-cicd-and-devops-blueprint.md](./06-cicd-and-devops-blueprint.md) |

---

## 5. Non-Negotiable Business Invariants (`INV-01`..`INV-14`)

Every invariant below is enforced structurally (Layer 01-03), never by prompt trust alone (full verification mapping in [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md)):

| ID | Non-Negotiable Rule | Structural Enforcement Anchor |
|---|---|---|
| `INV-01` | Never auto-accept conflicting or unknown critical product identity (strength, ingredient, dosage form, route, release type, manufacturer, pack). | Shared Go/Python `contracts/identity-rules/shared-test-vectors.jsonl` + Go fail-closed gate verifier |
| `INV-02` | Every accepted product row carries canonical `sku_id`, `sku_revision_id`, extraction revision, and traceable evidence/review decision. | PostgreSQL NOT NULL + composite `(tenant_id, id)` FK + immutable `row_revisions` |
| `INV-03` | LLM output is an untrusted proposal; Go Core validates all mutations and calculates final money; LLM never executes SQL. | Zero DB credentials in `services/ai`; typed Go tool endpoints only |
| `INV-04` | Uploads, retries, webhooks, or Copilot replays never create duplicate business mutations. | `idempotency_keys` table + `fence_token` CAS + unique domain keys |
| `INV-05` | Ordered, approved, and received quantities are positive integral ordering packs verified against catalog/offer pack revisions. | `CHECK (qty > 0)` + immutable `sku_pack_levels` conversion snapshot |
| `INV-06` | Money uses integer VND (`BIGINT`) with explicit half-up tax and largest-remainder proportional allocation; zero float math. | `VndAmount` typed wrapper + Go `golangci-lint` ban on float money |
| `INV-07` | Submitted/approved PO snapshots are immutable; any material edit invalidates approval and requires a new revision/re-approval. | Immutable `po_revisions` + `snapshot_hash` check on approve/dispatch |
| `INV-08` | Goods receipt is atomic: creates immutable `stock_movements`, updates balances and PO state; no negative available stock; no over-receipt. | Deterministic `SELECT ... FOR UPDATE` row locking + `CHECK (available <= on_hand AND available >= 0)` |
| `INV-09` | Invoice acceptance requires approved dispatch/receipt evidence, no over-allocation, and resolved discrepancies; never triggers payment. | `invoice_allocations` row locks + `reconciliation_issues` blocking gate |
| `INV-10` | Tenant, actor, revision, reason, timestamp, and trace ID are recorded on impactful mutations; audit history is append-only. | `audit_events` INSERT-only privileges for app role |
| `INV-11` | Prompt injection or malicious documents cannot elevate permissions, alter policy, fetch external URLs, or execute code/formulas. | Sandboxed non-root parser, tool allowlist with `additionalProperties: false`, Excel formula escaping |
| `INV-12` | Every AI metric and decision binds exact model, prompt, parser, index, and policy versions; calibration never overrides hard gates. | `document_runs` & `match_runs` immutable version manifests |
| `INV-13` | AI never auto-approves POs, posts goods receipts, accepts invoices, adjusts stock, or dispatches real supplier orders. | Separate authenticated user confirmation + `SimulationSupplierAdapter` only |
| `INV-14` | A rejected match never becomes valid via one-click override; corrections repair evidence/identity and re-run validation. | `review_actions` requires new `row_revision` + full Go gate re-check |

---

## 6. Architecture Decision Records Registry (`ADR-0001`..`ADR-0012`)

All 12 ADRs mandated by `spec (5).md` §23.2 are locked into the execution roadmap (`WP01`-`WP12`):

| ADR | Locked Architectural Decision | Primary WP |
|---|---|---|
| `ADR-0001` | Modular Go Core + separate Python AI/workers (no per-feature microservice sprawl); Go owns business truth. | `WP01` |
| `ADR-0002` | Pinned dependency, runtime, container digest, and model artifact SHA256 matrix with license checks. | `WP01` |
| `ADR-0003` | PostgreSQL durable job ledger + transactional outbox + dedicated Redis/Celery broker with monotonic `fence_token`. | `WP03` |
| `ADR-0004` | Exact commercial SKU identity rules and synthetic-only portfolio data boundary; zero clinical substitution. | `WP02` |
| `ADR-0005` | Qdrant hybrid candidate retrieval (BM25 sparse + BAAI/bge-m3 dense + pg_trgm fuzzy), app-side RRF, BAAI/bge-reranker-v2-m3. | `WP05` |
| `ADR-0006` | Deterministic spreadsheet/native PDF parser first, Docling + PaddleOCR fallback in isolated worker images, multimodal crop last resort. | `WP04` |
| `ADR-0007` | Statistical calibration/abstention policy: one-sided Clopper-Pearson 95% lower bound >= 99.5%, fail-closed `CALIBRATED_AUTO_ENABLED=false`. | `WP05`, `WP11` |
| `ADR-0008` | Single bounded LangGraph workflow (max 3 planning steps, 6 tools, 45s deadline) + Go action proposals vs autonomous multi-agent chat swarm. | `WP09` |
| `ADR-0009` | OIDC Authorization Code + PKCE, PostgreSQL `FORCE ROW LEVEL SECURITY` (`SELECT set_config('app.current_tenant_id', $1, true)`), tenant-scoped Qdrant/MinIO/Redis keys. | `WP01` |
| `ADR-0010` | GCP GKE default for perpetual Celery/dispatcher workers + cost-capped single-node/Cloud Run demo alternative + verified backup/restore. | `WP12` |
| `ADR-0011` | Pluggable `ModelGateway` (OpenAI primary, Gemini fallback, deterministic `stub` for CI/fork PRs), PII redaction, atomic token budget cap. | `WP04`, `WP09` |
| `ADR-0012` | Integer VND arithmetic, half-up tax rounding, largest-remainder proportional invoice allocation, `SimulationSupplierAdapter` dispatch boundary. | `WP07`, `WP08` |

---

## 7. Master Definition of Done

### 7.1 Planning & CI/CD Phase DoD (Scoped Local vs Hosted Gates)
- [x] Git repo initialized with `.gitignore` and all 4 original user docs preserved intact (verified by byte-exact SHA256 in `scripts/ci/original-inputs.sha256`).
- [x] All 10 authoritative plan documents in `docs/plan/` authored, cross-linked, privacy-clean, and traceable via authoritative mapping tables (`M01..M10/X01`, `INV-01..14`, `WP01..12`, `AT-01..40`, `ADR-0001..12`, `Layer 01..05`, and all Buymed JD competencies, excluding review/audit reports from coverage counts).
- [x] All 4 GitHub Actions workflows (full 40-char commit SHA pinning) + `dependabot.yml` + `CODEOWNERS` + `preflight.py` + `release_gate.py` + `verify_plan_and_cicd.py` pass local multi-pass deterministic validation (`0` errors).
- [ ] Hosted GitHub Actions `ci-verdict` (including `secret-and-sca-scan` with SHA-pinned `aquasecurity/trivy-action`) passes on the exact pushed revision before opening the first `WP01` pull request (`H1`).

### 7.2 Full-Release Implementation Phase DoD (`target`, post-WP12)
- Every work package `WP01`-`WP12` implemented end-to-end with real PostgreSQL RLS, Qdrant, Redis/Celery, MinIO, OIDC, Next.js BuyOps UI, and OTel/Langfuse instrumentation.
- All 40 acceptance scenarios (`AT-01`..`AT-40`) pass in CI and local `make up` fresh-start demo.
- `verify-pharmamatch` Feature Map CLI produces verified screenshots, API traces, and DB invariant checks for all 8 user journeys.
- M09 Golden Dataset held-out evaluation report published with real measured metrics, dataset SHA256 manifests, and honest disclosure of `CALIBRATED_AUTO_ENABLED` gate status.
