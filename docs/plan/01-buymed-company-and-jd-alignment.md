# 01. Buymed Company Intelligence, B2B Pharma Domain Pain Points & JD-to-PharmaMatch Alignment

> **Document Role:** Strategic company intelligence, generalized B2B pharmaceutical domain analysis, and 1-to-1 job description traceability for `PharmaMatch AI`.
> **Date:** 2026-12-12
> **Related Plans:** [Master Plan](./00-master-executive-plan.md) | [Poteto Agentic Architecture](./02-poteto-agentic-architecture.md) | [Work Packages Roadmap](./03-work-packages-execution-roadmap.md) | [UI/UX & Feature Map](./04-ui-ux-design-and-feature-map.md) | [Verification Loop](./05-verification-and-recheck-loop.md) | [CI/CD Blueprint](./06-cicd-and-devops-blueprint.md) | [Career Playbook](./07-career-portfolio-execution-playbook.md)
> **Source Baseline:** Public `buymed.com`, public `thuocsi.vn`, live BeBee/ITviec Applied AI Engineer postings, [Buymed_Applied_AI_Engineer_JD.md](../Buymed_Applied_AI_Engineer_JD.md), and `docs/spec (5).md` (§0, §1, §5-§23).

## Evidence & Ethical Scope Boundary

Every statement in this plan is explicitly separated into three non-overlapping domains and tagged by evidence class (`measured`, `inferred`, or `target`):

1. **Domain A - Public Buymed Intelligence (`measured`):** Verifiable public facts collected on 2026-12-12 from `buymed.com`, `thuocsi.vn`, public Series B disclosures, and live Applied AI Engineer job postings (BeBee / ITviec).
2. **Domain B - Generalized B2B Pharmaceutical Supply Chain Operations (`inferred`):** Industry-level operational pain points common to high-volume Southeast Asian B2B medical marketplaces. Strictly anonymized and domain-level: zero proprietary endpoints, zero internal hostnames, zero real pharmacy records, and zero confidential catalog codes.
3. **Domain C - `PharmaMatch AI` Synthetic Portfolio Architecture (`target`):** Independent portfolio specification defined in `docs/spec (5).md` (§0). Not an internal Buymed system or API. Uses synthetic catalog, supplier, and invoice fixtures (`SYN-PM-*`, `SUP-A-*`), executes simulated procurement only, and makes zero clinical, prescription, or drug-substitution claims.

---

## 1. Buymed Company Intelligence (`measured`)

### 1.1 Vision, Mission & Founding Market Thesis

- **Vision / Tagline (`measured`, `buymed.com`):** *"Empowering Better Healthcare Everyday & Beyond."*
- **Mission (`measured`, `buymed.com`):** Leverage technology, innovation, and data to build a seamless, intelligent pharmaceutical supply chain connecting manufacturers, distributors, hospitals, pharmacies, and patients for faster, fairer, and more efficient access to healthcare.
- **Structural Problem Solved (`measured`, `buymed.com`):** Traditional Southeast Asian pharmaceutical distribution ran on offline wholesale hubs, fragmented sourcing, inconsistent pricing (*"Mỗi nơi một giá"*), and relationship-gated inventory where access depended on *"who you know"* rather than product availability. Founded in 2017/2018 (Singapore headquarters expanding across Vietnam and Southeast Asia; `500+` employees), Buymed digitizes this supply chain end to end.
- **Three Core Pillars (`measured`, `buymed.com`):**
  - **Partnership:** `200+` global pharmaceutical partners connected directly into the supply network.
  - **Innovation:** Technology- and data-driven supply chain orchestration across sourcing, catalog, pricing, and fulfillment.
  - **Infrastructure:** Nationwide cold-chain-aware fulfillment processing thousands of B2B orders daily with strict SLA precision.

### 1.2 Dual Product Ecosystem (`measured`)

| Product Line | Segment | Operational Role (`measured`) | Engineering Surface (`inferred`) |
|---|---|---|---|
| **Buymed App (`thuocsi.vn`)** | B2B Marketplace | All-in-one ordering platform for pharmacies, clinics, and hospitals to discover products, compare distributor offers, and procure directly with transparent pricing and delivery tracking. | Multi-seller catalog governance, regional offer pricing, SKU matching, VAT invoicing, order/fulfillment pipelines. |
| **Circa** | O2O Retail Pharmacy | Company-owned and franchised B2C pharmacy network modernizing traditional retail pharmacies via data-driven insights, systematic supply chain replenishment, and upgraded SOPs across customer service and marketing. | Demand replenishment, inventory visibility, standardized store catalog, automated procurement workflows. |

### 1.3 Operational Scale, Logistics & Compliance Footprint (`measured`)

