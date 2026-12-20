# PharmaMatch AI

Production-oriented B2B pharmaceutical document intelligence, hybrid product entity resolution, and auditable procurement platform.

## Verify a document before sourcing

Open **Documents** to check the extracted price, quantity, source and matching decision. The [reliability plan](docs/plan/26-p0-reliability.md) lists the hold conditions. For a row with a conflicting total, claim its task in **Review**, compare the original line with the recorded values and correct only what the source supports. Record the reason and keep rematching enabled. A new revision retains the original evidence. Unclear price basis, unsupported summaries or ambiguous column layouts require a corrected source. A zero price stays on hold without a free-sample policy.

## Source a request within a spending limit

In **Documents**, review a synthetic supplier quote and choose **Create offers**. Specify freight per selected row and verify the tax rate in basis points for rows missing tax. Enter zero only where confirmed. A blank value means unknown.

In **Purchase requests**, open a request, choose **Within budget · verified quotes** and enter a limit in VND. The [buyer workflow](docs/plan/25-buyer-sourcing.md) compares delivered costs for the exact pack, shows available warehouse stock and flags remaining demand. Review the source rows before creating drafts. If evidence changes, recalculate. The limit covers this decision only. The approval, simulated dispatch, receiving and invoice steps remain separate.

Run `make test-integration` for sourcing and `make test-e2e` for the buyer journey. On Windows, if the host reserves port 55431, set `$env:PM_POSTGRES_PORT = '35431'` in PowerShell before starting and testing the stack. The default port is unchanged.

## Watch the demos

| [▶ Product showcase · 1:12](docs/media/product-showcase.mp4?raw=true) | [▶ Narrated walkthrough · 5:03](docs/media/product-walkthrough.mp4?raw=true) |
|---|---|
| [![Would you approve this order?](docs/media/product-showcase.webp)](docs/media/product-showcase.mp4?raw=true) | [![An approver checks the total for PO-1045](docs/media/product-walkthrough.webp)](docs/media/product-walkthrough.mp4?raw=true) |
| See why a strength mismatch blocks a match and how a buyer reviews a Copilot draft. | Follow one purchase through approval, receiving, invoice reconciliation and the audit trail. |

Both videos use synthetic data and are available in **1080p**. The walkthrough includes English narration and captions ([SRT](docs/media/product-walkthrough.srt) · [WebVTT](docs/media/product-walkthrough.vtt)).

> [!IMPORTANT]
> **Independent Portfolio Scope & Safety Disclosure:** This workspace runs strictly on synthetic pharmaceutical catalogs and fixtures under `MODEL_MODE=stub` and `CALIBRATED_AUTO_ENABLED=false` by default. Supplier dispatch uses `SimulationSupplierAdapter` (`SIM-PO-*`), database constraints lock `payment_initiated = false`, and the system makes zero clinical equivalence or dosage claims and has no affiliation with any commercial pharmacy operator.

<details>
<summary>Earlier demo teaser and storyboards</summary>

![Earlier PharmaMatch AI demo teaser](docs/media/pharmamatch-demo-teaser.gif)

[Product intro storyboard](docs/media/intro-contact-sheet.png) · [Full walkthrough storyboard](docs/media/full-demo-contact-sheet.png)

The original local recordings are `PharmaMatch_AI_Product_Intro.mp4`, `PharmaMatch_AI_Full_Demo_A2Z.mp4` and `pharmamatch-live-walkthrough-raw.mp4` under `artifacts/demo/`. They are excluded from Git.

</details>

## Live UI Screenshots (`1440x900 @ 2x Retina`, BuyOps Theme)

| Executive Dashboard & Action Queue | Products, SKUs & Active Qdrant Index (`538/538`) |
|---|---|
| ![Dashboard](docs/media/01-dashboard.png) | ![Catalog and Qdrant Index](docs/media/02-catalog.png) |

