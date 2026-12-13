# WP06 Handoff: HITL Review Center, Zero-Override Hard Gates, and Document Apply

Branch: `feat/full-release-wp03-wp12`
Contract freeze commit: `f03c1f9`
ADR: [0008-hitl-review-and-zero-override.md](../adr/0008-hitl-review-and-zero-override.md)

## Delivered Scope
- **Contracts (`contracts/openapi/core.yaml`, `contracts/events/`):**
  - 7 public endpoints: `GET /api/v1/review/tasks`, `GET /api/v1/review/tasks/{taskId}`, `POST /api/v1/review/tasks/{taskId}/{claim,release,correct,decide}`, `POST /api/v1/documents/{documentId}/apply`.
  - Frozen `ReviewTask.status` enum (`OPEN | IN_PROGRESS | RESOLVED_MATCH | RESOLVED_EXCLUDED | ESCALATED | SUPERSEDED`) and `ReviewDecisionAction` enum (`CONFIRM_MATCH | EXCLUDE_ROW | ESCALATE`) with zero hard-gate override (`INV-14`).
  - Event schemas: `review.task.decided.v1.json`, `document.applied.v1.json`.
- **Database & Go Core (`db/migrations/0006_review_center.sql`, `services/core/internal/review/`, `services/core/internal/matching/sql_gates.go`):**
  - 2 new `FORCE ROW LEVEL SECURITY` tables (`review_tasks`, append-only `review_actions` with `protect_review_actions()` trigger and `SELECT, INSERT`-only grants) plus composite provenance FKs `(tenant_id, source_document_id)` and `(tenant_id, source_row_id)` on `offer_revisions` -> **43 total FORCE RLS tables** (`0` `BYPASSRLS`).
  - Independent SQL `G01`..`G11` verification (`VerifyRowAgainstSKUFromSQL`) in both `RecordMatchResult` and `CONFIRM_MATCH`, rejecting any hard-gate conflict with `422 HARD_GATE_CONFLICT` (`INV-14`, closes WP05 advisory #2).
  - 15-minute claim leases with `If-Match` optimistic CAS (`409 CLAIM_CONFLICT`, `AT-12`), immutable `row_revision + 1` OCR correction + `MATCH_ROWS` rematch (`AT-13`), exclusion & all-excluded/unresolved apply guards (`422 ALL_ROWS_EXCLUDED`, `422 UNRESOLVED_REVIEW_TASKS`, `AT-14`), `SUPPLIER_QUOTE` apply to `supplier_offers`/`offer_revisions` with provenance and zero-duplicate idempotent replay (`AT-15`), and live DB membership revalidation inside `*db.TenantTx` (`AT-36`).
- **Web BuyOps Review Center (`apps/web/components/review/`, `apps/web/components/documents/`, `apps/web/app/api/master/[...path]/route.ts`):**
  - Connected `/review` queue and `/review/:taskId` 3-pane workspace gated on `review.read`/`review.decide`/`review.apply`, enforcing `INV-14` zero-override in UI, SSE live invalidation on `review.task.decided.v1` and `document.applied.v1`, `Apply document` modal on `READY` documents, and `CONFLICT` danger-red badge fix in `matches.tsx` (closes WP05 advisory #1).

## Measured Verification Evidence
- Stack: 13/13 healthy containers (`pmwp01`), `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`, migration version 6, 43 FORCE RLS tables, 0 `BYPASSRLS`.
- `lint`: 15 checks and 30 rejected violations PASS (Go AST, Python AST, RLS DDL, `gofmt`, `go vet`, `golangci-lint` 0 issues, `sqlc compile/diff`, `ruff`, `pyright` 0 errors, web `eslint`/`stylelint`/`web_token_guard`/`tsc`, `verification-types` incl. `scripts/review.ts`).
- `test`: Go `-race` all packages PASS, Python 33/33 PASS, Web Vitest 99/99 PASS, `scope.test.mjs` 1/1 PASS, `test_foundation` 5/5 PASS, `test_checkout` PASS.
- `test-contract`: 7/7 PASS, Go/TS generated clients compile cleanly, zero drift.
- `test-integration`: `foundation` PASS, `catalog` PASS, `test_wp04_extraction.py` 4/4 PASS, `test_wp05_matching.py` 5/5 PASS, `test_wp06_review.py` 4/4 PASS (`artifacts/wp06/at12..at36*.log`).
- `test-security`: PASS (`test_wp03_quarantine_and_isolation.py` 2/2).
- `test-faults`: PASS (`test_worker_kill_and_fencing.py` 3/3).
- `test-e2e` (`verify-pharmamatch`): all 4 enabled journeys PASS (`auth-and-tenant-isolation: wp01-foundation`, `catalog-and-indexing: wp05-index`, `document-ingestion-ocr: full`, `entity-resolution-review: wp06-review`), 0 axe-core WCAG 2.2 AA violations, 0 console errors.
- Independent Review: `artifacts/wp06/independent-review.md` -> **PASS** (0 blocking defects).

## Pending Scope
- `docs/release-checklist.md` retains 23 `pending_wp` rows covering WP07 through WP12 (including `AT-15` purchase list and invoice apply slices).
