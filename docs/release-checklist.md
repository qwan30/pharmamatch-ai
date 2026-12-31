# Release evidence by scenario

> Evidence note: Historical artifacts missing from this checkout are marked unavailable and do not count as current release evidence.


WP01 through WP12 use synthetic accounts and real local services. Every row below requires a passing result at the same revision as the code. Pending items block release.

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
| AT-15 (WP06-WP07 slices) | Apply a quote or purchase list once, including replay | [Quote](../artifacts/wp06/at14-at15-exclusion-and-apply.log), [purchase list](../artifacts/wp07/at15-purchase-list-apply.log), [invoice](../artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log) |
| AT-16 | Offer compare (expired, MOQ, unknown availability) and split sourcing plan across suppliers | `artifacts/wp07/at16-split-sourcing.log`, `artifacts/verify/procurement-sourcing-approvals/` (2 split DRAFT POs, server integer VND totals) |
| AT-17 | Concurrent source request allocation exceeding desired qty blocked via UUID-ordered `FOR UPDATE` | `artifacts/wp07/at17-concurrent-allocation.log` (2-actor race `[201, 409]`, sequential over-allocation `409`) |
| AT-18 | PO submit immutable snapshot; self-approval denied; 2 distinct approvers >= 20,000,000 VND | `artifacts/wp07/at18-sod-and-two-step-approvals.log` (`po_revisions` + 64-hex `snapshotHash`, `403 SELF_APPROVAL_DENIED`, `409 DUPLICATE_APPROVER`, 2 distinct approvers) |
| AT-19 | Modify approved price/qty or expire backing offer before dispatch invalidates approval | `artifacts/wp07/at19-approval-invalidation.log` (`revise` + `PATCH` -> `INVALIDATED`; expired offer `dispatch` -> `409 APPROVAL_INVALIDATED`) |
| AT-20 | Dispatch simulation timeout and repeated request reconciles one synthetic `SIM-PO-*` ref | `artifacts/wp07/at20-at01-dispatch-isolation-and-rls.log` (`simulation=true`, `DISPATCH_PENDING` -> `DISPATCHED`, `unique_refs=1`, zero real supplier calls) |
| AT-16, AT-35 | Comparison and CSV | [Integer VND split sourcing](../artifacts/wp07/at16-split-sourcing.log), [catalog export](../artifacts/wp02/catalog-export-formula-check.log), filtered report (artifact unavailable in the current checkout) |
| AT-30 (WP04 slice) | Embedded instructions flagged and routed to review | [Document](../artifacts/wp04/at30-doc-prompt-injection.log) and [Copilot refusal](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml) |
| AT-31 | Kill worker before commit and after commit before broker ack | `artifacts/wp03/at31-worker-kill-recovery.log` (real SIGKILL recovery + duplicate dispatch zero-dup check) |
| AT-32 | Broker message loss after outbox published, expired lease and stale fence rejected | `artifacts/wp03/at32-broker-loss-stale-fence.log` (pre-reconciler 409 STALE_FENCE with 0 writes + broker FLUSHDB/restart redrive) |
| AT-33 | Provider 429/timeout/schema invalid bounded 1-repair/1-fallback and atomic daily token budget | `artifacts/wp04/at33-provider-fault-budget.log` (`POST /internal/v1/ai/budget/reserve`, idempotent `/ai/usage`, `GET /api/v1/ai/usage` RBAC, `repairAttempts <= 1`) |
| AT-34 | Index pagination and preservation after interruption, count mismatch or stale checksum | [Live promotion checks](../artifacts/wp05/at34-at01-index-and-vector-isolation.log), multi-page regression (artifact unavailable in the current checkout), [catalog journey](../artifacts/verify/catalog-and-indexing/test-results.json) |
| AT-36 | Revoked A manager, separate Buyer denial, and revoked reviewer on open review task | Keycloak browser session, 403, audit and unchanged row; `artifacts/wp06/at36-revoked-reviewer-denial.log` (revoked claimant denied 403 on `/decide` and `/release`) |
| AT-39 and INV-04 | Same and different body creation races | One warehouse and one successful creation event per key |
| AT-40 | Organization switch and Back, SSE replay, reconnect and polling fallback, mobile draft confirmation | [Tenant switch](../artifacts/verify/auth-and-tenant-isolation/test-results.json), [event IDs](../artifacts/verify/procurement-copilot-and-ai-ops/reconnect.json), [simulated outage and live recovery](../artifacts/verify/procurement-copilot-and-ai-ops/polling.json), [375px draft](../artifacts/verify/procurement-copilot-and-ai-ops/proposal-mobile.png), English rerun (artifact unavailable in the current checkout). Automated accessibility checks only. |
| AT-15 | Supplier invoice -> invoice draft (WP08 closeout with zero-dup replay) | WP08 document replay produced the same draft ID. `artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log` |
| AT-21 | Partial receipt 12 of 20 packs then 8 packs updates lots and stock ledger | WP08 postings of 1,200 and 800 units reconciled to the stock ledger. `artifacts/wp08/at21-at22-receiving-and-over-receipt.log` |
| AT-22 | Concurrent receipts exceeding remaining qty & double-click post rollback | WP08 concurrent posts returned 200 and 409. Replaying the winner preserved the same ledger balance. `artifacts/wp08/at21-at22-receiving-and-over-receipt.log` |
| AT-23 | Expired/damaged/quarantined lot unavailable; governed release and return | WP08 expired release denied, 400 valid units released, 400 damaged units unavailable. `artifacts/wp08/at23-at24-inventory-lots-and-sod.log` |
| AT-24 | Return/adjustment negative stock, self-approve, concurrent modification denied | WP08 negative balance and self-approval denied. Concurrent approvals returned 200 and 409 with 150 units remaining. `artifacts/wp08/at23-at24-inventory-lots-and-sod.log` |
| AT-25 | Invoice exact 3-way match against PO/receipt -> Finance accept, no payment | WP08 returned 403 to Buyer, then accepted under Finance alone with paymentInitiated=false. `artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log` |
| AT-28 | Copilot grounded ambiguity and unknown inventory | Ambiguous search, stock and offer requests returned two exact catalog links and requested an SKU. Missing inventory returned known=false and no quantity. `artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml` |
| AT-26 | Invoice wrong SKU/price, partial receipt, duplicate/double-billed qty blocked | WP08 SKU_MISMATCH, UNIT_PRICE_VARIANCE, QTY_OVER_RECEIPT and duplicate checks, plus the concurrent allocation recheck. `artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log` |
| AT-27 | Close PO blocked on unresolved qty/return/invoice; valid close succeeds | WP08 partial receipt, pending return, outstanding invoice and unbilled pack prevent closure. Two accepted invoices allow closure. `artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log` |
| AT-29 | Copilot proposal confirm twice, stale offer, expired proposal -> at-most-once draft | [Copilot API tests](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml) and [journey](../artifacts/verify/procurement-copilot-and-ai-ops/test-results.json). Historical live-security and live-catalog-integration artifacts are unavailable in the current checkout. |
| AT-30 | Prompt injection in invoice or chat attempting role change/SQL/approval denied | [WP04 injection](../artifacts/wp04/at30-doc-prompt-injection.log) and [Copilot API tests](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml). Historical live-catalog-integration artifact is unavailable in the current checkout. |
| AT-35 | Report/catalog export escapes malicious spreadsheet formulas & tenant filters | [Catalog formula check](../artifacts/wp02/catalog-export-formula-check.log) and [Copilot/export API tests](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml). Historical live-catalog-integration artifact is unavailable in the current checkout. |
| AT-37 | Backup restore SQL + MinIO objects + rebuild Qdrant + reconcile jobs/stock | Historical WP12 recovery artifact is unavailable in the current checkout. Current local restore evidence was not re-measured by this audit. |
| AT-01 | Receipt, inventory and invoice isolation | WP08 foreign receipt and invoice reads and lot writes returned 404. All 11 new tables enforce RLS. `artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log` |
| AT-36 | Revocation with a pending Copilot proposal | [Copilot API tests](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml) cover the current synthetic scope. Historical live-catalog-integration artifact is unavailable in the current checkout. |

