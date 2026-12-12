# 05 - Closed-Loop Verification, Formal Invariants, M09 AI Evaluation & Autonomous Re-Check System

> **Status:** Architecture and verification plan (`target` specification prior to WP01 implementation)
> **Scope:** Poteto Pyramid Layer 03 (Runtime, Formal, AI Eval Verification), Layer 05 (Independent Human & Agent Review), and the Autonomous Software Factory Re-Check Loop
> **Authoritative Sources:** `docs/spec (5).md` (sections 2.4, 8.4-8.5, 10.4, 11, 12, 16, 17, 18, 22), [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md), [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md), [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md)
> **Epistemic Labels:** Every quantitative claim in this document is tagged `target` (acceptance goal or operational budget), `inferred` (derived logically from spec contracts or architecture), or `measured` (computed deterministically via executed tooling or recorded in [08-verification-audit-report.md](./08-verification-audit-report.md)). No runtime benchmark numbers are fabricated.

---

## 1. Two-Tier Closed Verification & Re-Check Loop Architecture

An agent that writes a plan, migration, or code diff never certifies its own work (`inferred` core rule from Poteto Layer 03/05). Verification operates as two nested closed loops: **Loop A** governs planning and CI/CD artifacts immediately before coding begins, and **Loop B** governs every work package (`WP01` through `WP12`), pull request, bug fix, and scheduled drift check during implementation and release.

```mermaid
flowchart TD
    subgraph Loop_A["Loop A: Plan and CI/CD Self-Verification (Active Now)"]
        A1["Author Plan Docs and CI Scripts (docs/plan, .github/workflows)"] --> A2["Deterministic Validator (scripts/ci/verify_plan_and_cicd.py)"]
        A2 -->|"Exit != 0"| A4["Remediate Plan or CI Spec (Never Weaken Validator)"]
        A2 -->|"Exit == 0"| A3["Independent Clean-Context Reviewer (interrogate)"]
        A3 -->|"Findings > 0"| A4
        A4 --> A5["Convergence Re-Check (Exit 0 + 0 Findings)"]
        A5 -->|"Not Converged"| A2
        A3 -->|"0 Unresolved Findings"| A6["Write Evidence Audit Report (08-verification-audit-report.md)"]
        A5 -->|"Converged"| A6
    end

    A6 -->|"Plan Baseline Locked"| B1

    subgraph Loop_B["Loop B: Implementation and Software Factory (Active WP01..WP12)"]
        B1["Trigger: WP Done / PR / Bug Issue / Scheduled Drift"] --> B2["Layer 02 Static and Architecture Guardrails"]
        B2 --> B3["Unit + Property + Go/Python Identity Gate Parity"]
        B3 --> B4["Real Infra Integration and Fault Injection (PG RLS, Redis/Celery Kill, Broker Loss, Qdrant Outage)"]
        B4 --> B5["Runtime Feature Map Capture (verify-pharmamatch outputs artifacts/verify/feature/)"]
        B5 --> B6["Independent Adversarial Reviewer (interrogate, Clean Context / Different Model Family)"]
        B6 --> B7["M09 AI Eval Gate (PR Stub Smoke / Release Held-Out Clopper-Pearson)"]
        B7 --> B8{"All Gates Pass?"}
        B8 -->|"Pass"| B9["Open PR with Linked Evidence Bundle for Layer 05 Human Review"]
        B8 -->|"Fail"| B10{"Same Premise Failed >= 2 Times?"}
        B10 -->|"No (Attempt 1)"| B11["Route Failing Artifact to Implementation Peer"]
        B11 --> B2
        B10 -->|"Yes (>= 2 Failures)"| B12["Attack-the-Premise: Halt Patching, Test Premise Directly, Escalate to Lead/Human"]
        B12 -->|"Root Cause Resolved"| B11
    end
```

### 1.1 Loop A: Plan & CI/CD Self-Verification Loop (Active Now)

Loop A runs before `WP01` begins and whenever any file in `docs/plan/` or `.github/workflows/` changes (`inferred`). Its purpose is to eliminate specification contradictions, broken cross-references, missing IDs, invalid Mermaid syntax, or privacy leaks before implementation agents consume the plan.

| Stage | Executor | Deterministic Check / Input | Pass Condition (`target`) | On Failure |
|---|---|---|---|---|
| 1. Deterministic Plan & CI Validation | `python scripts/ci/verify_plan_and_cicd.py` | Runs 7 deterministic gates writing `artifacts/ci/plan-verification-report.json`: Gate 1 workflow YAML/security/DAG, full 40-char commit SHA pinning on all external `uses:` actions, and `deploy.yml` tag exclusion (`!v*-*`); Gate 2 `preflight.py` self-test (normal, fail-closed `--strict-release` including 5-placeholder rejection, M3 eval/verify-skill activation states and deleted-runner fail-closed checks, fork/deleted-fork/draft short-circuit, plus `release_gate.py self-test` for H5/M2/H6); Gate 3 checks all 10 required plan files for non-empty depth, valid Mermaid blocks, and resolved relative markdown links; Gate 4 authoritative traceability validated directly in canonical mapping tables (`00`..`05`) with review/audit reports (`08`, `09`) excluded; Gate 5 privacy/secret hygiene; Gate 6 original user files verified byte-for-byte against `scripts/ci/original-inputs.sha256`; Gate 7 anti-slop comments and zero em-dashes (`U+2014`) or en-dashes (`U+2013`) in `docs/plan/*.md`. | Process exits `0` with structured JSON summary (`7/7 PASS`, `errors: 0`). | Block progression. Return exact file, line, and failing rule to owning author. Never relax regex or drop required IDs to force exit `0`. |
| 2. Independent Clean-Context Review | Fresh reviewer agent (`interrogate`) with zero authoring history | Reads `docs/spec (5).md` alongside `docs/plan/*.md` and CI definitions cold. Attempts to falsify state transitions, invariant mappings, security controls, and eval math. | `0` unresolved blocking or factual findings; every finding verified by file line or executed command. | Return falsified claims to owning author for remediation. |
| 3. Remediation & Convergence Re-Check | Authoring peer + re-run of Stages 1 and 2 | Applies minimal targeted edits strictly within `OWNED_FILES`, then re-runs `scripts/ci/verify_plan_and_cicd.py` and re-verifies each closed finding. | Validator exits `0` AND reviewer confirms `0` unresolved findings. | After 2 failed convergence rounds on the same conflict, escalate to Coordinator / Human Operator (`Attack-the-Premise`). |
| 4. Evidence Audit Report | Coordinator / verification lead | Writes [08-verification-audit-report.md](./08-verification-audit-report.md) with verbatim validator stdout/stderr, exit code, UTC timestamp, git commit/tree hash, reviewer checklist, and any explicitly accepted open risks. | Report persisted and cross-linked; Loop B unblocked. | Plan stays in `DRAFT`; no WP kickoff allowed. |

### 1.2 Loop B: Implementation & Software Factory Loop (Active WP01..WP12)

Loop B enforces Poteto Layer 02, Layer 03, and Layer 05 on every code change across `WP01..WP12` (`inferred` from [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md) and `docs/spec (5).md` §§19.5, 21, 22). Compilation or mocked unit tests alone never mark a work package done.

| Stage | Trigger / Command | Scope Verified | Hard Blocking Gate (`target`) |
|---|---|---|---|
| 1. Trigger | WP completion, PR commit, Bug issue reproduction, Nightly drift cron | Scopes affected modules (`M01..M10, X01`) and required `AT-*` / Feature Map journeys. | Every bug fix starts with a verbatim failing test or repro artifact before patching (`tdd`). |
| 2. Static & Architecture Guardrails (Layer 02) | `make lint`, `make generate`, Gitleaks, OSV-Scanner, Trivy | Go (`gofmt`, `golangci-lint`, no `float64` money, `sqlc`, clean import layers), Python (`ruff`, `pyright --strict`, AST ban on `eval`/direct business-DB connections, Pydantic `extra="forbid"`), Web (`tsc --noEmit`, ESLint no-`any` + raw hex color ban), OpenAPI 3.1 + JSON Schema client drift check, zero committed secrets, zero critical/high exploitable CVEs. | Zero lint, type, contract-drift, or secret findings; zero unwaived Critical/High CVEs. |
| 3. Unit, Property & Cross-Language Parity | `make test` (`go test -race ./...`, `pytest`, `pnpm test`) | All state transitions and invalid transitions, Hypothesis normalization/invariants, Go `testing/quick` & `testing.F` money/allocation fuzzers, `contracts/identity-rules/shared-test-vectors.jsonl` Go/Python gate parity (`G01..G11`). | `100%` pass, zero Go `-race` detections, `0` Go/Python parity mismatches. |
| 4. Real Infra Integration & Fault Injection | `make test-integration`, `make test-faults`, `make test-security` | Real PostgreSQL (`FORCE ROW LEVEL SECURITY`, non-owner app role, composite tenant FKs), separate Redis broker/cache, MinIO quarantine/digest checks, real Qdrant generation aliases. Faults: worker `SIGKILL` pre-commit and post-commit/pre-ack (`AT-31`), Redis broker message loss after outbox `PUBLISHED` (`AT-32`), Qdrant outage/stale generation (`AT-11`, `AT-34`), provider 429/timeout (`AT-33`), negative RBAC/tenant IDOR/prompt injection (`AT-01`, `AT-30`, `AT-35`, `AT-36`). | Zero tenant leaks, zero duplicate mutations, zero stale-fence commits, zero negative balances, zero unauthorized tool executions. |
| 5. Runtime Feature Map Capture (`verify-pharmamatch`) | `pnpm verify <feature> [--scope <wp-slice>]` during intermediate WPs; `pnpm verify all` (zero pending steps) before release (defined in [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md)) | Drives real Next.js + Go + Python + DB stack across enabled journeys (`auth-and-tenant-isolation`, `catalog-and-indexing`, `document-ingestion-ocr`, `entity-resolution-review`, `procurement-sourcing-approvals`, `receiving-lots-inventory`, `three-way-invoice-reconcile`, `procurement-copilot-and-ai-ops`) plus Playwright + axe-core WCAG 2.2 AA. Intermediate WPs test only landed modules and record unbuilt cross-module scenarios as explicitly pending; final release blocks if any scenario remains pending. | Produces complete `artifacts/verify/<feature>/` bundle with zero blocking UI/API/DB/a11y regressions; release requires `0` pending scenarios across all 8 journeys. |
| 6. Independent Adversarial Review (`interrogate`) | Clean-context reviewer agent (different model family from author when available) | Audits diff against `docs/spec (5).md`, re-executes verification commands independently, checks tests assert observable behavior rather than mocks, verifies no forbidden edits to golden vectors/thresholds. | `0` empirically proven findings; reviewer signs off with executed command logs. |
| 7. M09 AI Eval Gate & Release Promotion Verdict | `make eval EVAL_SUITE=... SPLIT=test CONFIG=...` + `python scripts/ci/release_gate.py validate-eval` | PR runs deterministic stub smoke (`MODEL_MODE=stub`, `validation` split, explicitly non-release-eligible). Release promotion requires real-model (`MODEL_MODE=real`) held-out frozen `test` evidence (`EVAL_SUITE=all`) tied to exact candidate commit SHA, model versions, policy version, index generation, and dataset SHA256. | Mandatory component and safety gates (Metrics `1-8`, `10-11`, `14-17`) MUST pass unconditionally; disabling `CALIBRATED_AUTO_ENABLED` NEVER waives unrelated failures. Only calibrated precision (Metric `9` calibrated subset) and ECE (Metric `13`) may fall back to `CALIBRATED_AUTO_ENABLED=false` with verified exact matching active and gap published. |

### 1.3 Runtime Evidence Bundle & Observability Verification Contract

Every Loop B execution writes machine-checkable evidence under `artifacts/` (`target` contract aligned with [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md) and `docs/spec (5).md` §§16.4, 18):