| Deterministic Extraction & Evidence Anchors (`92.0%`) | 3-Pane HITL Review & `G01..G11` Safety Gates |
|---|---|
| ![Document Extraction Detail](docs/media/04-document-detail.png) | ![3-Pane HITL Review Center](docs/media/05-review-detail.png) |

| Bounded LangGraph Copilot (`Draft PO` Proposal) | Dual SoD Approvals (`Donut / Bar / Gauge` + Stepper) |
|---|---|
| ![Copilot Draft Proposal](docs/media/06b-copilot-proposal.png) | ![Approvals Queue](docs/media/08-approvals.png) |

| FEFO Lot & Stock Ledger | 3-Way Invoice Reconciliation (`QTY_OVER_RECEIPT` Block) |
|---|---|
| ![Inventory FEFO Ledger](docs/media/09-inventory.png) | ![Three-Way Invoice Reconciliation](docs/media/10-invoices.png) |

| Procurement Reports (`StageProgressBar`) | AI Quality Reports (`StatusDonut` & Token Telemetry) |
|---|---|
| ![Procurement Reports](docs/media/11-reports.png) | ![AI Quality Reports](docs/media/11b-reports-ai.png) |

| Offline AI Evaluations & Method Comparison | Tenant-Scoped Immutable Audit Log |
|---|---|
| ![AI Evaluation Results](docs/media/13-evaluations.png) | ![Audit Log](docs/media/14-audit.png) |

## The Problem: Why Naive LLM/RAG Fails in Pharmaceutical B2B Procurement

Generic document chatbots and cosine-similarity RAG break dangerously on pharmacy B2B workflows:

1. **Lethal & Commercial Semantic Collisions:** Dense embeddings score `Paracetamol 500mg Tablet Box 10x10` near `Paracetamol 650mg XR Capsule Box 3x10`. PharmaMatch AI blocks silent substitutions with **11 deterministic hard identity gates (`G01..G11`)** enforced identically in Python and Go (`INV-01`).
2. **Hostile or Degraded Supplier Files:** Supplier spreadsheets carry formulas (`=CMD|...`), PDFs carry active scripts or prompt-injection text, and scanned invoices suffer stamps, rotation, or handwriting. A networkless quarantine sandbox (`AT-06`), formula-inert `openpyxl(read_only=True, data_only=True)` parsing (`AT-04`), bounding-box/cell anchors (`INV-02`), and safe abstention (`AT-05`) stop malicious or unreadable inputs before downstream execution.
3. **Direct AI Writes & Retry Duplication:** Letting LLM agents or async workers write directly to business tables causes cross-tenant leaks, duplicate orders, and stale overwrites. **Go Core owns 100% of business DB writes** (`INV-03`, `INV-13`) using `lease_until > clock_timestamp()` job fencing (`409 STALE_FENCE`) and human-confirmed expiring `ActionProposal` drafts.
4. **Financial & Supply-Chain Drift:** Floating-point money math, self-approved orders, over-allocated sourcing, quarantined lot release, and double-billed invoices are structurally prevented via **100% integer VND arithmetic** (128-bit largest-remainder proration, `INV-06`), Separation of Duties (`SoD`), FEFO lot ledgers (`INV-08`), and 3-way invoice reconciliation (`INV-09`).

## End-to-End Business Logic & Domain Invariants