| Dimension | Verified Public Metric (`measured`) | Source |
|---|---|---|
| **Catalog & Supply Depth** | `>35,000` genuine pharmaceuticals, supplements, medical supplies, and devices from manufacturers and `>2,000` distributors (`>30,000` SKUs across `>1,000` sellers also cited on public storefront cards) | `thuocsi.vn` |
| **Healthcare Buyer Network** | `35,000+` pharmacies, clinics, and hospitals across all `63` provinces of Vietnam | Live JD / `thuocsi.vn` |
| **Fulfillment Infrastructure** | `3` central fulfillment hubs totaling `18,000 m2` (Ho Chi Minh City, Hanoi, Binh Duong) + `120` nationwide delivery hubs | `thuocsi.vn` |
| **Delivery SLAs** | HCMC & Hanoi: orders before `09:00` same-day; `09:00-14:00` next morning; after `14:00` next day. Other provinces: `3-5 days` | `thuocsi.vn` |
| **Freight & Return Policy** | Free shipping for orders `>= 2,000,000 VND` (`100,000 VND` fee below threshold). Returns: `5 days` standard, `24 hours` cold-chain/frozen, `30 days` quality-related | `thuocsi.vn` |
| **Regulatory Onboarding** | Mandatory verification of `GDP` (Good Distribution Practice), `GPP` (Good Pharmacy Practice), `GSP` (Good Storage Practice), pharmaceutical business eligibility license, and enterprise registration | `thuocsi.vn` |
| **VAT Invoicing & Reconciliation** | Red VAT invoice (*"Hóa Đơn Nhanh"*) issued post-delivery for official/brand sellers and `8-10 days` post-delivery for third-party sellers; partial-shortage bank-transfer refund reconciliation | `thuocsi.vn` |
| **Capital & Regional Expansion** | Series B funding `$33.5M-$51.5M` across closes (UOB Venture Management, DFC, Smilegate, Cocoon Capital, Genesia Ventures); active footprint in Vietnam, Cambodia (`buymed.com.kh`), and Thailand | Public funding reports |
| **Engineering Culture Signal** | *"We move fast, act decisively, and focus on measurable outcomes."* | Live BeBee / ITviec JD |

### 1.4 Strategic Mapping: From Supply Chain Scale to Applied AI Chokepoints

At `>35,000` SKUs, `>2,000` distributors, and `35,000+` healthcare buyers operating under same-day fulfillment SLAs (`measured`), manual document entry, inconsistent SKU taxonomy, and billing mismatches directly bottleneck gross margin and working capital (`inferred`).

```mermaid
flowchart LR
    S1["Manufacturers and 2,000+ Distributors (Fragmented PDF/XLSX Quotes)"] --> C1["AI Chokepoint 1: Document Parsing and OCR (M02 / M03)"]
    C1 --> C2["AI Chokepoint 2: Strict SKU Entity Resolution (M04 / M05)"]
    C2 --> S2["35,000+ SKU Master Catalog and Regional Offers (M01)"]
    S2 --> C3["AI Chokepoint 3: Deterministic Sourcing and 3-Way Reconciliation (M07)"]
    C3 --> S3["3 Hubs 18,000 m2 and 120 Delivery Hubs (63 Provinces)"]
    S3 --> S4["35,000+ Pharmacies, Clinics, Hospitals and Circa O2O"]
    S2 --> C4["AI Chokepoint 4: Grounded Procurement Copilot (M06)"]
    C4 --> C3
    C1 -.-> G1["Durable Async Jobs, Eval Gates and OTel/Langfuse (M08 / M09 / M10)"]
    C2 -.-> G1
    C4 -.-> G1
```

---

## 2. Real-World B2B Pharmaceutical Supply Chain Pain Points (Generalized Domain Analysis)

The five operational failure modes below synthesize public storefront observations (`thuocsi.vn`, `measured`) with generalized Southeast Asian B2B pharmaceutical distribution patterns (`inferred`). Each failure mode directly justifies a hard engineering constraint inside `PharmaMatch AI` (`target`).

### 2.1 Fragmented Bilingual Drug Naming & Clinical Substitution Hazard