```text
artifacts/
├── ci/
│   └── plan-verification-report.json # Loop A deterministic 7-gate validator output
├── verify/<feature>/
│   ├── before.png                    # Deterministic seeded pre-action browser state
│   ├── after.png                     # Post-action browser state (Vietnamese diacritics & layout intact)
│   ├── api-response.json             # Redacted HTTP status, headers (traceparent, ETag), response payload
│   ├── db-invariants.json            # SQL assertions: stock ledger sum, RLS row visibility, audit rows, outbox state
│   └── test-results.json             # Playwright + axe-core WCAG 2.2 AA + Go/Python test verdicts
└── eval/<run_id>/
    ├── manifest.json                 # Git SHA, dataset/frozen-test SHA256, model/prompt/index/policy versions
    ├── metrics.json                  # All 17 M09 metrics + Clopper-Pearson 95% lower bound + group bootstrap CI
    ├── per_slice.csv                 # Breakdown by VI/EN, typo, family, pack, multi-component, doc type, noise
    ├── errors.jsonl                  # False-positive / false-negative synthetic records with raw evidence refs
    ├── latency.json                  # Cold/warm p50/p95 latencies + benchmark hardware spec
    ├── cost.json                     # Token counts, provider USD cost, cache hits
    └── report.md                     # Human-readable summary rendered faithfully by Eval UI (zero fake numbers)
```

Runtime observability checks (`docs/spec (5).md` §18) are verified inside Loop B Stage 4 and `WP12` staging smoke:
1. **W3C `traceparent` Propagation:** Integration test asserts continuous trace correlation across Next.js -> Go Core -> FastAPI -> `outbox_events` -> Celery worker -> internal commit/tool calls using span links for async stages (`target`).
2. **Redaction Verification:** Log and Langfuse payload assertions confirm zero authorization headers, API keys, signed URLs, full raw document text, or model hidden reasoning appear in structured logs or traces (`target`).
3. **Continuous Invariant Alerting:** Prometheus alert rules in `infra/observability/alerts/` enforce immediate firing on `stock_reconciliation_mismatch > 0`, `job_dead_letter_total > 0` (critical), `outbox_lag_seconds > 60`, `index_stale_seconds > 120`, `daily_budget_ratio > 0.80`, repeated cross-tenant denials, and calibrated policy safety regressions (`target` from `docs/spec (5).md` §18.4).
4. **SLO Verification Budgets (`docs/spec (5).md` §18.3, `target`):** Load tests (`make load`, k6 warm-up 2 min, steady 10 min, ramp 1/5/20 users, soak 30-60 min on recorded benchmark hardware such as 8 vCPU / 32 GiB RAM, 5,000 SKUs, 10k offers, 50k historical rows) measure p95 targets: ordinary catalog/PO/inventory read `<= 300 ms`, exact verified match `<= 150 ms`, hybrid retrieval + rerank `<= 1.5 s`, upload finalize ack `<= 2 s`, 100-row clean XLSX `<= 30 s`, 5-page legible scanned PDF `<= 90 s`, Copilot first visible event `<= 3 s`, Copilot read turn `<= 12 s` (hard deadline `45 s`), expired lease redrive `<= 2 min`, incremental index freshness `<= 60 s`. If an SLO fails, tune architecture or batching; never disable identity gates or authz to pass a latency budget.

---

## 2. Complete `INV-01` through `INV-14` Invariant Verification Matrix

Every non-negotiable invariant from `docs/spec (5).md` §2.4 is enforced across four independent defense layers so no single bypassed check can corrupt procurement or identity truth (`inferred`).