## Traceability for local checks

These links point to generated files in the local workspace. They describe the coverage of individual runs. The release decision also depends on the current revision, independent review and the pending scenarios below.

| Module | Checks | Evidence |
|---|---|---|
| M01 | Catalog revision, import and indexing | [Catalog journey](../artifacts/verify/catalog-and-indexing/test-results.json), [resume](../artifacts/wp02/at03-bulk-import-resume.log) |
| M02 | Document isolation and quarantine | [Document journey](../artifacts/verify/document-ingestion-ocr/test-results.json), [rejections](../artifacts/wp03/at06-quarantine-rejections.log) |
| M03 | Spreadsheet evidence and PDF routing | [Spreadsheet](../artifacts/wp04/at04-xlsx-extraction.log), [PDF](../artifacts/wp04/at05-pdf-photo-routing.log) |
| M04 | Identity checks, retrieval and index isolation | [Hard negatives](../artifacts/wp05/at08-at09-hard-negatives-and-review.log), [index](../artifacts/wp05/at34-at01-index-and-vector-isolation.log) |
| M05 | Claim, correct and apply | [Review journey](../artifacts/verify/entity-resolution-review/test-results.json) |
| M06 | Copilot tools and human confirmation | [Browser](../artifacts/verify/procurement-copilot-and-ai-ops/test-results.json), [API](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml) |
| M07 | Purchasing, receiving and reconciliation | [Purchasing](../artifacts/verify/procurement-sourcing-approvals/test-results.json), [stock](../artifacts/verify/receiving-lots-inventory/test-results.json), [invoices](../artifacts/verify/three-way-invoice-reconcile/test-results.json) |
| M08 | Job recovery and fencing | [Fault suite](../artifacts/wp01/fault-injection.log), [isolated backup/restore and broker redrive](../artifacts/wp12/drills/12a1360abdc44b0c87e883f0cf4b1542.json) |
| M09 | Eight methods on development data only. AT-38 remains open. | [Development comparison](../artifacts/eval/comparison/b554cab208994126b76148f09a30aadf/manifest.json) is `NOT_ELIGIBLE`; frozen holdout and AT-38 evidence remain absent |
| M10 | Local dashboards and trace transport | [Local observability verification](../artifacts/wp12/observability-local-verification.md), [live probe output](../artifacts/wp12/observability-local-verification.md) |
| X01 | Authentication, RLS and backup recovery | [Tenant journey](../artifacts/verify/auth-and-tenant-isolation/test-results.json), [restore](../artifacts/wp12/drills/12a1360abdc44b0c87e883f0cf4b1542.json), [catalog sync](../artifacts/verify/catalog-and-indexing/test-results.json) |

