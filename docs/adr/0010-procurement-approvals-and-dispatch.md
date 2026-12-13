# ADR-0010: Procurement Sourcing, Separation-of-Duties Approvals, and Simulated Dispatch

Status: Accepted (WP07)

## Context
PharmaMatch AI M07 requires deterministic procurement from purchase requests (`PURCHASE_LIST` apply or manual creation) through same-SKU split sourcing, immutable Purchase Order (PO) revision snapshots, policy-driven separation-of-duties (SoD) approvals, and idempotent simulated supplier dispatch with zero real external supplier calls or payments.

## Decisions
1. **Row-Locked Sourcing Allocation (`AT-16`, `AT-17`):**
   - `POST /api/v1/purchase-requests/{requestId}/sourcing/commit` locks all referenced `purchase_request_lines` with `SELECT ... FOR UPDATE` in deterministic ascending UUID order inside `*db.TenantTx` before computing remaining `requested_packs - allocated_packs`.
   - Any concurrent allocation that would exceed `requested_packs` is rejected atomically with `409 ALLOCATION_EXCEEDED`.
   - Offer eligibility checks verify active supplier, active SKU revision, MOQ, offer validity window, and exact pack conversion; no cross-SKU substitution is allowed.
2. **Integer VND Server-Computed Totals & Immutable PO Snapshots (`INV-06`, `INV-07`, `AT-18`):**
   - Go Core computes all money fields using checked integer VND math (`subtotalVnd`, `discountVnd`, `netTotalVnd`, `taxVnd`, `shippingVnd`, `totalVnd`, half-up per-line tax rounding `taxBps / 10000`). Client totals are never trusted.
   - `POST /api/v1/purchase-orders/{poId}/submit` writes an immutable `po_revisions` snapshot with SHA-256 `snapshot_hash` over canonical header, lines, offer revision IDs, and computed VND totals, and freezes required `po_approval_steps` from the tenant's active `approval_policies` (default: 1 independent approver; `totalVnd >= 20,000,000` VND requires 2 distinct authorized approvers).
3. **Strict Separation of Duties & Re-Approval Invalidation (`INV-13`, `AT-18`, `AT-19`):**
   - No actor may approve a PO they created, submitted, or last materially edited (`403 SELF_APPROVAL_DENIED`), and the same approver cannot satisfy two distinct steps (`409 DUPLICATE_APPROVER`).
   - Every `approve` and `dispatch` call re-verifies live DB membership, `If-Match` version, `snapshotHash`, and current offer validity. Any material edit (`revise` -> `PATCH` -> `submit`) or expired offer invalidates prior approvals (`INVALIDATED`) and requires a new revision and fresh approvals (`422 OFFER_EXPIRED` / `409 APPROVAL_INVALIDATED`).
4. **Simulated Dispatch Reconciliation (`AT-20`):**
   - Only `SimulationSupplierAdapter` (`Dispatch`, `Lookup`, `Cancel`) is implemented; it never performs external network calls or payments and always produces synthetic references matching `SIM-PO-*` with persistent banner `SIMULATION - no real supplier contacted`.
   - Uncertain timeout (`simulateTimeout: true` in stub mode) persists `DISPATCH_PENDING` with a stable `simulation_key` (derived from `po_id` + `revision_id` + `Idempotency-Key` or dispatch key). Retrying `POST /api/v1/purchase-orders/{poId}/dispatch` reconciles via `Lookup(simulation_key)` to a single `SIM-PO-*` reference and transitions `DISPATCH_PENDING -> DISPATCHED` with zero duplicate dispatch records.

## Consequences
- All WP07 tables (`purchase_requests`, `purchase_request_lines`, `sourcing_plans`, `sourcing_allocations`, `purchase_orders`, `po_revisions`, `po_lines`, `po_approval_steps`, `dispatch_attempts`) enforce `FORCE ROW LEVEL SECURITY` with composite tenant FKs and `0` `BYPASSRLS` roles.
- `POST /api/v1/documents/{documentId}/apply` extends `DocumentApplyResult` with nullable `createdPurchaseRequestId` for `PURCHASE_LIST` documents (`AT-15` WP07 slice).