- **Domain Reality (`measured` on public `thuocsi.vn` + `inferred`):** Real Vietnamese B2B catalogs mix accented Vietnamese strings, accent-stripped abbreviations, compact pack notations such as `(h/100v nén)`, `(C/100v)`, and `(H/20o/10ml)`, multi-item promotional bundles (`Combo 5 ...`, `Combo 10 ... và 1 ...`), dosage forms, manufacturer suffixes, and variant tags (`(mẫu ngẫu nhiên)`). Supplier quote spreadsheets strip diacritics, drop denominators, and abbreviate ingredients arbitrarily.
- **Why Naive Semantic Similarity Fails (`inferred`):** Multilingual embedding models assign cosine similarity `> 0.90` to pairs that are commercially and clinically incompatible: `500mg` vs `650mg`, immediate-release vs extended-release (`XR`/`SR`), oral tablet vs pediatric oral suspension (`125mg/5mL`), or `Box of 10` vs `Box of 100`. Ranking similarity is not identity equivalence.
- **`PharmaMatch AI` Engineering Defense (`target`, `docs/spec (5).md` §2.4, §8):**
  - Enforces `INV-01` (matching means exact commercial SKU identity, never clinical equivalence) and `INV-14` (rejected conflict cannot be overridden by clicking confirm; reviewer must repair evidence and re-run validation).
  - Runs 11 deterministic hard identity gates (`G01` Identifier through `G11` Evidence) in both Python proposal evaluation and Go authoritative commit verification via shared test vectors (`contracts/identity-rules/shared-test-vectors.jsonl`).
  - Uses explicit abstention states (`NEEDS_REVIEW`, `UNMATCHED`, `REJECTED_CONFLICT`) whenever critical strength, form, route, release type, manufacturer, or pack hierarchy is unknown or conflicting.

### 2.2 Multi-Level Commercial Identity Hierarchy & Regional Offer Volatility

- **Domain Reality (`inferred`):** High-scale pharmaceutical marketplaces cannot model inventory as a flat `(product_name, price)` table. Operations rely on a four-tier hierarchy:
  1. **Product Family / Master Product:** Conceptual product grouping and shared reference media.
  2. **Commercial SKU & Revision:** Immutable pharmaceutical specification (active components, per-component strength and denominator, dosage form, route, release mechanism, manufacturer, and pack hierarchy).
  3. **Seller-Scoped Listing / Supplier Mapping:** Specific distributor's binding to a SKU and seller-scoped promotional campaigns.
  4. **Regional / Fulfillment Offer Revision:** Region-specific pricing, delivery region factors, and live stock availability states (`ACTIVE`, `LIMITED`, `OUT_OF_STOCK`, `SUSPENDED`). Operational suffix conventions (such as `.1` or `.2`) cannot be assumed to map statically to North/South/Central regions; systems must read the authoritative region attribute and live stock state explicitly.
- **`PharmaMatch AI` Engineering Defense (`target`, `docs/spec (5).md` §5, §6):**
  - Models the full normalized relational chain: `product_families -> product_skus -> sku_revisions (+ sku_components, sku_pack_levels) -> supplier_sku_mappings -> supplier_offers -> offer_revisions` (`M01`, `M07`).
  - Any critical-field change emits a new immutable `sku_revision_id` (`INV-02`), preserving historical POs, receipts, and invoices (`INV-07`).
  - Offer comparison (`POST /api/v1/offers/compare`) enforces same-SKU, verified pack conversion, warehouse eligibility, MOQ, validity window, and explicit distinction between `unknown` availability and `0` stock.

### 2.3 Zero-VND Financial Determinism & Safe Policy Evaluation

- **Domain Reality (`inferred`):** B2B marketplace pricing combines base VAT-inclusive or net prices with dynamic platform fee multipliers, regional freight factors, buyer-tier multipliers, seller fee-absorption flags, and layered direct discounts (standard seller deals plus time-bounded, quota-capped campaign deals). Three failure classes cause silent margin leakage:
  1. **Floating-Point & Rounding Drift:** Binary `float64` arithmetic or ambiguous rounding boundaries (rounding individual fee components vs rounding final sums to `100 VND` or `1 VND`) produce `100 VND` per-unit drift across bulk campaign orders.
  2. **Unsafe Formula Evaluation:** Evaluating dynamic pricing strings with `eval()` or `new Function()` introduces remote code execution and unvalidated variable injection risks. Production pricing engines require strict AST / Shunting-yard expression parsing against whitelisted variables or typed domain evaluators.
  3. **Silent Zero Fallback on Upstream Failures:** Treating an HTTP `404` route error, schema drift, or missing fee tier as `discount = 0` or `fee = 0` silently corrupts published prices. Systems must distinguish verified empty results (`200 []` -> `0`) from upstream errors (fail-fast with explicit audit flag).
- **`PharmaMatch AI` Engineering Defense (`target`, `docs/spec (5).md` §5.2, §11.3, §11.7):**
  - Enforces `INV-06`: all money stored as `BIGINT` integer VND (`VndAmount` checked arithmetic in Go), tax stored in basis points (`tax_bps`, e.g., `500` = `5%`), deterministic half-up per-line rounding, and largest-remainder integer VND allocation for shared discounts/invoices (`ADR-0012`).
  - Bans `float64` money in Go (`golangci-lint` / custom architecture lint) and bans `eval()`/`exec()` in Python (`ruff` / AST guardrail, `Layer 02`).
  - Enforces `INV-03`: LLMs never compute final totals or approve monetary variances; missing or ambiguous price bases route fail-closed to `UNKNOWN_PRICE_BASIS` / `TOTAL_MISMATCH` review rather than defaulting to `0`.

