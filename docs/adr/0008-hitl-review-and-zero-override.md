# ADR-0008 Human-in-the-loop review center and zero-override gate enforcement

Accepted for WP06 human-in-the-loop review, evidence-backed row corrections, and document apply routing.

Unresolved or conflicting extracted rows enter persistent PostgreSQL `review_tasks` rather than holding open HTTP connections or sleeping workers. Every reviewer action is recorded in append-only `review_actions` and `audit_events` inside one `*db.TenantTx` transaction.

## Decisions

1. **Advisory claim leases and optimistic CAS (`AT-12`):** Reviewers acquire a 15-minute lease via `POST /api/v1/review/tasks/{taskId}/claim` with `If-Match` and `Idempotency-Key`. Concurrent claims by another reviewer while the lease is active or with a stale version return `409 CLAIM_CONFLICT`, and every attempt is audited.
2. **Zero-override hard gate enforcement (`INV-14`):** `POST /api/v1/review/tasks/{taskId}/decide` exposes only `{CONFIRM_MATCH, EXCLUDE_ROW, ESCALATE}` with no force-override flag. On `CONFIRM_MATCH`, Go Core loads the authoritative current SQL `row_revisions` and `sku_revisions`, re-evaluates all 11 deterministic gates (`G01`..`G11`), and returns `422 HARD_GATE_CONFLICT` with zero mutations if any gate is `CONFLICT` or `UNKNOWN`.
3. **Immutable extraction corrections and rematch (`AT-13`):** When OCR or extraction misreads a field (such as strength `650 mg` instead of `500 mg`), reviewers call `POST /api/v1/review/tasks/{taskId}/correct` with source `evidenceIds` and `reason`. Go Core appends an immutable `row_revisions` row (`revision_no + 1`) without altering the original file and optionally enqueues a `MATCH_ROWS` rematch job.
4. **Explicit exclusions and guarded document apply (`AT-14`, `AT-15`):** Reviewers may exclude non-product or unresolvable rows via `EXCLUDE_ROW` with an explicit reason code. `POST /api/v1/documents/{documentId}/apply` blocks if any review task remains unresolved (`422 UNRESOLVED_REVIEW_TASKS`) or if all rows are excluded (`422 ALL_ROWS_EXCLUDED`). For `SUPPLIER_QUOTE`, apply atomically creates or updates `supplier_offers` and `offer_revisions` with `(document_id, row_id)` provenance and zero-duplicate idempotent replay, transitioning the document to `APPLIED`.
5. **Immediate revocation enforcement (`AT-36`):** Every review mutation revalidates live tenant membership and permissions inside `*db.TenantTx`; revoking a reviewer immediately denies open-task mutations with `403`.

## Consequences

Human review remains auditable, concurrency-safe, and incapable of bypassing pharmaceutical identity gates by clicking override. Downstream apply hooks for `PURCHASE_LIST` (WP07) and `SUPPLIER_INVOICE` (WP08) share the same guarded router.
