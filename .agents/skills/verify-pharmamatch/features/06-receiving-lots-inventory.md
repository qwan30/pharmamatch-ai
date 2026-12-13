# Receiving, Lots & Inventory Ledger (`wp08-receiving`)

## Scope
- `AT-21` & `AT-22`: Partial goods receipts (`12 + 8 = 20` packs) update `inventory_lots`, `stock_balances`, and append-only `stock_movements`; concurrent over-receipt race blocked (`409`); double-post idempotent; `SUM(delta_base_units) = physical_base_units`.
- `AT-23` & `AT-24`: Expired/quarantined lots report `availableBaseUnits = 0`; releasing expired lot blocked; SoD denies self-approval (`403`) on adjustments/returns; negative stock blocked (`409`).
- `AT-01`: Cross-tenant `404` on receipts & inventory + `>= 63` PostgreSQL `FORCE ROW LEVEL SECURITY` tables + `0` `BYPASSRLS` + immutable `stock_movements` trigger.

## Evidence
- `artifacts/wp08/at21-at22-receiving-and-over-receipt.log`
- `artifacts/wp08/at23-at24-inventory-lots-and-sod.log`
- `artifacts/wp08/receiving-inventory-ui.png`
- `artifacts/verify/receiving-lots-inventory/{test-results.json,db-invariants.json,api-response.json,browser.json,before.png,after.png,mobile.png}`
