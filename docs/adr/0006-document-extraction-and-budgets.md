# ADR-0006 Document extraction, per-page OCR routing, and AI token budgets

Accepted for WP04 document processing and structured extraction.

Document parsing, OCR routing, and structured LLM fallback run in Python workers and produce untrusted `DocumentIR` proposals. Go Core owns authoritative persistence (`document_runs`, `document_headers`, `document_pages`, `extracted_rows`, `row_revisions`, `ai_usage_events`), daily tenant token budgets, and capability preview URLs.

## Decisions

1. **Deterministic-first routing:** Spreadsheets use `openpyxl(..., read_only=True, data_only=True)` and strict CSV parsing without executing formulas or macros. Native PDF pages with usable text layers route to native PDF extraction; scanned PDF pages, low-quality text pages, and rotated photos route per page to OCR with geometry aligned to original dimensions.
2. **Evidence-anchored DocumentIR (`contracts/schemas/document-ir.v1.json`):** Parsers assign deterministic `sourceRowKey` and `evidenceId` values referencing exact `(pageNo, bbox)` or `(sheetName, cellRef)` spans and original artifact SHA-256. Any non-null extracted value without valid evidence or with ambiguous Vietnamese locale punctuation (`95,000` vs `95.000đ`) flags a blocking issue (`EVIDENCE_MISSING`, `AMBIGUOUS_LOCALE`, `UNSUPPORTED_FORMULA`, `INVALID_QUANTITY`) rather than guessing values.
3. **Prompt-injection data isolation:** Embedded instructions in uploaded invoices, quotes, or spreadsheets are treated strictly as untrusted data, flagged in `promptInjectionFlags`, and never granted tool or role privileges (`INV-11`).
4. **Bounded fallback and PostgreSQL budget authority (`AT-33`):** Before any LLM extraction fallback call, Python reserves estimated tokens atomically via `POST /internal/v1/ai/budget/reserve` and settles actual usage via `POST /internal/v1/ai/usage`. Each chunk allows at most 1 schema repair and 1 provider fallback; if both fail or the tenant daily token cap is reached, the run marks `EXTRACTION_INCOMPLETE` and routes to `NEEDS_REVIEW` rather than fabricating fields or looping.
5. **Immutable runs and private page previews:** Each extraction run writes immutable `document_runs` and initial `row_revisions`. Rendered page preview PNGs are uploaded via fenced `PUT /internal/v1/documents/{documentId}/artifacts/{artifactName}` into private MinIO and served only through short-lived Go Core capability URLs (`GET /api/v1/documents/{documentId}/pages/{pageNo}/image-url`).

## Consequences

`MODEL_MODE=stub` remains the default in local CI and tests, exercising deterministic parsers, page routing, evidence anchors, and simulated `PROVIDER_429`/`SCHEMA_INVALID`/budget-exhausted paths without requiring external API keys. Unscanned `QUARANTINED` and `FAILED` documents remain blocked from preview URLs.