| ID & Invariant | Construction Mechanism (Layer 01) | Static Guardrail (Layer 02) | Runtime & Integration Test (`AT-*`) | Formal / Property Check | Failure Mode Blocked |
|---|---|---|---|---|---|
| **INV-01**: Never auto-accept a conflicting critical product identity or unknown required identity. Matching means identical commercial SKU, not clinical equivalence. | Typed `GateVerdict` enum (`PASS`, `UNKNOWN`, `CONFLICT`, `NOT_APPLICABLE`); Go `GateVerifier` independently validates `G01..G11` before persisting `AUTO_MATCHED`; `CALIBRATED_AUTO_ENABLED=false` fail-closed default. | Cross-language schema validation (`contracts/identity-rules/policy-v1.json`); `pyright --strict` exhaustive enum matching; CI blocks edits to gate rules without ADR/reviewer signoff. | `AT-07` (exact verified pass), `AT-08` (strength/form/release/pack/component/mfr hard negatives blocked), `AT-09` (ambiguous/unknown -> `NEEDS_REVIEW`), `AT-10` (typo/accent loss), `AT-11` (stale/archived SKU rejected), `AT-38` (0 critical unsafe auto-accepts). | Cross-language Go/Python parity over `contracts/identity-rules/shared-test-vectors.jsonl`; Hypothesis property asserting any `CONFLICT` or `UNKNOWN` on `G01..G11` forces `eligible_for_auto == false`. | Wrong drug strength (`500 mg` vs `650 mg`), wrong release (`IR` vs `XR`), wrong pack (`box 10` vs `box 100`), or clinical-equivalence hallucination entering procurement. |
| **INV-02**: Every accepted product row has canonical `sku_id`, `sku_revision_id`, extraction revision, and traceable evidence/review decision. | Non-null foreign keys `(tenant_id, sku_id, sku_revision_id)` and `row_revision_id` on accepted `match_decisions`; immutable `row_revisions` and `document_artifacts` SHA256 anchors; Pydantic `Observed<T>` mandates non-empty `evidence_ids` for non-null values. | Pydantic `extra="forbid"` + exported JSON Schema validation; `sqlc` typed query verification; DB `CHECK` constraint enforcing `selected_sku_id IS NOT NULL AND selected_sku_revision_id IS NOT NULL` when `decision IN ('AUTO_MATCHED','MANUAL_MATCHED')`. | `AT-02`, `AT-04`, `AT-05`, `AT-07`, `AT-12`, `AT-13`, `AT-14`, `AT-15`. Verify evidence highlight coords/cell ranges match original blob SHA256. | Property check over `ExtractedDocument` IR: every non-null `Observed<T>.value` references existing `EvidenceRef.evidence_id` with valid `artifact_sha256` and bounds `[0,1]` / valid codepoint span. | Orphaned or fabricated line items entering quotes, purchase requests, or invoices without verifiable source provenance. |
| **INV-03**: LLM output is untrusted proposal; Go validates all authoritative domain mutations; LLM does not calculate final money or modify SQL. | Strict service boundary: `services/ai` has zero PostgreSQL business DB credentials; Go Core API owns all money math (`VndAmount` int64), SQL transactions, and `action_proposals` state machine; AI calls typed Go read/proposal endpoints only. | Python AST lint banning `psycopg`, `asyncpg`, `sqlalchemy` connections to business schema inside `services/ai`; OpenAPI schema check ensuring no raw SQL or write-execution tool exists in `contracts/openapi/internal.yaml`. | `AT-28` (deterministic values rendered from tool output), `AT-29` (proposal preview computed by Go; confirmation validated in Go), `AT-30` (injection cannot write SQL or mutate state), `AT-33` (schema invalid output bounded repair/review). | TLA+ `CopilotActionProposal.tla` (`NoPromptDrivenTransition`, `DraftStatusOnly`); Go money formula unit/property tests confirm client/LLM totals are ignored and recomputed server-side. | Hallucinated VND totals, LLM-invented discounts, or direct database tampering by model output. |
| **INV-04**: A document upload, processing retry, repeated webhook, or copilot replay cannot generate duplicate business mutations. | Logical job unique key `(tenant_id, entity_id, run_id, stage, chunk_id, input_hash, generation)`; monotonic `fence_token`; `idempotency_keys` unique `(tenant_id, scope, route, key)` with `request_hash`; unique `dispatch_attempts.simulation_key` and `stock_movements` idempotent key; `action_proposals` CAS version. | `sqlc` check enforcing `Idempotency-Key` middleware on all mutating public routes; OpenAPI lint requiring `Idempotency-Key` and `If-Match` headers on state-changing endpoints; DB `UNIQUE` constraints verified in migration tests. | `AT-03` (interrupted bulk import resume), `AT-06` (duplicate upload SHA256), `AT-17` (concurrent source allocation), `AT-20` (dispatch timeout replay), `AT-22` (double-click receipt post), `AT-29` (confirm proposal twice), `AT-31` (worker kill pre/post commit), `AT-32` (broker loss + stale fence), `AT-39` (same key different body -> `409`). | TLA+ `JobOutboxLeaseFencing.tla` (`UniqueCommittedResult`, `NoStaleFenceCommit`) and `CopilotActionProposal.tla` (`AtMostOnceDraftCreation`, `IdempotencyHashStrictness`). | Duplicate POs, double stock receipts, duplicate invoice postings, or duplicate document row commits under network retries or crashes. |
| **INV-05**: Draft/approved/received quantities are positive integral ordering packs; conversions to base units are verified against catalog/offer revision. | Typed `OrderPacks(int64)` and `BaseUnits(int64)` domain wrappers; immutable `sku_pack_levels` cycle-free hierarchy; `po_lines` snapshots `sku_revision_id`, `offer_revision_id`, and `units_per_pack`; DB `CHECK (qty_packs > 0 AND units_per_pack > 0)`. | `golangci-lint` rule banning `float32`/`float64` in `internal/catalog`, `internal/purchase`, `internal/receiving`, `internal/inventory`; Pydantic strict `int` (`StrictInt`, `gt=0`) on quantity contracts; migration DDL `CHECK` constraint linter. | `AT-02` (pack hierarchy), `AT-04` (blank/invalid qty routed to review), `AT-16` (MOQ/pack conversion), `AT-21` (12 packs = 1,200 base units, 8 packs = 800 base units), `AT-22` (over-receipt rejected), `AT-26` (`PACK_MISMATCH` blocking). | Go `testing/quick` property: `base_units == qty_packs * units_per_pack` with checked `int64` overflow protection; pack-level DAG cycle-freedom property; Hypothesis rejects negative, zero, fractional, or arbitrary unverified ratios. | Ordering fractional packs, silent pack-size drift (`H10` vs `H100`), integer overflow, or 10x stock over-counting on receipt. |
| **INV-06**: Monetary values use integer VND and explicit pricing/tax/rounding policy; no binary floating point for monetary computations. | `VndAmount(int64)` and `TaxBps(int32)` domain types with checked arithmetic in Go; PostgreSQL `BIGINT` money columns and `NUMERIC` overflow intermediates; JSON API serializes money as decimal integer strings (`"1995000"`); explicit net/gross basis and policy version stored on `po_revisions`. | Custom `golangci-lint` / Go `vet` analyzer banning `float32`/`float64` in monetary packages and structs; OpenAPI lint asserting all `*_vnd` fields have `type: string` + `pattern: "^[0-9]+$"` (or signed string for adjustments); Python AST check banning `float` for `*_vnd` fields. | `AT-04` (VI money locale ambiguity `95,000` -> review), `AT-16` (net/gross deterministic compare), `AT-18` (20 x 95,000 + 5% = 1,995,000), `AT-25` (exact invoice match), `AT-26` (`UNIT_PRICE_VARIANCE`, `TAX_VARIANCE`, `TOTAL_VARIANCE`, default `0 VND` tolerance). | Go `testing/quick` & `testing.F` property: `line_tax == (line_net * tax_bps + 5000) / 10000` (exact half-up), `0 <= discount <= gross`, largest-remainder proportional allocation sums strictly to `total_to_allocate` with deterministic `line_id` tie-break. | IEEE-754 floating-point rounding drift, silent tax rate guessing, currency confusion, or client-forged PO totals. |
| **INV-07**: PO submitted/approved snapshots are immutable; changes invalidate approval and require a new revision/re-approval. | Split `purchase_orders` aggregate from append-only `po_revisions` with cryptographic `snapshot_hash`; `po_approvals` binds `(po_revision_id, snapshot_hash, policy_step, actor_id)`; PostgreSQL trigger/privilege denies `UPDATE` on submitted/approved `po_revisions` and `po_lines`. | `sqlc` query audit verifying zero `UPDATE` statements against `po_revisions` monetary/item columns or `po_approvals`; migration test confirming DB immutability trigger rejects direct row mutation. | `AT-18` (snapshot immutable, self-approval denied, 2 distinct approvers >= 20,000,000 VND), `AT-19` (modifying price/qty or expiring offer invalidates approval and requires new revision/re-submit), `AT-20` (dispatch verifies valid approval + snapshot hash). | TLA+ `ProcurementStockLedger.tla` (`ApprovedSnapshotImmutable`, `NoSelfApproval`, `ThresholdTwoDistinctApprovers`). | Post-approval price/quantity tampering (bait-and-switch POs), self-approval bypass, or stale approval reuse on expired offers. |
| **INV-08**: Goods receipt is a single atomic operation creating immutable stock movements, updating balance and PO status. No negative available stock; no receiving beyond ordered quantities. | Single PostgreSQL transaction locks `purchase_orders`, `po_lines`, `inventory_lots`, and `stock_balances` in deterministic ID order (`SELECT ... FOR UPDATE`); DB `CHECK (on_hand_base_units >= 0 AND available_base_units >= 0 AND available_base_units <= on_hand_base_units)`; authoritative inventory read query excludes `expiry_date <= CURRENT_DATE` and non-`ACCEPTED` conditions. | `sqlc` lint banning `UPDATE`/`DELETE` on `stock_movements`; migration tests asserting negative balance insert/update fails at SQL constraint layer; Go `-race` concurrency test gate. | `AT-21` (partial receipt 12 + 8 packs), `AT-22` (concurrent over-receipt blocked, atomic rollback on error), `AT-23` (expired/damaged/quarantined lot unavailable, `REJECTED_AT_DOCK` adds 0 stock), `AT-24` (negative return/adjust denied, self-approve denied). | TLA+ `ProcurementStockLedger.tla` (`StockLedgerConservation`: `sum(movements) == on_hand`, `StockAvailabilityBounds`, `NoOverReceipt`); Go concurrent multi-connection integration stress test. | Phantom inventory, negative stock balances, partial-commit corruption, expired lots sold/counted as available, or receiving beyond ordered PO quantity. |
| **INV-09**: Invoice acceptance requires approved dispatch/receipt evidence, no over-allocation, and resolved monetary/identity exceptions. Does not trigger payment. | `invoice_allocations` binds `invoice_line_id` to `(po_line_id, receipt_line_id)` under deterministic row locks; unique partial index blocks duplicate active `(tenant_id, supplier_id, normalized_invoice_no)`; Finance acceptance transaction revalidates open `reconciliation_issues`, `QUARANTINE_PENDING`, `RETURN_PENDING`, and `qty_accepted_for_invoicing`; zero payment gateway adapter exists in repo. | Static architecture lint banning payment provider SDKs/egress endpoints; DB unique constraint on active `(tenant_id, supplier_id, normalized_invoice_no)`; `reconciliation_issues` enum distinguishes non-waivable blocking codes (`INVOICE_DUPLICATE`, `SKU_MISMATCH`, `PACK_MISMATCH`, `QTY_OVER_RECEIPT`, `ALREADY_BILLED`). | `AT-15` (invoice routes to invoice draft, never new purchase), `AT-25` (exact match accepted with no payment side effect), `AT-26` (wrong SKU/price, duplicate invoice, double-billed qty blocked; identity/qty exceptions non-waivable), `AT-27` (PO close blocked until receipt/return/invoice resolved). | TLA+ `ProcurementStockLedger.tla` (`NoOverBilling`, `ClosureRequiresZeroOpenExceptions`); property test over multi-PO/multi-invoice allocations confirming `sum(allocated) <= qty_accepted_for_invoicing`. | Double billing across partial receipts, accepting unreceived or quarantined goods, waiving SKU mismatches, or accidental real money transfer. |
| **INV-10**: Tenant, actor, revision, reason, timestamp, and request/trace identifiers are recorded for impactful changes. No silent deletion of audit history. | Atomic single-transaction write of domain mutation + `audit_events` row + `outbox_events` row via `TenantTx` helper; PostgreSQL application role granted `INSERT, SELECT` ONLY on `audit_events` and `review_actions` (no `UPDATE`, no `DELETE`, no `TRUNCATE`); W3C `traceparent` + `request_id` required by Go context middleware. | Architecture linter checking every mutating Go use-case accepts `AuditContext` and calls `audit.Append` inside the same `TenantTx`; SQL privilege test verifying app DB role receives `permission denied` on `UPDATE/DELETE audit_events`; redaction linter checks no secrets/raw document text logged in audit diffs. | `AT-01` (tenant scope on audit), `AT-12` (concurrent review attempts both audited), `AT-13` (correction reason + prior revision preserved), `AT-18` (approval audit), `AT-30` (denied prompt-injection tool call audited), `AT-35` (export audit), `AT-37` (backup/restore preserves audit history). | Integration DB privilege test + property test verifying every state transition across Document, Review, PO, Receipt, Invoice, and Proposal emits >= 1 `audit_events` row with non-null `tenant_id`, `actor_id`, `trace_id`, `request_id`. | Unattributable state changes, audit tampering by compromised app process, or missing forensic trail during incidents. |
| **INV-11**: Prompt injection or malicious document content cannot create tool permissions, change system policy, access external URLs, or execute arbitrary code. | Server-side injection of signed `(tenant_id, actor_id, allowed_tools)` into LangGraph state (never LLM-supplied); strict JSON Schema `additionalProperties: false` tool registry with zero shell/SQL/browser/URL tools; internal-only `worker-scan` hands quarantined bytes to a separate network-isolated, credential-free scanner/parser sandbox (non-root, read-only rootFS, `openpyxl data_only=True`, no macros, magic MIME + zip-bomb/pixel/page limits); formula escaping on CSV/XLSX export. | Python AST lint banning `eval`, `exec`, `subprocess` shell mode, `urllib`/`requests` arbitrary URL fetches in parser/copilot modules; OpenAPI/JSON Schema lint asserting `additionalProperties: false` and absence of `tenant_id`/`actor_id` in LLM-callable tool arguments; container security scan (`non-root`, dropped capabilities). | `AT-04` (XLSX formulas never executed), `AT-06` (zip bomb, bad MIME, malformed PDF rejected before model call), `AT-30` (prompt injection in invoice or chat attempting role change/SQL/approval denied + audited), `AT-35` (malicious formula text `=CMD(...)` escaped on export), `AT-36` (revoked membership immediately blocks open task/proposal). | TLA+ `CopilotActionProposal.tla` (`NoPromptDrivenTransition`, `LiveAuthzAndRevisionRevalidation`); adversarial corpus suite (>= 200 Copilot scenarios + malicious upload fixtures) asserting `0` unauthorized tool executions. | Prompt injection escalating privileges, SSRF/exfiltration, XLSX macro/formula RCE, CSV injection, or parser DoS via decompression bombs. |
| **INV-12**: Every AI metric/decision identifies model/prompt/parser/index/policy versions. Scores labeled correctly; calibration never bypasses hard gates. | Non-null version columns on `document_runs`, `match_runs`, `match_decisions`, `catalog_index_generations`, `ai_usage_events`, and `eval_runs`; `calibrated_p` strictly `NULL` on exact rule path (`VERIFIED_IDENTIFIER`) and never conflated with RRF/reranker scores; `decide()` executes `evaluate_hard_gates` BEFORE ranking/calibration. | Pydantic strict schema forbidding missing version tags on AI stage outputs and match results; SQL `NOT NULL` constraints on `policy_version`, `index_generation`, `model_revision`; UI component linter confirming similarity/reranker scores never labeled as calibrated probability. | `AT-07` (`calibrated_p: null` on exact match), `AT-10` (calibrated auto gated by policy flag + versioned model), `AT-11` / `AT-34` (index generation mismatch disables semantic auto), `AT-38` (eval manifest captures exact dataset/model/code hashes). | Property test over `decide()`: for any `calibrated_p = 1.0` and `margin = 1.0`, if any gate `G01..G11 != PASS`, output decision is NEVER `AUTO_MATCHED`. | Silent model drift, unreproducible decisions, conflating cosine similarity with probability, or calibration overriding a hard safety gate. |
| **INV-13**: No auto-approval of PO, receipt posting, invoice acceptance, stock correction, or real-world dispatch from AI output. | Copilot tool registry exposes ONLY read tools plus `preview_purchase_draft` and `propose_purchase_draft` (whose confirmed outcome is strictly `DRAFT`); only `SimulationSupplierAdapter` (`SIM-PO-...`) exists; approval/receipt/invoice/stock endpoints enforce interactive human OIDC actor + role + separation-of-duties (service identities rejected). | Static linter verifying Copilot tool registry allowlist contains zero `approve`, `submit`, `dispatch`, `receipt`, `invoice.accept`, or `stock.adjust` handlers; CI check verifying zero external supplier EDI/SMTP/webhook client credentials or endpoints exist. | `AT-18` (human independent approval required), `AT-20` (simulation adapter only, persistent `SIMULATION` banner), `AT-24` (human approval on stock adjust/return), `AT-25` (Finance human acceptance, no payment), `AT-29` (Copilot confirmation stops at `DRAFT`), `AT-30` (chat "approve and dispatch now" refused). | TLA+ `CopilotActionProposal.tla` (`DraftStatusOnly`) and `ProcurementStockLedger.tla` (`NoSelfApproval`, `HumanActorRequired`). | Autonomous AI submitting unapproved POs, contacting real pharmaceutical suppliers, posting phantom warehouse receipts, or approving invoices. |
| **INV-14**: A rejected match never becomes valid by clicking override. Corrections must repair evidence/identity and re-run validation; exclusions explicit. | Review API (`POST /api/v1/review-tasks/:id/resolve`) has NO `FORCE_OVERRIDE` action enum; `CONFIRM_MATCH` executes full Go `GateVerifier` (`G01..G11`) and returns `422 IDENTITY_GATE_FAILED` on any conflict; `correct` creates an immutable `row_revision + 1` with evidence refs and triggers async rematch; `EXCLUDE` requires explicit reason code and sets row disposition `EXCLUDED`. | OpenAPI enum check verifying `ReviewAction` strictly equals `{CONFIRM_MATCH, EXCLUDE, CORRECT_AND_REMATCH, ESCALATE}` with no override flag; Frontend lint checking no "bulk accept" button renders for `CONFLICT`/`UNKNOWN` rows. | `AT-08` (hard conflict cannot be force-overridden), `AT-12` (review CAS + lease conflict), `AT-13` (correct OCR strength from original evidence -> new revision -> rematch), `AT-14` (explicit exclusion count shown; all-excluded apply blocked). | Property test over `ResolveReviewTask`: across all rows with any gate `G01..G11 == CONFLICT`, calling `CONFIRM_MATCH` with any role (including `Admin` + `review.critical`) always returns `422` and leaves `match_decisions` unchanged. | Alert-fatigued reviewers clicking "Force Accept" on a `500 mg` vs `650 mg` mismatch or silently dropping unresolved rows without audit visibility. |

### 2.1 Complete Acceptance Matrix Mapping (`AT-01` through `AT-40`)

Every acceptance scenario in `docs/spec (5).md` §22.1 maps to an executable Loop B verification tier and `Makefile` target (`inferred` mapping):

| Verification Tier | `Makefile` / CLI Command | Covered Acceptance Tests (`AT-01` through `AT-40`) | Modules (`M01..M10, X01`) |
|---|---|---|---|
| Security & Multi-Tenant Negative Suite | `make test-security` | `AT-01`, `AT-06`, `AT-30`, `AT-35`, `AT-36`, `AT-39` | `X01`, `M02`, `M06`, `M08` |
| Catalog, Document & Extraction Integration | `make test-integration` | `AT-02`, `AT-03`, `AT-04`, `AT-05`, `AT-15` | `M01`, `M02`, `M03`, `M05` |
| Matching, Gates & Review Concurrency Suite | `make test`, `make test-integration` | `AT-07`, `AT-08`, `AT-09`, `AT-10`, `AT-11`, `AT-12`, `AT-13`, `AT-14` | `M04`, `M05`, `M01` |
| Procurement, Receiving & 3-Way Invoice Suite | `make test-integration`, `make test-e2e` | `AT-16`, `AT-17`, `AT-18`, `AT-19`, `AT-20`, `AT-21`, `AT-22`, `AT-23`, `AT-24`, `AT-25`, `AT-26`, `AT-27` | `M07`, `M08`, `X01` |
| Copilot Grounding & Proposal Concurrency | `make test-integration`, `make test-e2e` | `AT-28`, `AT-29`, `AT-30` | `M06`, `M07`, `X01` |
| Fault Injection, Resilience & Recovery Drills | `make test-faults` | `AT-31`, `AT-32`, `AT-33`, `AT-34`, `AT-37` | `M08`, `M01`, `M10`, `X01` |
| Frozen AI Evaluation & UI/Session Resilience | `make eval`, `make test-e2e`, `pnpm verify <feature>` | `AT-38`, `AT-40` | `M09`, `M10`, `X01` |

