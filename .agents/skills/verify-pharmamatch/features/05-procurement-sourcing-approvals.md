# Procurement, Sourcing, Approvals & Simulated Dispatch (`wp07-procurement`)

## Scope
- `AT-15` (WP07 slice): `PURCHASE_LIST` document apply creates provenance-linked `purchase_requests` with zero-duplicate idempotent replay.
- `AT-16`: Offer compare flags expired/MOQ offers and commits split sourcing across multiple suppliers into supplier-grouped `DRAFT` POs.
- `AT-17`: Concurrent sourcing commits exceeding `requestedPacks` are serialized via UUID-ordered `FOR UPDATE` and excess is rejected (`409`).
- `AT-18`: PO submit writes immutable `po_revisions` + canonical `snapshot_hash`; strict SoD denies self-approval (`403`) and duplicate approver; `>= 20,000,000 VND` requires 2 distinct approvers.
- `AT-19`: Revising/editing an approved PO or an expired backing offer before dispatch invalidates prior approvals.
- `AT-20`: Simulated supplier dispatch (`SIMULATION - no real supplier contacted`, zero external supplier calls) reconciles `simulateTimeout: true` -> `DISPATCH_PENDING` -> retry -> single `SIM-PO-*` ref.
- `AT-01`: Cross-tenant PO/PR `404` isolation + `>= 52` PostgreSQL `FORCE ROW LEVEL SECURITY` tables (9 new WP07 tables; `approval_policies` from WP01) + `0` `BYPASSRLS`.

## Evidence
- `artifacts/wp07/at15-purchase-list-apply.log`
- `artifacts/wp07/at16-split-sourcing.log`
- `artifacts/wp07/at17-concurrent-allocation.log`
- `artifacts/wp07/at18-sod-and-two-step-approvals.log`
- `artifacts/wp07/at19-approval-invalidation.log`
- `artifacts/wp07/at20-at01-dispatch-isolation-and-rls.log`
- `artifacts/wp07/procurement-ui.png`
- `artifacts/verify/procurement-sourcing-approvals/{test-results.json,db-invariants.json,api-response.json,browser.json,before.png,after.png,approvals.png,mobile.png}`