1. **Multi-Tenant Zero-Trust Foundation (`WP01-WP02`):** [Go Core](services/core/) (`39,073` LOC across `19` packages) owns all mutations, RBAC, and append-only `audit_events`. PostgreSQL 16 enforces `FORCE ROW LEVEL SECURITY` across **`70/70` business tables** via `*db.TenantTx` (`SET LOCAL ROLE pharmamatch_app`), composite `(tenant_id, id)` foreign keys, and **`0` `BYPASSRLS` roles**. [Next.js BFF](apps/web/) (`32,674` LOC) keeps OIDC tokens strictly server-side. Static linters ([Go](tools/architecture-lint/go_boundaries.go), [Python](tools/architecture-lint/py_ast_guard.py), [Web](tools/architecture-lint/web_token_guard.mjs), [RLS DDL](tools/architecture-lint/rls_ddl_lint.py)) reject boundary leaks at lint time.
2. **Quarantined Ingestion & Fenced Outbox (`WP03`):** Uploads (`<= 25 MiB`, SHA-256 verified, private MinIO via short-lived HMAC capability URLs) enter `QUARANTINED`. Credential-free, network-disabled `worker-scan` rejects **13/13** malicious fixture classes (EICAR, MIME spoofing, zip/XML/pixel bombs, OOXML macros, active/encrypted PDFs) with `0` downstream jobs. Durable Go Dispatcher + Celery (`noeviction` Redis, `task_acks_late=True`, `20s` heartbeat) prevent stale writes under `SIGKILL` (`AT-31`) and Redis `FLUSHDB` (`AT-32`), verified in [JobOutboxLeaseFencing.tla](formal/tla/JobOutboxLeaseFencing.tla).
3. **Multi-Modal Document AI & Atomic Token Budgets (`WP04`):** Parses CSV/XLSX, native PDFs, scanned/mixed PDFs, and EXIF-rotated photos into [DocumentIR v1](contracts/schemas/document-ir.v1.json) with `bboxMilli` and `cellRef` evidence anchors. Flags embedded prompt injections (`AT-30`) and abstains cleanly on untrusted image scans (**60/60** Hyperbots template fixtures). `ModelGateway` reserves atomic daily tenant token budgets before model calls, capped at `<= 1` schema repair and `<= 1` provider fallback (`AT-33`).
4. **4-Branch Hybrid Entity Resolution & 11 Hard Gates (`WP05`):**
   - **Branch 1 (Exact Verified Fast-Path):** Unique verified supplier/SKU identifiers settle as `AUTO_MATCHED` with **`0` vector/LLM calls** (`AT-07`).
   - **Branches 2..4 (Hybrid Retrieval + RRF + Rerank):** Qdrant `tenant_id`-filtered Sparse BM25 + Dense vectors + Vietnamese accent-folded fuzzy similarity fused with application-level `RRF (k=60)` and cross-encoder reranking.
   - **11 Hard Gates (`G01..G11`):** Check Identifier (`G01`), Brand (`G02`), Components (`G03`), exact `math/big.Rat` / `Decimal` Strength & Denominator (`G04`), Form (`G05`), Route (`G06`), Release `IR` vs `XR` (`G07`), Manufacturer (`G08`), Pack Hierarchy (`G09`), Catalog Validity (`G10`), and Evidence (`G11`). `UNKNOWN` never acts as a wildcard. Python and Go achieve **`221/221` (100%) parity** on [gate-test-vectors.jsonl](contracts/identity-rules/gate-test-vectors.jsonl); Go Core re-verifies live SQL `sku_revisions` (`422 MATCH_POLICY_MISMATCH`).
   - **Atomic Qdrant Index Generations:** Indexes `200`-row UUID cursor pages and checks full active-catalog SHA-256 before promotion, preserving the prior generation on mismatch or Qdrant outage (`AT-11`, `AT-34`).