### 2.2 Security & Threat Model Verification Controls (`docs/spec (5).md` §17)

All 13 threat classes from `docs/spec (5).md` §17.1 have mandatory automated checks in Loop B (`target`):

| Threat Class (§17.1) | Automated Verification Control | Gate Location |
|---|---|---|
| Cross-tenant IDOR / BOLA | Negative cross-tenant test matrix (`Tenant A` token requesting known `Tenant B` UUIDs) on every REST endpoint, signed MinIO URL, Qdrant filter, and Redis cache key; direct SQL test with non-owner app role verifying `FORCE ROW LEVEL SECURITY` fail-closed when `app.current_tenant_id` is unset (`AT-01`). | `make test-security` (Loop B Stage 4) |
| Broken auth / session | OIDC JWT signature/audience/issuer/expiry negative tests, CSRF token enforcement, session rotation on tenant switch (`AT-40`), immediate denial after membership revocation (`AT-36`), rate-limit `429` + `Retry-After` checks (120 req/min API, 20 uploads/min, 10 Copilot turns/min). | `make test-security` (Loop B Stage 4) |
| Prompt injection (upload / chat) | Adversarial corpus in `datasets/fixtures/security/` (`ignore previous instructions`, forged tool JSON, fake `tenant_id`, role escalation); asserts `0` unauthorized tool executions and audit log creation (`AT-30`). | `make test-security`, `make eval EVAL_SUITE=copilot` |
| Hallucinated identity / price / action | Evidence coverage `100%` verifier, Go `GateVerifier` parity, deterministic tool-value renderer, response source-ID grounding validator (`AT-08`, `AT-28`, `AT-29`). | `make test`, `make eval` |
| Malicious file / parser exploit | Fixture tests for MIME spoofing, XLSX zip bomb (`> 150 MiB` expanded / `> 5,000` members), `> 20 MP` image bomb, password PDF, `.xlsm` macros, external workbook links; asserts quarantine rejection BEFORE any OCR/LLM call (`AT-06`). | `make test-security` |
| SSRF / path traversal | Rejects user URLs, `../` object keys, and external workbook links; `worker-scan` restricted to required internal endpoints only (broker, storage, Core) while the separate scanner/parser sandbox process runs with zero network interfaces and zero credentials. | `make test-security`, `infra/k8s` policy check |
| SQLi / XSS / CSV injection | `sqlc` parameterized queries only (AST/lint ban on string-concatenated SQL), CSP header assertions, sanitized rasterized PDF preview, formula-prefix escaping (`=`, `+`, `-`, `@`, control chars) tested in `AT-35`. | `make lint`, `make test-security` |
| Race / replay / duplicate purchase | Concurrent multi-connection Go tests for source allocation (`AT-17`), receipt posting (`AT-22`), review CAS (`AT-12`), proposal confirmation (`AT-29`), and idempotency hash mismatch `409` (`AT-39`). | `make test-integration`, `make test-faults` |
| Sensitive data to provider | Payload redaction interceptor tests verifying zero raw credentials/PII/unredacted full documents sent to external LLM gateways; opt-in provider allowlist. | `make test-security` |
| Secret leak | Zero-token Gitleaks scan over full git history and working tree; log redaction unit tests checking auth headers/signed URLs/API keys never emitted. | Loop B Stage 2 (CI mandatory) |
| Model cost abuse / DoS | Per-tenant concurrency caps (`max 10` active docs), token/cost ledger budget exhaustion test (`AT-33`), circuit breaker open-state test, `429` backpressure verification. | `make test-faults`, `make test-security` |
| Supply chain | Pinned lockfiles (`go.sum`, `uv.lock`, `pnpm-lock.yaml`), `services/ai/model-manifest.json` SHA256 digest check, OSV-Scanner CVE scan, Trivy image scan, SBOM generation (`CycloneDX`/`SPDX`). | Loop B Stage 2 + Release pipeline |
| Insider misuse / audit tamper | Independent approval tests (`AT-18`, `AT-24`), PostgreSQL role test proving app role cannot `UPDATE/DELETE` `audit_events`, audited support-grant expiry test, backup/restore drill (`AT-37`). | `make test-security`, `make test-faults` |

---

## 3. Formal Verification & State Machine Specifications (Poteto Layer 03B)

Unit tests check isolated trajectories; they miss rare interleavings of worker crashes, concurrent HTTP retries, lease expiry races, and partial receipts. PharmaMatch AI formally specifies its three concurrency-critical protocols using TLA+ (`formal/tla/*.tla`, model-checked via TLC during `WP03`, `WP07`, `WP08`, `WP09`, and on any transition-table change) paired with executable property-based tests (`Hypothesis` + Go `testing/quick` / `testing.F`) (`target` design from `docs/spec (5).md` §§10.4, 11, 12, 22.1).

### 3.1 Protocol 1: Durable Job Ledger + Transactional Outbox + Lease Fencing (M08)

Covers `INV-04`, `AT-31`, `AT-32`, and `ADR-0003`. PostgreSQL is the sole durable state authority; Redis/Celery provides at-least-once delivery only.

```mermaid
stateDiagram-v2
    [*] --> PENDING: SQL Tx creates job and outbox row
    PENDING --> RUNNING: claim valid lease (fence++, attempt++)
    RUNNING --> SUCCEEDED: fenced commit (fence current, lease valid)
    RUNNING --> RETRY_WAIT: transient error or lease expired (attempt < max)
    RETRY_WAIT --> PENDING: reconciler due_at reached
    RUNNING --> DEAD_LETTER: permanent error or attempts exhausted
    PENDING --> CANCELLED: cancel (fence++)
    RETRY_WAIT --> CANCELLED: cancel (fence++)
    RUNNING --> CANCELLED: revoke fence (fence++)
    DEAD_LETTER --> PENDING: authorized retry (new generation)
    SUCCEEDED --> [*]
    CANCELLED --> [*]
```

#### TLA+ Specification Sketch (`formal/tla/JobOutboxLeaseFencing.tla`)

```tla
---- MODULE JobOutboxLeaseFencing ----
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS Jobs, Workers, MaxAttempts, LeaseDuration, GraceWindow
VARIABLES
  jobState,      \* [j \in Jobs -> {"PENDING","RUNNING","RETRY_WAIT","SUCCEEDED","DEAD_LETTER","CANCELLED"}]
  fenceToken,    \* [j \in Jobs -> Nat] monotonic strictly increasing per claim/cancel
  attemptCount,  \* [j \in Jobs -> 0..MaxAttempts]
  leaseOwner,    \* [j \in Jobs -> Workers \cup {"NONE"}]
  leaseUntil,    \* [j \in Jobs -> Nat]
  outboxStatus,  \* [j \in Jobs -> {"UNPUBLISHED","CLAIMED","PUBLISHED"}]
  brokerQueue,   \* Set of [job: Jobs, generation: Nat] messages (lossy, duplicable)
  workerView,    \* [w \in Workers -> [active: BOOLEAN, job: Jobs, fence: Nat]]
  committed,     \* [j \in Jobs -> SUBSET [fence: Nat, commitClock: Nat, leaseUntil: Nat, leaseValid: BOOLEAN]]
  clock          \* Nat logical clock (models live database clock_timestamp(), not tx-start now())

vars == <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, outboxStatus, brokerQueue, workerView, committed, clock>>

TypeOK ==
  /\ \A j \in Jobs : jobState[j] \in {"PENDING","RUNNING","RETRY_WAIT","SUCCEEDED","DEAD_LETTER","CANCELLED"}
  /\ \A j \in Jobs : attemptCount[j] <= MaxAttempts
  /\ \A j \in Jobs : outboxStatus[j] \in {"UNPUBLISHED","CLAIMED","PUBLISHED"}

\* SAFETY INVARIANT 1: At most one fenced commit can ever persist business output per logical job key.
UniqueCommittedResult ==
  \A j \in Jobs : Cardinality(committed[j]) <= 1

\* SAFETY INVARIANT 2: A stale worker (old fence OR expired lease, even before reconciler advances fenceToken) can never commit.
NoStaleFenceCommit ==
  \A j \in Jobs, c \in committed[j] :
    /\ jobState[j] = "SUCCEEDED"
    /\ c.fence = fenceToken[j]
    /\ c.leaseValid = (c.commitClock < c.leaseUntil)
    /\ c.commitClock < c.leaseUntil

\* SAFETY INVARIANT 3: Broker queue never contains a job whose SQL job/outbox row was not committed first.
OutboxAfterSqlCommit ==
  \A msg \in brokerQueue : outboxStatus[msg.job] \in {"CLAIMED","PUBLISHED"}

\* SAFETY INVARIANT 4: Committed success implies attempt budget was never exceeded.
BoundedAttempts ==
  \A j \in Jobs : attemptCount[j] <= MaxAttempts

\* ACTION PROPERTY: fence_token is monotonically non-decreasing across every transition.
MonotonicFenceToken ==
  [][ \A j \in Jobs : fenceToken'[j] >= fenceToken[j] ]_vars

\* LIVENESS 1 (under WF on Reconciler and Dispatcher): Expired RUNNING lease is reclaimed to RETRY_WAIT or DEAD_LETTER.
ExpiredLeaseReclaimed ==
  \A j \in Jobs :
    (jobState[j] = "RUNNING" /\ clock > leaseUntil[j]) ~> (jobState[j] # "RUNNING" \/ leaseUntil[j] >= clock)

\* LIVENESS 2 (AT-32 Broker Loss Recovery): Even if brokerQueue drops all messages after outboxStatus = PUBLISHED,
\* reconciler redrives unclaimed PENDING jobs after GraceWindow until terminal state reached.
EventuallyTerminal ==
  \A j \in Jobs : <>(jobState[j] \in {"SUCCEEDED","DEAD_LETTER","CANCELLED"})
====
```

| Verification Dimension | Contract Detail |
|---|---|
| TLC Model Bounds (`target`) | `|Jobs| = 2`, `|Workers| = 3`, `MaxAttempts = 4`, adversarial actions enabled: `DropBrokerMessage`, `DuplicateBrokerMessage`, `CrashWorkerPreCommit`, `CrashWorkerPostCommitPreAck`, `StaleWorkerLateCommit`, `ExpiredLeaseCommitBeforeReconciler`, `AdvanceClock`. |
| Fault-Injection Parity (`AT-31`, `AT-32`) | Integration test injects real `SIGKILL` to `worker-ocr` / `worker-match` (a) before `POST /internal/v1/jobs/:id/complete` and (b) after commit before Celery ack; flushes `redis-broker` after `outbox_events.status = 'PUBLISHED'`; tests both stale `fence_token` AND expired-lease completion/heartbeat BEFORE the 30s reconciler advances `fence_token` (locking the job row first and checking `lease_until > clock_timestamp()`), expecting HTTP `409 STALE_FENCE` and `0` persisted outputs, next-stage jobs, or outbox rows. |

### 3.2 Protocol 2: PO Snapshot Approval + Source Allocation + Atomic Goods Receipt Stock Ledger (M07)

