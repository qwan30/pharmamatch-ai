# ADR-0011: Goods Receipt, Lot Inventory Ledger, and Three-Way Invoice Reconciliation

Status: Accepted (WP08)

## Context
PharmaMatch AI M07/WP08 requires atomic goods receiving against dispatched Purchase Orders, an append-only lot-level stock movement ledger with zero negative stock, governed quarantine release / returns / adjustments with separation of duties, exact three-way invoice reconciliation (`PO` vs `Goods Receipt` vs `Supplier Invoice`) with zero payment initiation, and strict PO closure checks.

## Decisions
1. **Atomic Goods Receipt & Over-Receipt Prevention (`INV-08`, `AT-21`, `AT-22`):**
   - `POST /api/v1/goods-receipts/{receiptId}/post` locks the parent PO, referenced `po_lines`, and target `stock_balances` in deterministic ascending UUID order inside `*db.TenantTx`.
   - Verifies PO state is `DISPATCHED` or `PARTIALLY_RECEIVED`, checks `If-Match` version, validates `posted_packs <= remaining_packs` (`409 OVER_RECEIPT` on concurrent race), computes exact `base_units = received_packs * base_units_per_order_pack` from the PO snapshot, upserts `inventory_lots` and `stock_balances`, appends immutable `stock_movements`, and transitions PO to `PARTIALLY_RECEIVED` or `RECEIVED`.
   - `POSTED` receipts and `stock_movements` are immutable (`BEFORE UPDATE OR DELETE OR TRUNCATE` triggers + `SELECT, INSERT`-only grants).
2. **Lot Availability, Quarantine Release, Returns & Adjustments (`AT-23`, `AT-24`):**
   - Authoritative inventory queries compute `availableBaseUnits` dynamically: lots with `disposition != 'AVAILABLE'` (`QUARANTINE`, `DAMAGED`, `EXPIRED`) or `expiry_date <= CURRENT_DATE` always have `availableBaseUnits = 0`.
   - `POST /api/v1/inventory/lots/{lotId}/disposition` governs release from `QUARANTINE` to `AVAILABLE` (blocked if expired) or transition to `DAMAGED` with transfer movements and audit.
   - `inventory_adjustments` (`COUNT_GAIN`, `COUNT_LOSS`, `DAMAGE`, `CORRECTION`) and `inventory_returns` require independent approval (SoD: requester cannot approve own request -> `403 SELF_APPROVAL_DENIED`), recheck live lot balance on approval (`409 NEGATIVE_STOCK_BLOCKED`), and append signed `stock_movements`.
3. **Three-Way Invoice Reconciliation & Zero-Payment Acceptance (`INV-09`, `AT-15`, `AT-25`, `AT-26`):**
   - `POST /api/v1/documents/{documentId}/apply` handles `SUPPLIER_INVOICE` documents, creating a draft `supplier_invoices` + `invoice_lines` record with provenance and zero-duplicate idempotent replay (`createdInvoiceId`).
   - `POST /api/v1/invoices/{invoiceId}/reconcile` detects duplicate `(supplier_id, normalized_invoice_no)` (`INVOICE_DUPLICATE`), `SUPPLIER_MISMATCH`, `SKU_MISMATCH`, `PACK_MISMATCH`, `NO_PO_LINK`, `NO_ELIGIBLE_RECEIPT`, `QTY_OVER_RECEIPT`, `QTY_OVER_PO`, `ALREADY_BILLED`, `UNIT_PRICE_VARIANCE`, `TAX_VARIANCE`, `TOTAL_VARIANCE`, `RETURN_PENDING`, `QUARANTINE_PENDING`.
   - Identity, quantity, and duplicate issues are non-waivable (`waivable = false`); `POST /api/v1/invoices/{invoiceId}/issues/{issueId}/resolve` rejects attempts to waive them with `422 ISSUE_NOT_WAIVABLE`.
   - `POST /api/v1/invoices/{invoiceId}/accept` locks allocations, re-verifies zero unresolved blocking issues and no double-billed quantity, commits `ACCEPTED` status (immutable), and NEVER initiates any payment (`paymentInitiated: false`).
4. **Strict PO Closure (`AT-27`):**
   - `POST /api/v1/purchase-orders/{poId}/close` requires PO status `RECEIVED`, zero pending/open receipts, zero pending/unapproved returns, and zero unaccepted/exception linked invoices (and at least one accepted invoice covering received eligible quantities, or explicit zero-invoice check); otherwise blocks with `422 PO_CLOSURE_BLOCKED` listing blocking reasons.

## Consequences
- All 11 new WP08 tables (`goods_receipts`, `receipt_lines`, `inventory_lots`, `stock_balances`, `stock_movements`, `inventory_adjustments`, `inventory_returns`, `supplier_invoices`, `invoice_lines`, `invoice_allocations`, `reconciliation_issues`) enforce `FORCE ROW LEVEL SECURITY` with composite tenant FKs (`63` total FORCE RLS tables, `0` `BYPASSRLS`).
- Stock ledger invariant `SUM(stock_movements.delta_base_units) = stock_balances.physical_base_units` holds at every commit.
