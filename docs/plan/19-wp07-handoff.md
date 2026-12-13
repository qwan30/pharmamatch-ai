# WP07 Handoff: Procurement, Split Sourcing, Approvals, and Simulated Dispatch

Branch: `feat/full-release-wp03-wp12`
Contract freeze commit: `49fcb3f`
ADR: [0010-procurement-approvals-and-dispatch.md](../adr/0010-procurement-approvals-and-dispatch.md)

## Delivered Scope
- **Contracts (`contracts/openapi/core.yaml`, `contracts/events/`):**
  - 15 new WP07 public endpoints: Purchase Requests & Sourcing (`GET/POST /purchase-requests`, `GET /purchase-requests/{requestId}`, `POST /purchase-requests/{requestId}/sourcing/{preview,commit}`, `POST /purchase-requests/{requestId}/cancel`), Purchase Orders & Approvals (`GET/POST /purchase-orders`, `GET/PATCH /purchase-orders/{poId}`, `GET /purchase-orders/{poId}/revisions`, `POST /purchase-orders/{poId}/{submit,approve,reject,revise,dispatch,cancel}`, `GET /approvals`).
  - Extended `POST /api/v1/documents/{documentId}/apply` with `warehouseId`/`needByDate` input and `createdPurchaseRequestId` result for `PURCHASE_LIST` (`AT-15` WP07 slice).
  - Event schemas: `purchase_order.submitted.v1.json`, `purchase_order.approved.v1.json`, `purchase_order.dispatched.v1.json`.
- **Database & Go Core (`db/migrations/0007_procurement.sql`, `services/core/internal/procurement/`, `services/core/internal/platform/money/vnd.go`):**
  - 9 new `FORCE ROW LEVEL SECURITY` tables (`purchase_requests`, `purchase_request_lines`, `sourcing_plans`, `sourcing_allocations`, `purchase_orders`, immutable `po_revisions` + `po_lines` with `protect_po_revisions()` trigger and `SELECT, INSERT`-only grants, `po_approval_steps`, `dispatch_attempts` with `CHECK (simulation = true)`) -> **52 total FORCE RLS tables** (`0` `BYPASSRLS`).
  - Checked integer VND math (`LineBreakdown`, `CheckedAdd`, half-up per-line tax rounding, zero floats).
  - UUID-ordered `FOR UPDATE` row locking during sourcing commit (`409 ALLOCATION_EXCEEDED`, `AT-17`), deterministic offer eligibility & split PO generation (`AT-16`), immutable `po_revisions` + 64-hex `snapshotHash`, SoD self-approval (`403 SELF_APPROVAL_DENIED`) and 2 distinct approvers `>= 20,000,000` VND (`409 DUPLICATE_APPROVER`, `AT-18`), edit/expired-offer approval invalidation (`409 APPROVAL_INVALIDATED`, `AT-19`), and `SimulationSupplierAdapter` (`SIM-PO-*`, `simulation: true`, timeout reconciliation to a single synthetic ref, `AT-20`).
- **Web BuyOps Procurement UI (`apps/web/components/procurement/`, `apps/web/app/api/master/[...path]/route.ts`):**
  - Connected `/purchase-requests`, `/purchase-orders`, `/approvals` inside `<Shell>` with persistent `SIMULATION - no real supplier contacted` banner, server integer VND summaries, SoD guards, and SSE invalidation on `purchase_order.{submitted,approved,dispatched}.v1`.

## Measured Verification Evidence
- Stack: 13/13 healthy containers (`pmwp01`), `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`, migration version 7, 52 FORCE RLS tables, 0 `BYPASSRLS`.
- `lint`: 15 checks and 30 rejected violations PASS (incl. `scripts/procurement.ts` and zero floats in money/procurement).
- `test`: Go `-race` all packages PASS (incl. `internal/procurement`), Python 33/33 PASS, Web Vitest 101/101 PASS, `scope.test.mjs` 1/1 PASS, `test_foundation` 5/5 PASS, `test_checkout` PASS.
- `test-contract`: 8/8 PASS, Go/TS clients compile cleanly, zero drift.
- `test_wp07_procurement.py`: 6/6 PASS (`artifacts/wp07/at15..at20*.log`).
- `test-security`: PASS (`test_wp03_quarantine_and_isolation.py` 2/2).
- `test-faults`: PASS (`test_worker_kill_and_fencing.py` 3/3).
- `test-e2e` (`verify-pharmamatch`): `procurement-sourcing-approvals: wp07-procurement` PASS (`0` axe-core WCAG 2.2 AA violations, `0` console errors); all 5 enabled journeys PASS.
- Independent Review: `artifacts/wp07/independent-review.md` -> **PASS** (0 blocking defects).

## Pending Scope
- `docs/release-checklist.md` retains 17 `pending_wp` rows covering WP08 through WP12 (including `AT-15` invoice apply slice).