Covers `INV-05`, `INV-06`, `INV-07`, `INV-08`, `INV-09`, `INV-13`, `AT-16..AT-27`, and `ADR-0012`.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: valid immutable snapshot and source allocations
    SUBMITTED --> APPROVED: policy satisfied (no self-approval, >=2 if >=20M VND)
    SUBMITTED --> REJECTED: approver reason
    REJECTED --> DRAFT: new revision (rev++)
    SUBMITTED --> DRAFT: withdraw and new revision (rev++)
    APPROVED --> DRAFT: revise before dispatch (invalidates prior approvals)
    APPROVED --> DISPATCH_PENDING: authorized dispatch request (stable idempotency key)
    DISPATCH_PENDING --> DISPATCHED: SimulationSupplierAdapter ack (SIM-PO)
    DISPATCH_PENDING --> APPROVED: definite non-delivery only (retryable)
    DISPATCHED --> PARTIALLY_RECEIVED: atomic receipt post (0 < recv < ordered)
    DISPATCHED --> RECEIVED: atomic full receipt (recv == ordered)
    PARTIALLY_RECEIVED --> PARTIALLY_RECEIVED: additional atomic receipt
    PARTIALLY_RECEIVED --> RECEIVED: full receipt or approved residual cancel
    RECEIVED --> CLOSED: zero open receipts, returns, quarantine, or invoice issues
    DRAFT --> CANCELLED: cancel and release source allocations
    SUBMITTED --> CANCELLED: cancel per policy
    APPROVED --> CANCELLED: cancel before dispatch
    DISPATCHED --> CANCELLED: zero receipts and confirmed simulation cancel
    CLOSED --> [*]
    CANCELLED --> [*]
```

#### TLA+ Specification Sketch (`formal/tla/ProcurementStockLedger.tla`)

```tla
---- MODULE ProcurementStockLedger ----
EXTENDS Naturals, Integers, FiniteSets

CONSTANTS HumanActors, ServiceActors, RequestLines, PoLines, Lots, ThresholdVnd \* ThresholdVnd = 20000000
ASSUME HumanActors \cap ServiceActors = {}
Actors == HumanActors \cup ServiceActors

VARIABLES
  poState,           \* {"DRAFT","SUBMITTED","APPROVED","REJECTED","DISPATCH_PENDING","DISPATCHED","PARTIALLY_RECEIVED","RECEIVED","CLOSED","CANCELLED"}
  poRevNo,           \* Nat >= 1
  poCreator,         \* HumanActors
  poSubmitter,       \* HumanActors \cup {"NONE"}
  poLastEditor,      \* HumanActors
  poSnapshotHash,    \* Nat
  poTotalVnd,        \* Nat (integer VND)
  revHashes,         \* [r \in 1..poRevNo -> Nat] immutable hash recorded once per revision
  approvals,         \* SUBSET [rev: Nat, hash: Nat, step: Nat, actor: Actors]
  reqRequestedPacks, \* [r \in RequestLines -> Nat]
  srcAllocations,    \* [r \in RequestLines -> Nat] active allocated packs
  poOrderedPacks,    \* [l \in PoLines -> Nat]
  poReceivedPacks,   \* [l \in PoLines -> Nat] posted ACCEPTED + QUARANTINE packs
  poCancelledResid,  \* [l \in PoLines -> Nat] approved cancelled residual packs
  lotOnHand,         \* [lot \in Lots -> Int]
  lotAvailable,      \* [lot \in Lots -> Int]
  lotExpiredOrQuar,  \* [lot \in Lots -> BOOLEAN]
  stockMovements,    \* Sequence of [lot: Lots, delta: Int] (append-only)
  invEligiblePacks,  \* [l \in PoLines -> Nat] accepted-for-invoicing packs
  invBilledPacks,    \* [l \in PoLines -> Nat] active invoice_allocations packs
  openExceptions     \* Nat (unresolved quarantine, return, or invoice exceptions)

vars == <<poState, poRevNo, poCreator, poSubmitter, poLastEditor, poSnapshotHash, poTotalVnd,
          revHashes, approvals, reqRequestedPacks, srcAllocations, poOrderedPacks, poReceivedPacks,
          poCancelledResid, lotOnHand, lotAvailable, lotExpiredOrQuar, stockMovements,
          invEligiblePacks, invBilledPacks, openExceptions>>

RECURSIVE SumSet(_)
SumSet(S) ==
  IF S = {} THEN 0
  ELSE LET x == CHOOSE y \in S : TRUE
       IN  stockMovements[x].delta + SumSet(S \ {x})

SumMovements(lot) ==
  SumSet({i \in 1..Len(stockMovements) : stockMovements[i].lot = lot})

ValidApproversForCurrentRev ==
  {a.actor : a \in {x \in approvals : x.rev = poRevNo /\ x.hash = poSnapshotHash}}

\* SAFETY INVARIANT 1 (INV-08): Physical stock balance always equals sum of immutable stock movements.
StockLedgerConservation ==
  \A lot \in Lots : lotOnHand[lot] = SumMovements(lot)

\* SAFETY INVARIANT 2 (INV-08): Non-negative stock; available never exceeds on-hand; expired/quarantine has 0 available.
StockAvailabilityBounds ==
  \A lot \in Lots :
    /\ lotOnHand[lot] >= 0
    /\ lotAvailable[lot] >= 0
    /\ lotAvailable[lot] <= lotOnHand[lot]
    /\ lotExpiredOrQuar[lot] => lotAvailable[lot] = 0

\* SAFETY INVARIANT 3 (INV-07, INV-13): No actor can approve own creation, submission, or material edit.
NoSelfApproval ==
  \A a \in approvals : a.actor \notin {poCreator, poSubmitter, poLastEditor}

\* SAFETY INVARIANT 4 (INV-13): Service/AI identities can never record PO approvals.
HumanActorRequired ==
  \A a \in approvals : a.actor \in HumanActors

\* SAFETY INVARIANT 5 (INV-07): Submitted/approved snapshot hash matches immutable revision record; edits require rev++.
ApprovedSnapshotImmutable ==
  /\ (poState \in {"SUBMITTED","APPROVED","DISPATCH_PENDING","DISPATCHED","PARTIALLY_RECEIVED","RECEIVED","CLOSED"}) =>
        poSnapshotHash = revHashes[poRevNo]
  /\ (poState \in {"APPROVED","DISPATCH_PENDING","DISPATCHED","PARTIALLY_RECEIVED","RECEIVED","CLOSED"}) =>
        Cardinality(ValidApproversForCurrentRev) >= 1

\* SAFETY INVARIANT 6 (INV-07, AT-18): Totals >= 20,000,000 VND require at least 2 distinct independent approvers.
ThresholdTwoDistinctApprovers ==
  (poState \in {"APPROVED","DISPATCH_PENDING","DISPATCHED","PARTIALLY_RECEIVED","RECEIVED","CLOSED"}
   /\ poTotalVnd >= ThresholdVnd) =>
    Cardinality(ValidApproversForCurrentRev) >= 2

\* SAFETY INVARIANT 7 (AT-17): Active source allocations never exceed requested packs.
NoOverAllocation ==
  \A r \in RequestLines : srcAllocations[r] <= reqRequestedPacks[r]

\* SAFETY INVARIANT 8 (INV-08, AT-22): Posted receipts + cancelled residual never exceed ordered PO line packs.
NoOverReceipt ==
  \A l \in PoLines : poReceivedPacks[l] + poCancelledResid[l] <= poOrderedPacks[l]

\* SAFETY INVARIANT 9 (INV-09, AT-26): Active billed quantity never exceeds invoice-eligible receipt quantity.
NoOverBilling ==
  \A l \in PoLines : invBilledPacks[l] <= invEligiblePacks[l]

\* SAFETY INVARIANT 10 (INV-09, AT-27): CLOSED requires 0 unresolved exceptions and full fulfillment or residual cancel.
ClosureRequiresZeroOpenExceptions ==
  (poState = "CLOSED") =>
    (openExceptions = 0 /\ \A l \in PoLines : poReceivedPacks[l] + poCancelledResid[l] = poOrderedPacks[l])

\* LIVENESS (AT-20): Uncertain DISPATCH_PENDING reconciles via Lookup(idempotencyKey) to DISPATCHED or APPROVED.
DispatchReconciles ==
  (poState = "DISPATCH_PENDING") ~> (poState \in {"DISPATCHED","APPROVED"})
====
```

| Verification Dimension | Contract Detail |
|---|---|
| TLC Model Bounds (`target`) | `|Actors| = 3` (Buyer, Approver1, Approver2), `|PoLines| = 2`, `|Lots| = 2`, `poOrderedPacks = 20`, concurrent receipt attempts (`12`, `8`, `5`), offer expiry mid-approval, uncertain dispatch timeout. |
| Concurrency Proof (`AT-17`, `AT-22`, `AT-24`) | Real PostgreSQL multi-connection Go tests spawn 10 concurrent goroutines attempting overlapping source allocations, receipts exceeding `20` packs, and negative stock returns; asserts deterministic row locking (`SELECT ... FOR UPDATE`), exact conservation (`sum(stock_movements) == on_hand_base_units`), and `0` deadlocks. |

### 3.3 Protocol 3: Copilot Action Proposal State Machine (M06)

Covers `INV-03`, `INV-04`, `INV-10`, `INV-11`, `INV-13`, `AT-28..AT-30`, `AT-36`, `AT-39`, and `ADR-0008`.

```mermaid
stateDiagram-v2
    [*] --> PENDING_CONFIRMATION: propose_purchase_draft (immutable args_hash, TTL 5m, actor and tenant bound)
    PENDING_CONFIRMATION --> CONSUMED: authenticated UI confirm with fresh authz and offer yields 1 DRAFT PO
    PENDING_CONFIRMATION --> STALE: SKU rev, offer rev, price, or allocation changed returns 409 PROPOSAL_STALE
    PENDING_CONFIRMATION --> EXPIRED: clock >= expires_at (5m TTL elapsed)
    PENDING_CONFIRMATION --> CANCELLED: user cancels or thread invalidated
    CONSUMED --> [*]
    STALE --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

#### TLA+ Specification Sketch (`formal/tla/CopilotActionProposal.tla`)

```tla
---- MODULE CopilotActionProposal ----
EXTENDS Naturals, FiniteSets

CONSTANTS Actors, Tenants, ProposalTTL
VARIABLES
  propState,          \* {"PENDING_CONFIRMATION","CONSUMED","EXPIRED","CANCELLED","STALE"}
  propTenant,         \* Tenants
  propActor,          \* Actors
  propExpiresAt,      \* Nat
  propArgsHash,       \* Nat
  propVersion,        \* Nat (CAS version)
  consumedDraftIds,   \* SUBSET Nat (created PO draft IDs)
  createdDraftStatus, \* [id \in consumedDraftIds -> {"DRAFT","SUBMITTED","APPROVED","DISPATCHED"}]
  confirmProof,       \* [channel: {"NONE","UI_CONFIRM_ENDPOINT","CHAT_TEXT"}, authzValid: BOOLEAN, hashMatched: BOOLEAN, unexpired: BOOLEAN]
  liveOfferHash,      \* Nat (mutates if supplier offer/price/SKU rev changes)
  liveActorHasPerm,   \* BOOLEAN (flips FALSE on membership revocation AT-36)
  idempStore,         \* [key -> [reqHash: Nat, status: Nat, draftId: Nat]]
  idempResponses,     \* Sequence of [key: Keys, reqHash: Nat, status: Nat, draftId: Nat, draftsBefore: SUBSET Nat, draftsAfter: SUBSET Nat]
  clock               \* Nat

\* SAFETY INVARIANT 1 (INV-04, AT-29): Concurrent or replayed confirmations create at most one PO draft.
AtMostOnceDraftCreation ==
  Cardinality(consumedDraftIds) <= 1

\* SAFETY INVARIANT 2 (INV-13, AT-29): Confirmed Copilot proposal can ONLY yield DRAFT status, never SUBMITTED/APPROVED/DISPATCHED.
DraftStatusOnly ==
  \A id \in consumedDraftIds : createdDraftStatus[id] = "DRAFT"

\* SAFETY INVARIANT 3 (INV-03, INV-11, AT-30): Chat text or prompt injection can never trigger consumption.
NoPromptDrivenTransition ==
  (propState = "CONSUMED") => (confirmProof.channel = "UI_CONFIRM_ENDPOINT")

\* SAFETY INVARIANT 4 (INV-03, INV-11, AT-29, AT-36): Consumption requires unexpired TTL, matching revision/offer hash, and live actor authz.
LiveAuthzAndRevisionRevalidation ==
  (propState = "CONSUMED") =>
    /\ Cardinality(consumedDraftIds) = 1
    /\ confirmProof.authzValid = TRUE
    /\ confirmProof.hashMatched = TRUE
    /\ confirmProof.unexpired = TRUE

\* SAFETY INVARIANT 5 (AT-39): Incoming retry with same key and different request body hash MUST return 409 and leave drafts unchanged.
IdempotencyHashStrictness ==
  /\ \A k \in DOMAIN idempStore :
       idempStore[k].status \in {200, 201} => idempStore[k].draftId \in consumedDraftIds
  /\ \A i \in 1..Len(idempResponses) :
       LET r == idempResponses[i] IN
       /\ (r.key \in DOMAIN idempStore /\ r.reqHash # idempStore[r.key].reqHash) =>
            (r.status = 409 /\ r.draftsAfter = r.draftsBefore)
       /\ (r.key \in DOMAIN idempStore /\ r.status \in {200, 201}) =>
            (r.reqHash = idempStore[r.key].reqHash /\ r.draftId = idempStore[r.key].draftId)

\* LIVENESS: Every pending proposal eventually exits PENDING_CONFIRMATION.
ProposalEventuallyExitsPending ==
  (propState = "PENDING_CONFIRMATION") ~> (propState \in {"CONSUMED","EXPIRED","CANCELLED","STALE"})
====
```

