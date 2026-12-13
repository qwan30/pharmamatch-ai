# WP04 document extraction, OCR routing, and AI budget handoff

Open [the connected app](http://127.0.0.1:3180/login), sign in as `admin` or `buyer` with `PM_USER_PASSWORD` from `.env.wp01`, and select Hanoi.

## What landed in WP04

1. **Contracts and DocumentIR schema (`f853342`):** Added `contracts/schemas/document-ir.v1.json`, WP04 public/internal/AI endpoints across `contracts/openapi/{core,internal,ai}.yaml`, 2 event schemas (`document.extraction.completed.v1`, `document.extraction.failed.v1`), [ADR-0006](../adr/0006-document-extraction-and-budgets.md), and zero-drift generated clients.
2. **PostgreSQL migration 0004:** Added 7 `FORCE ROW LEVEL SECURITY` tables (`document_runs`, `document_artifacts`, `document_headers`, `extracted_rows`, immutable `row_revisions`, `ai_daily_budgets`, `ai_usage_events`), raising cumulative FORCE RLS tables to 37 with zero `BYPASSRLS`.
3. **Go Core extraction and AI budget services:** Implemented `GET /api/v1/documents/{documentId}/extracted`, `GET /api/v1/documents/{documentId}/pages/{pageNo}/image-url`, `GET /api/v1/ai/usage`, and internal fenced `extraction-result`, `artifacts/{artifactName}`, atomic `ai/budget/reserve`, and idempotent `ai/usage`. Closed WP03 advisory #1 by blocking `QUARANTINED` and unscanned `FAILED` documents from preview URLs. Clean scan commits now automatically enqueue `DOCUMENT_EXTRACT` on queue `extract`.
4. **Python AI extraction pipeline and `worker-extract`:** Implemented deterministic CSV/XLSX parsing (`openpyxl read_only=True, data_only=True`, repeated headers, Vietnamese integer VND parsing, formula non-execution), per-page native PDF vs OCR/image routing with EXIF orientation handling and sanitized PNG page previews, prompt-injection flagging (`promptInjectionFlags`), bounded `ModelGateway` (`<= 1` schema repair + `<= 1` fallback + atomic daily token budget enforcement), `POST /ai/v1/extract`, and non-root `worker-extract` container (`uid=65534`, zero DB/MinIO credentials).
5. **Connected 3-panel Extraction Workbench and AI Usage UI:** Upgraded `/documents/:id` to the 3-panel BuyOps extraction workbench (sanitized page preview + zoom + `bboxMilli` highlights, extracted rows table with integer VND formatting, prompt-injection alert banner, and linked evidence anchors) and added the `audit.read`-gated daily token budget panel to `/operations/jobs`.

## Reproduce local verification

```powershell
./scripts/wp01/dev.ps1 up migrate seed health
./scripts/wp01/dev.ps1 lint test test-contract recovery
./scripts/wp01/dev.ps1 test-integration test-security test-faults test-e2e
py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .
```

| Check | Local evidence |
|---|---|
| AT-04 messy XLSX repeated headers, VI money, blank qty, non-executed formulas | `artifacts/wp04/at04-xlsx-extraction.log` |
| AT-05 native, scanned, mixed PDF and photo routing + PNG previews | `artifacts/wp04/at05-pdf-photo-routing.log` |
| AT-30 document prompt-injection flagging and `NEEDS_REVIEW` routing | `artifacts/wp04/at30-doc-prompt-injection.log` |
| AT-33 provider faults (`<=1` repair/fallback), atomic budget cap, 37 FORCE RLS tables | `artifacts/wp04/at33-provider-fault-budget.log` |
| Connected 3-panel workbench, 0 axe violations, 37 FORCE RLS invariants | `artifacts/verify/document-ingestion-ocr/`, `artifacts/wp04/doc-extraction-ui.png` |
| Independent clean-context review (PASS) | `artifacts/wp04/independent-review.md` |

## Next stage (WP05)

WP05 builds pharmaceutical normalization, 4-branch hybrid retrieval (Exact SQL + Qdrant sparse/dense + fuzzy), RRF fusion, reranking, all 11 hard identity gates (`G01`..`G11`) with 100% Go/Python parity, and atomic Qdrant catalog index generation rebuild/promotion (`AT-07`..`AT-11`, `AT-34`).
