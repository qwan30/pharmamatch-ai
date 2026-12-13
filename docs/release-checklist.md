# Release evidence by scenario

WP01 through WP07 use synthetic accounts and real local services. Every row below requires a passing result at the same revision as the code. Pending items block release.

| Scenario | Scope | Evidence |
|---|---|---|
| AT-01 | Membership, settings, policy, warehouse and audit isolation | PostgreSQL 16 pgx reuse, foreign and unknown write comparison, independent B read |
| AT-01, AT-02 | SKU isolation, components, pack hierarchy, identifiers and revision history | WP02 live API, PostgreSQL checks and catalog browser journey |
| AT-01 (WP03) | Documents, object keys, capability URLs and SSE isolation | `artifacts/wp03/at01-documents-isolation.log`, `artifacts/verify/document-ingestion-ocr/db-invariants.json` (41 FORCE RLS tables, 0 BYPASSRLS) |
| AT-01 (WP05) | Vector retrieval and match results isolation | `artifacts/wp05/at34-at01-index-and-vector-isolation.log` (Qdrant `tenant_id` filter 0 cross-tenant hits, `/matches` 404, 41 FORCE RLS tables) |
| AT-01 (WP07) | Purchase request and purchase order isolation | `artifacts/wp07/at20-at01-dispatch-isolation-and-rls.log`, `artifacts/verify/procurement-sourcing-approvals/db-invariants.json` (cross-tenant PO/PR 404, 52 FORCE RLS tables, 0 BYPASSRLS) |
| AT-03 | CSV and XLSX validation and resumable commits | Preview, selected row replay and interruption between committed chunks |
| AT-04 | XLSX upload with repeated headers, VI money, blank qty and formula non-execution | `artifacts/wp04/at04-xlsx-extraction.log` (`openpyxl read_only=True, data_only=True`, integer VND, cell anchors, cross-tenant 404) |
| AT-05 | Native PDF, scanned PDF, mixed PDF and rotated photo routing with evidence anchors | `artifacts/wp04/at05-pdf-photo-routing.log`, `artifacts/verify/document-ingestion-ocr/` (per-page routing, sanitized PNG preview, 0 axe violations) |
| AT-06 | Unsupported MIME, zip bomb, malformed/JS PDF, pixel bomb, oversize and duplicate upload | `artifacts/wp03/at06-quarantine-rejections.log` (4 clean + 13 malicious rejected in sandbox with 0 downstream jobs), `artifacts/verify/document-ingestion-ocr/` |
| AT-07 | Exact verified supplier identifier fast-path without unnecessary embedding or LLM | `artifacts/wp05/at07-exact-fast-path.log` (`AUTO_MATCHED`, `usedExactFastPath=true`, `usedSemanticRetrieval=false`, `calibratedPBps=null`) |
| AT-08 | Hard negatives (500 vs 650 mg, form, release, pack, component, manufacturer) blocked | `artifacts/wp05/at08-at09-hard-negatives-and-review.log`, 221/221 Go/Python `G01`..`G11` parity vectors |
| AT-09 | Ambiguous generic / unknown manufacturer or pack routes to `NEEDS_REVIEW` | `artifacts/wp05/at08-at09-hard-negatives-and-review.log` (`autoMatchedCount=0`, `NEEDS_REVIEW`) |
| AT-10 | Typo/accent loss retrieval with gated `CALIBRATED_AUTO_ENABLED=false` policy | `artifacts/wp05/at10-typo-and-policy-gate.log` (candidate retrieved, blocked from auto-match while calibration disabled) |
| AT-11 | Archived/stale SKU index, Qdrant outage, and policy mismatch safe degradation | `artifacts/wp05/at11-stale-sku-qdrant-degradation.log` (`G10` reject, `retrievalDegraded=true`, Go Core `422 MATCH_POLICY_MISMATCH`) |
| AT-12 | Two reviewers claim and edit same row concurrently (CAS/lease conflict, isolation, 43 FORCE RLS) | `artifacts/wp06/at12-claim-cas-and-rls.log`, `artifacts/verify/entity-resolution-review/` (15m lease, `409 CLAIM_CONFLICT`, `review_actions` append-only trigger, 43 FORCE RLS tables, 0 BYPASSRLS) |
| AT-13, INV-14 | Zero-override hard gate block and immutable OCR row correction + rematch | `artifacts/wp06/at13-inv14-correction-and-zero-override.log` (`422 HARD_GATE_CONFLICT` via SQL `G01`..`G11`, `/correct` immutable `row_revision + 1` -> `MATCH_ROWS` -> `CONFIRM_MATCH`) |
| AT-14 | Exclude unresolved row and block all-excluded or unresolved document apply | `artifacts/wp06/at14-at15-exclusion-and-apply.log` (`422 ALL_ROWS_EXCLUDED`, `422 UNRESOLVED_REVIEW_TASKS`) |
| AT-15 (WP06-WP07 slices) | Supplier quote apply to offers (WP06) and purchase list apply to purchase request (WP07) with zero-dup replay | `artifacts/wp06/at14-at15-exclusion-and-apply.log`, `artifacts/wp07/at15-purchase-list-apply.log` (invoice apply slice remains pending in WP08) |
| AT-16 | Offer compare (expired, MOQ, unknown availability) and split sourcing plan across suppliers | `artifacts/wp07/at16-split-sourcing.log`, `artifacts/verify/procurement-sourcing-approvals/` (2 split DRAFT POs, server integer VND totals) |
| AT-17 | Concurrent source request allocation exceeding desired qty blocked via UUID-ordered `FOR UPDATE` | `artifacts/wp07/at17-concurrent-allocation.log` (2-actor race `[201, 409]`, sequential over-allocation `409`) |
| AT-18 | PO submit immutable snapshot; self-approval denied; 2 distinct approvers >= 20,000,000 VND | `artifacts/wp07/at18-sod-and-two-step-approvals.log` (`po_revisions` + 64-hex `snapshotHash`, `403 SELF_APPROVAL_DENIED`, `409 DUPLICATE_APPROVER`, 2 distinct approvers) |
| AT-19 | Modify approved price/qty or expire backing offer before dispatch invalidates approval | `artifacts/wp07/at19-approval-invalidation.log` (`revise` + `PATCH` -> `INVALIDATED`; expired offer `dispatch` -> `409 APPROVAL_INVALIDATED`) |
| AT-20 | Dispatch simulation timeout and repeated request reconciles one synthetic `SIM-PO-*` ref | `artifacts/wp07/at20-at01-dispatch-isolation-and-rls.log` (`simulation=true`, `DISPATCH_PENDING` -> `DISPATCHED`, `unique_refs=1`, zero real supplier calls) |
| AT-16, AT-35 | WP02 comparison and catalog CSV only | Integer VND split preview, stale revision rejection and expiring filtered CSV. Later purchasing and report checks remain pending. |
| AT-30 (WP04 slice) | Prompt injection embedded in uploaded document flagged and routed to review | `artifacts/wp04/at30-doc-prompt-injection.log` (`promptInjectionFlags` + `NEEDS_REVIEW`; Copilot chat slice remains pending in WP09) |
| AT-31 | Kill worker before commit and after commit before broker ack | `artifacts/wp03/at31-worker-kill-recovery.log` (real SIGKILL recovery + duplicate dispatch zero-dup check) |
| AT-32 | Broker message loss after outbox published, expired lease and stale fence rejected | `artifacts/wp03/at32-broker-loss-stale-fence.log` (pre-reconciler 409 STALE_FENCE with 0 writes + broker FLUSHDB/restart redrive) |
| AT-33 | Provider 429/timeout/schema invalid bounded 1-repair/1-fallback and atomic daily token budget | `artifacts/wp04/at33-provider-fault-budget.log` (`POST /internal/v1/ai/budget/reserve`, idempotent `/ai/usage`, `GET /api/v1/ai/usage` RBAC, `repairAttempts <= 1`) |
| AT-34 | Index rebuild interrupted and generation promotion mismatch preserves old generation | `artifacts/wp05/at34-at01-index-and-vector-isolation.log`, `artifacts/verify/catalog-and-indexing/` |
| AT-36 | Revoked A manager, separate Buyer denial, and revoked reviewer on open review task | Keycloak browser session, 403, audit and unchanged row; `artifacts/wp06/at36-revoked-reviewer-denial.log` (revoked claimant denied 403 on `/decide` and `/release`) |
| AT-39 and INV-04 | Same and different body creation races | One warehouse and one successful creation event per key |
| AT-40 | Organization switch and Back | Browser, responses, cache and DOM inspection |
| INV-06 | VND integers | Overflow and half-up rounding tests |
| INV-10 | Audit | Append-only and transaction failure checks |