5. **HITL Review Center & Zero-Override (`WP06`):** 3-pane review workspace with 15-minute claim leases, optimistic `If-Match` CAS (`409 CLAIM_CONFLICT`, `AT-12`), and in-transaction membership checks (`AT-36`). Enforces **`INV-14` Zero-Override**: reviewers cannot force-confirm a hard-gate conflict (`422 HARD_GATE_CONFLICT`); OCR fixes require an immutable `row_revision + 1` correction + rematch (`AT-13`). Idempotent `Apply` (`AT-15`) creates offer revisions, purchase requests, or supplier invoice drafts only after all tasks resolve (`AT-14`).
6. **Split Sourcing, SoD Approvals, Lot/FEFO Stock & 3-Way Reconciliation (`WP07-WP08`):** Filters expired/MOQ-invalid offers and locks PR lines with UUID-ordered `FOR UPDATE` (`AT-16`, `AT-17`). PO submission freezes `po_revisions` (`64-hex` `snapshotHash`), blocks self-approval (`403`), requires **2 distinct approvers for orders `>= 20,000,000 VND`** (`AT-18`), and invalidates approvals on edits or expired backing offers (`AT-19`). Partial receipts convert packs to base units (`12 + 8 = 20` packs -> `2,000` units, `AT-21`), block concurrent over-receipt (`AT-22`), isolate expired/damaged lots from FEFO stock (`AT-23`), enforce SoD on returns/adjustments (`AT-24`, **4,855 TLA+ states, 0 errors** in [ProcurementStockLedger.tla](formal/tla/ProcurementStockLedger.tla)), restrict invoice acceptance to Finance (`403` to Buyer, `AT-25`), block `SKU_MISMATCH`, `UNIT_PRICE_VARIANCE`, `QTY_OVER_RECEIPT`, and duplicate billing (`AT-26`), and guard PO closure (`AT-27`).
7. **Bounded Bilingual LangGraph Copilot (`WP09`):** Bilingual VI/EN `StateGraph` (`recursion_limit: 4`, `<= 3` steps, `<= 6` tools/turn, `<= 2` parallel tools, `<= 45s` HMAC-SHA256 `TurnGrant`, **10 allowlisted tools**). Enforces `BOUNDARY` refusal on SQL/role-change/approve/dispatch/pay/dosage queries (`AT-30`), grounded `CLARIFY`/`GAP` answers (`known=false`, `AT-28`), and `ActionProposal` (`<= 5m` TTL, `409 PROPOSAL_STALE`, live RBAC recheck `AT-36`) creating at most one `DRAFT` PO under concurrent confirm (`AT-29`, `AT-39`, **220 TLA+ states, 0 errors** in [CopilotActionProposal.tla](formal/tla/CopilotActionProposal.tla)).

## Concrete 4-Row Supplier Quote Walkthrough

| Raw Quote Row | Pipeline Path & Gates | Outcome | Mechanism Proved |
|---|---|---|---|
| Verified supplier code (`SUP-A-0101`, `20` packs @ `95,000` VND) | Branch 1 Exact SQL -> `G01..G11` `PASS` | `AUTO_MATCHED` | Resolves with `0` embedding/LLM calls (`AT-07`) |
| `AMOX EXAMPLE 500 H100` (missing manufacturer/pack) | Branches 2..4 RRF + `G08`/`G09` flag | `NEEDS_REVIEW` | Reviewer cites page-2 evidence -> `row_revision + 1` -> rematch (`AT-09`, `AT-13`) |
| `PARA EXAMPLE 500MG H100` vs catalog `650mg` SKU | Branches 2..4 -> `G04` Strength `CONFLICT` | `REJECTED_CONFLICT` | `422 HARD_GATE_CONFLICT` blocks auto-match & human override (`AT-08`, `INV-14`) |
| Incomplete generic string without brand or pack | Branches 2..4 -> unresolved identity | `NEEDS_REVIEW` -> `EXCLUDE_ROW` | Explicitly excluded & audited before `Apply` (`AT-14`) |

## System Architecture

