# WP04 Independent Adversarial Review

- **Date (UTC):** 2026-12-13
- **Reviewer:** `reviewer` (Independent Clean-Context Read-Only Verifier; zero edits to code, contracts, migrations, infra, or tests)
- **Branch / Base Head:** `feat/full-release-wp03-wp12` over `f853342` (WP04 working tree prior to WP04 closeout commit)
- **Verdict:** **PASS** (0 blocking defects; 2 non-blocking advisories for WP05+ / closeout)

---

## 1. Independent Executed Verification (`measured`)

Every command below was executed directly by `reviewer` against the live 12-container `pmwp01` stack and working tree:

| Check | Command | Observed Result |
|---|---|---|
| Plan, CI/CD & Original Inputs SHA-256 | `py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .` | `Overall: PASS (7/7 passed, 0 errors)` — 4/4 original user files byte-exact against `scripts/ci/original-inputs.sha256` (exit `0`) |
| Live 12-Service Stack Health | `./scripts/wp01/dev.ps1 health` | `12 services healthy. Core readiness tested: True` (exit `0`) |
| Full Static & Architecture Lint Gate | `./scripts/wp01/dev.ps1 lint` | `15 checks and 30 rejected violations` (`go_boundaries`, `py_ast_guard`, `rls_ddl_lint`, `gofmt`, `go vet`, `golangci-lint` 0 issues, `sqlc compile/diff`, `ruff check/format` 32 files, `pyright` 0 errors, `web_token_guard`, `tsc`, `web_index_guard`, verification `tsc`; exit `0`) |
| Contract & Generated Client Drift | `./scripts/wp01/dev.ps1 test-contract` | `Ran 5 tests -> OK`, `TestProblemEnvelope PASS`, Go & TS generated clients compile cleanly (exit `0`) |
| Live `worker-extract` UID & Env Isolation | `docker compose -p pmwp01 exec -T worker-extract id` & `env` filter | `uid=65534(nobody) gid=65534(nogroup)`, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`, zero `MINIO_*`/`DATABASE_*`/`POSTGRES_*`/`DB_PASS` env vars |
| Live PostgreSQL RLS & Role Audit | `psql` query on `pg_class` and `pg_roles` | `37` `FORCE ROW LEVEL SECURITY` tables; `pharmamatch_app` (`rolbypassrls=f, rolsuper=f`), `pharmamatch_login` (`rolbypassrls=f, rolsuper=f`) |

---

## 2. Adversarial Audit Findings by Control Area

### 2.1 PostgreSQL RLS & Migration (`db/migrations/0004_document_extraction.sql`) — PASS
- All 7 new WP04 tables (`document_runs`, `document_artifacts`, `document_headers`, `extracted_rows`, `row_revisions`, `ai_daily_budgets`, `ai_usage_events`) enforce `tenant_id uuid NOT NULL REFERENCES organizations(id)`, `UNIQUE(tenant_id, id)`, `ENABLE`/`FORCE ROW LEVEL SECURITY`, `tenant_boundary` policy on `pharmamatch_app` using `nullif(current_setting('app.current_tenant_id', true), '')::uuid`, composite FKs, and explicit integer `CHECK` constraints on all `*_vnd`, `qty_packs`, `confidence_bps`, `tax_bps`, and `*_tokens` columns.
- `row_revisions` is immutable via `BEFORE UPDATE OR DELETE OR TRUNCATE` trigger (`protect_row_revision()`) and `SELECT, INSERT`-only privileges; `document_headers` and `ai_usage_events` also grant `SELECT, INSERT` only.
- Live PostgreSQL confirms `37` `FORCE ROW LEVEL SECURITY` tables and `0` `BYPASSRLS` roles.

### 2.2 Go Core Fencing, WP03 Advisory #1, Artifacts & Atomic AI Budget — PASS
- **WP03 Advisory #1 closed:** `CanPreviewStatus` (`services/core/internal/documents/extraction.go:196-205`) is enforced in `getPreviewURL` (`documents.go:628`), `DownloadContent` (`documents.go:677`), and `getPageImageURL` (`extraction.go:485`), returning `409 DOCUMENT_NOT_PREVIEWABLE` for `UPLOADING`, `QUARANTINED`, `REJECTED`, `CANCELLED`, and unscanned `FAILED`.
- **Strict fencing (`INV-04`, H4):** `RecordExtractionResult` (`extraction.go:624-649`) and `UploadArtifact` (`extraction.go:546-556`) both acquire `LockJobWithClock` (`SELECT ... FOR UPDATE`, `lease_until > clock_timestamp()`) and call `jobs.ValidateActiveLease`, rejecting stale/expired callers with `409 STALE_FENCE` and zero writes. `ParseOptionalVnd` validates integer VND strings strictly (`^(0|[1-9][0-9]{0,18})$`), and `storage.ValidateObjectKey` blocks traversal/cross-tenant keys.
- **Atomic daily budget & idempotent usage (`AT-33`):** `services/core/internal/aiusage/aiusage.go` locks `ai_daily_budgets` via `LockDailyBudget` (`FOR UPDATE`), atomically checks `reserved + estimated <= daily_token_cap` returning `DAILY_TOKEN_BUDGET_EXCEEDED` on over-cap, and records `ai_usage_events` idempotently on `UNIQUE(tenant_id, call_id, attempt_no)`. `GET /api/v1/ai/usage` enforces `audit.read` (`Admin`/`Auditor` 200, `Buyer` 403).

### 2.3 Python AI Extraction Pipeline, Parsers, Budget Gateway & Worker — PASS
- **Spreadsheet safety (`AT-04`, `INV-11`):** `services/ai/pharmamatch/parsers/spreadsheet.py:403` opens workbooks with `load_workbook(io.BytesIO(data), read_only=True, data_only=True)`, never executing formulas, flagging formula cells, deduplicating repeated headers, parsing VI money into integer VND strings, and keeping blank quantities as `None` (never fabricated `0`).
- **PDF/Image routing (`AT-05`) & prompt-injection flags (`AT-30`):** Live evidence (`artifacts/wp04/at05-pdf-photo-routing.log`, `at30-doc-prompt-injection.log`) proves native PDF (`PDF_NATIVE_DOCLING`), scanned PDF (`PDF_OCR_PADDLE`), 2-page mixed PDF (`PDF_MIXED_ROUTED` `[PDF_NATIVE, PDF_OCR]`), and photo PNG (`IMAGE_OCR_PADDLE`) with sanitized PNG downloads (`no-store`) and adversarial prompt-injection CSV flagged (`INJECTION_IGNORE_INSTRUCTIONS`, `INJECTION_SQL_DIRECTIVE`) and routed to `NEEDS_REVIEW`.
- **Bounded fallback & stub honesty (`AT-33`, `INV-12`):** `services/ai/pharmamatch/providers/model_gateway.py` gates `simulate_fault` strictly on `MODEL_MODE == "stub"`, reserves budget via Go Core before provider invocation, settles usage idempotently, bounds to `<= 1` schema repair / `<= 1` fallback, and routes exhaustion cleanly to `NEEDS_REVIEW` / `EXTRACTION_INCOMPLETE`.
- **Worker fencing & credential isolation:** `services/ai/pharmamatch/workers/extract_worker.py` runs 20s `LeaseHeartbeater` for 90s leases, aborts immediately on `abort_event` (`409 STALE_FENCE`), and streams artifacts through Go Core internal endpoints with zero MinIO/DB credentials in the `worker-extract` container (`uid=65534`).

### 2.4 Web BFF & 3-Panel Extraction Workbench — PASS
- `apps/web/app/api/master/[...path]/route.ts` allowlists `documents/:id/extracted`, `documents/:id/pages/:revision/image-url`, and `ai/usage` as read-only (`POST`/`PATCH` blocked).
- `apps/web/components/documents/extracted.tsx` loads page PNGs exclusively via authorized BFF `/api/storage/download/{token}` (`private, no-store`, `nosniff`, `CSP: sandbox`), renders `bboxMilli` highlights, formats integer VND via `formatVnd`, displays `—` for null qty, and surfaces `promptInjectionFlags` danger alerts.
- `artifacts/verify/document-ingestion-ocr/` confirms `wp04-extraction` PASS, `0` axe-core WCAG 2.2 AA violations, `0` console errors, `restricted_tables: 37` (6/6 WP03 + 7/7 WP04 FORCE RLS, `0` BYPASSRLS), `clean_runs_count: 1`, `clean_extracted_rows_count: 2`, `clean_row_revisions_count: 2`, and `malicious_non_scan_jobs: 0`.

---

## 3. Non-Blocking Advisories (Tracked for WP05+ / Closeout)

1. **Checklist Closeout (`docs/release-checklist.md`):** Close WP04 scenarios (`AT-04`, `AT-05`, `AT-33`, plus document slice of `AT-30` while keeping Copilot chat slice of `AT-30` pending for WP09) and keep WP05–WP12 scenarios `pending_wp`.
2. **Untracked File Hygiene (`docs/spec-data-pipeline.md`):** Keep untracked `docs/spec-data-pipeline.md` unstaged when committing WP04.
