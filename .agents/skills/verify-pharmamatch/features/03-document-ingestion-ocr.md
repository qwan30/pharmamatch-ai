# Document ingestion and OCR

Use `pnpm verify document-ingestion-ocr --scope wp04-extraction` from the skill folder on a seeded local stack. Add `--locale en` for English. The default is Vietnamese.

The WP04 scope signs in through Keycloak, runs the AT-06 quarantine, AT-01 isolation, AT-04 messy XLSX extraction, AT-05 native/scanned/mixed PDF and rotated photo routing, AT-30 document prompt-injection flagging, and AT-33 bounded provider fault/daily budget checks, uploads a clean synthetic quote PDF and a malicious active-JS PDF through `/documents`, verifies the 3-panel extraction workbench (`/documents/:id` extracted rows, evidence anchors, authorized page preview, quarantine rejection UX), inspects `/operations/jobs` and AI usage visibility, checks WCAG 2.2 AA accessibility and mobile layout, and validates PostgreSQL FORCE RLS across WP03 and WP04 tables. Inspect evidence under `artifacts/verify/document-ingestion-ocr/`, `artifacts/wp03/`, and `artifacts/wp04/`.

Normalization and entity matching remain pending until WP05. The full journey stays disabled.
