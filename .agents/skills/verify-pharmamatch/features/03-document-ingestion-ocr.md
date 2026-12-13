# Document ingestion and OCR

Use `pnpm verify document-ingestion-ocr --scope wp03-async` from the skill folder on a seeded local stack. Add `--locale en` for English. The default is Vietnamese.

The WP03 scope signs in through Keycloak, runs the AT-06 quarantine and AT-01 document/job/signed-URL/SSE isolation checks, uploads a clean synthetic PDF and a malicious active-JS PDF through `/documents` (upload-url, capability PUT, finalize, live SSE/status progression), verifies quarantine rejection UX and authorized preview, inspects durable job attempts and monotonic fence tokens on `/operations/jobs`, checks WCAG 2.2 AA accessibility and mobile layout, and validates PostgreSQL FORCE RLS and job/scan invariants. Inspect screenshots, browser checks, API responses, database invariants, and test results under `artifacts/verify/document-ingestion-ocr/` and `artifacts/wp03/`.

AT-04 spreadsheet extraction and AT-05 PDF/photo OCR routing remain pending until WP04. Normalization and matching remain pending until WP05. The full journey stays disabled.
