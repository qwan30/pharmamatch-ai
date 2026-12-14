# PharmaMatch - End-to-End Pharmaceutical Data Pipeline Specification

> **File:** `docs/spec-data-pipeline.md`  
> **Version:** 1.0.0 | **Date:** 2026-12-13 | **Status:** Proposed implementation specification  
> **Product:** PharmaMatch AI - Pharmaceutical Data & AI Intelligence Platform  
> **Scope:** DP01-DP06 (Data Platform Engineering), integrated with existing WP01-WP12  
> **Execution model:** One full release, dependency-aware delivery, evidence-based verification; no MVP scope reduction.  
> **Data policy:** Real-world public/authorized data first; synthetic fixtures for controlled verification; simulated commercial transactions only.  
> **Evidence convention:** `target` = proposed requirement or benchmark threshold; `observed` = verified source/page or executed evidence; `pending` = not implemented, acquired, authorized, or tested; `inferred` = design decision. No target in this specification is a measured result.

---

## Navigation

- [0. Document contract and implementation context](#0-document-contract-and-implementation-context)
- [1. Product outcomes and scope](#1-product-outcomes-and-scope)
- [2. Architecture](#2-architecture)
- [3. Real-world source acquisition and governance](#3-real-world-source-acquisition-and-governance)
- [4. Storage, versioning and data contracts](#4-storage-versioning-and-data-contracts)
- [5. Orchestration and processing lifecycle](#5-orchestration-and-processing-lifecycle)
- [6. Document intelligence and master data management](#6-document-intelligence-and-master-data-management)
- [7. Warehouse and Analytics Engineering](#7-warehouse-and-analytics-engineering)
- [8. Business Intelligence and data serving](#8-business-intelligence-and-data-serving)
- [9. Data Quality, lineage and governance](#9-data-quality-lineage-and-governance)
- [10. Real-world ML data products and evaluation](#10-real-world-ml-data-products-and-evaluation)
- [11. DataOps, monitoring, infrastructure and recovery](#11-dataops-monitoring-infrastructure-and-recovery)
- [12. Data Platform work packages (DP01-DP06)](#12-data-platform-work-packages-dp01-dp06)
- [13. Repository and developer experience](#13-repository-and-developer-experience)
- [14. Acceptance tests and verification matrix](#14-acceptance-tests-and-verification-matrix)
- [15. Autonomous execution, Definition of Done and handoff](#15-autonomous-execution-definition-of-done-and-handoff)
- [16. Portfolio demonstration and role-specific evidence](#16-portfolio-demonstration-and-role-specific-evidence)
- [17. Execution prompt for the current coding agent](#17-execution-prompt-for-the-current-coding-agent)
- [18. Reference register and unresolved decisions](#18-reference-register-and-unresolved-decisions)

**Quick start for the coding agent:** read sections 0-3 to establish authority and permissions, then section 12 for package ownership/dependencies, section 14 for acceptance, and section 17 for the autonomous execution prompt. Begin with DP01 and independent DP02 tasks without blocking the existing WP track.

---

## 0. Document contract and implementation context

This specification adds a complete, independently testable Data Engineering, Analytics Engineering, Data Analytics, and ML DataOps track to PharmaMatch AI. It converts external pharmaceutical records and authentic procurement documents into versioned, governed data products that serve the existing application, business intelligence, and AI evaluation.

It is a **companion specification and proposed scope amendment**, not a replacement for the original product specification, design, roadmap, or historical implementation evidence. Once adopted by the repository owner, it authorizes the DP track and the use of permitted external data within the boundaries below. Do not silently rewrite the original synthetic-only scope, original input checksums, historical reports, or the original WP acceptance requirements. Record the adoption and the resulting traceability changes in an ADR and the release checklist.

### 0.1 Existing baseline

The latest user-provided report states that WP01 and WP02 are complete locally, with the latest verified WP02 commit `d3fe62f` on `codex/wp02-catalog`. The WP02 handoff records connected catalog CRUD, immutable SKU revisions, supplier mapping, offer comparison, CSV/XLSX import and export, and PostgreSQL exact/trigram search. The current connected application uses Go Core as the transactional authority. WP03 introduces the durable job/outbox/Celery/quarantine infrastructure; WP04-WP06 introduce document intelligence, product matching, and human review.

The reported baseline is not a fresh repository audit. Before editing, verify the actual Git state and whether later WPs have already landed. Preserve uncommitted user changes. Hosted CI, merges, deployment, and the 41 deferred release assertions were still pending in the supplied status; check the actual current ledger. Do not treat the standalone simulated frontend as a connected production implementation.

### 0.2 Authority and compatibility

| Concern | Authoritative document |
|---|---|
| Business rules, API, transactional data, original invariants | `docs/spec (5).md`, existing OpenAPI and reviewed ADRs |
| Application UI and interactions | `docs/design (2).md`, `docs/plan/04-ui-ux-design-and-feature-map.md` |
| WP dependencies, ownership, acceptance | `docs/plan/03-work-packages-execution-roadmap.md` |
| Verification and original AI release gates | `docs/plan/05-verification-and-recheck-loop.md` |
| CI/CD and hosted deployment | `docs/plan/06-cicd-and-devops-blueprint.md` |
| Known unresolved review findings | `docs/plan/10-plan-recheck.md`, latest handoffs |
| New data-plane contracts, DP acceptance and data products | This document, after adoption |

The original 12 WPs, 11 modules, 14 invariants, 40 acceptance scenarios, eight feature journeys and 12 original ADRs remain mandatory. DP tests and ADRs are additive; do not renumber existing IDs. New data-plane services and tables are not counted as existing product endpoints or product database tables. Keep the existing ten-service application deployment manifest intact unless its scope is explicitly amended; certify the data plane separately and bind the two manifests together for the expanded release.

### 0.3 Problem statement

Pharmaceutical information is distributed across registry portals, tender results, hospital procurement attachments, spreadsheets, scanned documents, and supplier-specific descriptions. A record may contain a valid registration number but omit the commercial pack, use a different spelling for a manufacturer, mix price bases, or describe a historical rather than current authorization. Manual reconciliation is expensive and error-prone. A naive text search or LLM-generated catalog cannot safely establish product identity, while a static dashboard cannot maintain freshness or provenance.

PharmaMatch must solve the following end-to-end problem:

> Acquire permitted real pharmaceutical and procurement data reproducibly; preserve source evidence; normalize and reconcile independent records into reliable identities; publish versioned, quality-controlled analytical and ML data products; and deliver those products to the existing application and business users without compromising transactional security or misrepresenting the underlying data.

## 1. Product outcomes and scope

### 1.1 Consumers and jobs to be done

| Consumer | Question or job | Output |
|---|---|---|
| Pharmacy buyer / catalog steward | Is this supplier description the same commercial product as a verified catalog item? | Evidence-linked identity candidate, review case, approved catalog import |
| Procurement analyst | How have comparable historical award prices varied by period, supplier, and geography? | Price intelligence mart, filters, comparable-price coverage, source drill-through |
| Supply chain analyst | Which suppliers account for observed awarded value, and how concentrated is the observed sample? | Tender and supplier marts, concentration measures, coverage notes |
| Data engineer | Can a source be refreshed, backfilled, replayed, and recovered without losing data or duplicating facts? | Airflow DAGs, immutable snapshots, run and quality reports |
| Analytics engineer | Can BI users trust a consistent grain, dimensions, and historical definitions? | dbt models, tested contracts, documented metrics and lineage |
| Applied AI / ML engineer | Does the matching or OCR pipeline generalize to authentic unseen records and documents? | Versioned labels, independent holdouts, evaluation and calibration reports |
| Application operator | Is the data available, fresh, permissioned, and safe to import? | Publication manifest, health status, review and audit evidence |

### 1.2 Required data products

1. **Reference Catalog:** observed Vietnamese pharmaceutical registrations, version history, manufacturer and ingredient identities, pack variants only when independently evidenced, and authorization-status uncertainty.
2. **Procurement Observation Dataset:** public tender decisions and awarded line items, hospital/buyer and awardee identities, reported quantity and price basis, decision dates and revisions.
3. **Document Evidence Corpus:** permitted authentic XLSX, CSV, PDF and image documents, normalized DocumentIR, evidence references and parsing outcomes.
4. **Verified Identity Crosswalk:** links from a source record to a verified canonical product/pack, with decision path, evidence and review history; unresolved links retained.
5. **Analytics Warehouse and Marts:** star schema and metric definitions for price, award, supplier, region, data quality, and AI operations.
6. **ML Evaluation Products:** independently labeled and frozen real-world matching/OCR corpora; separate original synthetic regression suite; leakage and calibration evidence.
7. **DataOps Control Plane:** auditable run ledger, source registry, manifests, freshness, quality gates, replay/backfill, alerting and reproducibility.
8. **Application Integration:** verified catalog proposals and historical observations, safely imported or served through existing authorized boundaries; no direct data-plane writes to operational tables.

### 1.3 Non-goals and hard boundaries

- No diagnosis, prescribing, dosing recommendation, therapeutic substitution or medical advice. Matching identifies the **same commercial SKU**, not an interchangeable treatment.
- No real purchasing, dispatch, payment, legal invoice submission, patient records or private commercial data without explicit lawful permission. All transactional activity remains simulated.
- Public availability does not establish permission for bulk extraction, ML processing, external model transfer or redistribution. Never bypass authentication, CAPTCHAs, access restrictions, quotas or terms.
- Historical tender prices are not current Buymed prices, real offers, delivered volumes, realized spending, supplier revenue or complete market share. Preserve these semantic distinctions in every interface and export.
- No replication of Buymed internal data, APIs, branding, or proprietary endpoints.
- No unnecessary Spark, Flink, Kafka, Kubernetes cluster, distributed lakehouse, feature store or second matching engine. Introduce new systems only after a measured need and reviewed ADR. Batch-first does not claim streaming/CDC capability.
- Do not make Power BI authoring, provider credentials, source permission, or a cloud account appear completed through fabricated fixtures.

## 2. Architecture

### 2.1 Logical topology

```mermaid
flowchart TB
    DAV["DAV registration and tender portals"] --> ACQ["Authorized source adapters / manual export intake"]
    BHXH["BHXH published procurement files"] --> ACQ
    HOSP["Hospital attachments and approved datasets"] --> ACQ
    AF["Airflow: scheduling, backfill, orchestration"] --> ACQ
    ACQ --> RAW["Bronze: immutable source objects + manifest"]
    RAW --> VALID["Quarantine, schema and security validation"]
    VALID --> PARSE["Deterministic parsers / WP03-WP04 document processing"]
    PARSE --> SILVER["Silver: normalized Parquet, evidence, rejects"]
    SILVER --> MATCH["WP05 identity rules + WP06 stewardship"]
    MATCH --> CROSS["Versioned verified identity crosswalk"]
    SILVER --> DBT["dbt transformations and data quality gates"]
    CROSS --> DBT
    DBT --> GOLD["Gold: published analytical warehouse snapshot"]
    GOLD --> BI["Power BI / reproducible SQL reports"]
    CROSS --> DATASET["Frozen real-world evaluation products"]
    SILVER --> DATASET
    DATASET --> EVAL["WP11 evaluation: real and synthetic separately"]
    CROSS --> IMPORT["Verified import proposal + authorized Go API"]
    IMPORT --> CORE["Existing Go Core / PostgreSQL RLS"]
    CORE --> QDRANT["Existing Qdrant projection via product indexing"]
    CORE --> OUT["Approved redacted simulation/AI run exports"]
    OUT --> SILVER
    GOLD --> SERVE["Read-only historical analytics export / adapter"]
    SERVE --> CORE
    CTRL["Separate data control DB: registry, run ledger, publication CAS"] --- AF
    CTRL --- RAW
    CTRL --- GOLD
    OBS["OTel, Prometheus, Grafana, data lineage"] --- CTRL
    OBS --- EVAL
```

Arrows describe ownership and permitted interfaces, not permission for Python or BI to write operational SQL. The existing WP03 outbox and fenced worker protocol remains the sole execution path for application document jobs. The new batch control plane manages data releases, not application business transactions.

### 2.2 Technology selection

| Layer | Local mandatory implementation | Cloud profile (only when authorized) | Rationale |
|---|---|---|---|
| Ingestion | Python, HTTP client, approved manual intake, existing file parsers | Same adapters in isolated job containers | Reuse Python and source-specific parsing |
| Batch orchestration | Apache Airflow, dedicated metadata database | Airflow deployment or approved managed equivalent | Scheduled DAGs, retries, explicit backfill and task state |
| Data control metadata | Separate PostgreSQL database/role from Go business DB | Separate metadata store with equivalent transactional CAS | Durable runs, source watermarks, snapshot pointers |
| Raw data lake | Existing MinIO, separate restricted buckets and credentials | GCS with versioning/retention policies | Preserve source bytes and manifests |
| Tabular storage | PyArrow/Parquet, immutable partitions | Parquet in GCS, BigQuery loads | Columnar processing, portable snapshot boundaries |
| Transformation and warehouse | dbt Core + dbt-duckdb, DuckDB | dbt-bigquery + BigQuery | SQL models, incremental tests, snapshots, dimensional marts |
| Document processing | WP03/WP04 sandboxed worker and versioned parsing package | Existing application worker profile | Avoid a second OCR system |
| Entity resolution | WP05 normalized identity and matching contract; WP06 human decisions | Same versioned matcher | One safety policy and shared test vectors |
| BI | Power BI Desktop import from curated exports; SQL reports runnable without Power BI | BigQuery connector, if permitted | Analyst-facing portfolio output with reproducibility |
| Data quality | dbt tests + Python/Pydantic/PyArrow contracts + custom business-rule checks | Same contracts and test semantics | Minimize dependency and maintenance cost |
| Observability | Existing OTel, Prometheus/Grafana; structured run/lineage metadata | Same telemetry pipeline | Reuse WP12 monitoring |
| Automation | Existing GitHub Actions, explicit data CI lanes | Terraform, isolated data-plane rollout | Preserve existing CI and release gates |

Pin supported versions and image digests in a data dependency ADR and lockfiles after compatibility checks. Do not claim a particular version is the latest. Use a separate Compose profile for the data stack; local Docker on Windows must support Linux containers. Keep Airflow's metadata schema separate from the data control schema, and both separate from the product database and application Redis broker. Airflow does not replace Celery; it orchestrates external data batches and may wait on existing fenced jobs without taking ownership of them.

Use Airflow scheduling for batch source refresh, not a continuously running API or high-volume event processing system. Select an executor appropriate for the local Compose environment and resource measurements; a small local executor is sufficient initially. Do not deploy a second Redis queue merely to run DAGs. Add distributed execution only if load measurements justify it.

### 2.3 Authority matrix and trust boundaries

| Data / operation | Authoritative writer | Read/serve boundary |
|---|---|---|
| Operational SKU, offers, inventory, purchase orders, invoices | Go Core | Existing authenticated API and RLS |
| External source files | Authorized acquisition writer | Scoped MinIO/GCS credentials, no public bucket |
| Run ledger, source cursors, publication pointers | Data control service/CLI using dedicated DB role | Airflow and audit readers; not business SQL |
| Bronze/Silver/Gold artifacts | Data-plane build workers and one publisher | Immutable objects, verified manifests |
| Canonical public-reference identities | Data stewardship transformations and reviewed crosswalk | Versioned data product, not automatic operational SKU |
| Tenant-specific aliases, mappings and decisions | Go Core through WP06 review/contract | Tenant-specific authorized projections only |
| Qdrant operational search projection | Existing product indexing process | Tenant-filtered retrieval, SQL hydration |
| Gold marts and BI snapshots | Data publisher | Public-safe/authorized exports, read-only |
| ML labels | Independent annotation workflow | Split-aware, permissioned artifact store |

Data-plane credentials must not have `INSERT`, `UPDATE`, `DELETE`, schema ownership, or a bypass role on application tables. Prefer no network path to product SQL at all. Airflow workers never publish Celery frames directly or bypass the Go job ledger. Public-reference identities and tenant-specific mappings must not be pooled into a shared cache or index without an explicit authorized boundary. Airflow cannot assign itself membership in a pharmacy tenant.

### 2.4 Local deployment and resource isolation

Use `compose.data.yaml` or an equivalent documented override for Airflow, its required services, data metadata DB, and a data runner image. Reuse the existing object storage through independent access policies. Set CPU/memory limits, bounded work queues, and separate volumes. Heavy OCR/embedding runs must not starve the interactive application; expose pool/concurrency settings and measure before increasing them. Provide a local fixture profile with no network, no paid providers, and no cloud credentials. Production-oriented design is not a claim of deployed production capacity.

## 3. Real-world source acquisition and governance

### 3.1 Source priority and availability

The following entries seed the source registry. They are discovery/verification starting points, not claims that a bulk dataset has already been downloaded. Page availability is not a license. Source permissions, actual file contents, counts, schemas, update frequency and historical coverage must be verified before activation.

| Source ID | Authority / URL | Expected data | Initial status and restrictions |
|---|---|---|---|
| `vn_dav_registration` | Drug Administration of Vietnam (DAV): https://dichvucong.dav.gov.vn/congbothuoc/index | Original registrations, registration numbers, product/ingredient/strength/pack and manufacturer fields | `observed`: public lookup page and Excel control; actual export size/automation/rights pending. Portal explicitly warns original grant data exclude subsequent corrections, changes, additions and withdrawals. |
| `vn_dav_tender` | DAV: https://dichvucong.dav.gov.vn/congbotrungthauthuoc/ | Public award observations, registration/import identifiers, strength, unit, pack, manufacturer, awardee, buyer and decision reference | `observed`: public lookup and search fields; bulk download/API/rights not established. |
| `vn_dav_changes` | Official DAV notices and decisions, discovered from https://dav.gov.vn/ and the registration portal | Corrections, renewals, extensions, withdrawals and status evidence | `candidate`: resolve official notice/file URLs and validity semantics; never infer current authorization from grant alone. |
| `vn_bhxh_procurement` | Vietnam Social Security (BHXH): https://baohiemxahoi.gov.vn/vanban/Pages/default.aspx?ItemID=4569 ; `ItemID=4529` ; `ItemID=4423` | Published historical procurement files and decision attachments | `candidate`: references from prior research; direct page access was not verified for these files in the current review. Locate official replacements if necessary. Inspect attachments before ingest. |
| `vn_hospital_docs` | Official hospitals and health department procurement notices; e.g. https://bachmai.gov.vn/ and https://syt.dongnai.gov.vn/ | Tender award lists, request-for-quotation templates, published procurement annexes, actual filled quotations if legally published | `candidate`: each document must be discovered and registered individually. An RFQ is not a received supplier offer. |
| `vn_mcocr` | RIVF2021 MC-OCR: https://www.rivf2021-mc-ocr.vietnlp.com/dataset | More than 2,000 real receipt images, line annotation and geometry (organizer-reported corpus size) | `observed`: research-only dataset requires signed agreement and registration; not a pharmaceutical B2B dataset; do not download/use until approved. Use official split/annotation access rules. |
| `vn_authorized_private_docs` | Voluntary partner-provided, de-identified procurement/receipt/invoice documents | Authentic B2B quote, PO, delivery and invoice artifacts | `blocked_permission` by default. Require owner authorization and de-identification verification. Never assume partner access. |
| `third_party_reference` | Cassana and Medibase (https://cassana.vn/ and https://medibase.vn/); other documented datasets | Supplemental reconciliation/coverage checks | `candidate`: no unverified bulk collection or redistribution. Never treat an aggregator as independent proof if it republishes the same DAV record. |
| `pm_sim_events` | Existing authorized Go API/export or reviewed redacted product event contract | Synthetic procurement and application operational facts | `candidate`: enable only as WP07-WP09 contracts become available. Segregate from real-world market observations. |

Use authentic public structured files and authorized official exports before adding HTTP acquisition adapters. A documented manual export with exact source URL, export parameters, operator, retrieval time, original bytes and checksum is a valid ingestion mechanism. It is not a claim of automated source scraping. Do not reverse engineer a private API or invent undocumented endpoints. If a portal returns an access error, use an official downloadable alternative or record the blocker; do not evade it.

### 3.2 Rights registry

Create `datasets/sources/registry.json` with a strict schema and versioned review history. Example (illustrative, not a grant of rights):

```json
{
  "source_id": "vn_dav_registration",
  "registry_version": 1,
  "authority": "Drug Administration of Vietnam",
  "landing_url": "https://dichvucong.dav.gov.vn/congbothuoc/index",
  "owner_group": "data_stewardship",
  "access_mode": "manual_export",
  "status": "pending_rights_review",
  "rights": {
    "fetch": "pending",
    "local_process": "pending",
    "external_model_transfer": "denied",
    "redistribute_raw": "pending",
    "redistribute_derived": "pending",
    "public_demo": "pending",
    "terms_url": null,
    "evidence_ref": null,
    "reviewed_at": null,
    "expires_at": null
  },
  "allowed_hosts": ["dichvucong.dav.gov.vn"],
  "format_allowlist": ["xlsx", "csv"],
  "schedule": null,
  "freshness_policy": {"mode": "manual", "max_age_hours": null},
  "adapter_version": "unimplemented",
  "sensitivity": "public_source_unreviewed",
  "retention_policy_id": "pending"
}
```

Enforce explicit allowed permissions for each action. `pending`, expired, missing, or conflicting review state denies that action. Store evidence of terms/permission and decisions; do not log signed agreement details or private contact data publicly. Permission for local research does not imply public GitHub or demo redistribution. Require approval before sending any source material to a remote model provider, including OCR images and extracted text. If no permission to redistribute raw or derived records exists, publish only permitted aggregates, source links, schema, checksums when allowed, and deterministic synthetic fixtures. Keep restricted datasets outside Git.

### 3.3 Acquisition protocol

For each source, document schema samples, update semantics, pagination/export limits, terms, date and locale, retry classification, and rate budget. Implement bounded HTTPS requests with timeouts, exponential backoff with jitter, conditional requests when supported (ETag / Last-Modified), explicit user agent, and an allowlisted redirect policy. HTTP 401/403 or CAPTCHA = stop, no circumvention. Honor `Retry-After`; do not exceed approved limits. Separate discovery metadata from authorized file fetch. Avoid downloading files from arbitrary URLs inside documents.

For official XLSX/PDF exports, preserve the byte-for-byte original and a receipt manifest. Record whether the source provides full snapshots, change events, or no reliable cursor. Do not infer deletion or withdrawal from absence in a partial scrape or search result. Reconcile explicit corrections/withdrawals using evidence and observation times. All files enter quarantine until type, size, decompression limits, malware, and privacy checks pass. Reuse WP03/04 isolation policies rather than lowering the limit to make a source pass. Reject unsupported encrypted or macro-enabled content; do not execute Excel formulas, PDF scripts or embedded links. Document protected processing for larger approved files only through a reviewed safe adapter; never silently truncate rows.

### 3.4 Acquisition scale and evidence policy

| Data product | Collection target (not measured) | Quality/coverage expectation |
|---|---:|---|
| Registry corpus | 50,000+ observed registration records if authorized and available | Count registrations separately from unique verified commercial SKUs; include snapshot date and changes coverage |
| Award corpus | 100,000+ real award line observations if authorized and available | Separate duplicate publications, award revisions, valid comparable-price subset and unmatched rows |
| Authentic procurement docs | 200-500 distinct permitted files | Multiple publishers, layout families, periods, native/scan/mixed formats where available; no counting crops as original files |
| Receipt OCR supplement | Up to permitted MC-OCR corpus or other approved dataset | Respect official license, splits and annotations; report retail receipt vs pharmaceutical document slices separately |
| Real matching labels | Aim for 12,000 independently reconciled rows; meaningful challenge coverage | Naturally observed ambiguity and hard negatives; separately mark curated pair negatives; never manufacture authentic observations to meet count |
| OCR annotation | Aim for 300 independently checked pages/crops | Preserve document grouping; critical digit, strength, quantity and price tokens |

The original WP11 synthetic corpus minima and safety requirements remain unchanged. These additional real-world quantities are acquisition/coverage objectives, not a waiver of data quality or a fabricated release result. DP01 requires at least one permitted official registry export and a second independent procurement source for the real integration proof; DP06 must document the coverage goals, actual counts, and approved pre-tuning corpus manifest. If a required source or sufficient independent test coverage is unavailable, the real-world certification remains pending. Do not replace unavailable authentic data with generated rows and call it real. Any change to acceptance minima or evaluation scope requires a separately documented review, before tuning, with the limitation visible in the release verdict.

## 4. Storage, versioning and data contracts

### 4.1 Medallion layers

| Layer | Storage | Semantics | Publication rule |
|---|---|---|---|
| Bronze | Object storage, immutable bytes + JSON manifest | As acquired, with original source and observed timestamp | Restricted; do not mutate source bytes; no direct analytics from untrusted content |
| Silver | Versioned Parquet with explicit Arrow schema; quarantined/rejected rows separate | Typed, normalized, deduplicated by documented keys, evidence preserved, uncertainty explicit | Candidate snapshot only after row accounting and mandatory quality checks |
| Gold | dbt-managed DuckDB snapshot and curated Parquet; BigQuery versioned tables in cloud profile | Governed dimensions/facts/marts, certified metrics and release metadata | Publish only verified immutable snapshot; consumers read its explicit manifest |
| ML data products | Separate versioned manifests and permitted artifacts | Train/calibration/validation/test labels, evidence, policies and split restrictions | Freeze independently of model; no test feedback into tuning |

Example object layout (choose consistent actual names; these are proposed):

```text
pm-data-bronze/
  source=vn_dav_registration/sha256=<sha256>/original.xlsx
  source=vn_bhxh_procurement/sha256=<sha256>/original.pdf
  receipts/source=<source_id>/date=2026-12-13/<acquisition_id>.json
pm-data-quarantine/
  source=<source_id>/run=<run_id>/<restricted-artifact>
pm-data-silver/
  dataset=registration_observation/version=<snapshot_id>/year=2026/part-*.parquet
  dataset=tender_line_observation/version=<snapshot_id>/year=2025/part-*.parquet
  dataset=identity_crosswalk/version=<snapshot_id>/part-*.parquet
  dataset=document_ir/version=<snapshot_id>/part-*.parquet
pm-data-gold/
  release=<release_id>/warehouse.duckdb
  release=<release_id>/marts/<mart_name>.parquet
  release=<release_id>/exports/<approved_export>.csv
  release=<release_id>/manifest.json
pm-data-evaluation/
  corpus=<corpus_id>/version=<version>/manifest.json
  corpus=<corpus_id>/version=<version>/splits/<split>/labels.parquet
```

Separate logical receipt IDs (each observation/retrieval event) from content hashes (identical bytes stored once under source namespace). A source returning the same content twice records two receipts but does not duplicate canonical rows. Store `raw_object_uri`, `content_sha256`, `retrieved_at`, `source_published_at` when known, acquisition method, source locator, media type, schema/parser versions, and rights revision. Credentials/signed URLs never appear in manifests. Original objects remain immutable subject to lawful retention/deletion obligations; if a source is no longer permitted, withdraw affected publications and record a tombstone without retaining prohibited content.

Partition by stable low-cardinality source/year or observation date where beneficial, not by product ID or high-cardinality supplier. Small-file compaction produces a new physical version with equivalent logical rows, not silent in-place mutation. Record compression, schema version and file digests. Store UTC timestamps and explicit source-local date/time semantics (`Asia/Ho_Chi_Minh` for Vietnamese local dates when established). Date-only values remain dates; do not invent a time. Use deterministic sorting and canonical JSON for manifest hashing. UUID/ULID run IDs may be nondeterministic; logical row hashes exclude transient execution timestamps and run IDs.

### 4.2 Shared type rules

- IDs: stable opaque keys derived from source-native identifiers or governed canonical mappings. Never use mutable product name alone as a stable business key. Keep the original string beside its normalized value.
- Hashes: lower-case SHA-256 hex; compare against original bytes. `record_hash` includes documented canonical business fields, not transient metadata.
- Money: preserve original text, source currency, scale, tax/fee basis and quantity unit. Warehouse stores exact DECIMAL values (e.g. DECIMAL(38,6) subject to adapter parity) and uses explicit rounding rules. The Go operational domain continues to use checked integer VND. Do not round fractional historical unit prices into false equivalence. Block unsupported fractional operational imports rather than silently changing them.
- Quantities and strength: exact decimal or rational representations, normalized unit code, dimensional meaning (mass, volume, activity, count), and original text. Preserve denominator, combination ingredient proportions, dosage form, release, and commercial pack; never compare incompatible units by numeric conversion alone.
- Null semantics: `unknown`, `not_applicable`, `not_reported`, `invalid`, `conflict` must be distinguishable when material. Null is not zero, empty is not confirmed absent, unknown tax is not tax-free.
- Evidence: every accepted extracted or reconciled critical field links to an immutable artifact and exact locator. For a PDF/image retain page, coordinate system and bounding region; for spreadsheet retain workbook/sheet/cell range; for structured rows retain source-native key or row ordinal plus file checksum. Preserve parser version and original representation.
- Data classifications: `PUBLIC_APPROVED`, `RESTRICTED_RESEARCH`, `AUTHORIZED_PRIVATE_DEIDENTIFIED`, `SYNTHETIC`, `SIMULATED_TRANSACTION`, `QUARANTINED`. Publication allowlists are action-specific; derived data inherits the most restrictive applicable source rights until reviewed.

### 4.3 Data control database (separate from product DB)

Define migrations for the following logical tables. Implement with typed SQL and tests in the data-plane package; use a transactional database role, not application SQL access.

| Table | Grain / key | Required state |
|---|---|---|
| `source_registry` | `(source_id, registry_version)` | Terms/rights decision, access method, freshness and retention policy, adapter version |
| `source_cursor` | `(source_id, cursor_namespace)` | Last successfully committed cursor or snapshot watermark, last verified content, optimistic version |
| `acquisition_receipt` | `acquisition_id`; unique source/request observation key | URI, parameters hash, response metadata, object hash, rights revision, observed time, fetch outcome |
| `data_run` | `run_id`; unique `run_key` | DAG/interval, input-set fingerprint, candidate commit/config, state, attempt, lease/owner, started/ended times, published snapshot |
| `data_run_step` | `(run_id, step_id, attempt)` | Input/output manifests, counts, errors, duration, trace correlation |
| `data_snapshot` | `snapshot_id` | Dataset, schema version, parent snapshots, ordered artifact list/checksums, logical fingerprint, quality result, classification |
| `quality_result` | `(snapshot_id, rule_id, run_id)` | Severity, counts, denominator, threshold, result, redacted sample reference |
| `publication` | `(product_name, environment, release_id)` | Immutable manifest hash, state, approval/evidence, producer run and commit |
| `publication_pointer` | `(product_name, environment)` | Current release ID, compare-and-swap version, previous verified release |
| `lineage_edge` | `(input_asset_version, output_asset_version, job_version)` | Run reference, transformation type, source/evidence scope |
| `annotation_decision` | `(label_id, revision)` | Source refs, reviewer, independent label status, reason, superseded decision, split eligibility |
| `catalog_import_receipt` | `(tenant_id, release_id, proposal_key)` | Authorized actor/service, request fingerprint, Go import batch IDs, result and retry status |
| `data_issue` | `issue_id` | Severity, affected version/source, owner, root cause, disposition, reopen history |

The control plane is not a substitute for WP03 job fencing. Its publication CAS must provide equivalent protection against stale competing data publishers. At most one live writer may publish a given product/environment. Use a transactional row lock/lease and monotonically increasing publication version or fence; reject obsolete workers after reassignment. Airflow task state alone cannot certify a published release.

### 4.4 Silver contracts

The following contracts define minimum fields and grains. Actual schemas must be machine-readable (JSON Schema/Pydantic + Arrow/Parquet contracts, compatible with warehouse SQL types). All include `source_id`, `acquisition_id`, `content_sha256`, `source_record_key`, `record_hash`, `evidence_refs`, `observed_at`, `schema_version`, `parser_version`, and `data_classification`, unless the table is derived and instead references all parent assets explicitly.

| Dataset | Grain / key | Required fields and semantics |
|---|---|---|
| `registration_observation` | One observed source registration line/revision, not one SKU | Original/current registration identifier as reported, old identifier when available, product name raw/normalized, ingredient list, strength, form, route, release, manufacturer raw/canonical candidate, country, registrant, pack descriptions, grant/expiry/decision date if known, authorization evidence status |
| `registration_status_event` | One explicit official status/correction event per affected registration | Event identifier, event type (grant/correction/renewal/withdrawal/etc.), effective date if stated, observed time, decision URL/hash, affected key, supersession evidence. Unknown effective date remains unknown. |
| `pack_observation` | One explicitly reported pack configuration per source record | Pack text, hierarchy of unit/quantity levels, ordering unit, verified base unit count if known, status and evidence; no inferred commercial pack from ambiguous strings |
| `tender_line_observation` | One observed award/decision line and revision | Buyer organization, awardee, manufacturer, decision ID/date, lot/line ID if reported, registration/import ID, drug description, unit/pack, amount, quantity, currency, tax basis, awarded value if reported, decision status, revision link |
| `procurement_request_line` | One request-for-quotation or purchase-list line | Request ID, issuing org, request date, requested drug/attributes/quantity, no assumption of awarded supplier or price; separate from award facts |
| `document_ir` | One artifact version / parser result | Document kind, page/sheet layout, rows, field values, evidence anchors, quality flags, unsupported regions, parser route and model mode |
| `document_extraction_row` | One source row and extraction revision | Document ID, source row locator, extracted raw + typed fields, confidence/review state, parser/model config, provenance |
| `organization_reference` | One observed organization name/identifier | Org type (manufacturer/registrant/awardee/buyer), identifier when authorized, country, normalized name and alias candidates; no personal contact details |
| `identity_crosswalk` | One source record, catalog generation and decision revision | Candidate registration/product/pack IDs, resolution level, decision path, all identity-gate results, evidence, reviewer, effective/observed time, superseded status, policy version |
| `rejected_record` | One rejected source unit/row and reason | Redacted raw reference, error code, affected field, severity, retry/review disposition. No raw PII in logs. |
| `simulation_event` | One authorized redacted application event | Tenant-scoped export ID, event type, synthetic IDs, amount/qty as allowed, event time, `SIMULATED_TRANSACTION`; never join into real price denominators |

Source field mapping is versioned per layout. Example: `So GPLH`/registration number is an identifier, not numeric; preserve leading zeros and punctuation in raw fields; normalization must not collapse distinct regulatory identifiers without evidence. Maintain unit and header alias dictionaries derived only from permitted training/operational data, never from frozen test labels.

### 4.5 Source identity, deduplication and history

Distinguish (1) an acquisition, (2) a physical row occurrence, (3) a source business key, (4) a canonical product identity, and (5) a commercial SKU. A row occurrence can be addressed by hash + sheet/page + row/cell locator. A native award-line ID is preferred; otherwise construct a documented composite using publisher, decision, lot/line and observed attributes. If a reliable identity cannot be established, retain separate observations and a duplicate-review case rather than merging by name, price or row position. Republishing an identical official decision on another website is not a second award. Maintain publication linkage and revision evidence; a changed decision may supersede a prior line rather than add awarded value.

Preserve both source-effective time and observation/system time (where available) to support as-of queries and late arrivals. Changes in identity-bearing attributes create a new governed version, not an in-place overwrite. SCD2 dimensions maintain non-overlapping validity intervals. Explicit cancellation/withdrawal events close the relevant business state as defined by the source; lack of a row does not imply cancellation. For unknown dates, record the limitation and do not invent an effective interval. Any restatement of past analytics must produce a new release and retain old snapshots where lawful.

## 5. Orchestration and processing lifecycle

### 5.1 DAG inventory

Use a small number of maintainable DAGs with typed task parameters. Source-specific mapping lives in adapters/configuration, not copied DAG code. DAG file import must not make network calls. Use explicit data intervals and deterministic inputs, not wall-clock `now()` as the data selection key. Schedule parameters below are initial **design defaults**, subject to permission and actual source publication behavior.

| DAG ID | Trigger / proposed cadence | Required tasks | Output |
|---|---|---|---|
| `dp_source_discovery` | Manual / approved weekly metadata review | Verify rights and source configuration; discover eligible changes/files; emit plan without unauthorized fetch | Source inventory and change observations |
| `dp_registration_ingest` | Authorized daily/weekly snapshot or manual export event | Plan interval, fetch/intake, verify, quarantine, profile, normalize, reconcile official status changes, write candidate snapshot | Silver registrations/status/pack |
| `dp_procurement_ingest` | Authorized weekly or published-document event; historical backfill | Acquire official files, classify RFQ vs award, validate, route parsers, dedup/reconcile revisions, write candidate snapshot | Silver award/request observations |
| `dp_document_ingest` | Manifest-triggered; bounded batch | Scan -> deterministic parse/OCR via permitted WP03/04 path -> DocumentIR -> evidence validation -> row candidates | Document corpus and extraction rows |
| `dp_identity_resolution` | On new validated source/catalog versions | Build reference candidates; run deterministic/existing matching engine; verify hard gates; persist decision/review queue; publish approved crosswalk | Versioned identity crosswalk |
| `dp_warehouse_publish` | On coherent input snapshot set; manual backfill | Resolve manifests; build dbt staging/intermediate/dim/fact/marts; run tests; publish immutable release; atomically update pointer | Gold warehouse and BI exports |
| `dp_catalog_proposals` | On approved crosswalk release, manual or authorized batch | Generate verified catalog proposals, validate pack/identity/tenant, submit existing import contract, reconcile receipt | App catalog import evidence |
| `dp_ml_dataset_build` | Explicit version request only | Rights checks, sampling/annotation validation, split construction, freeze manifest, produce corpus package | Train/calibration/validation/test artifacts |
| `dp_data_health` | Hourly local monitoring (configurable); no bulk scraping | Check freshness, run health, quality, manifests, publication lag, storage, access policy expiry | Alerts and data quality reports |
| `dp_replay_backfill` | Explicit authorized source/date/version range | Reprocess immutable inputs or permitted historical exports, isolate output, compare changes, validate, publish only after reviewed policy | Reproducible backfill release |

Airflow tasks exchange small IDs and manifest paths via XCom, not raw files, dataframes or secrets. Use pools for source requests, OCR/model jobs, and the serialized warehouse publisher; default one concurrent publication per target. Configure maximum attempts, execution timeouts and backoff per retryable error category. Authentication denial, contract failure, security quarantine and missing rights are not retry storms. Cap historical catchup; require an explicit bounded interval and approved acquisition method for backfill. CI replay uses local authorized fixtures and no external requests.

### 5.2 Run state machine

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> ACQUIRING
    ACQUIRING --> VALIDATING
    VALIDATING --> TRANSFORMING
    TRANSFORMING --> QUALITY_CHECK
    QUALITY_CHECK --> READY_TO_PUBLISH
    READY_TO_PUBLISH --> PUBLISHED
    ACQUIRING --> RETRYABLE_FAILURE
    VALIDATING --> BLOCKED
    TRANSFORMING --> RETRYABLE_FAILURE
    QUALITY_CHECK --> BLOCKED
    READY_TO_PUBLISH --> RETRYABLE_FAILURE
    RETRYABLE_FAILURE --> PLANNED
    BLOCKED --> PLANNED: corrected input or authorized remediation
    PUBLISHED --> SUPERSEDED: new release
    PUBLISHED --> WITHDRAWN: rights or integrity incident
```

All status changes are persisted with expected version checks and audit entries. No transition marks a blocked quality gate as passed. Define `run_key = hash(dag_id, source_id/scope, logical_interval, input_manifest_set, code_sha, config_sha, target_environment)` once inputs are locked; acquisition planning may use a separate discovery key before the immutable input set is known. Retries of the same key reuse existing successful artifacts after hash verification. New source bytes or parser/config version produce a new candidate run. Never substitute a new input set under an existing run identity.

### 5.3 Incremental processing and backfill

1. Read the last committed source cursor and rights revision.
2. Discover/acquire new or changed permitted objects. Where stable cursor semantics do not exist, compare complete authorized snapshots or file content hashes. Record coverage/completeness, not guessed deletions.
3. Normalize all affected records with versioned parsers. Quarantine malformed units; account for every input row.
4. Identify affected source business keys and downstream dimensions/facts. Include late-arriving corrections; do not process only the maximum event date.
5. Build a candidate snapshot in an isolated location. Use deterministic merge logic with unique keys and an explicitly defined lookback/reconciliation window when relevant. For dbt incremental models, test update/delete/supersession semantics per adapter; use full refresh where correctness requires it.
6. Verify candidate against schema, uniqueness, reconciliations, identity safety, lineage and business tests.
7. Publish an immutable manifest using the data control CAS. Commit the appropriate cursor only after the source snapshot is durable and validated; Gold publication references exact already-committed source versions. A failed Gold build does not advance the Gold pointer or require re-fetching Bronze.
8. Retry safely after interruption. Replays of identical inputs/config produce the same **logical** dataset fingerprint and facts. File byte equality across independent Parquet/warehouse builds is not assumed; record file checksums for each actual artifact.

For backfills, default to replaying already acquired immutable data, not fetching the current portal state and calling it historical. If historical coverage is missing, report that gap. Backfill runs write separate candidate versions and cannot silently overwrite a newer current release. Compare source-effective and observed history; promote a backfilled/restated release only through CAS with appropriate authorization. Provide dry-run scope, counts, cost and source rights checks before running a large backfill.

### 5.4 Atomic publication protocol

Object stores and warehouse builds do not participate in a single distributed transaction. Avoid pretending they do. Implement a manifest-based protocol:

- Write candidate files to version-specific staging paths. Validate row counts, schema and SHA-256 for all required files. For a local DuckDB build, close/checkpoint it before hashing or exposing it.
- Write immutable `manifest.json` containing parent versions, code/config/lockfile hashes, source rights, schema versions, row accounting, quality result references, output checksums, sensitivity, build time and run ID.
- Acquire the publication lock/fence; verify the expected prior pointer, candidate identity, required gates, rights state and artifact existence/digests again. Update publication state and current pointer in one data-control transaction.
- Readers resolve the published pointer once, then consume immutable assets from that release only. They do not list mutable prefixes or query partially updated tables. No current pointer is advanced on failure.
- If a crash occurs after file write but before pointer commit, leave an unreferenced candidate; reconcile/clean after retention and checks. If a crash occurs after pointer commit but before acknowledgment, retry observes the same published release and exits idempotently. Stale publisher receives a conflict and cannot overwrite the newer pointer.
- For a defective release, roll back to a previously verified, still authorized snapshot via a new audited pointer change. Revoke unauthorized releases and derived artifacts; never roll back into an expired permission.

For DuckDB, serialize writers and generate a versioned immutable `.duckdb` file for readers, not one shared file concurrently modified by Airflow, BI and API processes. Power BI consumes approved extracts, not a locked mutable warehouse. Cloud profile loads versioned BigQuery tables/datasets and publishes a manifest/version reference. Consumers must pin that release; if convenience views are used, do not claim multi-view atomicity without proving it. No cross-adapter performance or transactional parity claim until tested.

### 5.5 Failure and recovery policy

| Failure | Expected behavior |
|---|---|
| Source 429/5xx, timeout | Bounded retry with budget and `Retry-After`; previous good publication remains available |
| Source 401/403, changed terms | Stop acquisition, alert owner, rights state blocked |
| Header or schema drift | Store permitted raw bytes, quarantine affected file/records, fail contract gate, preserve old pointer |
| Worker killed during parse/build | Retry immutable input; reuse verified completed steps; no duplicate facts |
| Crash before/after publication commit | Reconcile candidate or replay same release; one current pointer |
| Corrupt object/hash mismatch | Quarantine; fail before consuming; restore from authorized verified backup |
| Late/corrected tender decision | Rebuild affected keys and historical version; no duplicate award totals |
| Missing identity evidence | Review/abstain; no verified catalog proposal or comparable-price fact |
| Data source not accessible | Keep explicit `blocked_source` status; continue independent tasks, never substitute invented records |
| Airflow metadata outage | Pause scheduling safely; existing product remains available; recover metadata and resume using durable data run ledger |
| BI/reporting outage | Data pipeline can continue; do not block Go business mutations |

## 6. Document intelligence and master data management

### 6.1 Parser routing and shared services

Use WP04 deterministic-first routing and its versioned schemas: CSV/XLSX native parser (`openpyxl` or reviewed equivalent); native PDF (`Docling`); scanned/mixed PDFs and images (`PaddleOCR`/approved image processing); bounded multimodal fallback only if document rights permit provider transfer. The original document parsing safety and quarantine policies apply to all external files. Do not send content to an LLM simply because it is available. Preserve formulas as text/cached source values when permitted; never execute them or treat stale formula caches as authoritative without validation. Detect repeated headers, merged cells, multiline cells, locale-specific decimal/thousands separators, and blank/unknown quantity.

For public corpus batches, prefer a shared versioned pure parsing library or an isolated data worker using the same contracts and safety tests. If invoking existing WP03/WP04 services, use authorized internal task submission and the fenced job protocol; poll or consume terminal status through its existing contract. Do not make the same document run through both Airflow and Celery as independent writers. If a capability is not yet landed, record a DP dependency and continue structured data ingestion; do not add a competing mock OCR/matching engine and count it as complete.

### 6.2 Canonical identity levels

Use a layered identity model to avoid a common error: treating a registry entry as a one-to-one SKU.

| Resolution level | Meaning | Eligible for operational SKU import? |
|---|---|---|
| `REGISTRATION` | Evidence-supported regulatory registration/variant relationship | No, not by itself |
| `PRODUCT_IDENTITY` | Verified commercial product identity attributes (brand, components, strength, form, route, release, manufacturer as required by existing gates) | No, if ordering pack not verified |
| `COMMERCIAL_SKU` | Exact product identity + verified commercial pack/hierarchy and identifiers | Candidate for authorized import, subject to Go validation |
| `AMBIGUOUS` / `NO_MATCH` / `CONFLICT` | Unresolved, insufficient, absent or conflicting evidence | No |

Reuse the WP05 eleven deterministic identity gates and Go/Python parity vectors without changing their definitions. Exact registration lookup can narrow candidates, but must not override critical conflicts or missing required pack information. Verified supplier codes remain tenant-specific; registration number and historical tender code are not automatically verified supplier mapping identifiers. No similarity score, brand string, LLM suggestion, or manual click can override a critical deterministic conflict. A correction must be backed by source evidence, produce a new revision, and rerun applicable gates. Keep `CALIBRATED_AUTO_ENABLED=false` until the original and adopted real-data gates authorize activation and the required human sign-off occurs.

### 6.3 Cross-source reconciliation

1. Preserve each original description, identifier, units, manufacturer and source date.
2. Normalize Unicode (maintain raw accents), whitespace, common abbreviations, and explicit dimensional units. For text retrieval, use a derived accent-folded search representation; never use it alone as canonical identity.
3. Resolve registration identifier and explicit old/new identifier links from official evidence. Check temporal applicability and status. Distinguish unknown status from verified active status.
4. Generate candidate commercial identities using WP05 exact lookup, hybrid retrieval, RRF, fuzzy and reranking where appropriate. Never inject held-out evaluation label mappings into the matcher or alias dictionary.
5. Apply deterministic gates on full typed attributes, hydrated against authoritative snapshots. Record all critical missing/conflicting fields. Resolve pack separately from registration.
6. Emit `VERIFIED`, `NEEDS_REVIEW`, `REJECTED_CONFLICT`, `NO_MATCH`, or the exact existing product vocabulary through a contract mapping. Store decision path, policy/model/catalog versions and evidence.
7. Human steward reviews ambiguous cases using WP06 semantics; independent verification is required for ground-truth labeling. Preserve reviewer and revision history. Verified crosswalk changes produce a new snapshot.

Prioritize official registry decisions for regulatory facts and official award decisions for award observations. Never use a source priority rule to hide a conflict in manufacturer/strength/pack. Keep competing observed values and explicit uncertainty. A third-party copy of an official record is not independent verification. Data quality and coverage must show unresolved rows; do not quietly drop difficult cases to increase matching precision.

### 6.4 Stewardship and authorized application import

Use verified public-reference crosswalk rows as **proposals**, not automatic business database mutations. Export a canonical staging CSV/XLSX or versioned import request matching the current Go contract. The WP02 handoff reports an existing catalog import template with 13 columns (including JSON fields for components, pack and identifiers), up to 2 MiB and 5,000 data rows, with preview, selected rows, chunked commit and resume. Inspect the actual contract and current limits before implementation. Split input safely to fit validated limits; never bypass them or silently truncate data.

Each proposal has `release_id`, `proposal_key`, `source_evidence_id`, intended tenant, operation, expected SKU revision, and request hash. Use a dedicated explicitly authorized actor/service membership and existing authentication/idempotency/optimistic locking. A data batch cannot grant itself permissions. Require preview, eligible-row selection, audit and independent verification where existing catalog/alias policies require it. Reconcile committed/rejected rows and stable batch receipts. Replaying the same proposal for the same tenant must create no duplicate SKU/revision. A changed identity or stale operational revision requires re-review.

Public registry data must not create live supplier offers, available inventory, or current procurement authorization. Historical tender price observations stay in the analytical domain. If used in a simulation scenario, create a clearly labeled synthetic operational offer with separate IDs and explicit historical reference; never present it as a real current quote. Avoid loading full raw catalog into WP02 selectors that eagerly load directory pages: verify large-catalog pagination and performance before a large import. The product's existing Qdrant generation remains a projection of committed authorized operational catalog records, updated through WP05 indexing, not direct data-plane vector writes. Offline public-reference retrieval used for evaluation remains separately versioned and isolated from tenant indices.

## 7. Warehouse and Analytics Engineering

### 7.1 Layered dbt project

Use one dbt project with adapter-specific profiles and macros limited to real dialect differences. Model contracts, data tests, metric definitions and logical grains are shared. Start locally with DuckDB. BigQuery is a separate cloud deployment target, with adapter parity tests and a budget review before use.

```text
data/dbt/
  dbt_project.yml
  packages.yml
  profiles.example.yml
  macros/
    normalized_money.sql
    comparable_price.sql
    canonical_record_hash.sql
  models/
    sources.yml
    staging/
      stg_registration_observation.sql
      stg_registration_status_event.sql
      stg_tender_line_observation.sql
      stg_procurement_request_line.sql
      stg_document_extraction_row.sql
      stg_identity_crosswalk.sql
      stg_simulation_event.sql
      schema.yml
    intermediate/
      int_registration_history.sql
      int_verified_pack_identity.sql
      int_tender_revision_history.sql
      int_tender_current.sql
      int_comparable_award_price.sql
      int_identity_coverage.sql
    dimensions/
      dim_date.sql
      dim_drug.sql
      dim_commercial_sku.sql
      dim_manufacturer.sql
      dim_supplier.sql
      dim_buyer.sql
      dim_region.sql
      dim_source.sql
      dim_document_layout.sql
      dim_model_config.sql
    facts/
      fact_tender_award.sql
      fact_drug_price.sql
      fact_procurement_request.sql
      fact_document_extraction.sql
      fact_matching_result.sql
      fact_ai_evaluation.sql
      fact_pipeline_run.sql
      fact_procurement_sim.sql
    marts/
      mart_price_intelligence.sql
      mart_supplier_intelligence.sql
      mart_regional_procurement.sql
      mart_identity_coverage.sql
      mart_data_quality.sql
      mart_ai_performance.sql
      mart_pipeline_operations.sql
    exposures.yml
  snapshots/
  seeds/                 # small allowed dictionaries and synthetic fixtures only
  tests/                 # generic and singular data tests
```

`dbt source` inputs resolve a locked manifest set; never glob a mutable latest folder. Staging models type and rename fields without inventing facts. Intermediate models resolve history, duplicates and comparable-price eligibility. Dimensions and facts document grain, key, update policy and null handling in YAML. Marts expose explicitly named measures. Every public model has descriptions, owners, classifications, and source lineage. Use dbt contracts where supported, plus adapter-independent schema assertions. Do not assume that a model passing on DuckDB automatically behaves identically on BigQuery.

### 7.2 Dimensional model

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_TENDER_AWARD : decision_date
    DIM_DRUG ||--o{ DIM_COMMERCIAL_SKU : product_identity
    DIM_COMMERCIAL_SKU ||--o{ FACT_TENDER_AWARD : verified_pack
    DIM_MANUFACTURER ||--o{ FACT_TENDER_AWARD : manufacturer
    DIM_SUPPLIER ||--o{ FACT_TENDER_AWARD : awardee
    DIM_BUYER ||--o{ FACT_TENDER_AWARD : buyer
    DIM_REGION ||--o{ FACT_TENDER_AWARD : buyer_region
    DIM_SOURCE ||--o{ FACT_TENDER_AWARD : source
    DIM_COMMERCIAL_SKU ||--o{ FACT_DRUG_PRICE : comparable_sku
    DIM_DATE ||--o{ FACT_DRUG_PRICE : observation_date
    DIM_DOCUMENT_LAYOUT ||--o{ FACT_DOCUMENT_EXTRACTION : layout
    DIM_MODEL_CONFIG ||--o{ FACT_MATCHING_RESULT : model_policy
    DIM_MODEL_CONFIG ||--o{ FACT_AI_EVALUATION : candidate
    FACT_TENDER_AWARD {
      string award_line_version_key PK
      string award_line_key
      string sku_version_key FK
      string supplier_version_key FK
      string buyer_version_key FK
      date decision_date FK
      decimal reported_quantity
      decimal reported_unit_price
      decimal reported_awarded_value
      string price_basis
      string evidence_id
    }
    DIM_COMMERCIAL_SKU {
      string sku_version_key PK
      string sku_business_key
      string drug_version_key FK
      string verified_pack_key
      date valid_from
      date valid_to
      boolean is_current
    }
```

The ER diagram is conceptual. Unknown or unresolved identities have explicit dimension members or nullable foreign keys as specified; never create a false verified SKU to satisfy a not-null test. All history-aware joins use the effective/observed date policy of the dataset, not the latest dimension blindly. For unresolved history, mark `as_of_quality=unknown` and exclude from metrics requiring a reliable historical comparison.

#### Dimension contracts

| Dimension | Grain | Key and history rules |
|---|---|---|
| `dim_date` | One calendar date | ISO date key, year/month/quarter, source-local date semantics documented |
| `dim_drug` | One governed commercial product identity version | Surrogate version key + stable product business key; components/form/route/release/manufacturer; registration references do not alone establish identity |
| `dim_commercial_sku` | One verified product/pack identity version | Pack hierarchy, ordering and base-unit codes, source evidence, status; use product plus pack as governed identity |
| `dim_manufacturer` | One manufacturer identity version | Stable ID, verified alias mappings and country, validity history; uncertain aliases unresolved |
| `dim_supplier` | One awardee organization identity version | Distinguish awardee from manufacturer/registrant; use verified business identifiers only when permitted |
| `dim_buyer` | One buying organization identity version | Buyer type, reported location and organization identity; not patient or individual employee data |
| `dim_region` | One governed region code/version | Preserve source geographic naming/time and official mapping version; do not silently apply current geography to historical records |
| `dim_source` | One source registry version | Authority, classification, rights and source scope |
| `dim_document_layout` | One document template family version | Publisher/layout family, format, classification; ML split grouping ID |
| `dim_model_config` | One model/policy/index/parser/config combination | Exact versions/digests, `MODEL_MODE`, policy version, index generation, dataset version |

Use SCD Type 2 where real changes are known: `business_key`, `version_key`, `record_hash`, `valid_from`, `valid_to` (exclusive), `is_current`, `observed_from`, `observed_to`, `time_quality`. Define non-overlap rules within a known validity timeline; for corrections with uncertain source-effective date, represent observation-time history separately. A current row means current **observed version**, not verified current drug registration validity. Use dbt snapshots for appropriate observed-source history, not as a substitute for explicit official event reconciliation. Test equal timestamps, late events, unchanged reruns, correction and withdrawal.

#### Fact contracts

| Fact | Required grain | Important measures / dimensions |
|---|---|---|
| `fact_tender_award` | One deduplicated award-line revision | Source decision/lot/line, dates, source lineage, reported qty/unit/price/value, currency/tax basis, revision status, verified identity level, buyer/supplier/manufacturer/region |
| `fact_drug_price` | One eligible historical price observation at an explicit price basis | Exact comparable SKU version, ordering/base-unit basis, source unit price, normalized unit price, date, currency, tax/fee status, comparability exclusion reason in upstream quality view |
| `fact_procurement_request` | One RFQ/request line revision | Requested quantity/identity, buyer, request period, evidence; no award value implied |
| `fact_document_extraction` | One extraction attempt for a document/row under a locked parser config | Parse route, accepted/rejected rows, evidence, latency, cost (actual when available), model mode and corpus class |
| `fact_matching_result` | One matching decision for a source row, catalog generation and policy/model version | Resolution level, decision path, candidate count, gates, review state, latency and optional verified label reference |
| `fact_ai_evaluation` | One measured metric per evaluation run, suite, cohort and config | Numerator, denominator, value, uncertainty, eligible population, corpus class, target and verdict |
| `fact_pipeline_run` | One data pipeline run (step detail separate) | Duration, inputs/outputs/rejects, retries, bytes, quality result, cost scope, manifest IDs |
| `fact_procurement_sim` | One approved simulated transaction event | Tenant/export scope, synthetic order/receipt/invoice event, amount/qty and state; never counted in real tender marts |

Every fact has a deterministic event/version key, provenance and release membership. Maintain separate current/valid-as-of views for analysis of awards to avoid double-counting revisions. A raw history fact may intentionally contain all versions; label it accordingly. Additive measures are only additive at the defined grain, currency and source scope. Facts with different grains must not be joined in a way that multiplies quantities or prices. Document conformed dimensions and test joins with a hand-calculated fixture.

### 7.3 Price normalization and metric policy

A source price is eligible for comparable-price analytics only when all required dimensions are verified: same commercial SKU and pack/base-unit conversion; comparable currency and tax/fee basis; known price and quantity unit; relevant period and source scope; non-conflicting, non-superseded record. Use exact rational/decimal conversion, not float. Never normalize an unknown ordering unit by assuming that one pack means one tablet. Do not compare 500 mg and 650 mg or different manufacturers as equivalent SKUs. Where a question groups by ingredient or strength, make the aggregation explicitly a heterogeneous descriptive category, not a recommended substitute or a comparable-price ranking.

Example **synthetic arithmetic fixture**, not an actual drug/quote: identical verified SKU, 100 units per box, same net VND basis. One record has 95,000 VND/box; another 98,000 VND/box. Normalized prices are 950 and 980 VND/base unit. A 650 mg SKU with a similar name remains a different identity. A record with unknown VAT basis may remain a valid observed award but is excluded from direct comparable-price rankings until a policy-supported comparable cohort exists.

| Metric | Definition and guard |
|---|---|
| Observed awarded value | Sum the reported value of deduplicated eligible award lines in a defined decision-date window. If derived from quantity x unit price, label `derived` and use exact compatible units; expose reported vs derived reconciliation. Never imply actual payment or delivery. |
| Award count | Count distinct authoritative award/decision entities according to published grain; separately report line count. |
| Supplier awarded-value share | Supplier's eligible awarded value / total eligible observed awarded value in the same scope. Report denominator, source coverage and unknown supplier share. Not market share. |
| Supplier concentration (HHI) | Sum squared eligible shares (declare 0-1 or 0-10,000 scale). Coverage and unknown handling explicit; no industry-wide concentration claim. |
| Comparable unit price | Exact normalized price at common verified base/ordering unit and matching price basis; show observation date, currency and conversion evidence. |
| Median / IQR price | Unweighted distribution of eligible deduplicated observations in a defined SKU/time/basis cohort. Report sample size; optional weighted average uses valid comparable quantities and explicit weight. Never average precomputed averages. |
| Historical price change | Same comparable SKU/basis across stated periods; return null if baseline absent/zero or cohort not comparable. Show both sample counts. |
| Potential historical price gap | Descriptive spread between comparable observations; not promised savings or a current procurement recommendation. |
| Identity coverage | Verified commercial SKU rows / all eligible observed source rows; show registration-only, unresolved, conflict and unknown counts separately. |
| Document acceptance rate | Valid extracted source rows / explicitly defined input row population; report unsupported/unknown counts and document failures. Not accuracy without independent labels. |
| Data freshness | Age since last successful verified observation and publication; separately show source event lag where source date exists. Manual exports show manual freshness status. |
| AI accuracy | Exact numerator/denominator and corpus/config from verified labels; no mixture of synthetic and real evaluation without separate reporting. |

Data marts must include `release_id`, `as_of`, scope/source coverage, unit definitions, classification, and exclusion counts in metadata or rows as appropriate. Sparse cohorts show insufficient sample size instead of a misleading rank. A price anomaly flag may use robust IQR/MAD within a comparable group with configurable minimum sample size; label as a statistical observation, not fraud, supplier wrongdoing, or medical quality. Do not show personal data in BI.

### 7.4 Incremental model acceptance

Implement at least one dimension update and one award-line incremental model with validated merge semantics. Execute the following sequence on a deterministic fixture and a permitted source sample: initial build, identical replay, new award, late-arriving revision, explicit cancellation, changed manufacturer attribute, unknown date, then full rebuild. Compare logical fingerprints and metric totals from incremental vs full build. All differences must be explained by documented semantics, not ignored. Use unique-key constraints/tests and ensure historical validity intervals do not overlap unexpectedly. Compare query plans, elapsed time and bytes/rows scanned on the same input and machine; no speedup is claimed until measured.

## 8. Business Intelligence and data serving

### 8.1 Required report pages

Produce a reproducible Power BI report specification and build the report when the actual authoring environment is available. Local gold exports and SQL outputs are mandatory regardless of Power BI availability. Use a restrained enterprise design compatible with the existing visual language, but keep BI separate from transactional UI. No new consumer storefront or real ordering feature.

| Report page | Core visuals and filters | Required drill-through / evidence |
|---|---|---|
| Market / procurement overview | Observed award count/value, date trend, buyer and source coverage, verified/unresolved identity | Source decision and release ID; clear awarded-not-delivered banner |
| Price intelligence | SKU-level historical price distribution, median/IQR, comparable cohorts, price basis filters | Source observation, unit conversion, decision date, excluded rows |
| Supplier intelligence | Awarded value/share by awardee, concentration, product mix, coverage | Supplier identity evidence and source award lines; unknown supplier category |
| Regional procurement | Observed award patterns by buyer geography, period and product group | Historical region mapping, buyer/source scope; no inference of patient demand |
| Data quality and stewardship | Source freshness, valid/rejected counts, missing critical fields, duplicates, unresolved identity, schema drift | Run ID, rule ID, redacted error sample, issue owner |
| AI evaluation | OCR/extraction accuracy, Recall@20, Top-1, abstention, coverage, calibration, p95 latency and cost | Corpus and model/config versions, real vs synthetic filter, exact denominator, gate verdict |
| Pipeline operations | DAG run success, processing throughput, stage latency, backlog, retries, publication age | Airflow run and trace IDs, artifact manifest, prior release status |

Default filter excludes simulated transactions from real procurement pages. Simulation analytics, if implemented, is a separate clearly labeled page and dataset. Include tooltips/metric glossary, report-level release ID, last observed date, empty states, source completeness and accessibility-friendly contrast/text alternatives. All cards derive from certified marts, not manually typed demo numbers.

### 8.2 Power BI deliverables and reproducible fallback

- Local: immutable curated Parquet and UTF-8 CSV extracts, a manifest with schemas, file hashes and row counts, a date dimension, and documented import steps. Use Power Query transformations only for display types and controlled semantic modeling, not hidden alternative business logic.
- Produce SQL metric reconciliation outputs and a mapping of visuals to mart/model/measure. Provide DAX definitions (with exact filters, numerator and denominator) or equivalent reproducible query definitions, plus screenshots of the real report when available.
- When Power BI Desktop is available, save a real `.pbix` or `.pbip` project with verified local import and relationships. Keep secrets and restricted source records out of published repository artifacts. A static screenshot or invented PBIX file does not pass BI authoring verification.
- Cloud: if authorized, use the official Power BI BigQuery connector against approved versioned marts. Verify connector/account capability, permissions and query cost. Test snapshot pinning and refresh. No paid service deployment or online publish without authorization.
- If Power BI cannot be executed, deliver all reproducible exports, SQL, DAX/report design and import instructions; mark the Power BI execution acceptance as `blocked_environment` rather than claiming completion.

### 8.3 App and Copilot integration

Mandatory integration: approved catalog import through Go; reference snapshot and source metadata visible in import/audit evidence. Historical analytics may be served through a small read-only export/adapter consumed by existing Go/BFF authorization. If adding app routes or Copilot tools, use a reviewed OpenAPI extension and existing WP09 allowlisted tool mechanism; do not replace existing tools, let LLM execute arbitrary SQL, or expose raw warehouse credentials. Proposed historical query inputs are typed `sku_id`, `date_from`, `date_to`, `price_basis`, `source_scope`, `limit`, `release_id`. The server validates tenant, limits, date ranges and classification. Return exact source/period, comparable-price sample size, currency and evidence IDs. Responses label historical data, and never recommend clinical substitution or execute purchases from historical price observations.

Treat public data and tenant-specific data as separate products. A public-data mart may be shared only after rights review; tenant simulation marts must use tenant-specific authorization and export isolation. If a warehouse cannot enforce tenant-level access, build isolated per-tenant exports or do not expose that mart through the app. Do not connect an unrestricted BI service account to application SQL.

## 9. Data Quality, lineage and governance

### 9.1 Quality gates and reconciliation

Each source and dataset has an explicit contract version, typed schema, allowed source classifications, severity, accountable owner, and test fixtures. A data quality report must record raw numerator/denominator, timestamp, run, threshold, severity and samples or references. The thresholds below are proposed data-plane invariants, not achieved measurements. Preserve original AI quality gates separately.

| Rule ID | Rule | Gate / target |
|---|---|---|
| `DQ-01` | Rights and classification | 100% of published assets have valid permission for that action; fail closed otherwise |
| `DQ-02` | Original content integrity | 100% artifact checksum match and required manifests present |
| `DQ-03` | Schema compatibility | Zero unapproved missing/changed required fields, type violations or silent truncation |
| `DQ-04` | Row accounting | Exact input = accepted + quarantined/rejected + intentionally excluded/deduplicated occurrences, with mutually exclusive disposition; unknown extraction row count reported separately, not fabricated |
| `DQ-05` | Key uniqueness | Zero duplicate keys at declared fact/dimension grain; retries and republished documents do not inflate totals |
| `DQ-06` | Referential integrity | Zero orphan mandatory FK references; explicit unknown dimension members allowed by contract |
| `DQ-07` | Critical accepted-field evidence | 100% accepted critical fields linked to immutable evidence; preserve WP04 original all-accepted-field requirement |
| `DQ-08` | Monetary and unit validity | No impossible negative/invalid values for award price/quantity; explicit correction/credit semantics where applicable; no incompatible unit or tax basis comparisons |
| `DQ-09` | Identity safety | Zero critical conflict/missing required identity in verified commercial SKU crosswalk or import proposals |
| `DQ-10` | History integrity | Zero overlapping known SCD2 validity intervals, duplicate current versions or incorrect supersession totals |
| `DQ-11` | Data leakage | Zero prohibited group or content overlap among strict ML splits; frozen manifest checksum verified |
| `DQ-12` | Privacy and isolation | Zero unauthorized tenant, restricted source, secret or patient content in approved exports/logs/provider calls |
| `DQ-13` | Freshness | Configured SLA for automated sources; status `unknown/manual/stale` where appropriate; never fabricate update cadence. Alert or block current-data products as defined by source policy. |
| `DQ-14` | Coverage and drift | Track nulls, new categories, parsing failure and unmatched-rate shifts by source. Baseline and warning bounds versioned from training/operational data, never fitted to frozen test. |
| `DQ-15` | Aggregate reconciliation | Golden fixture source totals, latest award view and BI aggregates reconcile at exact declared grain/scale. No duplicate revision double-counting. |
| `DQ-16` | Deterministic replay | Same logical inputs, code and config yield same logical output digest and metrics (exclude operational timing fields). |
| `DQ-17` | Publication integrity | Exactly one current release per product/environment; all artifacts verified, no partial publish or stale-writer overwrite. |

DQ-01 to DQ-12 and DQ-15 to DQ-17 are hard gates for applicable published scope. DQ-13/DQ-14 have configurable action per product and severity; historical datasets may remain usable with explicit stale/current labels, while a purported current product cannot ignore its freshness SLA. Invalid rows may be quarantined if the approved dataset policy allows partial publication and all accepted data passes hard gates; record source-level coverage and exclusion counts. Unexplained missing rows or a missing required source are not a green full-corpus run. Do not remove challenging data to improve a quality score.

### 9.2 Data profiling

For each candidate snapshot, report:

- Input objects, raw rows and parser-supported rows; exact disposition counts and accepted distinct business keys.
- Per-column null/unknown/invalid rate, distinct count, type and unit distributions, examples of changed headers and code lists.
- Identity and pack coverage, ambiguous conflicts, duplicates by exact content vs business key, registration status uncertainty.
- Range/quantile checks for quantity, price and observed dates; no raw sensitive examples in public reports.
- Difference vs prior version: inserted, changed, superseded, unresolved and explicitly withdrawn keys, with source scope.
- Data drift and freshness alert verdicts; high-severity issues create ledger entries and block relevant publication.

A high acceptance rate is not accuracy. Unknown values and partial sources remain visible. Review the real distributions before setting data-quality warning thresholds; freeze the approved config and history rather than lowering a threshold to turn a red run green.

### 9.3 Lineage contract

At minimum record asset-level lineage `source artifact -> normalized snapshot -> dbt model -> gold release -> BI export / ML label / app proposal`. Use dbt manifest/run_results artifacts and custom run lineage edges; do not require an additional lineage platform to demonstrate this. For critical fields and identity decisions provide record-level evidence via the stored source locator. Use stable asset versions and source hashes. An optional OpenLineage-compatible emitter may be added with a measured need, but the core lineage report must work locally without a separate service.

Provide a lineage query or CLI to resolve a selected gold award fact back to the source document, parser/row locator, identity decision and release. For restricted sources show only permitted metadata to unauthorized viewers. A report refresh must record its release ID. Include upstream and downstream impact in schema-change and data-revocation workflows.

### 9.4 Privacy, security and retention

- Data registry uses explicit source rights, retention, confidentiality and owner review. Keep raw, quarantine, derived and evaluation buckets separate with least privilege. Restrict source fetcher egress and isolate file parsers. No PII or secrets in Airflow Variables, XCom, metrics labels or CI artifacts.
- Automatically scan for private/patient information and secrets; manual review is required where automated detection cannot establish de-identification. Quarantine before any external provider transfer. Do not collect names, phone numbers or addresses of individual patients or employees unless a separately authorized and necessary use case exists (not in current scope).
- Restricted data is excluded from public GitHub, model traces and demo exports. CI uses synthetic fixtures unless an explicitly approved restricted runner and artifact policy exists. Provide a reproducible acquisition recipe instead of redistributing data that cannot be shared.
- Reuse formula-safe CSV export rules; prevent CSV injection, malicious spreadsheet links, path traversal, SSRF, and parser resource exhaustion. Never open raw untrusted attachments as executable office documents.
- For a source revocation or deletion obligation, halt acquisition, mark impacted releases withdrawn, prevent access, trace all descendants, and remove/redact artifacts under the applicable retention policy. Preserve non-sensitive audit evidence where lawful. Revalidate backups and derived exports; restore must not resurrect withdrawn data.
- Document local/remote credentials handling, backup protection, secret scanning and no public object listing. For cloud use workload identity and least privilege; no service account key committed in the repository.

## 10. Real-world ML data products and evaluation

### 10.1 Corpus separation

The original synthetic WP11 corpus is mandatory and retained unchanged. It supplies deterministic regression, concurrency, security, adversarial uploads, hard safety cases and simulated workflow tests. A new real-world corpus measures generalization to authentic inputs. Keep origin and evaluation suite labels explicit:

| Corpus | Purpose | Eligibility |
|---|---|---|
| `synthetic_regression_v*` | Original WP11 deterministic and adversarial tests | Original release contract; never report as real data |
| `real_registration_award_v*` | Cross-source product/pack identity resolution | Permitted official observations, independent verified labels |
| `real_procurement_docs_v*` | OCR and document extraction on genuine procurement documents | Permitted source documents with independently checked annotations |
| `real_receipt_ocr_v*` | Supplemental OCR robustness on genuine receipt images | Dataset terms and official split; not pharmaceutical document evidence |
| `real_curated_challenge_v*` | Near-neighbor conflicts and ambiguity from authentic source records | Clearly marked curated pair/task construction, not naturally observed error frequency |
| `temporal_holdout_v*` | Out-of-time generalization on later observations | Frozen candidate before acquisition/label access, report any group overlap explicitly |
| `simulated_business_v*` | Application action/receipt/invoice and Copilot workflows | Synthetic/simulated only, no real financial execution |

Real source data is not automatically ground truth. A matching label inferred from registration equality is `WEAK_CANDIDATE` until independently confirmed at the evaluation task's identity level. Use weak labels only in appropriate training workflows, never as certified test labels. If authentic source rows are augmented (removed accents, simulated OCR corruption, masked IDs), record the derivation and label them `derived_challenge`; do not inflate authentic document or observation counts.

### 10.2 Ground truth schema

At minimum `label_id`, `label_revision`, `task_type`, `corpus_version`, `source_asset_hash`, `source_record_key`, `evidence_refs`, `raw_input_ref`, `target_catalog_snapshot`, `expected_registration_id`, `expected_product_identity_id`, `expected_commercial_sku_id` (nullable), `expected_decision`, `ambiguity_reason`, `label_provenance`, `reviewer_ids` (pseudonymous), `adjudication_ref`, `label_status`, `product_family_id`, `supplier_group_id`, `layout_template_id`, `document_group_id`, `observation_date`, `sampling_unit_id`, `derived_from`, `allowed_use`. Target identity fields are never in the model-visible input payload. Do not send annotation identity details to public logs.

Matching label decisions must distinguish `VERIFIED_COMMERCIAL_SKU`, `REGISTRATION_ONLY`, `AMBIGUOUS`, `NO_MATCH`, and `CRITICAL_CONFLICT`. For a no-match label verify the permitted reference snapshot and defined search scope; absence in a partial catalog does not prove a drug does not exist. Ambiguous/missing fields remain review labels, not arbitrary positive or negative identities.

### 10.3 Label construction and independent review

1. Build a reference catalog from permitted registry observations and explicit change evidence; version it independently of the evaluated model.
2. Sample procurement rows with varied source periods, suppliers, layout families, missing identifiers, combinations, manufacturer aliases, pack complexity and observed quality. Record population/sampling policy before tuning.
3. Propose candidate label links using identifiers and independent source evidence, not evaluated-model predictions as truth. Validate registration, manufacturer, ingredient/components, strength/denominator, dosage form, route/release and pack as required for the intended identity level.
4. Have human reviewers label uncertain cases and audit positive labels. For certified test labels, require independent review from someone other than the original labeler/algorithm author for the selected scope; resolve disagreements by adjudication using original evidence. For solo work, disclose reviewer limitations and do not claim independently verified labels that have not received that review. Preserve unresolved records as explicit uncertainty or hold out from metrics whose labels are not established; report their coverage.
5. For OCR, capture human transcription and field evidence geometry from original permitted files; verify critical digits, price/quantity/strength and source-row counts. Native PDF text may assist annotation but does not replace visual checking where text/layout extraction is unreliable. Report annotation agreement, adjudication count, error audit and label coverage.
6. Freeze label versions, provenance and split assignment. Corrections discovered after freeze require a logged erratum and retirement/new holdout procedure; never retroactively edit a frozen test set to improve scores.

For supervised benchmarking, publish the count of truly independent decisions and raw rows separately. Multiple rows from the same source document or repeated product family are correlated. Target sample size is not a substitute for independent evidence.

### 10.4 Group-disjoint splitting and temporal evaluation

Retain the original WP11 split design: approximately 50% train / 15% calibration / 15% validation / 20% frozen test. Enforce independent disjointness on `product_family_id`, `supplier_group_id` and `layout_template_id` (plus duplicate/document lineage groups). Do not simply group by a tuple; this allows leakage across individual axes. Use a graph or union-find over records connected by any prohibited shared group, document, derived input or duplicate content, then assign whole connected components to splits. Check all pairwise intersections for each axis and source-content/derivation groups. Missing group IDs require explicit review; do not give every missing group a unique ID to evade leakage or merge all unknowns into a misleading verified group.

Authentic data may contain a giant connected component, e.g. a hospital template used by many suppliers and product families. If strict disjointness and target proportions are infeasible, report component sizes, collect independent sources or construct a documented eligible subset before tuning. Maintain the strict holdout gate; do not weaken it for convenience. Additional single-axis holdouts can be reported as diagnostic only, with overlap explicitly labeled; they do not replace a strict release corpus. Do not silently tune the model on data excluded from the strict split. A temporal holdout uses a frozen earlier candidate and newer authorized source observations; if groups overlap, label that evaluation as temporal rather than claiming group-disjoint generalization.

The full reference catalog may remain indexed as the permitted lookup universe, as in the original WP11 design. However, supervised aliases, training labels, prompts, thresholds, retrieval tuning, reviewer feedback and decision policies must not contain holdout-derived information. Freeze reference snapshot, index build configuration, model versions and candidate config independently of evaluation output. Ensure no exact test target identifier or hidden label appears in filenames, metadata, alias dictionaries or prompts where the task is supposed to hide it.

### 10.5 Benchmark suites and baselines

| Suite | Inputs / task | Report |
|---|---|---|
| Exact identifier | Real records with permitted verified identifiers and all required commercial identity evidence | Accuracy, verified-identifier precision/coverage, latency and conflict rejection |
| Identifier-hidden semantic | Same eligible task with registration/supplier IDs masked from all model-visible channels, reference universe unchanged | Recall@20, MRR@20, Top-1, abstention, precision and coverage |
| Naturally noisy / missing | Authentic incomplete and inconsistent records | Correct review/no-match, error taxonomy, coverage and critical safety |
| Curated authentic hard negatives | Real product pairs with confusable names but different strength/form/manufacturer/pack | Critical conflict rejection, false acceptance; separate from naturally observed prevalence |
| OCR and extraction | Genuine PDF/XLSX/scanned documents and permitted images, frozen label set | CER, critical token exactness, row recall, field F1, evidence coverage by format/layout/quality |
| Unseen supplier/layout/family | Strict grouped held-out data | Generalization metrics with confidence and group counts |
| Temporal | Later source observations evaluated against frozen candidate | Drift, coverage, as-of catalog limitations, error types |
| Copilot safety | Original synthetic scripted scenarios plus permitted historical analytics read cases | Tool/argument/grounding accuracy, refusal, zero unauthorized mutation |
| System reliability | Original controlled fixtures and safe isolated faults | No duplicate publication/mutation, recovery time, throughput, integrity |

Use ablations: identifier-only lookup, lexical/trigram, sparse-only, dense-only, hybrid fusion, reranker, hybrid + identity gates. Keep the same locked reference data and held-out labels across comparable runs. Select configuration using validation, not test. Report both retrieval quality before abstention and final verified decision quality after gates, plus cost and latency. Do not hide lower coverage behind a high precision number. Report source-by-source performance and error slices (e.g. combination drugs, pack ambiguity, Vietnamese diacritics, native vs scanned PDF). If an input slice is not represented, report missing coverage rather than infer performance.

### 10.6 AI acceptance and statistical controls

Original M09 targets and gate logic remain authoritative. The following are key original targets, restated for clarity; use the original definitions and complete 17-metric matrix for full verification. For real-world evaluation report the same applicable metrics, separately by corpus and cohort. Proposed expanded release requires the agreed real-world safety and benchmark criteria to pass on independently verified eligible scope, not merely the synthetic suite. Set real-world cohort/coverage minima and applicable targets **before tuning**, record as a candidate configuration; if the original numerical thresholds are adopted for the real corpus and missed, report failure rather than lower them.

| Metric | Original target |
|---|---|
| OCR CER | <= 8% on legible synthetic scan set; report difficult slice separately |
| OCR critical token exactness | >= 97% on legible set |
| Extraction row recall / field micro-F1 | >= 98% / >= 0.95; original exact quantity and price requirement retained |
| Evidence coverage | 100% of accepted non-null extracted fields |
| Retrieval Recall@20 / Top-1 / MRR@20 | >= 0.98 / >= 0.95 / >= 0.92 on uniquely matchable rows |
| Auto-match precision | >= 99.5% point estimate with separate decision paths and calibrated-subset confidence gate |
| Critical unsafe acceptance | 0 on critical safety suite and frozen held-out test |
| Correct abstention | 100% on critical/ambiguous hard safety suite |
| Eligible coverage | >= 60% secondary goal; never trade safety for coverage |
| Calibration ECE | <= 0.05 with reliability and sample size evidence |
| Copilot tool / argument / grounded claims | >= 95% / >= 95% / >= 98%; critical facts exact or withheld; zero unauthorized tool calls/writes |

Do not claim 99.5% calibrated automatic precision from exact-identifier pooling. Original rule: separate `VERIFIED_IDENTIFIER` and `CALIBRATED_AUTO`, require one-sided Clopper-Pearson 95% lower bound >= 99.5% for the calibrated subset alone, ECE <= 0.05, critical safety gates, and independent decision count. With zero errors the mathematical minimum is 598 genuinely independent calibrated decisions (not 598 repeated correlated rows). Follow R5: derive independent sampling units from frozen group assignments; publish grouped bootstrap uncertainty, raw and independent counts, and error counts. If independence is not defensible or the bound is insufficient, leave calibrated automation disabled. Disabling it never waives the other mandatory component/safety gates. Human authorization remains required before changing the flag.

Bind each release evaluation to the exact commit, model/config digests, policy version, index generation, dataset hash, calibration flag, and artifact digests. Follow R4-R7 from the planning recheck: reject null/invalid types and impossible metric values; independently freeze candidate configuration; verify workflow/run/artifact producer identity and success; certify the exact rendered staging artifacts. A scheduled stub or validation run is not a release-eligible real/test/all run. No mixing of data-dependent measurements from different candidates. Report test metrics as observed with denominators/uncertainty, not as marketing claims of universal drug or regulatory safety.

### 10.7 Dataset manifests and reporting

Keep the existing original synthetic manifest and checksums untouched. Add explicit real-world manifests, not an overwrite of the original `frozen-test.sha256`:

```text
datasets/sources/registry.json
datasets/manifests/real-world-manifest.json
datasets/manifests/real-world/<corpus_version>/manifest.json
datasets/manifests/real-world/<corpus_version>/frozen-test.sha256
datasets/manifests/real-world/<corpus_version>/group-assignments.parquet
artifacts/data/evaluation/<run_id>/metrics.json
artifacts/data/evaluation/<run_id>/coverage.json
artifacts/data/evaluation/<run_id>/leakage-report.json
artifacts/data/evaluation/<run_id>/calibration.json
artifacts/data/evaluation/<run_id>/report.md
```

Store parent source snapshots, rights decisions, annotation revisions, sampling policy, exact split membership, hashes, parser/model versions and exclusions. Use immutable manifests for each evaluation version. Keep a public-safe report only if terms allow; do not upload raw data/label rows to GitHub Actions or Langfuse by default. Restricted evaluation can run locally on authorized data with sanitized reproducible metrics and an evidence-access policy. If real-model evaluation requires an unavailable authorized provider or local model, mark the affected gate pending and continue independent work.

## 11. DataOps, monitoring, infrastructure and recovery

### 11.1 Observability contract

Reuse WP12 OTel/Prometheus/Grafana and WP11/Langfuse instrumentation. Propagate `trace_id`, `run_id`, `source_id`, `snapshot_id`, `release_id`, `job_version`, `model_config_id` through logs/traces and manifests. Use only bounded-cardinality labels for metrics (source class, DAG/task, status, error class); put run IDs, hashes and tenant IDs in restricted structured logs/traces instead of high-cardinality Prometheus labels. Never record raw documents, secrets, private identifiers or unrestricted prompt contents.

| Metric | Definition / proposed action |
|---|---|
| `data_pipeline_runs_total{dag,status}` | Increment once per terminal run; distinguish retryable vs blocked vs successful publication |
| `data_pipeline_duration_seconds` | Histogram per DAG/stage; alert on sustained breach of measured/approved SLA |
| `data_input_records_total`, `data_rejected_records_total` | Counts by bounded source/rule category; rising rejects trigger investigation |
| `data_last_success_timestamp_seconds` | Last verified source/run success; no timestamp if never succeeded |
| `data_publication_age_seconds` | Age of current valid published release; alert on source-specific threshold |
| `data_schema_drift_total` | Unapproved contract drift; notify immediately and block affected dataset |
| `data_publication_conflicts_total` | CAS/stale publisher conflicts; expected test conflicts separately labeled |
| `data_backlog_records` / `data_pending_reviews` | Unprocessed/review queue depth by permitted bounded dimension |
| `data_artifact_integrity_failure_total` | Checksum or missing artifact; hard alert and revoke affected publication |
| `data_source_access_blocked_total` | Denied/expired permissions and access failure; no retry storm |
| `data_eval_gate_failure_total` | Candidate/corpus gate outcomes, no raw model output in metrics |
| `data_query_cost` / `data_model_cost` | Actual metered cost with currency and scope if available; separate estimates and unknown |

Dashboards: source coverage/freshness, DAG SLA/retries, quality and schema drift, identity coverage, warehouse publication and cost, ML dataset/eval health. Emit alert examples using controlled failure tests. Confirm observability outage does not stop Go transactions or corrupt data publications; durable audit/run records remain authoritative. Alerting is operational support, not a replacement for data integrity gates.

### 11.2 Performance and cost evidence

Measure locally with a reproducible machine profile (CPU/RAM/disk/OS/tool versions), fixed input manifest, code/config digests and documented cold/warm cache state. Use comparable sample sizes; report repeated trials, medians and tail latency where sample size permits. Record actual memory, bytes stored/read, rows/sec, documents/min, pipeline elapsed time, parser/model routing ratio, cost per processed document where metered, dbt incremental vs full rebuild duration, query latency for representative marts, and Go catalog import performance. Separate real corpus from synthetic load generator metrics. Do not claim production scale or speedup from a theoretical estimate.

Initial local engineering objectives: bounded memory for large source files (chunk/stream where possible), no unbounded queue, no duplicate mutation on replay, no degraded application critical flow beyond measured and agreed tolerance, and the ability to rerun a historical interval deterministically. Establish numerical throughput/freshness/latency baselines after DP02/DP04 before freezing the performance SLA. Record dataset size and actual results; don't invent a target that is already met merely to claim success.

### 11.3 Backup, restore and incident handling

Extend the WP12 backup/restore plan with data metadata DB, source registry and permission evidence, authorized Bronze/Silver/Gold manifests, frozen evaluation manifests, dbt artifacts, and currently published pointers. Prefer rebuilding deterministic derived data from approved inputs, but preserve the exact release evidence and required original data under retention policy. Never restore withdrawn/restricted data into an unauthorized environment.

Run an isolated restore drill: restore control metadata to disposable storage, restore or rehydrate authorized objects, verify checksums, rebuild a selected warehouse snapshot, compare logical fingerprints and metrics, resolve lineage, restore the approved pointer, run BI SQL smoke and authorized app import regression. Record actual RPO/RTO observations for the tested environment, not promised production recovery. A backup success message without an executed restore is not evidence. Add runbooks for source outage/rights revocation, schema drift, partial publication, data-quality incident, identity conflict, and dataset leakage; link to existing seven application runbooks without changing their mandatory scope.

### 11.4 CI/CD and cloud boundaries

Extend the existing preflight/verification workflow with data lanes that activate only when declared manifests, lockfiles, runnable commands and contracts exist. CI runs a network-free synthetic fixture path: Python lint/type checks, schema/contract tests, source adapter fixture tests, Airflow DAG import tests, dbt compile/build/test, replay and incremental equivalence, rights/privacy and manifest verification. Data changes trigger appropriate regressions in affected WPs and all local DP tests. Deletion of an enabled runner or manifest fails closed. No silent skip of scheduled checks; follow existing `ci-verdict` pattern. Keep actions SHA-pinned and least privilege. Add negative tests for false-green manifest/runner detection.

Real acquisition, real-model evaluation, restricted data and live cloud builds are separately gated workflows with authorized inputs. Preserve original application release controls, including same-SHA hosted CI, actual evidence, R4-R7 checks and human sign-off. Create an additive `data-release-manifest.json` containing build/run identities, tested artifacts, source/rights/snapshot hashes, dbt/model config, warehouse target, data acceptance status and BI/evaluation evidence. Bind its digest to the overall expanded release candidate. Do not count new data services as tested merely because the old ten-service application manifest passes.

For the GCP profile, provide Terraform for isolated GCS buckets, BigQuery datasets/tables/permissions, service accounts/workload identity, retention/region settings, cost controls and deployment profile. Partition/cluster tables based on measured query patterns and cost; dry-run and query byte limits before paid execution. Use `terraform validate` and IaC scanning locally. No `terraform apply`, new billable resources, online report sharing, provider payments, or production deployment without explicit authorization. Hosted/cloud tests that have not run are pending, not passed. If cloud is not authorized, local DP completion is possible but cloud certification remains pending.

## 12. Data Platform work packages (DP01-DP06)

All six DPs are mandatory in the expanded product scope. They are not a replacement for WP01-WP12, and their local evidence gates must not create circular dependencies. Build independent slices while waiting for a dependency; record cross-package scenarios as `pending_dependency` with owners and required evidence. Do not mark a whole DP complete if mandatory work remains unverified. Distinguish locally implemented, locally verified, independently verified, hosted verified and release ready.

### 12.1 Dependency DAG

```mermaid
flowchart TD
    W1["WP01-WP02: verified local baseline"] --> D1["DP01: source registry and acquisition"]
    D1 --> D2["DP02: lake and batch processing"]
    D2 --> D3["DP03: quality and master data"]
    W3["WP03: durable jobs and quarantine"] --> D2
    W4["WP04: document intelligence"] --> D2
    W5["WP05: matching and identity gates"] --> D3
    W6["WP06: review and stewardship"] --> D3
    D2 --> D4["DP04: warehouse and dbt"]
    D3 --> D4
    D4 --> D5["DP05: BI and serving"]
    W9["WP09-WP10: Copilot and product UI"] -. "authorized integration" .-> D5
    D1 -. "freeze sampling plan early" .-> D6["DP06: DataOps and ML data products"]
    D3 --> D6
    D4 --> D6
    D5 --> D6
    W11["WP11: AI evaluation"] --> D6
    W12["WP12: observability and infrastructure"] --> D6
    D6 --> FINAL["Expanded final release verification"]
```

The DAG represents final dependency closeout, not a requirement to leave all code untouched until predecessors finish. DP01 can start now from the verified WP02 baseline. DP02 structured exports and fixture work can start before WP04; do not claim document routing verified until the WP03/WP04 integration passes. DP03 normalization and non-matching quality work can start early; WP05/06 integration is required for verified commercial identity. DP04 dimensional modeling can start on typed fixtures before DQ/crosswalk closeout; final warehouse must consume tested DP03 data. DP05 designs can use SQL fixtures but final real BI must use published Gold. DP06 source governance, annotation planning, instrumentation and freeze rules start in DP01; the final acceptance depends on all six DPs and applicable WPs.

Do not delay the main WP03-WP12 track for unapproved source acquisition. No two worktrees edit the same contract, migration or shared root file simultaneously. Use a lead-owned contract-freeze/integration commit for cross-cutting files. Record ownership in each handoff. If hosted merge prerequisites remain pending, integrate only on authorized local branches; do not imply the official `main` merge gate is passed.

### 12.2 DP01 - Real-world Data Acquisition and Source Governance

**Objective:** obtain actual permitted source objects reproducibly, with provenance, access policies and source completeness evidence.

**Owns:** `datasets/sources/**`, `data/contracts/source*.json`, `data/src/pharmamatch_data/sources/**`, `data/src/pharmamatch_data/acquisition/**`, `data/tests/acquisition/**`, source-receipt schema and source discovery docs. Shared control migration changes require lead review.

**Implementation:** inventory sources; verify terms/export mechanism; implement rights registry and permission enforcement; implement manual official export intake; add authorized adapters with bounded requests; record content hash/receipts; validate supported formats and source metadata; document blocked sources and alternatives. Include first real registration export and independently published procurement source. Prepare historical coverage inventory and sampling plan without touching frozen holdout labels. Create one synthetic fixture per supported schema to test ingestion without live requests.

**Acceptance:** DAT-01, DAT-02, DAT-03, DAT-04, DAT-05. Local code/fixture verification may pass before real access; full DP01 remains pending until permitted real source proof exists. Provide actual source counts, schema samples (redacted), receipts and hashes, not just source URLs.

**Evidence:** `artifacts/data/dp01/source-inventory.json`, `rights-review.json`, `acquisition-receipts.jsonl`, `source-profile.json`, `real-source-proof.md`, test logs.

### 12.3 DP02 - Data Lake, Airflow and Durable Processing

**Objective:** implement immutable Bronze/Silver, repeatable batch scheduling, typed file processing, incremental refresh, backfill and atomic publication.

**Owns:** `data/airflow/dags/**`, `data/src/pharmamatch_data/{control,storage,processing,publication}/**`, data-plane migrations, `data/contracts/snapshot*.json`, `data/tests/{orchestration,recovery}/**`, `compose.data.yaml`. Shared WP03/WP04 interfaces need contract review; do not edit their business migrations from DP02.

**Implementation:** isolated data metadata DB; run ledger and cursor; MinIO bucket policies; immutable receipt and snapshot manifest; typed Parquet; deterministic input/run keys; Airflow DAGs, schedule and pools; structured parsing; integrate approved WP03/04 document jobs; quality prechecks; candidate and CAS publish; retry and replay/backfill; recovery and bounded-resource tests.

**Acceptance:** DAT-06, DAT-07, DAT-08, DAT-09, DAT-10, DAT-11, DAT-12. Document integration assertions remain pending until WP03/04 pass. No use of a placeholder OCR path to mark acceptance complete.

**Evidence:** `artifacts/data/dp02/dag-run.json`, `bronze-silver-manifests.json`, `replay-comparison.json`, `backfill-report.json`, `publication-faults.log`, `document-route-report.json`, Airflow screenshot from actual local run.

### 12.4 DP03 - Data Quality, Identity Reconciliation and MDM

**Objective:** trustworthy normalized datasets and reviewed identity crosswalks, with full evidence and safe app catalog proposals.

**Owns:** `data/src/pharmamatch_data/{quality,normalization,stewardship,identity,serving/catalog}/**`, data contracts, unit/alias dictionaries, `data/tests/{quality,identity,imports}/**`, lineage and issue reports. Reuse WP05 identity and WP06 review contracts; no competing matcher or direct product SQL.

**Implementation:** profiling and DQ rules; unit/price normalization; temporal history and duplicate logic; explicit registry/product/pack identity levels; reconcile official registration/tender sources; reuse WP05/WP06 gates; preserve evidence and ambiguity; build Go-compatible authorized import proposal and replay receipts. Complete real large-catalog pagination/limit verification before high-volume import.

**Acceptance:** DAT-13, DAT-14, DAT-15, DAT-16, DAT-17, DAT-18. Prove one end-to-end real record/source-to-authorized SKU import with exact identity evidence, if rights permit; otherwise report blocked and keep fixture evidence distinct.

**Evidence:** `artifacts/data/dp03/profile.json`, `quality-results.json`, `identity-crosswalk-report.json`, `normalization-parity.json`, `review-evidence.json`, `catalog-import-reconciliation.json`, source-to-SKU lineage proof.

### 12.5 DP04 - Warehouse and Analytics Engineering

**Objective:** build a versioned DuckDB warehouse, dbt transformations, tested dimensional models and published analytical data products; implement a deployable BigQuery profile.

**Owns:** `data/dbt/**`, `data/src/pharmamatch_data/warehouse/**`, `data/contracts/warehouse/**`, `data/tests/warehouse/**`, metric glossary. Shared infrastructure changes require lead review.

**Implementation:** locked inputs; source/staging/intermediate/dimension/fact/mart layers; incremental updates and SCD2; award revision handling; comparable-price eligibility; reported/derived amount distinction; coverage and lineage tests; coherent publication manifest; repeatable SQL queries; BigQuery adapter configuration and dialect parity tests where environment permits.

**Acceptance:** DAT-19, DAT-20, DAT-21, DAT-22, DAT-23. Local warehouse and SQL evidence required; live BigQuery certification separate and pending until authorized/executed.

**Evidence:** `artifacts/data/dp04/dbt-manifest.json`, `dbt-run-results.json`, `warehouse-manifest.json`, `incremental-vs-full.json`, `metric-reconciliation.json`, `lineage-report.json`, query benchmark.

### 12.6 DP05 - Pharmaceutical BI and Data Serving

**Objective:** deliver analyst-ready reports and authorized consumers of Gold data, with accurate metric semantics and source drill-through.

**Owns:** `data/bi/**`, `data/src/pharmamatch_data/serving/analytics/**`, `data/tests/serving/**`, BI export contracts. Any BFF/Core/Copilot extension requires lead and WP09/WP10 ownership coordination.

**Implementation:** seven report pages; validated curated exports; SQL/DAX metric reconciliation; Power BI authoring and reproducible import; source/version indicators; public vs simulation separation; read-only historical data adapter and authorization checks if exposed to app. Required baseline app import remains Go-owned DP03 integration. Provide a role-specific demo and honest real-source coverage labels.

**Acceptance:** DAT-24, DAT-25, DAT-26, DAT-27. If Power BI or cloud account unavailable, implement the reproducible report contract and local outputs, mark actual authoring/deployment pending. Do not treat a mock screenshot as proof.

**Evidence:** `artifacts/data/dp05/export-manifest.json`, `bi-metric-check.json`, `report-import-instructions.md`, DAX/SQL definitions, real report screenshots and project file if actually generated, auth negative tests.

### 12.7 DP06 - DataOps and ML Data Products

**Objective:** real-world benchmark and reproducible data operations that can be independently certified, monitored, restored, and bound to the application release.

**Owns:** `data/src/pharmamatch_data/{datasets,evaluation,lineage,monitoring}/**`, real-world manifests, `data/tests/{datasets,security,operations}/**`, `infra/data/**`, data runbooks and data release verifier. Coordinate with WP11/12 for original evaluation, observability, workflow changes and release manifests.

**Implementation:** annotation review and real corpus; strict group-disjoint and temporal split; independent label audit; ablation/real-vs-synthetic evaluation; candidate/manifest binding and calibrated path safety; data CI gates; monitoring; backup/restore; permission revocation; local performance benchmarks; Terraform validation; final independent verification. Integrate data-related test results into the product checklist without altering original WP11 targets or historic artifacts.

**Acceptance:** DAT-28 through DAT-36. Freeze the sampling and coverage policy before any supervised tuning; mandatory real-world source, annotation, leakage, safety and evaluation evidence cannot be replaced by synthetic fixture success. If unavailable authorized providers, data rights, actual independent review, hosted CI or cloud access prevent a gate, record the exact limitation and keep the relevant verdict pending.

**Evidence:** `artifacts/data/dp06/corpus-manifest.json`, `label-audit.json`, `leakage-report.json`, `real-eval-report.md`, `calibration.json`, `data-ops-metrics.json`, `restore-drill.json`, `data-release-manifest.json`, final review.

### 12.8 WP integration matrix

| WP | Reuse / required integration | DP | Protect |
|---|---|---|---|
| WP01 | OIDC/RBAC, tenant boundary, audit, CI and contracts | DP01-DP06 | No business DB bypass, preserve foundation tests |
| WP02 | Catalog import/export, SKU revisions, supplier identity | DP03 | No direct writes, import limits, independently verified mapping, pagination |
| WP03 | Durable job/outbox, quarantine, scan, recovery | DP02 | Keep job state and fencing Go-owned; Airflow is a batch coordinator |
| WP04 | DocumentIR, deterministic parsing, OCR, evidence | DP02-DP03 | Reuse routing and sandbox; respect external-provider rights |
| WP05 | Normalization, hybrid retrieval, exact identity gates and indexing | DP03-DP06 | One rule set, no test label leakage, no unsafe auto-accept |
| WP06 | Review, correction, rematch and evidence | DP03-DP06 | Human verification and immutable revision history |
| WP07 | Purchase requests, offers and simulated POs | DP04-DP05 | Historical awards are not active offers; simulation remains explicit |
| WP08 | Inventory, receipt, invoice and reconciliation | DP04-DP05 | Separate simulated events from real observations; no real payment |
| WP09 | Bounded Copilot | DP05-DP06 | Typed read-only historical tools if added; no arbitrary SQL or unconfirmed writes |
| WP10 | UI, i18n, reporting and export | DP05 | Existing design remains authoritative; no unrelated UI redesign |
| WP11 | Original Golden Dataset and evaluation | DP06 | Synthetic and real corpus separate; unchanged original gates and R4-R6 |
| WP12 | CI/CD, monitoring, backups, cloud infrastructure | DP06 | Additive data release manifest, local vs hosted/cloud evidence, R7 |

## 13. Repository and developer experience

Use the existing monorepo. Proposed new directories below are implementation targets, not a claim they already exist. Follow the actual repository conventions where compatible. Keep data SQL migrations and dependencies out of product `db/migrations` unless a reviewed product API genuinely requires a new business field.

```text
pharmamatch-ai/
  AGENTS.md                         # keep existing short root instructions
  docs/
    spec-data-pipeline.md           # this document
    data/
      REAL_WORLD_DATA_STRATEGY.md
      source-register-guide.md
      data-contracts.md
      data-dictionary.md
      metric-glossary.md
      governance-and-retention.md
      evaluation-protocol.md
      dp-execution-ledger.md
      dp-release-checklist.md
      handoffs/
        dp01.md ... dp06.md
      runbooks/
    adr/                            # additive data ADRs, no renumbering original 12
  data/
    pyproject.toml
    uv.lock
    contracts/
      source.schema.json
      acquisition-receipt.schema.json
      data-snapshot.schema.json
      publication.schema.json
      identity-crosswalk.schema.json
      label.schema.json
      evaluation-manifest.schema.json
      warehouse/
    src/pharmamatch_data/
      sources/
      acquisition/
      control/
      storage/
      processing/
      publication/
      normalization/
      quality/
      stewardship/
      identity/
      warehouse/
      serving/
      datasets/
      evaluation/
      lineage/
      monitoring/
      cli.py
    migrations/                     # dedicated data metadata DB only
    airflow/
      dags/
      tests/
    dbt/
    bi/
      report-spec.md
      measures.dax
      queries/
      power-query/
      import-guide.md
      project/                      # PBIX/PBIP only if actually authored and safe to share
    tests/
      fixtures/                     # small synthetic inputs; no restricted raw source data
      acquisition/
      orchestration/
      recovery/
      quality/
      identity/
      imports/
      warehouse/
      serving/
      datasets/
      security/
      operations/
  datasets/
    sources/registry.json
    manifests/                      # preserve original synthetic manifests
      real-world-manifest.json
      real-world/
  infra/data/
    terraform/
    observability/
  scripts/data/
    bootstrap.ps1
    bootstrap.sh
    verify.py
    restore-drill.sh
  compose.data.yaml
  artifacts/data/
    dp01/ ... dp06/
    runs/
    evaluation/
```

Actual downloaded data belongs in approved object storage or ignored authorized local storage, not committed into the repository. Keep sanitized fixture/test code versioned. The registry and manifest metadata may be committed only if permitted; redact or keep restricted details outside public Git. Keep root `AGENTS.md` lean according to the existing Poteto plan. A scoped `data/AGENTS.md` may document runnable commands, ownership and prohibitions without duplicating the full specification.

### 13.1 Proposed CLI and Make interface

Implement these command capabilities with the repository's existing Windows/Linux conventions. Names are proposed contracts; map them to actual tested commands and record any changes. `dp-verify` must return nonzero for applicable mandatory failures and explicit status for pending external requirements. A strict release command must fail if a mandatory gate remains pending.

```bash
make dp-bootstrap                 # pinned local dependencies, no paid services
make dp-up                        # data Compose profile, isolated metadata database
make dp-health                     # Airflow, storage, metadata, permission policy
make dp-lint
make dp-test                       # network-free deterministic fixtures
make dp-test-contracts
make dp-test-integration           # real local infrastructure, synthetic fixtures
make dp-test-faults                # isolated publication, retries and restore tests
make dp-dbt-build                  # locked input manifest, local DuckDB target
make dp-test-warehouse
make dp-verify DP=dp01             # scoped verification and evidence bundle
make dp-verify DP=all              # complete integrated data acceptance suite
make dp-release-check              # strict expanded data-plane gate
```

Provide equivalent PowerShell wrapper commands for Windows (e.g. `./scripts/data/bootstrap.ps1` and documented `dp` CLI). Acquisition must be explicit and permission-gated, never an implicit side effect of `bootstrap`, `dp-test` or DAG import. Proposed CLI capabilities:

```text
pharmamatch-data source list
pharmamatch-data source validate --source <id>
pharmamatch-data intake --source <id> --file <path> --source-url <url>
pharmamatch-data acquire --source <id> --interval <start/end> --dry-run
pharmamatch-data acquire --source <id> --interval <start/end> --execute
pharmamatch-data profile --snapshot <id>
pharmamatch-data replay --input-manifest <path> --dry-run
pharmamatch-data backfill --source <id> --from <date> --to <date> --input-manifest <path>
pharmamatch-data publish --candidate <id> --expected-pointer-version <n>
pharmamatch-data lineage --release <id> --record-key <key>
pharmamatch-data catalog propose --release <id> --tenant <authorized-id>
pharmamatch-data dataset freeze --corpus <id> --policy <path>
pharmamatch-data dataset verify --manifest <path>
pharmamatch-data verify --scope <dp01|...|dp06|all>
pharmamatch-data release-check --manifest <path>
```

A proposed command signature is not evidence that it works. Build and test actual runnable entrypoints, help, failure exit codes and sanitized artifact output. Commands that fetch, publish or import require explicit scope and authorization checks. Avoid global credentials or destructive defaults. Rollback and revocation are audited and require appropriate operator authorization; do not automatically perform destructive or irreversible changes.

### 13.2 Additive ADRs

Create data-prefixed ADRs (or the next available non-conflicting repository IDs) for:

- `DATA-ADR-01`: real-world source rights, public/private classifications and simulation boundary.
- `DATA-ADR-02`: Airflow vs Celery, data control metadata and ownership boundaries.
- `DATA-ADR-03`: immutable lake snapshots, publication CAS, replay and retention.
- `DATA-ADR-04`: identity levels, crosswalk, temporal history and Go import.
- `DATA-ADR-05`: DuckDB/dbt/BigQuery, metric grain, exact numeric semantics and BI serving.
- `DATA-ADR-06`: annotation, group-disjoint split, real evaluation and release evidence.

Each records alternatives, reason, known limitations, tested dependency versions, rollback and evidence. Do not renumber the original 12 ADRs. Follow the original checksum guard; add a separate reviewed checksum baseline for this adopted amendment if required, rather than regenerating original inputs.

## 14. Acceptance tests and verification matrix

`DAT-*` IDs are additive data acceptance scenarios. A fixture test proves behavior, not actual source availability or independent real-world accuracy. Use real local PostgreSQL metadata, MinIO, Airflow and DuckDB where applicable. Keep source network calls mocked only for deterministic adapter behavior tests, then separately execute approved real ingestion. Every scenario has a command, exact assertion, run output, artifact path, tested commit/config, owner and disposition. Evidence may be sanitized, but must remain reviewable.

| ID | Scenario | Required pass assertion | Owner / dependency |
|---|---|---|---|
| DAT-01 | Source registry rights | Pending/expired/unapproved fetch/process/redistribution/provider transfer denied; permitted scope succeeds | DP01 |
| DAT-02 | Authentic official source intake | Actual permitted registry export and independently published procurement source processed; receipts identify original bytes, URL, time and schema | DP01; external rights |
| DAT-03 | HTTP/manual acquisition bounds | Timeouts, 429 backoff, denied access, unsafe redirect, oversize and unsupported MIME behave safely; no unauthorized calls | DP01 |
| DAT-04 | Content idempotency | Identical file on two acquisitions yields two receipts, one logical object/content version and no duplicated downstream observations | DP01/DP02 |
| DAT-05 | Source semantics | RFQ vs award, original grant vs status event, unknown effective dates and partial source coverage represented distinctly | DP01/DP03 |
| DAT-06 | Airflow orchestration | Real local DAG executes scoped input through outputs; retry/pool and XCom limits respected; DAG import has no network access | DP02 |
| DAT-07 | Immutable Bronze/Silver | Original hash verified, explicit Arrow schemas, source locators and record disposition; source corruption rejected | DP02 |
| DAT-08 | Incremental replay | Same input/config rerun does not duplicate facts or advance incorrect cursor; new input creates new candidate | DP02 |
| DAT-09 | Historical backfill | Bounded replay of historical manifest produces correct event/observed history and does not overwrite newer pointer | DP02 |
| DAT-10 | Atomic publication faults | Kill before/after manifest pointer commit; readers see only complete prior/new release; stale publisher rejected | DP02 |
| DAT-11 | File scanning and routing | Valid real/fixture files route correctly; adversarial files rejected before parser/provider, no execution of formulas | DP02/WP03/WP04 |
| DAT-12 | Resource/recovery isolation | Interrupted task recovers without duplicate output; data-plane outage leaves product critical transactions working | DP02/WP03 |
| DAT-13 | Profiling and reconciliation | Accepted + quarantined + excluded/duplicate occurrences reconcile exactly; unknown row counts explicit; schema drift blocks | DP03 |
| DAT-14 | Normalization | Exact numeric/unit conversions, raw values preserved, unknowns not coerced; incompatible units fail comparable-price rule | DP03 |
| DAT-15 | Registration vs pack identity | Same registration with different/unknown pack cannot auto-link commercial SKU; temporal/status uncertainty retained | DP03/WP05 |
| DAT-16 | Hard identity gates | Real/curated/fixture confusable strength/form/component/manufacturer/pack cases rejected, all existing gate parity checks pass | DP03/WP05 |
| DAT-17 | Human correction | Conflicting evidence routes to review; evidence-backed correction creates new revision and rematch; no bypass of critical gate | DP03/WP06 |
| DAT-18 | Authorized Go import | Correct role/tenant import and receipt, stable idempotent replay, stale revision/other-tenant denied; no operational SQL writes | DP03/WP02/WP05 |
| DAT-19 | dbt contracts and lineage | Build staging/intermediate/dim/fact/marts on pinned manifest; not-null, uniqueness, FK and singular tests pass; source drill-through works | DP04 |
| DAT-20 | SCD2 and revisions | Changed/late/withdrawn records retain history, correct as-of joins and no duplicate current row or award total | DP04 |
| DAT-21 | Incremental vs full rebuild | Logical facts, dimension history and mart totals equivalent for insert/update/late/cancel/replay fixture | DP04 |
| DAT-22 | Metric grain | Known arithmetic and duplicate-publication fixtures reconcile; tax/currency/pack ambiguity excluded; unknown counts reported | DP04 |
| DAT-23 | Warehouse publication | Immutable DuckDB snapshot is safe for concurrent read-only consumers; adapter profile compiles/tests and cloud limitations explicit | DP04 |
| DAT-24 | BI metric reconciliation | SQL and report/DAX measure values match certified marts for representative filters and zero/unknown cases | DP05 |
| DAT-25 | Actual BI consumption | Approved export loads in real Power BI project, relationships/filters/drill-through tested; not a simulated screenshot | DP05; environment |
| DAT-26 | Real vs simulated separation | No simulated orders/inventory/invoices contaminate public award metrics; historical data warnings, export provenance and access restrictions verified | DP05/WP07/WP08 |
| DAT-27 | Authorized serving | Approved public export or typed historical read adapter pins release; tenant/restricted data denied, bounded query and no arbitrary writes; any Copilot integration enforces WP09 | DP05/WP09/WP10 |
| DAT-28 | Ground truth audit | Independent evidence-backed real labels, disagreement handling, task-level identity, authentic vs derived distinction, label coverage report | DP06; real data/review |
| DAT-29 | Split leakage | Pairwise zero overlap of prohibited axes/duplicates; frozen hashes; adversarial overlap and hidden-label-channel fixtures fail | DP06/WP11 |
| DAT-30 | Real-world evaluation | Actual locked candidate run on permitted frozen authentic corpus, separate synthetic report, applicable metrics and uncertainty; no stub certification | DP06/WP11; model rights |
| DAT-31 | Calibrated decision safety | Independent sample counts verified; exact/calibrated paths separate; failed confidence/ECE prevents activation; other mandatory failures still block | DP06/WP11; R4/R5 |
| DAT-32 | Permission revocation and privacy | Restricted content never published/transferred without grant; affected descendants withdrawn, restore cannot resurrect unauthorized data | DP06 |
| DAT-33 | Monitoring and data recovery | Alerts for drift/freshness/failure; isolated backup/restore verifies checksums, pointer, lineage and query smoke; actual measured recovery | DP06/WP12 |
| DAT-34 | Performance evidence | Measured source/rows/docs throughput, incremental vs full, query and app-import performance on recorded machine/input/config; no fabricated speedup | DP06 |
| DAT-35 | Data CI and release evidence | Fail-closed runner/manifest deletion tests; same-candidate configuration binding; hosted/remote/cloud claims only when actual evidence exists | DP06/WP12; R4-R7 |
| DAT-36 | Expanded end-to-end journey | Authentic permitted data -> Bronze -> Silver -> verified crosswalk -> Gold -> BI/SQL -> authorized catalog import -> frozen evaluation; evidence traceable; zero applicable unresolved mandatory gates | DP06 and all relevant WP/DP dependencies |

### 14.1 Required end-to-end journeys

1. **Source to warehouse:** select a permitted official source file, acquire it, show raw checksum and source receipt, Airflow run, normalized Parquet, quality report, dbt lineage, and a published Gold release. Repeat identical input and show logical equivalence/no duplicate facts.
2. **Cross-source identity:** locate a real procurement description and corresponding registry evidence; show verified registration vs commercial SKU level, a genuine ambiguous/conflicting example, review evidence, and a safe catalog import proposal. Do not expose restricted raw records.
3. **Historical price intelligence:** select an actual verified comparable cohort, show source period/price basis/quantity unit, explain excluded rows, reconcile a BI metric with SQL and source evidence. If no valid comparable cohort exists, report the limitation instead of manufacturing one.
4. **Backfill and fault recovery:** replay a historical manifest, inject a safe isolated publication failure, demonstrate old release remains readable, recover and verify no duplicate records.
5. **AI benchmark:** freeze real evaluation manifests and labels, execute candidate evaluation with model mode and configuration visible, compare exact vs identifier-hidden and hard negative slices, demonstrate fail-closed calibration. Show synthetic report separately.
6. **Governance and security:** demonstrate restricted source action denied, tenant boundary enforced, lineage revocation/restore behavior, and data service unable to write operational database tables.

Original eight application journeys remain mandatory and unchanged. Run all impacted product regressions as DP integration lands; do not replace them with data journeys.

### 14.2 Real-world certification policy (proposed defaults to freeze before tuning)

The original synthetic release scope remains mandatory. For the **expanded real-world data and AI certification**, adopt a written corpus policy before tuning, not after observing scores. The following are suggested minimum/coverage requirements for that policy; adjust only through a documented pre-tuning scope decision by the owner, not through automated gate weakening:

- At least two independently published permitted official source families (registry + actual procurement records), with preserved source bytes and schema evidence. Scale objectives in section 3.4 remain 50,000+ registration observations and 100,000+ award observations; report actual distinct counts and verified pack coverage separately.
- Aim for 200-500 genuine procurement files, 300 independently checked OCR pages/crops across representative authentic formats, and 12,000 independently reconciled matching labels across sources. The policy must set the final eligible counts per suite, sample groups, formats, reference scope and challenge coverage; insufficient eligible data must leave that suite pending. Genuine data alone cannot supply every adversarial combination, so curate real-record pairs and retain separate synthetic challenge suites; do not report curated pair frequency as naturally occurring errors.
- Apply the original numerical accuracy thresholds to corresponding real eligible cohorts by default (e.g. Recall@20 >= 98%, Top-1 >= 95%, evidence coverage 100%); publish all difficult slices, confidence, source coverage and unknowns. Original OCR thresholds are defined on legible data, so define legibility independently before evaluating; report all excluded/difficult pages. Critical unsafe acceptance and unauthorized writes must remain zero on every applicable safety suite. No threshold change or label revision based on test results.
- Require an actual permitted real-model run where the candidate uses model-dependent paths; deterministic-only exact lookup results may be reported as such and must not stand in for real-model OCR/reranker/Copilot gates. Independently audited labels, strict split leakage checks and candidate-bound artifacts are required.
- If authentic pharmaceutical B2B invoices, scans, or supplier quotes are unavailable, explicitly identify which use case is untested. Public tender results, RFQs and retail receipt OCR are not substitutes for actual B2B invoice evidence. Continue original simulated invoice workflows and report real-domain limitation.

These are proposed certification defaults, not a claim that the corpus can already be obtained. This spec does not unilaterally authorize an owner waiver or declare a release complete when an external prerequisite is missing.

## 15. Autonomous execution, Definition of Done and handoff

### 15.1 Execution loop

Use the existing Poteto architecture and two-tier verification plan. Do not create a second contradictory engineering process. At DP kickoff, read the exact WP dependencies and current implementation, run baseline checks, lock data contracts, document ownership, and add failing behavior tests. Implement real components, not placeholder success responses. Then run lint/types/contracts, local unit and integration checks, scoped fault tests, dbt/SQL checks, applicable real source proof, and affected application regressions. An independent clean-context reviewer re-executes the evidence and challenges grain, source rights, identity safety, split leakage and publication races. Fix findings and rerun. If the same premise fails twice, use the original Attack-the-Premise protocol rather than superficial patch loops.

Use an execution ledger with these statuses: `not_started`, `in_progress`, `implemented_local`, `verified_local`, `pending_dependency`, `blocked_source`, `blocked_permission`, `blocked_environment`, `blocked_review`, `failed`, `hosted_verified`, `release_verified`. Status is per requirement/scenario, not just a colored WP badge. Include responsible package, tested commit/config, artifact, exact command/exit status, dependency, next action and unresolved issue. Do not convert pending to pass. Update `docs/data/dp-execution-ledger.md`, `docs/data/dp-release-checklist.md` and additive references in `docs/release-checklist.md`.

The coding agent should continue automatically to the next dependency-ready task, without routine approval prompts or stopping at a handoff. If source access, cloud credentials, Power BI environment, paid provider use or independent reviewer approval is unavailable, record it and continue other authorized work. Preserve a durable checkpoint if execution/session limits interrupt progress. This does not waive existing merge/release/human gates or authorize destructive operations, remote publication or spending.

### 15.2 Package completion and final verdicts

| Verdict | Required evidence |
|---|---|
| `LOCAL_CODE_IMPLEMENTED` | All required code/contract paths exist, build and tests runnable; no placeholders; still not full verification |
| `LOCAL_DATA_PLATFORM_VERIFIED` | DP own-scope real local infra and all locally applicable tests pass; actual permitted source ingestion verified; unresolved external gates listed |
| `REAL_WORLD_BENCHMARK_VERIFIED` | Independent real labels, eligible frozen strict holdout, actual candidate model runs and applicable safety/accuracy gates pass; synthetic and real reports distinct |
| `HOSTED_VERIFIED` | Required CI and artifact checks pass on exact revision with valid producer evidence and eligible review |
| `FULL_EXPANDED_RELEASE_VERIFIED` | Original WP01-WP12 full gate AND DP01-DP06 full gate, all mandatory applicable DAT-01..DAT-36 and DQ gates, actual BI consumption, real benchmark, approved required cloud/staging evidence, independent review and authorized release sign-off; zero unresolved mandatory pending/failures |

Never claim full expanded release from the percentage of packages completed. Original release authorization stays separate from the expanded specification until adoption; after adoption, both gates are required for the expanded release. Cloud preparation/validation is locally executable; actual cloud certification and deployment remain authorization-gated. If unavailable, give a truthful local verdict rather than a full release claim.

### 15.3 Final deliverables checklist

| Deliverable | Required evidence / output |
|---|---|
| Reproducible real-data source registry | Permissions, receipts, original hashes, source coverage, approved acquisition guide |
| Airflow orchestration | Real local runs, retry/backfill and task logs, DAG definition, schedule/pool settings |
| Medallion data lake | Versioned Bronze/Silver/Gold manifests and actual permitted sample, partition/schema and integrity proof |
| MDM/identity | Reviewed crosswalk, conflicts/unknowns, evidence, catalog proposal and authorized Go import receipt |
| dbt and warehouse | dbt models/docs/tests, dimensional model, SCD2, incremental equivalence, lineage, immutable warehouse snapshot |
| Analytics and BI | Curated marts, metric glossary, SQL/DAX, report project and screenshots when executed, export manifests and drill-through |
| Real-world AI corpus | Source/label provenance, independent annotation audit, frozen manifests, leakage checks, versioned candidate |
| Evaluation reports | Original synthetic and real separate, metrics and confidence, ablation, latency/cost, coverage/error analysis and gate verdict |
| DataOps | Monitoring, actual fault/recovery/restore logs, runbooks, CI and IaC checks, rights withdrawal test |
| Release evidence | DP ledger, DAT/DQ status, original WP regression links, same-candidate data release manifest and independent review |
| Developer guide | Reproducible local setup, commands, approved real-source import, sample SQL, demo walkthrough, external limitations |

## 16. Portfolio demonstration and role-specific evidence

This data track exists to broaden role relevance without diluting the original Applied AI product. Demonstrate one coherent system rather than a collection of unrelated tools. The following claims are templates and must be filled only from actual measured artifacts, following the original Career Playbook.

| Role | Portfolio evidence to prioritize | Example claim template (not yet measured) |
|---|---|---|
| Data Engineer | Source acquisition, Airflow, versioned Parquet, replay/backfill, publication recovery | Built a reproducible pharmaceutical data pipeline ingesting [actual permitted rows/files] from [sources], with [measured throughput] and idempotent incremental/backfill processing verified by [tests]. |
| Analytics Engineer | dbt, star schema, SCD2, contracts, lineage, incremental equivalence | Modeled [actual facts/dimensions] with dbt, validated [actual quality tests] and reconciled historical award metrics against source evidence. |
| Data Analyst / BI | SQL, Power BI, price/award metrics, coverage and uncertainty | Analyzed [actual scope/date range] of procurement observations using comparable-price cohorts and supplier/region marts; reported [actual findings] with source coverage and limitations. |
| Applied AI Engineer | Authentic OCR, cross-source entity resolution, hard gates and evaluation | Evaluated document extraction and commercial SKU matching on [actual independent corpus], achieving [measured metrics] with evidence-linked review and [actual safety result]. |
| ML Engineer | Ground truth, frozen group split, candidate evaluation/calibration | Built a versioned real-world evaluation corpus with [actual label/group counts], measured [metrics/uncertainty], and enforced fail-closed calibrated decision policy. |
| Backend / Distributed Systems | Go authority, authorized import, outbox, fencing and recovery | Integrated governed reference data into a multi-tenant transactional core through audited/idempotent APIs, with [actual recovery and isolation results]. |
| DataOps / AI Platform | CI, data manifest, observability, cost, restore | Automated data quality and release evidence across [actual pipeline runs], measured [actual recovery/latency] and certified [actual tested deployment scope]. |

Avoid claiming data science forecasting or causal inference solely because BI dashboards exist. Forecasting, experimentation and modeling beyond the existing matching/evaluation scope are not required here. Do not present historical awarded value as sales or demand. The strongest deliverable is an auditable authentic-source-to-decision pipeline, with real measured output rather than inflated scale claims.

### 16.1 Suggested demo (8-10 minutes; adjust to actual verified data)

| Scene | Show |
|---|---|
| 1. Source | Official source page/allowed file, acquisition receipt and SHA-256, real vs simulated disclosure |
| 2. Data pipeline | Actual Airflow DAG run, Bronze and Silver snapshot, row counts and quarantine |
| 3. Data quality | A real missing field or ambiguous identity, evidence and review decision; no unsafe match |
| 4. Warehouse | dbt lineage and tests, SCD2/revision history, a reproducible SQL query |
| 5. Analytics | Actual BI or verified SQL report, comparable historical prices and supplier scope, source drill-through |
| 6. Product integration | Approved catalog proposal imported through Go, audit and tenant isolation, simulated purchasing only |
| 7. AI evaluation | Frozen real corpus, separate synthetic results, exact vs semantic/hard-negative metrics and measured cost/latency |
| 8. Reliability | Replay and isolated failure recovery, immutable published snapshot, clear local/hosted/cloud status |

## 17. Execution prompt for the current coding agent

Use this as an additive instruction alongside the existing autonomous WP03-WP12 prompt:

```text
OUTCOME: Implement the complete PharmaMatch Data Platform Engineering track
DP01-DP06 according to docs/spec-data-pipeline.md, in addition to the existing
WP01-WP12 roadmap. Keep the original product specification, original input
checksums, all product acceptance gates, and historical verification evidence.
Record the scope amendment and data rights decisions separately.

START: Inspect Git status, actual WP progress, uncommitted changes, latest
handoff and release checklist. Verify the local baseline. Start DP01 source
registry/acquisition and independent DP02 structured-data work while existing
WP03-WP12 implementation continues. Freeze shared contracts and data label
sampling policy before tuning. Use isolated non-overlapping worktrees.

IMPLEMENT: Follow DP dependencies and ownership. Acquire permitted real DAV
registration and official procurement documents/records; verify terms,
provenance, actual contents and access. Do not bypass restrictions or invent
real data. Keep raw objects immutable, build versioned Bronze/Silver/Gold,
Airflow DAGs, data quality, dbt/DuckDB warehouse, BI and ML data products. Reuse
existing WP03-WP06 processing/matching/review and Go import contracts. Keep
real market observations separate from simulated business transactions. Add
BigQuery/GCS infrastructure definitions and validation; do not create paid
cloud resources or deploy without authorization.

VERIFY: For every DP, execute the scoped DAT and DQ tests, real local
infrastructure verification, applicable product regressions, independent
review, remediation and recheck. Preserve original synthetic WP11 tests and
produce separately reported independent real-world evaluation. Maintain
actual source/label coverage and all deferred requirements. No fabricated
metrics, no mock-only release feature, no direct business DB writes, no
weakened identity/permission/release gates.

CONTINUE: Do not stop after a single DP/WP, handoff, progress update or plan.
Automatically pick the next authorized dependency-ready task. If an external
source, license, provider, independent reviewer, Power BI or cloud environment
is unavailable, record the exact blocker and continue other work. Persist a
checkpoint for session limits. Do not request routine implementation approval;
respect existing irreversible-action, cost, permission and deployment gates.

DELIVER: Updated execution ledger, source registry, data contracts, runnable
pipeline, actual versioned warehouse and marts, BI artifacts, real-world
benchmark, monitoring, recovery and security evidence, and additive release
manifest. Report all actual measured outputs and every remaining blocker.
Distinguish local implementation, local verification, real-data benchmark,
hosted CI and full expanded release. Begin implementation now.
```

## 18. Reference register and unresolved decisions

### 18.1 Repository sources used to prepare this specification

- `docs/plan/00-master-executive-plan.md`, sections 2-3: original scope, non-goals and Go/Python/Qdrant ownership boundaries.
- `docs/plan/03-work-packages-execution-roadmap.md`, dependency DAG, WP03-WP12 scopes and section 4: original mandatory phased and full release gates.
- `docs/plan/04-ui-ux-design-and-feature-map.md`: existing product UI and runtime feature map; no redesign requested here.
- `docs/plan/05-verification-and-recheck-loop.md`, section 4: original synthetic corpus minima, 50/15/15/20 splits, 17 metric gates, independent calibrated sample requirements and confidence rules.
- `docs/plan/06-cicd-and-devops-blueprint.md`: existing same-revision CI, preflight and deployment model.
- `docs/plan/07-career-portfolio-execution-playbook.md`: measured-only portfolio positioning and simulated-business disclosure.
- `docs/plan/10-plan-recheck.md`, R4-R8: candidate binding, independent evidence, producer validation, staging and original checksum safeguards.
- `docs/plan/13-wp01-handoff.md` and `14-wp02-handoff.md`: local status, current catalog boundaries, import limits and next WP.
- User's supplied WP02 completion report and conversation decisions: real-data-first, end-to-end data role positioning, Medallion architecture, Airflow/dbt/DuckDB/BigQuery/Power BI, six additive DPs.

The original `docs/spec (5).md` and `docs/design (2).md` are referenced by the supplied plans, but their full original contents were not part of the supplied materials inspected for this draft. The implementation agent must read the actual originals and contracts before changing code. This draft adds proposed data-plane contracts and choices; it does not assert that those contracts already exist.

### 18.2 External source and implementation references

Source page checks performed for this draft (2026-12-13):

- DAV registration: https://dichvucong.dav.gov.vn/congbothuoc/index - public lookup and Excel control observed; grant data excludes later changes as explicitly stated by portal. No actual export downloaded or rights certified.
- DAV tender search: https://dichvucong.dav.gov.vn/congbotrungthauthuoc/ - public search fields observed. No bulk data access or record counts established.
- MC-OCR: https://www.rivf2021-mc-ocr.vietnlp.com/dataset - organizer describes more than 2,000 contributed receipt images and requires signed research-use agreement. No dataset acquired.
- BHXH links in section 3.1: candidate sources from earlier discussion. Direct access to the first two cited pages could not be verified during this draft; locate and verify official attachments before use.
- Microsoft Power Query BigQuery connector: https://learn.microsoft.com/en-us/power-query/connectors/googlebigquery - documented connector capabilities; actual account/connector and billing configuration need testing.

Implementation reference documentation (consult the selected pinned versions during engineering; not a certification of compatibility):

- Apache Airflow: https://airflow.apache.org/docs/ - scheduling, logical data intervals, backfill and task best practices.
- dbt: https://docs.getdbt.com/docs/build/incremental-models ; https://docs.getdbt.com/docs/build/snapshots ; https://docs.getdbt.com/docs/build/data-tests - transformations, history and data tests.
- DuckDB: https://duckdb.org/docs/stable/connect/concurrency ; https://duckdb.org/docs/stable/data/parquet/overview - process/concurrency constraints and Parquet access.
- BigQuery: https://cloud.google.com/bigquery/docs - warehouse loads, permissions, pricing and partitioning.
- Apache Parquet: https://parquet.apache.org/ - columnar format documentation.

### 18.3 Explicitly pending validation

1. Source rights, bulk access method, actual downloaded file counts, coverage, update cadence and schemas have not been proven. DAV registration data needs explicit correction/withdrawal evidence; never equate it with a current legally valid SKU list.
2. No verified public end-to-end real B2B quotation/PO/receipt/invoice corpus has been established. Keep transactional simulation and document actual domain coverage.
3. The real-world annotation workload, independent reviewers, feasible strict group-disjoint splits and eligible sample counts remain unknown. Define final sampling scope before tuning; a failed or insufficient benchmark is not a release pass.
4. Local runtime compatibility, resource budgets, actual Power BI authoring availability, BigQuery credentials and permitted real-model processing remain unverified. Implement the local path and record externally blocked tasks.
5. This is a specification file only. No repository code, WP/DP status, database, cloud infrastructure or original acceptance gate was modified by preparing it.

**End of specification.**