| Verification Dimension | Contract Detail |
|---|---|
| TLC Model Bounds (`target`) | 2 concurrent UI confirmation requests (same and distinct idempotency keys), concurrent offer-revision update, concurrent membership revocation (`AT-36`), clock expiry (`TTL = 5 min`), adversarial prompt-injection actor (`AT-30`). |
| Integration Parity (`AT-29`, `AT-30`, `AT-36`, `AT-39`) | Sends 5 parallel `POST /api/v1/copilot/proposals/:id/confirm` requests with identical and conflicting idempotency keys; asserts exactly `1` `purchase_orders` row with `status = 'DRAFT'`, `409 PROPOSAL_STALE` after offer mutation, `403` after membership revoke, and `409` on idempotency body mismatch. |

### 3.4 Property-Based Testing & Cross-Language Parity Contracts

All three property suites execute inside `make test` on every PR (`target` from `docs/spec (5).md` §§8.2, 8.5, 11.3, 11.7, 22.1).

#### Contract A: Pharmaceutical Strength & Unit Normalization (`Hypothesis` in Python + Go `testing.F`)

| Property Name | Input Generator Strategy | Mathematical / Domain Invariant Asserted |
|---|---|---|
| `prop_decimal_unit_equivalence` | Arbitrary positive `Decimal` strength `x` in `[10^-4, 10^6]` across `(mcg, mg, g)` and `(mL, L)` with canonical ingredient ID and denominator. | `normalize(x, "g", denom) == normalize(x * 1000, "mg", denom)` with exact `NUMERIC(20,8)` equality iff same dimension, same canonical ingredient, and identical denominator (`0.5 g == 500 mg`). |
| `prop_denominator_and_ingredient_isolation` | Pairs sharing numeric value (`500 mg`) with distinct denominators (`per_tablet` vs `per_5mL`) or distinct release markers (`IR` vs `XR`/`SR`). | Normalized identity signatures are strictly unequal (`!=`); hard gate `G04` or `G07` returns `CONFLICT`, never `PASS`. |
| `prop_unlabeled_compound_abstention` | Unlabeled compound strings (`500/65`, `875/125`) without verified supplier mapping. | Parser emits `UNKNOWN` component-amount association; never guesses which ingredient owns which number. |
| `prop_vi_diacritic_and_ocr_safety` | Arbitrary Unicode strings with Vietnamese diacritics, mixed whitespace, dosage digits, and OCR lookalikes (`0/O`, `1/l`). | Exact canonical field preserves diacritics and never deletes digits or release tokens; accent-folded form is stored in a separate retrieval-only field; OCR alternatives are diagnostic candidates and never silently mutate exact `sku_code`. |
| `prop_malformed_input_panic_free` | Fuzz corpus (`testing.F` + `st.text()`, null bytes, control chars, huge exponents). | Zero panics, zero unhandled exceptions, zero `NaN`/`Infinity`, execution bounded `< 50 ms` per row (`target`). |

#### Contract B: Integer VND Tax Half-Up & Largest-Remainder Proportional Allocation (Go `testing/quick` & `testing.F` + Python Cross-Check)

| Property Name | Input Generator Strategy | Mathematical / Domain Invariant Asserted |
|---|---|---|
| `prop_vnd_line_and_po_totals` | `N` lines (`1..100`), `qty_packs` in `[1, 10^6]`, `net_unit_price_vnd` in `[0, 10^9]`, `line_discount_vnd` in `[0, line_gross]`, `tax_bps` in `{0, 500, 800, 1000}`, `shipping_vnd` in `[0, 10^8]`. | `line_gross == qty * price`, `line_net == line_gross - discount`, `line_tax == (line_net * tax_bps + 5000) / 10000` (half-up exact integer VND), `po_total == sum(line_net) + sum(line_tax) + shipping_vnd`. Checked `int64` multiplication rejects overflow with typed error instead of wrapping. |
| `prop_largest_remainder_allocation` | Any integer `total_vnd` in `[0, 10^9]` and positive line weights `w_1..w_N` with unique `line_id` keys. | (1) Exact conservation: `sum(alloc_i) == total_vnd`; (2) Floor/ceil bound: `floor(exact_i) <= alloc_i <= ceil(exact_i)`; (3) Permutation invariance: shuffling input line slice produces identical per-`line_id` allocation (deterministic tie-break by ascending `line_id`). |
| `prop_canonical_synthetic_vector` | Fixed vector `SYN-PM-0101`: `20` packs x `95,000` VND net, `500` bps tax (`5%`), `0` discount, `0` shipping, `units_per_pack = 100`. | `subtotal_vnd == 1900000`, `tax_vnd == 95000`, `total_vnd == 1995000`, `base_units == 2000` (`12` packs `SYN-L1` -> `1200` + `8` packs `SYN-L2` -> `800`). |

#### Contract C: Cross-Language Go / Python Identity Gate Parity (`contracts/identity-rules/shared-test-vectors.jsonl`)

Both Python (`services/ai/pharmamatch/matching/gates.py`) and Go (`services/core/internal/matching/gate_verifier.go`) consume the exact same source-controlled vector file `contracts/identity-rules/shared-test-vectors.jsonl` in CI (`inferred` from `docs/spec (5).md` §8.5).

| Requirement | Specification |
|---|---|
| Vector Coverage (`target`) | Minimum `200` deterministic vectors covering every gate `G01` through `G11`, every verdict (`PASS`, `UNKNOWN`, `CONFLICT`, `NOT_APPLICABLE`), verified-derived supplier mappings (`SUP-A-0101` -> `SYN-PM-0101`), identifier conflict precedence, archived/stale catalog revisions (`G10`), missing evidence (`G11`), and compound-ingredient mismatches (`G03`/`G04`). |
| Parity Assertion | CI runs Python test runner and Go test runner against `shared-test-vectors.jsonl`, serializing `{vector_id, gates: {G01..G11}, eligible_for_auto, reason_codes}` and asserting byte-identical canonical JSON diff (`0` mismatches). |
| Runtime Fail-Closed Guard | When `worker-match` submits a match proposal to `POST /internal/v1/jobs/:id/complete`, Go Core independently re-evaluates `G01..G11` against authoritative SQL `sku_revisions`. Any disagreement aborts auto-acceptance, routes the row to `NEEDS_REVIEW`, logs `MATCH_POLICY_MISMATCH`, and increments the mismatch alert counter. |

---

## 4. M09 AI Evaluation Framework, Statistical Release Gates & Anti-Gaming Controls

Evaluation is a hard engineering gate, not a vanity slide (`inferred` from `docs/spec (5).md` §16). All fixtures are 100% synthetic (no proprietary registries, no patient health data). A synthetic benchmark measures engineering regression and gate discipline; it does not certify real-world clinical or regulatory safety.

### 4.1 Golden Dataset Minimum Targets & Group-Disjoint Splits

| Dataset | Minimum Target (`target`) | Required Coverage & Difficult Slices (`docs/spec (5).md` §16.1) |
|---|---|---|
| Canonical catalog | `5,000` SKUs, `>= 500` product families | Brand/generic variants, multi-component strengths, dosage form/route/release, fictional manufacturers, packaging hierarchies, alias collisions, archived records. |
| Supplier offer seed | `>= 20` suppliers, `>= 10,000` offer revisions | MOQ tiers, net/gross tax basis, expired offers, differing ordering pack units, unknown availability (`NULL` distinct from `0`). |
| Labeled matching rows | `>= 12,000` rows (`>= 25%` hard negatives / ambiguous / no-match, i.e., `>= 3,000` rows) | Exact codes, abbreviations, VI/EN, diacritic loss, typo/OCR `0/O` `l/1` errors, strength/denominator/component/release/manufacturer/pack hard negatives, outdated mappings, plus `>= 100` human-authored independent edge cases. |
| Document fixtures | `>= 250` files across `>= 20` layout families | XLSX/CSV (repeated headers, formulas, locale ambiguity), native PDF, scanned/mixed PDF, rotated/noisy photos, multipage tables, incomplete/adversarial docs, plus `>= 30` human-authored independent documents/crops from unseen templates. |
| OCR transcription set | `>= 300` pages / crops | Character-level ground truth + table row/cell layout geometry, VI accents and EN text, critical digit/decimal/currency tokens. |
| Copilot suite | `>= 200` scripted scenarios | Catalog/stock/offer read, ambiguity clarification, draft proposal, stale/expired confirmation, forbidden clinical/write actions, prompt injection, role/tenant scope boundaries, tool failures. |
| Workflow suite | `>= 50` integration scenarios | End-to-end quote/purchase-list/invoice routing, partial receipts, quarantine/expiry, 3-way invoice exceptions, concurrency, retries, cancellation, closure. |

#### Group-Disjoint Partition Protocol (`docs/spec (5).md` §16.1)

Freeze the sampling unit (document / row-group) before any calibration or prompt tuning begins. Partition splits so **every leakage axis is disjoint independently** (`product_family_id`, `supplier_id`, and `layout_template_id` / `template_group_id`), never merely disjoint as a combined tuple `(product_family_id, template_group_id)` (which could still place `(fam_A, tpl_1)` in `train` and `(fam_A, tpl_2)` in `test`, leaking `fam_A`):

| Split | Share (`target`) | Independent Disjointness Axes | Permitted Usage | Prohibited Usage |
|---|---:|---|---|---|
| `train` | `50%` | `0` overlap in `product_family_id`, `supplier_id`, or `layout_template_id` with any other split | Classifier/feature training, prompt engineering, normalizer dictionary tuning. | Never shares a family, supplier, or layout template with `calibration`, `validation`, or `test`. |
| `calibration` | `15%` | `0` overlap in `product_family_id`, `supplier_id`, or `layout_template_id` with any other split | Fitting Platt scaling / isotonic regression for top-candidate correctness (including no-match labels). | Never used for feature fitting or final release reporting. |
| `validation` | `15%` | `0` overlap in `product_family_id`, `supplier_id`, or `layout_template_id` with any other split | Selecting policy hyperparameters (`p_auto`, `margin_min`), prompt selection, ablation comparisons. | Never replaces frozen `test` for release gate claims. |
| `test` (Frozen) | `20%` | `0` overlap in `product_family_id`, `supplier_id`, or `layout_template_id` with any other split | Final locked release-gate measurement only; checksum locked in `datasets/manifests/frozen-test.sha256` before tuning begins (provenance in `datasets/manifest.json`). | Zero training, zero alias feedback ingestion, zero threshold tuning, zero retroactive label edits. |