```mermaid
flowchart TB
  Browser["Browser (Next.js BuyOps UI, VI/EN)"] --> Web["Next.js App Router BFF (Server OIDC Tokens, SSE Proxy)"]
  Web --> Identity["Keycloak (OIDC Identity Provider)"]
  Web --> GoCore["Go Core API (chi, pgx, sqlc, AuthZ, Integer VND, G01..G11 Verifier)"]
  GoCore --> PG[("PostgreSQL 16 (70 FORCE RLS Tables, Outbox, Stock Ledger)")]
  GoCore --> Obj[("MinIO Object Store (Quarantine & Immutable Blobs)")]
  GoCore --> RCache[("Redis Cache (Tenant-Keyed Read Cache)")]
  GoCore -->|"Signed Internal RPC"| FastAPI["Python FastAPI AI Plane (Hybrid Retrieval, Bounded LangGraph Copilot)"]
  Dispatcher["Go Outbox Dispatcher & Reconciler"] --> PG
  Dispatcher -->|"Fenced Dispatch"| FastAPI
  FastAPI --> Qdrant[("Qdrant (Tenant-Filtered Sparse BM25 & Dense Vectors)")]
  FastAPI --> Gateway["Model Gateway (Atomic Daily Tenant Budget & Bounded Fallback)"]
  FastAPI -->|"Authorized Read Tools (TurnGrant)"| GoCore
  FastAPI -->|"Celery send_task"| RBroker[("Redis Broker (Dedicated Queue, noeviction)")]
  RBroker --> Workers["Non-Root Celery Workers (scan, extract, match, index)"]
  Workers --> Obj
  Workers --> Qdrant
  Workers --> Gateway
  Workers -->|"Claim Lease + Fenced Commit (409 STALE_FENCE)"| GoCore
  GoCore --> OTel["OpenTelemetry Collector (Prometheus, Tempo, Grafana, Redaction)"]
  FastAPI --> OTel
  Workers --> OTel
```

**Contract & Artifact Scale:** `168` OpenAPI 3.1 operations across `142` paths ([core.yaml](contracts/openapi/core.yaml): `144`, [internal.yaml](contracts/openapi/internal.yaml): `16`, [ai.yaml](contracts/openapi/ai.yaml): `8`), `34` zero-drift generated Go/Python/TypeScript client files, `13` SQL migrations, `3` TLA+ specs (`5,075+` checked states), `12` ADRs, `7` runbooks, and `10` non-root release Dockerfiles.

## Measured Local Results (`MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`)

All metrics below come from local synthetic runs documented in [report.md](report.md) and [24-wp12-handoff.md](docs/plan/24-wp12-handoff.md). Stub adapters make no claim about real trained OCR, embedding, or LLM accuracy.

### 1. 8-Method Entity Resolution Ablation (`2,400` Test Rows from `5,000` SKUs / `12,000` Pairs)

Source: `artifacts/eval/comparison/da68cbff1f2c49569dfb4073bdbc10ba/manifest.json` (`1,560` uniquely matchable rows + `600` hard negatives + `120` ambiguous + `120` no-match; reproduce via `make eval-comparison` + `make eval-report RUN_ID=<id>`).

| Method | Top-1 (Uniquely Matchable) | Recall@10 | MRR | Unmatched / Distractor Rows Returned | Queue Rows Sent to Review |
|---|---:|---:|---:|---:|---:|
| `exact_only` | `48.72%` (`0%` on `800` noisy rows) | `48.72%` | `0.487` | `0` | `1,640` |
| `fuzzy_only` | `0.00%` | `0.00%` | `0.000` | `840` | `2,400` |
| `bm25_only` | `39.74%` (`9.85%` on OCR noise) | `100.00%` | `0.574` | `840` | `2,400` |
| `dense_only` | `31.86%` (`7.32%` on reordered) | `98.08%` | `0.532` | `840` | `2,400` |
| `hybrid_rrf` | `24.87%` | `100.00%` | `0.523` | `840` | `2,400` |
| `hybrid_rerank` | `24.87%` | `100.00%` | `0.523` | `840` | `2,400` |
| `hybrid_rerank_gates` | **`100.00%`** (`+51.28 pp` vs `exact_only`) | **`100.00%`** | **`1.000`** | **`60` (`-92.86%`)** | `2,400` |
| `calibrated_policy` | **`100.00%`** | **`100.00%`** | **`1.000`** | **`60` (`-92.86%`)** | **`1,640` (`-31.67%`)** |