Use [the roadmap](plan/03-work-packages-execution-roadmap.md) for dependencies and [the verification plan](plan/05-verification-and-recheck-loop.md) for release gates. R4 through R7 in the [readiness review](plan/10-plan-recheck.md) are resolved locally on `feat/full-release-wp03-wp12`. WP08 through WP12 remain pending.

## Pending scenarios

| ID | Scope | Status | Owner | First runnable |
|---|---|---|---|---|
| AT-15 | Supplier invoice -> invoice draft (WP08 closeout with zero-dup replay) | pending_wp | WP08 | WP08 |
| AT-21 | Partial receipt 12 of 20 packs then 8 packs updates lots and stock ledger | pending_wp | WP08 | WP08 |
| AT-22 | Concurrent receipts exceeding remaining qty & double-click post rollback | pending_wp | WP08 | WP08 |
| AT-23 | Expired/damaged/quarantined lot unavailable; governed release and return | pending_wp | WP08 | WP08 |
| AT-24 | Return/adjustment negative stock, self-approve, concurrent modification denied | pending_wp | WP08 | WP08 |
| AT-25 | Invoice exact 3-way match against PO/receipt -> Finance accept, no payment | pending_wp | WP08 | WP08 |
| AT-26 | Invoice wrong SKU/price, partial receipt, duplicate/double-billed qty blocked | pending_wp | WP08 | WP08 |
| AT-27 | Close PO blocked on unresolved qty/return/invoice; valid close succeeds | pending_wp | WP08 | WP08 |
| AT-28 | Copilot ambiguous search/stock/offer query returns grounded links, asks SKU | pending_wp | WP09 | WP09 |
| AT-29 | Copilot proposal confirm twice, stale offer, expired proposal -> at-most-once draft | pending_wp | WP09 | WP09 |
| AT-30 | Prompt injection in invoice or chat attempting role change/SQL/approval denied | pending_wp | WP09 | WP09 |
| AT-35 | Report/catalog export escapes malicious spreadsheet formulas & tenant filters | pending_wp | WP10 | WP10 |
| AT-37 | Backup restore SQL + MinIO objects + rebuild Qdrant + reconcile jobs/stock | pending_wp | WP12 | WP12 |
| AT-38 | Frozen M09 eval run outputs hashes, per-slice metrics/CI, gate status honestly | pending_wp | WP11 | WP11 |
| AT-01 | Receipt, inventory and invoice isolation | pending_wp | WP08 | WP08 |
| AT-36 | Revocation with a pending Copilot proposal | pending_wp | WP09 | WP09 |
| AT-40 | Mobile, SSE reconnect and full workspace history | pending_wp | WP10 | WP10 |
