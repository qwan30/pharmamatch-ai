# Entity Resolution & Human-in-the-Loop Review Center (`wp06-review`)

## Scope
- `AT-12`: Two reviewers concurrent claim/edit CAS & 15-minute lease conflict (`409 CLAIM_CONFLICT`), release & handoff.
- `AT-13`: Mistaken OCR strength correction (`650 mg -> 500 mg`) creates immutable `row_revision + 1`, triggers rematch, preserves original revision, and confirms match.
- `INV-14`: Zero-override hard gate enforcement (`422 HARD_GATE_CONFLICT` on `CONFIRM_MATCH` when any `G01`–`G11` gate is `CONFLICT` or `UNKNOWN`).
- `AT-14`: Explicit `EXCLUDE_ROW` succeeds; all-excluded document apply blocked (`422 ALL_ROWS_EXCLUDED`); unresolved review tasks block apply (`422 UNRESOLVED_REVIEW_TASKS`).
- `AT-15`: `SUPPLIER_QUOTE` apply creates/updates provenance-linked `supplier_offers` & `offer_revisions` with integer VND and zero-duplicate idempotent replay.
- `AT-36`: Revoked reviewer immediately denied (`403`) on open claimed review task.
- `AT-01`: Cross-tenant review task isolation (`404` indistinguishable from unknown UUID) + `43` PostgreSQL `FORCE ROW LEVEL SECURITY` tables + append-only `review_actions` immutability trigger.

## Evidence
- `artifacts/wp06/at12-claim-cas-and-rls.log`
- `artifacts/wp06/at13-inv14-correction-and-zero-override.log`
- `artifacts/wp06/at14-at15-exclusion-and-apply.log`
- `artifacts/wp06/at36-revoked-reviewer-denial.log`
- `artifacts/wp06/review-center-ui.png`
- `artifacts/verify/entity-resolution-review/{test-results.json,db-invariants.json,api-response.json,browser.json,before.png,after.png,mobile.png}`