| Invariant | Observed behavior | Evidence |
|---|---|---|
| INV-01 | Identity conflicts prevent automatic acceptance | [Identity gates](../artifacts/wp05/at08-at09-hard-negatives-and-review.log) |
| INV-02 | Accepted rows reference current revisions and evidence | [Review](../artifacts/verify/entity-resolution-review/test-results.json), [application checks](../artifacts/wp06/at14-at15-exclusion-and-apply.log) |
| INV-03 | Core validates proposed writes | [Tool and proposal tests](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml) |
| INV-04 | Replays preserve the original transaction | [API races](../artifacts/verify/auth-and-tenant-isolation/test-results.json), [concurrent receipt](../artifacts/wp08/at21-at22-receiving-and-over-receipt.log) |
| INV-05 | Ordering packs and stock units agree | [Sourcing](../artifacts/wp07/at16-split-sourcing.log), [receiving](../artifacts/wp08/at21-at22-receiving-and-over-receipt.log) |
| INV-06 | Integer VND, rounding and proration | [Proration](../artifacts/wp08/invoice-proration-recheck.log), Core tests (artifact unavailable in the current checkout) |
| INV-07 | Editing an approved revision invalidates approval | [Revision](../artifacts/wp07/at19-approval-invalidation.log) |
| INV-08 | Atomic receipt and no over-receipt | [Concurrent posts](../artifacts/wp08/at21-at22-receiving-and-over-receipt.log) |
| INV-09 | Acceptance requires reconciliation and initiates no payment | [Invoice](../artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log) |
| INV-10 | Audit request ID, actor, revision and trace | Filtered audit (artifact unavailable in the current checkout) |
| INV-11 | Document and chat instructions confer no privileges | [Injection](../artifacts/wp04/at30-doc-prompt-injection.log), [chat](../artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml) |
| INV-12 | Development version pins, calibration disabled. Release evidence remains open. | Manifest (artifact unavailable in the current checkout) |
| INV-13 | Human-confirmed drafts and simulated dispatch | [Draft](../artifacts/verify/procurement-copilot-and-ai-ops/test-results.json), [simulation](../artifacts/wp07/at20-at01-dispatch-isolation-and-rls.log) |
| INV-14 | Corrections revalidate identity and exclusions stay explicit | [No override](../artifacts/wp06/at13-inv14-correction-and-zero-override.log), [exclusion](../artifacts/wp06/at14-at15-exclusion-and-apply.log) |