- **Zero-LLM Fast-Path & Hard-Negative Safety:** `VERIFIED_IDENTIFIER` resolved **`760/2,400` (`31.67%`)** rows at **`100.0%` precision (`0` errors, `0` vector/LLM calls)**, while `G01..G11` blocked **`100%` (`600/600`)** of dosage/form/release/pack hard negatives from automatic acceptance.
- **Statistical Release Discipline:** Because the synthetic corpus holds only `4` independent group clusters, the one-sided 95% Clopper-Pearson lower bound is **`47.29%`** (below the `>= 598` zero-error independent group requirement), so [release_gate.py](scripts/ci/release_gate.py) locks `candidate_gate = NOT_ELIGIBLE` and keeps `CALIBRATED_AUTO_ENABLED = false`.

### 2. Matching Compute Optimization & Sustained Load Benchmarks

| Benchmark & Scope | Baseline / Phase | Measured Result | Target / SLA | Local Artifact |
|---|---|---|---|---|
| **Exact Match Compute** (`5,000` SKUs, 30 warm calls, in-memory) | `p50 224.48 ms` -> **`15.44 ms` (`14.5x`, `-93.12%`)** | `p95 279.57 ms` -> **`25.96 ms` (`10.8x`, `-90.71%`)** | `<= 150 ms` (`PASS`) | `artifacts/wp11/load/fe7ef13bd1ee435385f4a534518ed79d/matching.json` |
| **4-Arm Hybrid + Gates Compute** (`5,000` SKUs, 30 warm calls) | `p50 1,937.73 ms` -> **`425.56 ms` (`4.6x`, `-78.04%`)** | `p95 2,327.34 ms` -> **`639.77 ms` (`3.6x`, `-72.51%`)** | `<= 1,500 ms` (`PASS`) | `artifacts/wp11/load/fe7ef13bd1ee435385f4a534518ed79d/matching.json` |
| **k6 API Read Load** (`45m35s`, `20..25` VUs, `427` SKUs, `12` CPU / `7.36 GiB`) | `10,188 / 10,188` reads (`3.98..4.98 req/s`) | Inventory `p95 15.7..18.5 ms`; PO `22.7..25.3 ms`; Catalog `39.4..50.0 ms` | `0` errors / `0` `429`s / `0` queued | `artifacts/wp11/load/49ecdf6cf83542208647034f5f437dad/k6-load-report.json` |
| **Async 5-File Worker Batch** (`3x 100`-row XLSX + `2` image PDFs) | API upload ack `281..437 ms` | XLSX end-to-end `16.77..25.89 s`; unreadable PDF abstention `6.66..7.06 s` | `300/300` rows verified | `artifacts/wp11/load/9a3b73b9a67748d4b059ca6e4143ec39/workers.json` |

### 3. Verification, Security & Disaster Recovery Proof

- **Same-Revision Test Suites:** `Go -race`, `94` AI unit tests, `105` Web Vitest tests, `12` contract tests (`34/34` generated client files in sync), `226` data/Go-parity tests (`7` skipped requiring `DP_INTEGRATION=1`), `32+` live integration tests (`WP01..WP11`), `9` security suites (`+12` subtests), `3` fault-injection tests, and **`8/8` bilingual (VI/EN) Playwright journeys** (`0` console errors, `0` automated `axe-core` WCAG 2.2 AA violations across desktop and `375px` mobile).
- **Security & Hardened Packaging:** **`0` CVEs** across `5` lockfiles (`873` packages via `osv-scanner`), **`0` secrets** across `20` tracked source directories (`gitleaks`), **`10/10` non-root Docker images** (`1000:1000` / `65534:65534`, rebuilt in `52 s`).
- **Observability & DR Drill (`AT-37`):** `9/9` Prometheus targets `up`, `6` Grafana dashboards (`37` queries), Core/AI `/health/ready` stays HTTP `200` when the OTLP collector is down; backup/restore drill restored `70` FORCE RLS tables, **`1,364` MinIO objects**, rebuilt `2` Qdrant tenant indexes (`538/538` and `25/25` SKUs, `stale: false`), redrove `2` jobs, and reconciled **`81/81` stock balances against `114` stock movements (`0` discrepancies)** in `625.6 s`.

