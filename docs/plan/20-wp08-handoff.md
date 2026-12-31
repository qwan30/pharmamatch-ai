# WP08 Handoff: Receiving, Lots, Stock Ledger, and Three-Way Invoice Reconciliation


> Evidence note: Missing historical run artifacts are marked explicitly below. Historical measurements are not re-certified by the current audit.

Branch: `feat/full-release-wp03-wp12`
Contract freeze commit: `0abcc2f` (working tree adds pagination & test updates past `4465bbd`)
ADR: [0011-receiving-inventory-and-reconciliation.md](../adr/0011-receiving-inventory-and-reconciliation.md)

## Delivered Scope
- **Contracts (`contracts/openapi/core.yaml`, `contracts/events/`):**
  - 24 WP08 public endpoints covering Goods Receipts (`/purchase-orders/{poId}/receipts`, `/receipts`, `/receipts/{receiptId}`, `/receipts/{receiptId}/post`, `/cancel`), Inventory & Lots (`/inventory/stock`, `/inventory/lots`, `/inventory/lots/{lotId}/release`, `/inventory/movements`, `/inventory/adjustments`, `/inventory/returns`, approve/reject endpoints), Three-Way Invoices (`/invoices`, `/invoices/{invoiceId}`, `/invoices/{invoiceId}/reconcile`, `/invoices/{invoiceId}/issues/{issueId}/resolve`, `/invoices/{invoiceId}/accept`, `/invoices/{invoiceId}/reject`), and `POST /purchase-orders/{poId}/close`.
  - Extended `POST /api/v1/documents/{documentId}/apply` with `SUPPLIER_INVOICE` draft creation and idempotent replay (`AT-15` closeout).
- **Database, TLA+, & Go Core (`db/migrations/0008_receiving_inventory_invoicing.sql`, `formal/tla/ProcurementStockLedger.tla`, `services/core/internal/{receiving,inventory,invoicing}/`):**
  - 11 new `FORCE ROW LEVEL SECURITY` tables (`goods_receipts`, `inventory_lots`, `receipt_lines`, `stock_balances`, append-only `stock_movements` guarded by `protect_stock_movements()`, `inventory_adjustments`, `inventory_returns`, `supplier_invoices`, `invoice_lines`, `invoice_allocations`, `reconciliation_issues`), `CHECK (physical_base_units >= 0)`, `CHECK (payment_initiated = false)`, and `protect_posted_receipts()`.
  - Atomic partial receipts (`12 + 8 = 20` packs), concurrent over-receipt protection (`200` / `409`), FEFO/quarantine/expired lot gates, SoD adjustment/return approvals, three-way reconciliation with non-waivable hard blockers (`QTY_OVER_RECEIPT`, `SKU_MISMATCH`, `UNIT_PRICE_VARIANCE`), 128-bit integer shipping/discount proration with largest-remainder tie-breaking, and PO closure blockers.
- **Web BuyOps Fulfillment UI (`apps/web/components/fulfillment/`, `apps/web/tests/fulfillment-ui.test.ts`):**
  - Connected `/receiving`, `/receipts`, `/inventory`, `/invoices`, PO close, and `SUPPLIER_INVOICE` apply routes through `/api/master` with `If-Match` preconditions and SSE invalidation.

## Measured Verification Evidence
- Stack: 13/13 healthy (`pmwp01`), schema 13, 70 `FORCE ROW LEVEL SECURITY` tables, `0` `BYPASSRLS`.
- `lint` & `test` (same-rev-quality.log (artifact unavailable in the current checkout)): `go test -race` PASS (`internal/receiving`, `internal/inventory`, `internal/invoicing`), Web Vitest `19 passed (105 tests)` including `fulfillment-ui.test.ts` (`2/2`), `test-contract` `12/12` OK.
- `test_wp08_receiving_inventory_invoicing.py` (same-rev-integration.log (artifact unavailable in the current checkout)): `4 passed in 50.66s` (`AT-21`, `AT-22`, `AT-23`, `AT-24`, `AT-15` invoice apply, `AT-25`, `AT-26`, `AT-27`, `AT-01`, single-VND remainder recheck); logs in [at21-at22](../../artifacts/wp08/at21-at22-receiving-and-over-receipt.log), [at23-at24](../../artifacts/wp08/at23-at24-inventory-lots-and-sod.log), [at15-at25-at26-at27-at01](../../artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log), and [invoice-proration-recheck.log](../../artifacts/wp08/invoice-proration-recheck.log).
- TLA+ (tlc-stock-ledger.log (artifact unavailable in the current checkout)): TLC checked `4855` states (`1366` distinct, depth `7`, `0` errors).
- `verify-pharmamatch` ([receiving-lots-inventory](../../artifacts/verify/receiving-lots-inventory/test-results.json), [three-way-invoice-reconcile](../../artifacts/verify/three-way-invoice-reconcile/test-results.json)): both `status: "passed"`, `0` axe-core violations, `0` console errors.
- Independent review artifact is unavailable in the current checkout, so no current PASS claim is made. See [OPEN_BLOCKERS.md](../../artifacts/productionization/OPEN_BLOCKERS.md).

## Pending Scope
- `AT-38` (WP11 external held-out evaluation) remains `pending_wp` across release checklists.
