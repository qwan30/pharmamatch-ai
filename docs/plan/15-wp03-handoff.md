# WP03 durable jobs, outbox, quarantine, and SSE handoff

Open [the connected app](http://127.0.0.1:3180/login), sign in as `admin` or `buyer` with `PM_USER_PASSWORD` from `.env.wp01`, and select Hanoi.

## What landed in WP03

1. **Contracts and events:** Frozen OpenAPI 3.1 endpoints across `contracts/openapi/{core,internal,ai}.yaml`, 4 metadata-only event schemas (`document.upload.finalized.v1`, `document.scan.passed.v1`, `document.scan.rejected.v1`, `job.dead_lettered.v1`), and zero-drift Go, Python, and TypeScript clients (`dcaf3da`).
2. **PostgreSQL migration 0003:** Added 6 `FORCE ROW LEVEL SECURITY` tables (`documents`, `document_pages`, `file_scan_results`, `jobs`, `job_attempts`, `outbox_events`) bringing the database to 30 restricted tables with zero `BYPASSRLS` and narrow `SECURITY DEFINER` discovery helpers (`pm_due_tenants`, `pm_job_tenant`, `pm_document_tenant`) granted only to `pharmamatch_login`.
3. **Go Core and dispatcher:** Added `internal/{storage,jobs,outbox,documents,events}` and `cmd/dispatcher` (`/dispatcher` alongside `/api`). Capability upload/download endpoints keep `minio:9000` private while enforcing the 25 MiB cap and server SHA-256. Internal job transitions lock rows `FOR UPDATE` and enforce strict `lease_until > clock_timestamp()`, returning `409 STALE_FENCE` with zero writes on stale or expired leases even before reconciliation. Formalized in `formal/tla/JobOutboxLeaseFencing.tla` and [ADR-0003](../adr/0003-durable-jobs-and-outbox.md).
4. **Python AI, Celery worker, and sandbox scanner:** Added `POST /ai/v1/jobs/dispatch`, `POST /ai/v1/scan`, Celery worker (`worker-scan` on dedicated `noeviction` Redis `broker`), 20s lease heartbeater with immediate abort on `409 STALE_FENCE`, and credential-free, network-disabled `sandbox_scanner.py` rejecting EICAR, spoofed MIME, zip/member bombs, macros, external links, XML bombs, active/encrypted/malformed PDFs, and pixel bombs before any parser or model job can be created.
5. **Connected web UI and SSE:** Added `/documents`, `/documents/:id`, `/operations/jobs`, `/operations/jobs/:id`, same-origin BFF storage streaming proxies (`/api/storage/{upload,download}/[token]`), and tenant-scoped `/api/events` SSE proxy with `Cache-Control: private, no-store`.

## Reproduce local verification

```powershell
./scripts/wp01/dev.ps1 up migrate seed health
./scripts/wp01/dev.ps1 lint test test-contract test-integration recovery
./scripts/wp01/dev.ps1 test-security test-faults test-e2e
py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .
```

| Check | Local evidence |
|---|---|
| AT-01 documents, capability URLs, jobs, SSE, 30 FORCE RLS tables | `artifacts/wp03/at01-documents-isolation.log` |
| AT-06 4 clean uploads + 13 malicious fixtures rejected with 0 downstream jobs | `artifacts/wp03/at06-quarantine-rejections.log` |
| AT-31 worker SIGKILL pre-commit recovery + post-commit duplicate dispatch | `artifacts/wp03/at31-worker-kill-recovery.log` |
| AT-32 pre-reconciler expired lease 409 STALE_FENCE + broker FLUSHDB redrive | `artifacts/wp03/at32-broker-loss-stale-fence.log` |
| Connected browser, accessibility (0 axe violations), and SQL invariants | `artifacts/verify/document-ingestion-ocr/`, `artifacts/wp03/jobs-ui-after.png` |
| Independent clean-context review (PASS) | `artifacts/wp03/independent-review.md` |

## Next stage (WP04)

WP04 builds document parsing, OCR routing (Docling + PaddleOCR), structured extraction (`DocumentIR` + `EvidenceRef`), `document_runs`, `ai_usage_events`, and the 3-panel Document Detail preview UI on top of WP03's `QUEUED` state. Non-blocking advisory from WP03 review: also block `QUARANTINED` and unscanned `FAILED` documents in `getPreviewURL`/`DownloadContent` during WP04.