## Repository Layout

- [services/core/](services/core/): Go transactional API (`chi`, `pgx`, `sqlc`), outbox dispatcher/reconciler, integer VND math, `G01..G11` verifier, receiving/inventory/invoicing, and Copilot gateway.
- [services/ai/](services/ai/): FastAPI AI plane (`10,679` LOC across `50` files), Celery workers (`scan`, `extract`, `match`, `index`), [model-manifest.json](services/ai/model-manifest.json), Qdrant indexer, and bounded LangGraph Copilot.
- [apps/web/](apps/web/): Next.js App Router BFF + BuyOps UI keeping OIDC tokens server-side with tenant-scoped query keys.
- [contracts/](contracts/): Authoritative OpenAPI 3.1 specs, JSON/event schemas, `221` `G01..G11` parity vectors, and generated Go/Python/TypeScript clients.
- [db/migrations/](db/migrations/): PostgreSQL 16 schema migrations `0001..0013` enforcing `FORCE ROW LEVEL SECURITY`.
- [formal/tla/](formal/tla/): TLA+ specs for job lease fencing, procurement stock ledger, and Copilot `ActionProposal`.
- [evaluation/](evaluation/), [datasets/](datasets/), [data/](data/): M09 8-method comparison harness, synthetic generators, dbt/Dagster pipeline, and [release_gate.py](scripts/ci/release_gate.py).
- [infra/](infra/) & [tests/](tests/): Hardened `10`-image Dockerfiles, Kustomize overlays, Terraform GCP/GKE modules, OTel/Prometheus/Grafana stack, and cross-stack test suites.
- [docs/](docs/) & [report.md](report.md): [Specification](docs/spec%20(5).md), [Design System](docs/design%20(2).md), [Local Demo Guide](docs/demo/README.md), [Release Evidence](docs/release-checklist.md), and [WP01-WP12 Acceptance Report](report.md).

## Quickstart & Verification Commands

Requires Docker Compose v2, Go 1.27.5, Python 3.12, `uv`, Node 22.14+, Corepack, and Make. Configure [.env.example](.env.example) for local execution and follow [docs/demo/README.md](docs/demo/README.md) for synthetic demo accounts.

```bash
make bootstrap && make up && make migrate && make seed && make health
make lint && make test && make test-contract && make test-integration
make test-security && make test-faults && make test-e2e && make smoke
make dp-lint dp-test && make eval-comparison && make load LOAD_ARGS="--profile check"
python scripts/ci/verify_plan_and_cicd.py --repo-root .
make down
```

| Mode | Configuration | Behavior & Verification Scope |
|---|---|---|
| **Stub (Default)** | `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false` | Zero external API spend; verifies contracts, workflows, RLS isolation, `G01..G11` parity, budget reservation, and UI/E2E deterministically. |
| **Real Providers** | `MODEL_MODE=real` + provider keys + sealed test split | Runs actual OCR, BGE-M3 embeddings, cross-encoder reranker, and LLM extraction/Copilot; required for `AT-38` before any calibration gate review. |

### Real Provider & Public Data Acquisition Mode (`MODEL_MODE=real`, `DP_SOURCE_MODE=real`)