### 2.4 Hostile Multi-Sheet Excel Workbooks, Scanned Invoices & Formula Injection

- **Domain Reality (`inferred`):** B2B pharmaceutical purchasing and merchandising teams exchange multi-tab workbooks (5+ sheets) where merged title banners push table headers deep into the sheet (e.g., Row 23+), automated price columns sit directly beside manually edited target-price columns that must never be overwritten, and free-text product/supplier names may start with `=`, `+`, `-`, or `@` (triggering Excel/CSV formula injection). On the document side, invoices arrive as mixed native PDFs, rotated smartphone photos, and low-contrast scans with Vietnamese diacritics and locale ambiguity (`95.000đ` vs `95,000`).
- **`PharmaMatch AI` Engineering Defense (`target`, `docs/spec (5).md` §7):**
  - Routes each file by verified MIME and page geometry (`ADR-0006`): `openpyxl` (`read_only`, `data_only=True`, zero macro execution, flagging formulas with missing cached values) for spreadsheets, `Docling` for native PDF layout/tables, `PaddleOCR` for scanned/Vietnamese-English pages, and bounded multimodal LLM fallback only when schema or totals remain unresolved.
  - Preserves exact row order, blank-line boundaries, sheet/cell ranges, and normalized `[x0, y0, x1, y1]` bounding boxes inside immutable `DocumentIR` `EvidenceRef` records.
  - Escapes formula-leading characters (`=`, `+`, `-`, `@`, control chars) on all CSV/XLSX exports (`AT-35`) while keeping numeric money columns typed, and records versioned `document_runs` without overwriting originals.

### 2.5 Strict Read-Only AI vs Fenced Transactional Mutation Boundary

- **Domain Reality (`inferred`):** Allowing an AI service, OCR worker, or browser helper to invoke mutating ERP/catalog/order endpoints directly breaks auditability, risks duplicate orders under retries, and turns prompt injection into direct financial execution. Safe B2B operations enforce a hard boundary between read-only inference/extraction and authenticated transactional commits.
- **`PharmaMatch AI` Engineering Defense (`target`, `docs/spec (5).md` §3.1, §10.4, §12):**
  - Establishes a strict two-plane architecture (`ADR-0001`): Python (`services/ai`) has zero direct connection to business PostgreSQL tables and operates strictly as an untrusted computation plane (`INV-03`).
  - Go Core (`services/core`) owns OIDC + PostgreSQL RLS authorization (`ADR-0009`), `Idempotency-Key` + `If-Match` CAS preconditions (`INV-04`), monotonic `fence_token` job stage commits (`M08`, `ADR-0003`), independent PO approval (`INV-07`, `INV-13`), and explicit human confirmation of expiring `ActionProposal` records (`M06`, `ADR-0008`).

---

## 3. Complete 1-to-1 JD-to-PharmaMatch Traceability Matrix

### 3.1 The Crucial Hiring Bar Clause (`measured`, BeBee / ITviec Live JD)

> *"3+ years of professional software development experience, including hands-on AI application development **or substantial equivalent production project experience**."*

- **Strategic Interpretation (`inferred`):** This clause explicitly opens the door for candidates who prove production-grade software engineering depth through an end-to-end, benchmarked, CI-hardened system rather than title tenure alone. However, *"substantial equivalent production project experience"* is a high bar: mocked demos, unmeasured prompts, or single-script notebooks fail immediately. `PharmaMatch AI` is engineered specifically to clear that production bar across every pillar below.

### 3.2 Full Requirement & Technology Stack Traceability Matrix

Every requirement from [Buymed_Applied_AI_Engineer_JD.md](../Buymed_Applied_AI_Engineer_JD.md) (§2-§6), every responsibility pillar from the live BeBee/ITviec JD (`measured`), and all 18 required technical stack keywords (`Python`, `FastAPI`, `Golang`, `Next.js`, `PaddleOCR`, `Docling`, `Qdrant`, `BM25`, `RRF`, `LangGraph`, `Celery`, `Redis`, `PostgreSQL`, `Langfuse`, `OpenTelemetry`, `GCP`, `Terraform`, `GitHub Actions`) map 1-to-1 below (`target` until WP execution completes):

