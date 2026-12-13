# Three-Way Invoice Reconciliation & PO Closure (`wp08-invoicing`)

## Scope
- `AT-15` (closeout): `SUPPLIER_INVOICE` document apply creates provenance-linked `supplier_invoices` with zero-duplicate idempotent replay (`createdInvoiceId`).
- `AT-25` & `AT-26`: Exact 3-way match reconciles to `READY_FOR_ACCEPTANCE` -> `ACCEPTED` (`paymentInitiated: false`); over-billing/SKU/duplicate issues flagged non-waivable (`422 ISSUE_NOT_WAIVABLE`).
- `AT-27`: `POST /api/v1/purchase-orders/{poId}/close` blocked until fully received & reconciled, then transitions to `CLOSED`.
- `AT-01`: Cross-tenant `404` on invoices + `>= 63` PostgreSQL `FORCE ROW LEVEL SECURITY` tables (11/11 WP08) + `0` `BYPASSRLS`.

## Evidence
- `artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log`
- `artifacts/wp08/invoicing-ui.png`
- `artifacts/verify/three-way-invoice-reconcile/{test-results.json,db-invariants.json,api-response.json,browser.json,before.png,after.png,mobile.png}`