- **Configuration Template:** Copy [.env.real.example](.env.real.example) to gitignored `.env.real` with `DEEPSEEK_API_KEY`, optional `GEMINI_API_KEY` fallback, `SILICONFLOW_API_KEY` (`BAAI/bge-m3` + `BAAI/bge-reranker-v2-m3`), and host OCR bridge URL.
- **Host OCR Bridge:** Start `py -3.12 scripts/ocr_bridge/server.py` to serve local PaddleOCR (`TextDetection` + `TextRecognition` with pre-warmed startup) to `services/ai` and Docker workers (`OCR_BRIDGE_URL`).
- **Public Vietnamese Data Acquisition (`DP_SOURCE_MODE=real`):** Enables [real-public-registry.json](datasets/sources/real-public-registry.json) for public DAV endpoints (`vn_dav_registration`, `vn_dav_tender`, `vn_dav_changes`) and manual MC-OCR directory intake (`vn_mcocr`) via [http_fetcher.py](data/src/pharmamatch_data/acquisition/http_fetcher.py) and [real_public.py](data/src/pharmamatch_data/normalization/real_public.py) while keeping default `DP_SOURCE_MODE=synthetic` and private sources locked.
- **AT-38 Real Evaluation Harness:** Run `services/ai/.venv/Scripts/python.exe evaluation/scripts/run_real_eval.py --lane all --max-docs 30 --start-bridge` (results written to [report.md](artifacts/eval/real-at38/report.md)). Stub metrics never substitute for real providers, and `AT-38` remains open as a release gate until `SILICONFLOW_API_KEY` retrieval evaluation and sealed independent audit complete.

## Architecture Decisions, Runbooks & Open Release Gates

- **ADRs (`0001..0012`):** [0001 Boundaries](docs/adr/0001-service-boundaries.md), [0002 Dependencies](docs/adr/0002-dependency-matrix.md), [0003 Outbox/Jobs](docs/adr/0003-durable-jobs-and-outbox.md), [0004 Catalog](docs/adr/0004-catalog-identity.md), [0005 Copilot](docs/adr/0005-copilot-bounded-tool-execution.md), [0006 Extraction/Budgets](docs/adr/0006-document-extraction-and-budgets.md), [0007 Hybrid Matching](docs/adr/0007-hybrid-matching-and-identity-gates.md), [0008 HITL Review](docs/adr/0008-hitl-review-and-zero-override.md), [0009 Tenant AuthZ](docs/adr/0009-tenant-authorization.md), [0010 Procurement/SoD](docs/adr/0010-procurement-approvals-and-dispatch.md), [0011 Receiving/3-Way](docs/adr/0011-receiving-inventory-and-reconciliation.md), [0012 VND/Simulation](docs/adr/0012-money-and-simulation.md).
- **Operational Runbooks (`01..07`):** [01 Worker Crash](docs/runbooks/01-worker-crash-restart.md), [02 Provider Outage](docs/runbooks/02-provider-outage-rate-limit.md), [03 Index Corrupt](docs/runbooks/03-index-stale-corrupt.md), [04 DB/Redis Outage](docs/runbooks/04-db-redis-outage.md), [05 Unsafe Match](docs/runbooks/05-suspected-incorrect-auto-match.md), [06 Data Exposure](docs/runbooks/06-suspected-data-exposure.md), [07 Backup/Restore](docs/runbooks/07-backup-restore.md).
- **Open External Release Gates:** `preflight.py --strict-release` intentionally blocks release until `AT-38` completes outside the local stub sandbox (`>= 100` independently authored matching cases, `>= 30` independently audited documents, frozen `datasets/manifests/frozen-test.sha256`, `evaluation/configs/release.yaml`, `MODEL_MODE=real` evaluation), along with external Langfuse trace ingestion (populating the 5 live-traffic Grafana panels), manual assistive-technology WCAG 2.2 AA review, hosted GitHub Actions CI verdict on a pushed SHA, and separately authorized GCP/GKE deployment.

## AI processing traces

Open **Processing jobs** at `/operations/jobs` as an Admin or Auditor. Choose a document, job or request ID and submit its exact value. If an audited request ID belongs to multiple records, switch to the document or job ID. Expand a row to see confidence, source counts, candidate scores and blocking gates. Admins can open a dead-letter job and confirm a retry with a reason. See the [trace plan](docs/plan/27-ai-observability.md).