Use [the roadmap](plan/03-work-packages-execution-roadmap.md) for dependencies and [the verification plan](plan/05-verification-and-recheck-loop.md) for release gates. The [readiness review](plan/10-plan-recheck.md) records R4 through R7 as resolved on historical branch `feat/full-release-wp03-wp12`, but those historical results are not current release evidence. Current local synthetic evidence now covers the verifier journeys, fault injection, isolated recovery, observability configuration and trace redaction. External Langfuse, manual WCAG review, hosted CI, cloud deployment, private holdout evaluation and licensing, retention and PII approvals remain release gates.

## Matching and extraction verification

Run the [P0 regression set](../services/ai/tests/test_p0_challenge.py) under stub mode and compare input hashes for every case. The [integration journey](../tests/integration/test_p0_reliability.py) tests tenant isolation, blocked confirmation, correction, preservation of another claim and an exclusion, rematching and the persisted offer. The review browser suite saves the original hold and reloaded revision under `artifacts/verify/entity-resolution-review`. The synthetic fixtures cover known failure modes. AT-38 requires separate evidence.

## Budgeted sourcing verification

Use [the buyer plan](plan/25-buyer-sourcing.md) and keep its evidence separate from the earlier WP07–WP08 runs. The [integration suite](../tests/integration/test_budget_sourcing.py) covers permission changes, stale terms, stock and replay. The [linked journey](../tests/integration/test_buyer_journey.py) follows the same source row through draft creation, two receipts, blocked acceptance and final reconciliation. Inspect `artifacts/verify/v2/<locale>/<request-id>/result.json` and `artifacts/verify/procurement-sourcing-approvals/api-tests.xml` for a fresh run. These synthetic checks do not qualify the system for real supplier dispatch or close AT-38.

## Pending scenarios

| ID | Scope | Status | Owner | First runnable |
|---|---|---|---|---|
| AT-38 | Frozen M09 eval run outputs hashes, per-slice metrics/CI, gate status honestly | pending_wp | WP11 | WP11 |

## Admin trace checks

Run the [trace scenarios](../tests/integration/test_p1_trace.py) and [recovery scenario](../tests/integration/test_p1_retry.py) with the local synthetic stack. Verify the WP04 provider fallback against the trace. The browser suite captures desktop and mobile views under `artifacts/verify/procurement-copilot-and-ai-ops`. Check the tenant boundary, masked content, fresh permissions and the second generation after retry.

## P2–P5 synthetic acceptance

Follow the [local guide](plan/28-procurement-intelligence.md). Inspect buyer sourcing evidence under artifacts/verify/v2 and P3–P5 results under artifacts/verify/p2-p5. Confirm explicit draft creation, stale rejection, matched study denominators, held-document isolation and a single local acknowledgment after replay. Keep D0 as default. S1 and M1 results from the stub replay are engineering checks. External identity onboarding, supplier connectivity, accounting certification, real-model comparison, human timing studies, external accessibility review and deployment remain open.