| # | JD Requirement / Stack Keyword | Live JD Pillar & Priority (`measured`) | `PharmaMatch AI` Module & ADR (`target`) | Target Code Path (`spec.md` §20) | Measurable Benchmark / Verification Artifact (`target`) | Interview Talking Point |
|---|---|---|---|---|---|---|
| 1 | **Python** AI Application Development | Pillar 1 - Very High | `M02`-`M06`, `M08`-`M10` (`ADR-0001`, `ADR-0002`) | `services/ai/pharmamatch/` | `ruff`, `pyright --strict`, `pytest`, coverage & unit/property suites (`WP01`-`WP11`) | Strict separation between pure Python AI computation plane and Go transactional core; typed `Pydantic v2` (`extra="forbid"`). |
| 2 | **FastAPI** Microservices & REST APIs | Pillar 2 - Very High | `M02`-`M06`, `M08`, `X01` (`ADR-0001`) | `services/ai/app/{main.py,routers/}`, `contracts/openapi/ai.yaml` | OpenAPI 3.1 contract drift test, internal RPC latency p95, `AT-33`, `AT-39` | Thin internal FastAPI boundary (`/internal/v1/*`) handling retrieval, Copilot turns, and Celery publish bridge; never exposed to browser. |
| 3 | **Golang** Backend Integration | Pillar 2 - High | `M01`, `M05`, `M07`, `M08`, `X01` (`ADR-0001`, `ADR-0012`) | `services/core/cmd/{api,dispatcher}/`, `services/core/internal/` | `go test -race`, `sqlc` verify, `AT-01`, `AT-15`-`AT-27`, `AT-31`, `AT-32`, p95 read `<= 300ms` | Authoritative transactional truth: OIDC/RLS, integer VND arithmetic, PO/receipt/invoice state machines, outbox dispatcher, and independent gate verifier. |
| 4 | **Next.js** / React / TypeScript Frontend | Pillar 2 - High | `M01`-`M10`, `X01` (`design (2).md`) | `apps/web/{app,components,lib}/` | `tsc --noEmit`, ESLint hex-token ban, Playwright `AT-40`, axe-core WCAG 2.2 AA, `verify-pharmamatch` | BFF session proxy (`HttpOnly` cookie), tenant-keyed TanStack Query cache, Warm Minimal 3-pane Review Workspace, SSE Copilot streaming with proposal confirmation. |
| 5 | **PaddleOCR** Document OCR | Pillar 1 - Very High | `M02` (`ADR-0006`) | `services/ai/pharmamatch/ocr/` | `M09` OCR suite (`>= 300` pages/crops): CER `<= 8%`, critical token exactness `>= 97%`, `AT-05` | Isolated OCR worker image (`worker-ocr`) invoked selectively on scanned/mixed/photo pages after text-layer quality checks; preserves `[x0,y0,x1,y1]` bounding boxes. |
| 6 | **Docling** Layout & PDF Parsing | Pillar 1 - Very High | `M02`, `M03` (`ADR-0006`) | `services/ai/pharmamatch/parsers/` | Extraction row recall `>= 98%`, field micro F1 `>= 0.95`, `AT-04`, `AT-05` | Deterministic-first routing (`openpyxl` -> `Docling` native PDF -> `PaddleOCR` scan fallback) avoiding expensive blind multimodal calls on clean digital documents. |
| 7 | Structured Information Extraction (OpenAI / Gemini / Anthropic, Pydantic) | Pillar 1 - Very High | `M03` (`ADR-0011`) | `services/ai/pharmamatch/{extraction,providers}/`, `contracts/schemas/document-ir/` | Evidence coverage `100%`, qty/price exact accuracy `>= 98%`, `AT-04`, `AT-05`, `AT-33` | Model gateway (`Protocol`) supporting primary + fallback providers with strict `DocumentIR` `Observed<T>` schema, mandatory `EvidenceRef`, and max 1 repair + 1 fallback. |
| 8 | Prompt Engineering & Versioning | Pillar 1 - Very High | `M03`, `M06`, `M09` (`ADR-0011`) | `services/ai/prompts/{extract_header,extract_rows,classify_document,copilot_route,copilot_answer}/` | Prompt digest recorded on every `document_runs` & `ai_usage_events` row (`INV-12`), regression eval on prompt diff | Versioned prompt templates with explicit digests, strict anti-inference rules (null over guessing), and data-vs-instruction boundaries against injection. |
| 9 | Intelligent Product Matching & Entity Resolution | Pillar 1 & 3 - Very High | `M04` (`ADR-0004`, `ADR-0005`, `ADR-0007`) | `services/ai/pharmamatch/{normalization,matching,calibration}/`, `contracts/identity-rules/` | `M09` matching suite (`>= 12,000` rows, `>= 25%` hard negatives): Recall@20 `>= 0.98`, Top1 `>= 0.95`, MRR@20 `>= 0.92`, critical unsafe `= 0`, Clopper-Pearson 95% LCB `>= 99.5%`, `AT-07`-`AT-11` | Exact commercial SKU identity resolution combining verified exact SQL fast path, multi-branch hybrid search, 11 deterministic hard gates (`G01`-`G11`), and calibrated abstention. |
| 10 | **Qdrant** Vector Database | Pillar 3 - High | `M01`, `M04` (`ADR-0005`, `ADR-0009`) | `services/ai/pharmamatch/{retrieval,indexing}/` | Zero cross-tenant retrieval leak (`AT-01`), atomic generation swap & rollback (`AT-34`), hybrid p95 `<= 1.5s` | Rebuildable retrieval projection (never source of truth) with named dense (`BAAI/bge-m3`) + sparse vectors, tenant payload filters, SQL revision rehydration, and versioned collection aliases. |
| 11 | **BM25** Sparse Lexical Search & **RRF** + Reranking (Advanced RAG) | Pillar 3 - High | `M04` (`ADR-0005`) | `services/ai/pharmamatch/{retrieval,rerank}/` | 8-variant ablation (`exact_only` through `calibrated_policy`) in `artifacts/eval/<run_id>/report.md` (`AT-38`) | Real versioned BM25 tokenizer/IDF preserving `500mg` unit tokens + dense BGE-M3 + `pg_trgm`/RapidFuzz fuzzy fused via explicit application-level RRF (`k=60`) and `BAAI/bge-reranker-v2-m3` cross-encoder. |
| 12 | Conversational AI & Function / Tool Calling | Pillar 1 & 3 - High | `M06` (`ADR-0008`) | `services/ai/pharmamatch/tools/`, `services/core/internal/copilot/` | `M09` Copilot suite (`>= 200` scenarios): tool selection `>= 95%`, arg accuracy `>= 95%`, grounded claims `>= 98%`, unauthorized writes `= 0`, `AT-28`-`AT-30` | Bilingual VN/EN Procurement Copilot executing 10 typed server-authorized Go tools (`additionalProperties: false`), citing live record links + `as_of` timestamps, and emitting expiring `ActionProposal` cards. |
| 13 | **LangGraph** & Workflow Automation | Pillar 1 & 2 - High | `M02`-`M04`, `M06`, `M07` (`ADR-0008`) | `services/ai/pharmamatch/graphs/`, `services/core/internal/{purchase,receiving,invoice}/` | Bounded step/token/45s turn budgets, full E2E procurement workflow (`AT-15`-`AT-27`) | Single bounded computation graph (no uncontrolled multi-agent swarm); state durability lives in PostgreSQL stage checkpoints and Go state machines, never in sleeping Python worker memory. |
| 14 | Human-in-the-Loop Review Workflows | Pillar 3 - Very High | `M05` (`ADR-0004`, `ADR-0007`) | `services/core/internal/review/`, `apps/web/components/review/` | CAS conflict & lease expiry tests (`AT-12`), evidence correction rematch (`AT-13`), explicit exclusion (`AT-14`), alias governance | Prioritized exception queue (`critical conflicts > missing identity > monetary`), 15-min advisory leases, immutable `row_revisions`, and two-actor verified alias feedback loop. |
| 15 | **Celery** & **Redis** Async Processing | Pillar 2 - Very High | `M08` (`ADR-0003`) | `services/ai/pharmamatch/workers/`, `services/core/internal/{jobs,outbox}/` | Worker kill recovery (`AT-31`), broker loss redrive & stale fence rejection (`AT-32`), lease recovery `<= 2min` | Dedicated broker Redis (no eviction) split from cache Redis; Go transactional outbox relays via AI publish bridge; Celery `acks_late=true` + SQL monotonic `fence_token` prevents duplicate commits. |
| 16 | **PostgreSQL** Authoritative Persistence | Pillar 2 - Very High | `M01`-`M10`, `X01` (`ADR-0009`, `ADR-0012`) | `db/migrations/`, `services/core/queries/` | `FORCE ROW LEVEL SECURITY` negative tenant suite (`AT-01`), concurrent stock/allocation tests (`AT-17`, `AT-22`), backup/restore drill (`AT-37`) | Authoritative business ledger (`50+` normalized tables), fail-closed transaction-local RLS (`SELECT set_config('app.current_tenant_id', $1, true)`), composite `(tenant_id, id)` FKs, `pg_trgm` indexes, and `CHECK` constraints enforcing invariants in DB. |
| 17 | AI Evaluation, Regression & Calibration | Pillar 4 - High | `M09` (`ADR-0007`) | `datasets/`, `evaluation/`, `services/ai/pharmamatch/eval/` | Reproducible `make dataset` + `make eval`, group-disjoint splits (50/15/15/20), frozen SHA256 manifest, `AT-38` | Group-disjoint synthetic golden corpus (`5,000` SKUs, `12,000` rows, `250` docs, `200` Copilot turns) preventing template leakage; fail-closed `CALIBRATED_AUTO_ENABLED=false` until statistical bound passes. |
| 18 | **Langfuse** & **OpenTelemetry** Observability + Cost Optimization | Pillar 4 - High | `M10` (`ADR-0011`) | `services/ai/pharmamatch/observability/`, `services/core/internal/observability/`, `infra/observability/` | W3C `traceparent` cross-service spans, `ai_usage_events` cost ledger, tenant daily token cap enforcement (`AT-33`), Grafana/Prometheus dashboards | End-to-end trace correlation from Next.js -> Go -> Outbox -> Celery -> LLM/OCR; atomic pre-call budget reservation, routing-rate telemetry, and dated rate-card cost reporting per doc/row/turn. |
| 19 | AI Security, RBAC & Prompt Injection Defense | Pillar 4 - Very High | `X01`, `M02`, `M06` (`ADR-0009`) | `services/core/internal/{auth,tenant}/`, `tests/security/` | Cross-tenant negative tests (`AT-01`), malware/zip-bomb quarantine (`AT-06`), prompt injection corpus (`AT-30`), formula export (`AT-35`), revocation (`AT-36`) | OIDC PKCE + Go RBAC + separation of duties; non-root sandboxed file parsers; signed server-injected actor context on tools; Gitleaks + OSV-Scanner + Trivy FS static gates. |
| 20 | **GCP**, **Terraform** & **GitHub Actions** Cloud/DevOps | Preferred / Support | `X01`, `M10` (`ADR-0010`) | `.github/workflows/{ci,evaluation,deploy,verification-factory}.yml`, `infra/{docker,terraform,k8s}/` | Day-0 green `ci-verdict` aggregator, OpenClaw-hardened permissions/concurrency, Workload Identity deploy, backup/restore (`AT-37`) | Reproducible Docker Compose locally + GKE / Cloud SQL / GCS / Memorystore Terraform blueprint with OIDC Workload Identity, expand-contract migrations, and budget-capped teardown scripts. |
| 21 | Healthcare / Pharma B2B E-Commerce Domain | Preferred - High | `M01`-`M10` (`ADR-0004`, `ADR-0012`) | Full closed-loop workflow (`WP01`-`WP12`) | End-to-end 8-step demo (`spec.md` §22.3): Quote -> Review -> Offer Compare -> Copilot PO -> Approval -> Partial Lot Receipt -> 3-Way Invoice Match -> Closure | Proves domain fluency in lot/expiry FEFO visibility, quarantine stock isolation, pack-to-base-unit conversion, red-invoice 3-way reconciliation, and zero-substitution pharmaceutical safety. |