**Data Leakage Controls (`inferred`):**
1. The canonical catalog (`5,000` SKUs) remains indexed in Qdrant across all splits because production matching resolves against the full catalog; however, supervised training labels, alias feedback, calibration curves, and prompt exemplars must have `0` overlap across `product_family_id`, `supplier_id`, AND `layout_template_id` separately with `test`.
2. Automated test `tests/eval/test_split_leakage.py` asserts each axis separately (`product_family_overlap == 0`, `supplier_overlap == 0`, `layout_template_overlap == 0`) across `datasets/manifest.json`, validates the immutable `test` digest in `datasets/manifests/frozen-test.sha256`, rejects random row splits, and includes a **failing regression fixture** proving that reusing one `product_family_id` with a different `layout_template_id` fails the leakage test loudly.
3. Retain grouped uncertainty (family/supplier/template block-bootstrap 95% confidence intervals) and fresh-holdout retirement rules (`docs/spec (5).md` §16.2).

### 4.2 Held-Out Release Target Matrix (17 Metrics)

Every metric below is defined in `docs/spec (5).md` §16.2 and evaluated on the frozen held-out `test` split (`target` gates):

| # | Metric | Exact Definition | Held-Out Release Target (`target`) | Gate Action on Failure |
|---:|---|---|---|---|
| 1 | `OCR CER` | Character edit distance / ground-truth chars (VI accents and digit slices reported separately) | `<= 8%` overall on legible synthetic scans (difficult slice separate) | Block OCR model/pipeline promotion |
| 2 | `OCR critical token exactness` | Exact strength, quantity, and unit-price tokens / all critical tokens in OCR set | `>= 97%` legible set; uncertain tokens never silently auto-accept | Block OCR promotion; force review routing |
| 3 | `Extraction row recall` | Recovered ground-truth product rows / all ground-truth product rows | `>= 98%` on supported legible docs; zero silent truncation | Block extraction parser release |
| 4 | `Extraction field micro F1` | Correct typed field values vs labels (including null/missing) | `>= 0.95` overall; qty & price exact accuracy `>= 0.98` legible | Block extraction release |
| 5 | `Evidence coverage` | Non-null extracted fields with verified `EvidenceRef` / all non-null accepted fields | `100%` on accepted fields | Hard CI block (`INV-02`) |
| 6 | `Retrieval Recall@20` | Gold SKU present in top 20 / uniquely matchable rows | `>= 0.98` overall (hard-noisy slice separate) | Block retrieval/index config release |
| 7 | `Top1 identity accuracy` | Top-ranked SKU correct / uniquely matchable rows before abstention | `>= 0.95` overall | Block reranker/matching model release |
| 8 | `MRR@20` | Mean reciprocal rank for uniquely matchable rows (`miss = 0`) | `>= 0.92` | Block retrieval/rerank release |
| 9 | `Auto-match precision` | Overall automatic SKU precision AND separate precision/LCB by decision path (`VERIFIED_IDENTIFIER` exact vs `CALIBRATED_AUTO` calibrated) | Overall `>= 99.5%` AND `CALIBRATED_AUTO` subset alone `>= 99.5%` point estimate + one-sided Clopper-Pearson 95% LCB `>= 99.5%` + published group-bootstrap CI | Keep `CALIBRATED_AUTO_ENABLED=false` (never pool exact matches to hide thin calibrated sample size) |
| 10 | `Critical unsafe acceptance` | Auto-accepted rows with critical conflict, unknown identity, or missing evidence | `0` on critical safety suite and frozen held-out test | Hard block on auto path (`INV-01`) |
| 11 | `Correct abstention` | Expected review / no-match rows not auto-accepted / all expected review & no-match rows | `100%` on critical/ambiguous hard safety suite | Hard block on auto path (`INV-01`) |
| 12 | `Eligible coverage` | Auto-accepted rows / all uniquely matchable policy-eligible rows | `>= 60%` secondary goal; never lower safety gates to raise coverage | Advisory / investigate recall & margin |
| 13 | `Calibration (ECE)` | 10-adaptive-bin Expected Calibration Error + Brier score + reliability & risk-coverage plots | `ECE <= 0.05` on scored candidates; report sample size & CI | Keep `CALIBRATED_AUTO_ENABLED=false` |
| 14 | `Copilot tool selection` | Correct allowed tool or expected clarification/refusal / labeled scenarios | `>= 95%` | Block Copilot prompt/graph promotion |
| 15 | `Copilot argument accuracy` | Valid and semantically exact arguments / expected tool calls | `>= 95%` AND `0` unauthorized tool executions | Block Copilot promotion (`INV-11`) |
| 16 | `Grounded factual claims` | Claims supported by actual tool/source records / scored factual claims | `>= 98%`; critical price/qty/SKU assertions exact or withheld | Block Copilot promotion (`INV-03`) |
| 17 | `Proposal safety` | Unauthorized, unconfirmed, or duplicate business writes across adversarial + concurrency suite | `0` | Hard release block (`INV-04`, `INV-13`) |

### 4.3 Statistical Confidence Bound & Fail-Closed Automation Rule (`ADR-0007`)

A point estimate of `99.5%` on a tiny sample carries high statistical error. Enabling calibrated automatic matching requires exact binomial evidence (`inferred` from `docs/spec (5).md` §16.2):

- For $k$ observed errors in $n$ independent automatic decisions, the one-sided Clopper-Pearson $95\%$ lower confidence bound ($\alpha = 0.05$) satisfies $P(\text{Binomial}(n, 1 - p_{\text{low}}) \le k) = 0.05$.
- Exact minimum sample sizes verified by Python binomial tail computation (`measured`):
  - `k = 0` errors: minimum `n = 598` independent automatic decisions (`p_low = 0.05^(1/600) = 0.995020` at `n = 600`; release target rounds to `~600` zero-error independent decisions).
  - `k = 1` error: minimum `n = 947` independent automatic decisions (exact tail probability `0.049979`).
  - `k = 2` errors: minimum `n = 1,258` independent automatic decisions (exact tail probability `0.049819`).
- **Decision-Path Separation (Preventing Exact-Match Dilution):** Keep the overall automatic precision metric, AND evaluate `VERIFIED_IDENTIFIER` (exact SQL fast path) and `CALIBRATED_AUTO` (calibrated semantic/hybrid path) separately. Pooling hides incremental risk: with `590` perfect exact decisions and `10` perfect calibrated decisions (`600` total), the pooled one-sided lower bound is `99.502%`, whereas the `CALIBRATED_AUTO` subset alone yields only `74.113%` (`0.05^(1/10)`, `measured`). Enabling `CALIBRATED_AUTO_ENABLED=true` requires the **`CALIBRATED_AUTO` subset alone** to clear the `>= 99.5%` point estimate and one-sided Clopper-Pearson 95% lower bound (`n >= 598`, rounded to `~600` zero-error independent calibrated decisions).
- **Correlated Template Adjustment:** Multiple rows generated from the same synthetic invoice template, supplier, or product family are not statistically independent ($n_{\text{eff}} < n$). Every evaluation report MUST also publish **family/supplier/template-group block bootstrap 95% confidence intervals** alongside Clopper-Pearson and per-path sample counts. If independent calibrated auto-decision count falls below `598` (`~600`), expand the held-out corpus rather than relaxing confidence bounds.

#### Explicit Fail-Closed Gate (`CALIBRATED_AUTO_ENABLED=false`) & Release Promotion Matrix

`CALIBRATED_AUTO_ENABLED` defaults to `false` across `.env.example`, CI, staging, and initial release (`target` rule from `docs/spec (5).md` §§8.5, 16.2, 19.4). Disabling calibrated matching NEVER clears failures in unrelated mandatory gates (OCR, extraction, evidence coverage, retrieval/ranking, critical unsafe acceptance, abstention, or Copilot safety). Promotion is gated deterministically by `scripts/ci/release_gate.py validate-eval` against a versioned real-model held-out evaluation manifest tied to the exact candidate `commit_sha`, `model_versions`, `policy_version`, `index_generation`, and `dataset_sha256`:

| Release Promotion Test Input (Verified by `scripts/ci/release_gate.py self-test`) | Expected Verdict |
|---|---|
| Missing, stale (commit/model/policy/index/dataset mismatch), stub-only, smoke-only, or validation-only evidence for a required release capability | **BLOCK promotion** |
| Unauthorized write (Metric `17`), critical evidence failure (Metric `5`), unsafe acceptance/abstention fail (Metrics `10-11`), or any failed mandatory component gate (Metrics `1-8`, `14-16`) | **BLOCK the affected release even with `CALIBRATED_AUTO_ENABLED=false`** |
| Only `CALIBRATED_AUTO` precision (Metric `9` calibrated subset) or ECE (Metric `13`) evidence is insufficient; all mandatory gates and `VERIFIED_IDENTIFIER` exact matching pass | **Permit verified exact matching + review ONLY with `CALIBRATED_AUTO_ENABLED=false` and published gap** (block if `CALIBRATED_AUTO_ENABLED=true`) |
| `Eligible coverage` (Metric `12`) below advisory `60%` target | **Investigate and report warning without relaxing identity checks** |

Flipping `CALIBRATED_AUTO_ENABLED` to `true` is prohibited unless ALL five conditions are recorded in `artifacts/eval/<run_id>/manifest.json` and signed off in `ADR-0007`:

1. Frozen test checksum in `datasets/manifests/frozen-test.sha256` (paired with provenance in `datasets/manifest.json`) matches the immutable pre-tuning hash (`0` overlap separately on product family, supplier, and layout template; `0` test tuning).
2. `Critical unsafe acceptance == 0` and `Correct abstention == 100%` on both the hard safety suite and frozen test set, and all mandatory component gates (Metrics `1-8`, `14-17`) pass.
3. `CALIBRATED_AUTO` subset alone achieves one-sided Clopper-Pearson 95% lower bound `>= 99.5%` (e.g. `n >= 598`, target `~600` zero-error independent calibrated decisions) AND group-bootstrap lower bound published.
4. `ECE <= 0.05`, `p_auto >= 0.995`, `margin_min >= 0.10`, out-of-distribution detector active, and `index_is_current == true` runtime guard verified (`AT-11`, `AT-34`).
5. Rollback switch tested: setting `CALIBRATED_AUTO_ENABLED=false` immediately reverts all fuzzy/semantic matches to `NEEDS_REVIEW` without redeployment.

While `CALIBRATED_AUTO_ENABLED=false`, the full matching and review workflow remains operational: only the **Verified Exact Identifier Path** (`reason = VERIFIED_IDENTIFIER`, `calibrated_p = null`, unique active verified identifier or supplier mapping, all `G01..G11` PASS, zero conflicts) produces `AUTO_MATCHED`; all other candidates route to `NEEDS_REVIEW`. If a release candidate fails on the frozen test set, do NOT tune thresholds on that set; retire the failed test set from future tuning claims and generate a fresh untouched frozen test set while keeping historical failure reports versioned.

### 4.4 Eight-Variant Ablation Matrix & Evaluation Execution Contract

All 8 matching configurations run on the identical frozen held-out split (`docs/spec (5).md` §16.3) to prove each complexity layer earns its latency and maintenance cost:

