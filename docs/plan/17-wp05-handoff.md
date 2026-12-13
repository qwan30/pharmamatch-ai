# WP05 hybrid product matching, hard gates, and Qdrant index handoff

Open [the connected app](http://127.0.0.1:3180/login), sign in as `admin` or `buyer` with `PM_USER_PASSWORD` from `.env.wp01`, and select Hanoi.

## What landed in WP05

1. **Contracts and cross-language gate parity (`a5a0858`):** Added `contracts/identity-rules/gate-test-vectors.jsonl` (221 deterministic `G01`..`G11` vectors), WP05 OpenAPI 3.1 endpoints across `contracts/openapi/{core,internal,ai}.yaml`, 2 event schemas (`document.match.completed.v1`, `catalog.index.promoted.v1`), [ADR-0007](../adr/0007-hybrid-matching-and-identity-gates.md), and zero-drift generated clients.
2. **PostgreSQL migration 0005:** Added 4 `FORCE ROW LEVEL SECURITY` tables (`catalog_index_generations`, `match_runs`, `match_candidates`, `match_decisions`) raising cumulative FORCE RLS tables to 41 with zero `BYPASSRLS`, plus `catalog_index_single_active` partial unique index and `INV-02` SQL CHECK constraints on accepted decisions.
3. **Go Core matching and index governance:** Implemented `internal/matching/{gates,matching,index}.go` achieving 221/221 exact parity on `gate-test-vectors.jsonl` using `math/big.Rat` (zero floats), `GET /api/v1/documents/{documentId}/matches`, `POST /api/v1/documents/{documentId}/rematch`, `GET /api/v1/catalog/index/status`, `POST /api/v1/catalog/index/rebuild`, and internal fenced `match-result` (`422 MATCH_POLICY_MISMATCH` on policy disagreement, strict `CALIBRATED_AUTO_ENABLED=false` guard), `index-snapshot`, and atomic `generations/{generationId}/promote` (`AT-34`).
4. **Python AI 4-branch matching, Qdrant indexer, and `worker-match`:** Implemented `G01`..`G11` gates (221/221 parity + Hypothesis properties), Branch 1 exact verified identifier fast-path (`AT-07`, skipping semantic retrieval), Branches 2..4 Qdrant tenant-filtered sparse BM25 + dense + fuzzy retrieval with application-level RRF (`k=60`) and reranker, safe degradation on Qdrant outage (`AT-11`), versioned Qdrant generation indexing (`AT-34`, `AT-01`), `POST /ai/v1/match`, `POST /ai/v1/index/rebuild`, and non-root `worker-match` (`uid=65534`, zero DB/MinIO credentials).
5. **Connected UI:** Added `<MatchesPanel>` with `G01`..`G11` gate traces and `Rematch` on `/documents/:id`, `<CatalogIndexPanel>` with Admin `Rebuild index` on `/catalog`, and SSE subscriptions for `document.match.completed.v1` and `catalog.index.promoted.v1`.

## Reproduce local verification

```powershell
./scripts/wp01/dev.ps1 up migrate seed health
./scripts/wp01/dev.ps1 recovery lint test test-contract
./scripts/wp01/dev.ps1 test-integration test-security test-faults test-e2e
py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .
```

| Check | Local evidence |
|---|---|
| AT-01 Qdrant vector and `/matches` isolation + AT-34 atomic generation preservation | `artifacts/wp05/at34-at01-index-and-vector-isolation.log` |
| AT-07 exact verified identifier fast-path (0 semantic/embedding calls) | `artifacts/wp05/at07-exact-fast-path.log` |
| AT-08 hard negatives blocked + AT-09 ambiguous/unknown `NEEDS_REVIEW` | `artifacts/wp05/at08-at09-hard-negatives-and-review.log` |
| AT-10 Vietnamese typo/accent-loss retrieval with `CALIBRATED_AUTO_ENABLED=false` | `artifacts/wp05/at10-typo-and-policy-gate.log` |
| AT-11 archived SKU, Qdrant outage degradation, and `422 MATCH_POLICY_MISMATCH` | `artifacts/wp05/at11-stale-sku-qdrant-degradation.log` |
| Connected browser (`catalog-and-indexing: wp05-index`, `document-ingestion-ocr: full`, 0 axe) | `artifacts/verify/{catalog-and-indexing,document-ingestion-ocr}/`, `artifacts/wp05/{catalog-index-ui,doc-matches-ui}.png` |
| Independent clean-context review (PASS) | `artifacts/wp05/independent-review.md` |

## Next stage (WP06)

WP06 builds the human-in-the-loop review queue (`review_tasks`, `review_actions`), concurrent CAS/lease claims (`AT-12`), evidence-backed OCR corrections and rematch (`AT-13`), explicit row exclusion (`AT-14`), and quote-to-offer apply routing (`AT-15` quote slice, `AT-36` review revocation). Non-blocking WP05 review advisories to incorporate in WP06: map `"CONFLICT"` alongside `"FAIL"` to danger styling in `apps/web/components/documents/matches.tsx` and re-run `VerifyAllGates` directly against SQL `row_revisions` + `sku_revisions` on `CONFIRM_MATCH`.