### 3.3 Priority Coverage Audit (`docs/Buymed_Applied_AI_Engineer_JD.md` §7)

| Capability Priority (`measured` JD §7) | Capability | Coverage Status (`target`) | Primary Proof Gate |
|---|---|---|---|
| **Very High** | Intelligent Product Matching | Full (`M04`, `WP05`, `WP11`) | `AT-07`-`AT-11`, `AT-38`, Clopper-Pearson 95% LCB `>= 99.5%`, `0` critical unsafe |
| **Very High** | OCR & Document Processing | Full (`M02`/`M03`, `WP04`, `WP11`) | `AT-04`-`AT-06`, CER `<= 8%`, row recall `>= 98%`, `100%` evidence coverage |
| **Very High** | LLM Application Engineering | Full (`M03`/`M06`, `WP04`, `WP09`) | Structured output + evidence check + model gateway fallback (`AT-33`) |
| **Very High** | Production AI Engineering | Full (`M08`/`M10`/`X01`, `WP01`-`WP12`) | Outbox + lease fence (`AT-31`/`AT-32`), RLS (`AT-01`), Poteto `Layer 01`-`Layer 05` |
| **High** | Conversational AI & Tool Calling | Full (`M06`, `WP09`) | `AT-28`-`AT-30`, tool selection `>= 95%`, `0` unauthorized writes |
| **High** | Workflow Automation | Full (`M05`/`M07`, `WP06`-`WP08`) | `AT-12`-`AT-27`, immutable PO/receipt/invoice state machines |
| **High** | Advanced RAG | Full (`M04`, `WP05`) | BM25 + dense + fuzzy + RRF + cross-encoder 8-variant ablation |
| **High** | AI Evaluation & Observability | Full (`M09`/`M10`, `WP11`-`WP12`) | Frozen held-out eval + Langfuse + OpenTelemetry + cost ledger |
| **High** | Golang & Next.js Integration | Full (`X01`/`M07`, `WP01`-`WP10`) | OpenAPI 3.1 generated clients, `verify-pharmamatch` E2E browser proof |
| **Supporting** | Cloud & DevOps | Full (`X01`, `WP01`, `WP12`) | 4 hardened GitHub Actions workflows + GCP Terraform/K8s + runbooks |