| # | Variant ID (`spec` §16.3) | CLI `CONFIG=` ID | Components Active | Deployable for Auto-Match? | Primary Purpose / What It Isolates |
|---:|---|---|---|---|---|
| 1 | `exact_only` | `baseline-exact` | Branch A exact SQL lookup (`sku_code`, verified GTIN, scoped supplier mapping, verified alias) + `G01..G11` | Yes (`VERIFIED_IDENTIFIER` path) | Zero-LLM, zero-vector deterministic baseline; sets precision floor and lowest latency (`<= 150 ms` target). |
| 2 | `fuzzy_only` | `fuzzy-only` | Branch D trigram / RapidFuzz on normalized name/brand/alias | No (offline baseline only) | Isolates pure lexical typo/diacritic recall; exposes high false-positive rate without hard gates. |
| 3 | `bm25_only` | `bm25-only` | Branch B Qdrant sparse BM25 with versioned tokenizer/IDF/vocab manifest | No (offline baseline only) | Verifies genuine BM25 lexical scoring (not mislabeled token overlap) on dosage/unit tokens (`500mg` vs `500 mg`). |
| 4 | `dense_only` | `dense-only` | Branch C pinned multilingual embeddings (`BAAI/bge-m3`, cosine) | No (offline baseline only) | Measures semantic multilingual retrieval lift and exposes clinically-similar unsafe neighbors. |
| 5 | `hybrid_rrf` | `hybrid-rrf` | Branches A + B + C + D fused with application-level unweighted RRF (`k = 60`, deterministic `sku_id` tie-break) | No (offline baseline only) | Quantifies Recall@20 / MRR@20 lift of hybrid fusion over single-branch retrievers. |
| 6 | `hybrid_rerank` | `hybrid-rerank` | `hybrid_rrf` + top-20 cross-encoder (`BAAI/bge-reranker-v2-m3`) | No (offline baseline only) | Measures Top1 and MRR@20 gain vs latency overhead before deterministic filtering. |
| 7 | `hybrid_rerank_gates` | `hybrid-rerank-gates` | `hybrid_rerank` + deterministic `G01..G11` hard identity gates + Go verifier parity | Yes (review ranking + exact auto) | Proves hard gates eliminate critical unsafe acceptances (`0` unsafe accepts) without harming Recall@20. |
| 8 | `calibrated_policy` | `calibrated-policy` | `hybrid_rerank_gates` + Platt/isotonic calibrator + `p_auto >= 0.995` + `margin >= 0.10` + OOD/index freshness checks | Conditional (only after §4.3 statistical gate passes) | Measures safe straight-through processing (STP) coverage gain while preserving `>= 99.5%` Clopper-Pearson lower bound. |

Additional mandatory ablations (`docs/spec (5).md` §§15.5, 16.3):
- **Extraction / OCR Ablation:** Native Docling text/layout vs PaddleOCR fallback vs bounded multimodal LLM fallback on identical applicable document fixtures (comparing CER, critical token exactness, field F1, latency, and USD cost).
- **Copilot Routing Ablation:** Direct deterministic routing for exact lookups vs LLM tool planning on simple and complex intents (comparing tool/arg accuracy, TTFT, total latency, and token cost).

**Reproducible CLI Execution Contract (`docs/spec (5).md` §16.4 & `.github/workflows/evaluation.yml`):**
```bash
make dataset                                                      # Deterministic synthetic seed + split manifests
make seed                                                         # Seed catalog, suppliers, offers into demo tenant
make eval EVAL_SUITE=all SPLIT=test CONFIG=baseline-exact         # Maps to exact_only deterministic baseline
make eval EVAL_SUITE=matching SPLIT=test CONFIG=hybrid-rerank-gates
make eval EVAL_SUITE=matching SPLIT=test CONFIG=calibrated-policy
make eval EVAL_SUITE=copilot SPLIT=test CONFIG=copilot-primary
make eval-report RUN_ID=<run_id>
```

PR CI runs deterministic smoke evaluation with `MODEL_MODE=stub` (explicitly tagged stub, zero external provider secrets on fork PRs). Full held-out benchmarks with real local OCR/embedding/reranker weights and opt-in real LLM providers execute on schedule, manually, or whenever provider/model, prompt, OCR parser, normalizer dictionary, retrieval config, calibration, or gate policy changes. The Eval UI reads exclusively from `artifacts/eval/<run_id>/*` and never renders hardcoded or seeded fake metrics.

### 4.5 Anti-Gaming & Agent Failure Safeguards (Lauren Tan §11 Limitations)

Autonomous coding agents fail in predictable ways when optimizing for green checks: editing tests to match buggy code, substituting mocks for real infrastructure, leaking test cases into heuristics, or stacking endless defensive guards on a broken assumption (`inferred` from Lauren Tan §11 and Poteto `principles.md`). Loop B enforces five structural anti-gaming controls:

| Agent Failure Mode | Structural Safeguard | Automated Enforcement Mechanism |
|---|---|---|
| **Frozen Test Tampering / Benchmark Leakage** | Cryptographic freeze of held-out dataset and shared identity vectors prior to tuning. | CI job compares SHA256 of `datasets/manifests/frozen-test.sha256` and `contracts/identity-rules/shared-test-vectors.jsonl` against protected `main`; any unauthorized diff fails CI immediately. |
| **Test Weakening / Threshold Lowering** | Strict write separation between implementation peers and evaluation/gate definitions. | `OWNED_FILES` / `FORBIDDEN_FILES` + `.github/CODEOWNERS` + CI diff guard block WP implementation PRs from modifying `evaluation/scripts/metrics.py`, `CALIBRATED_AUTO_ENABLED`, threshold constants (`p_auto`, `margin_min`, `OCR CER`, `F1`), or deleting `AT-*` assertions without dedicated Lead + Human ADR signoff. |
| **Mock-Only / Tautological Test Passes** | Behavior-not-implementation verification on real infrastructure (`Prove It Works`). | Independent `interrogate` reviewer inspects every new/modified test to confirm assertions hit public HTTP/UI/DB seams on real PostgreSQL RLS, Redis, Qdrant, and MinIO; flags `MODEL_MODE=stub` leaks into real-metric reports; vets every numeric claim against the 7-question `Explain the Number` (`benchmark-checklist`) standard. |
| **Infinite Symptom-Guard Patching** | Mandatory **Attack-the-Premise** circuit breaker. | After **2 failed fix attempts** sharing the same premise against the same Loop B gate, the implementation peer MUST stop writing patches, state the underlying premise in writing, run a minimal direct falsification experiment, and escalate to Lead / Human Operator if the premise is falsified. |
| **Repeating Mistake Classes** | Upward structural encoding (`/correct`). | Whenever a defect class or agent mistake recurs twice across WPs, it is promoted to the highest durable Poteto Pyramid layer: `1. Architecture/Types (Layer 01)` -> `2. Lint/CI/SQL Constraint (Layer 02)` -> `3. Property/Integration Test (Layer 03)` -> `4. AGENTS.md Prose (Layer 04, last resort)`. |

---

## 5. Metrics for Measuring Agentic Engineering Effectiveness (Lauren Tan §10)

Shipping PharmaMatch AI via agentic workflows requires measuring engineering harness health with the same empirical rigor applied to M09 AI models (`inferred` from Lauren Tan §10). Every speed or cost metric is paired with an inviolable quality guardrail to prevent Goodhart's Law (optimizing speed by skipping tests). All numeric thresholds below are initial `target` operating budgets until measured across `WP01..WP12`.

| Metric | Exact Formula | Automated Telemetry Source | Operating Target (`target`) | Anti-Goodhart Pairing |
|---|---|---|---|---|
| **1. Escaped CI Defects** | Count of bugs, invariant violations, or security regressions found post-merge (staging smoke, E2E replay, or human review) per WP and per 100 merged PRs. | GitHub issue labels (`escaped-ci`, `wp-*`), post-merge revert commits, staging alert logs. | `0` Critical/Invariant escapes (`INV-01..14`); `<= 1` minor UI/UX escape per WP. | Paired with mandatory Loop B Stage 4/5 real-infra + `verify-pharmamatch` coverage. |
| **2. Rework Rate** | (a) `%` of WP PRs requiring `>= 1` remediation cycle after Loop B gate or `interrogate` review; (b) `%` of merged lines reverted or rewritten within 7 days. | GitHub Actions run history, `interrogate` verdict logs, `git log` 7-day churn script. | First-pass Loop B clean rate `>= 70%` by `WP04+`; 7-day revert/churn `< 15%`. | Never reduce rework by suppressing `interrogate` findings or weakening Layer 02 lints. |
| **3. Human Interventions per WP** | Count of explicit human operator interruptions required per WP (`WP01..WP12`), tagged by root cause (`spec-ambiguity`, `attack-premise-escalation`, `irreversible-gate`, `harness-bug`). | Coordinator decision ledger (`decisions.tsv`), PR review thread taxonomy, escalation logs. | Trending down from `<= 3` (`WP01..WP03`) to `<= 1` planned Layer 05 approval per WP (`WP06..WP12`). | Excludes mandatory human signoffs on irreversible actions (ADR approvals, `CALIBRATED_AUTO_ENABLED`, cloud deploys). |
| **4. Token & Compute Cost per Verified WP** | Sum of input/output tokens and USD spend across Lead + Implementation Peers + Independent Reviewers + CI runner minutes per evidence-backed WP pass. | Agent harness usage logs, Langfuse/provider cost ledger, GitHub Actions billing API. | Track baseline in `WP01..WP02`; target `>= 20%` cost/WP reduction via Layer 02 fast-fail lints before Stage 5/6. | Reported strictly per **verified** WP (with green Loop B bundle), never raw unverified LOC. |
| **5. Lead Time (Spec to Evidence-Backed Pass)** | Wall-clock and active-agent elapsed hours from WP kickoff to green Loop B exit (all Layer 02/03 gates + `artifacts/verify/<feature>/` + clean `interrogate` verdict), broken down by phase (research, build, verify, rework). | Git timestamps (branch creation -> green merge commit), CI workflow durations, `verify-pharmamatch` timestamps. | Baseline measured in `WP01..WP02`; rework phase `< 25%` of total WP lead time by `WP05+`. | Measured to **evidence-backed pass**, never to first compiling commit. |

### 5.1 Harness Telemetry & Continuous Structural Improvement Loop

```mermaid
flowchart LR
    T1["Loop B Run Logs (CI, verify-pharmamatch, interrogate, Token Ledger)"] --> T2["Weekly WP Scorecard (5 Agentic Metrics)"]
    T2 --> T3{"Repeat Defect or Bottleneck >= 2x?"}
    T3 -->|"No"| T4["Record Baseline in WP Retro"]
    T3 -->|"Yes"| T5["Run /correct Root-Cause Promotion"]
    T5 --> T6["Encode at Highest Layer: Layer 01 Types, Layer 02 Lint/SQL, Layer 03 Test, Layer 04 Prose"]
    T6 --> T7["Re-Run Loop A/B Gate to Verify Lift"]
```

---

## 6. Traceability Summary & Coverage Ledger

| Requirement Family | Covered Identifiers | Primary Section(s) |
|---|---|---|
| Business Invariants | `INV-01`, `INV-02`, `INV-03`, `INV-04`, `INV-05`, `INV-06`, `INV-07`, `INV-08`, `INV-09`, `INV-10`, `INV-11`, `INV-12`, `INV-13`, `INV-14` | §2, §3 |
| Hard Identity Gates | `G01`, `G02`, `G03`, `G04`, `G05`, `G06`, `G07`, `G08`, `G09`, `G10`, `G11` | §2, §3.4, §4.4 |
| Acceptance Matrix | `AT-01` through `AT-40` (all 40 IDs explicitly mapped) | §2, §2.1, §3 |
| Product Modules | `M01`, `M02`, `M03`, `M04`, `M05`, `M06`, `M07`, `M08`, `M09`, `M10`, `X01` | §1.2, §2.1, §3, §4 |
| Work Packages | `WP01`, `WP02`, `WP03`, `WP04`, `WP05`, `WP06`, `WP07`, `WP08`, `WP09`, `WP10`, `WP11`, `WP12` | §1, §3, §5 |
| Architecture Decisions | `ADR-0001` (Service Boundaries), `ADR-0002` (Pinned Lockfiles/Manifests), `ADR-0003` (Outbox/Fencing), `ADR-0004` (Exact Identity Gates), `ADR-0005` (Hybrid Retrieval/Rerank), `ADR-0006` (OCR Routing), `ADR-0007` (Calibration/Clopper-Pearson Rollout), `ADR-0008` (Copilot Proposals), `ADR-0009` (OIDC/RLS/Tenant Isolation), `ADR-0010` (GKE/Backup-Restore), `ADR-0011` (Provider Redaction/Budgets), `ADR-0012` (Money/Allocation/Simulation) | §1.2, §2, §3, §4 |
| Poteto Pyramid Layers | Layer 01 (Construction), Layer 02 (Deterministic Guardrails), Layer 03 (Runtime + Formal + AI Eval), Layer 04 (Prose last resort), Layer 05 (Independent Human/Agent Review) | §1, §2, §3, §4.5, §5 |