---

## 4. High-Leverage Differentiation Analysis: Top 5% vs 95% of Applicants

Most Applied AI Engineer applicants submit a single-repo Python wrapper around an LLM API (a PDF Q&A chatbot or basic RAG demo) with zero transactional boundaries, zero failure drills, and hand-picked screenshots (`inferred`). At a B2B healthcare logistics operator moving thousands of regulated orders per day (`measured`), those portfolios signal prototype fluency rather than production reliability.

| Evaluation Dimension | Generic "LangChain Chatbot" Portfolio (95% of Applicants, `inferred`) | `PharmaMatch AI` Portfolio (Top 5% Production Signal, `target`) | Why Buymed Hiring Managers Care (`inferred`) |
|---|---|---|---|
| **1. Core Architecture** | Monolithic Python script calling OpenAI + Streamlit/basic React; talks directly to SQLite/Chroma. | Polyglot Go transactional Core (`chi`/`pgx`/`sqlc`/RLS) + Python FastAPI/LangGraph/Celery AI plane + Next.js BFF (`ADR-0001`). | Aligns with Buymed's stated `Golang` + `Next.js` + `Python/FastAPI` integration surface while adopting `PostgreSQL`, `Qdrant`, and `Redis` as project choices matching desirable JD experience. |
| **2. Product Matching Safety** | Embeds drug names and returns top-1 cosine hit; silently confuses `500mg` with `650mg` or `box 10` with `box 100`. | Exact SQL fast path + hybrid BM25/dense/fuzzy + RRF + reranker gated by 11 hard identity rules (`G01`-`G11`) verified in both Python and Go (`INV-01`, `INV-14`). | Prevents clinical and financial mis-fulfillment across `>35,000` complex bilingual pharmaceutical SKUs. |
| **3. Document AI Economics** | Dumps entire PDFs into expensive vision models; no layout evidence; hallucinates missing quantities. | Deterministic-first routing (`openpyxl` -> `Docling` -> `PaddleOCR` -> bounded multimodal fallback) with immutable `EvidenceRef` boxes (`ADR-0006`). | Keeps per-document inference cost and p95 latency predictable at scale while preserving audit traceability. |
| **4. Async Failure Recovery** | Runs `BackgroundTasks` in FastAPI or unguarded Celery tasks; crashes cause lost jobs or duplicate DB rows. | PostgreSQL durable job ledger + transactional outbox + monotonic `fence_token` lease commits + 30s reconciler proven under worker-kill and broker-loss tests (`AT-31`, `AT-32`). | Guarantees zero duplicate orders or dropped supplier invoices when workers OOM or Redis restarts. |
| **5. Financial & State Integrity** | Lets LLM sum prices in `float`, auto-create orders from chat text, or skip approval states. | `BIGINT` integer VND checked math (`INV-06`), 3-way invoice allocation (`INV-09`), immutable PO snapshots with independent approval (`INV-07`), and UI-confirmed expiring `ActionProposal` (`INV-13`). | Protects real working capital and enforces enterprise separation of duties. |
| **6. Evaluation Rigor** | Claims *"95% accuracy"* from 10 hand-picked examples; tunes prompts directly on the test file. | Group-disjoint frozen golden corpus (`5,000` SKUs, `12,000` rows, `>= 25%` hard negatives), 8-variant ablation, and Clopper-Pearson 95% lower bound (`>= 99.5%`) gating `CALIBRATED_AUTO_ENABLED` (`ADR-0007`). | Matches Buymed's explicit culture: *"focus on measurable outcomes"* without fabricated benchmarks. |
| **7. Security & Multi-Tenancy** | App-layer `WHERE org_id = ?`; trusts client IDs; vulnerable to PDF prompt injection and CSV formula injection. | PostgreSQL `FORCE ROW LEVEL SECURITY` (`SELECT set_config('app.current_tenant_id', $1, true)`), composite `(tenant_id, id)` FKs, Qdrant tenant filter + SQL rehydration, sandboxed parser, prompt injection suite, and formula-escaped exports (`AT-01`, `AT-06`, `AT-30`, `AT-35`). | Ready for multi-distributor / multi-pharmacy isolation and enterprise security review. |
| **8. Engineering Process** | Manual ad-hoc testing; no CI security hardening; prose docs out of sync with code. | 5-Layer Poteto Pyramid (`Layer 01`-`Layer 05`), OpenClaw-hardened GitHub Actions CI (`ci-verdict`, draft-aware concurrency, anti-injection `env:` bindings), and `verify-pharmamatch` runtime evidence factory. | Demonstrates staff-grade maintainability and fast, disciplined execution from day one. |

---

## 5. Cross-Document Traceability Handoff

- **How these alignment constraints become code guardrails:** See [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md) (`Layer 01`-`Layer 05`, `ADR-0001`-`ADR-0012`).
- **How all 11 modules (`M01`-`M10`, `X01`) ship in dependency order:** See [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) (`WP01`-`WP12`, `AT-01`-`AT-40`).
- **How to convert measured WP outputs into CV bullets, live demo proof, and interview answers:** See [07-career-portfolio-execution-playbook.md](./07-career-portfolio-execution-playbook.md).
