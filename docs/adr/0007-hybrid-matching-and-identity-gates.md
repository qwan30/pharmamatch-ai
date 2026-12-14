# ADR-0007 Hybrid product matching, hard identity gates, and Qdrant index generations

Accepted for WP05 pharmaceutical entity resolution and catalog vector indexing.

Matching resolves each extracted document row to an exact commercial SKU within the active tenant. Clinical equivalence and unverified semantic similarity are never grounds for automatic acceptance.

## Decisions

1. **Eleven deterministic hard identity gates (`G01`..`G11`):** Both Go (`services/core/internal/platform/identity`) and Python (`services/ai/pharmamatch/matching`) evaluate the exact same 11 gates (`G01` Identifier, `G02` Brand, `G03` Components, `G04` Strength & Denominator, `G05` Form, `G06` Route, `G07` Release, `G08` Manufacturer, `G09` Pack, `G10` Catalog Validity, `G11` Evidence) and verify 100% cross-language parity against `contracts/identity-rules/gate-test-vectors.jsonl` (>= 200 deterministic vectors). `UNKNOWN` is never wildcard equality.
2. **Exact verified fast path (`AT-07`):** When a row carries a uniquely verified active supplier mapping or verified SKU identifier and passes all gates with zero observed contradictions, matching selects `AUTO_MATCHED` (`reason: VERIFIED_IDENTIFIER`, `calibratedPBps: null`) without requiring dense embedding or cross-encoder calls.
3. **Four-branch hybrid retrieval and RRF (`k=60`):** Non-exact rows retrieve candidates from Exact SQL, Qdrant tenant-filtered sparse BM25, Qdrant tenant-filtered dense vectors, and fuzzy name/alias similarity, fused in application code with `sum(1 / (60 + rank_i))` and deterministic SKU ID tie-breaking. `CALIBRATED_AUTO_ENABLED=false` stays locked until M09 held-out statistical gates pass (`AT-10`).
4. **Go Core authoritative gate verification:** Python submits scored candidates and proposed decisions via fenced `POST /internal/v1/documents/{documentId}/match-result`. Go Core locks the job with strict `lease_until > clock_timestamp()`, rehydrates current SQL `sku_revisions`, re-evaluates `G01`..`G11`, fails closed with `422 MATCH_POLICY_MISMATCH` on policy disagreement, and blocks `AUTO_MATCHED` whenever any gate fails or calibrated auto-accept is disabled.
5. **Atomic Qdrant generation rebuild and safe degradation (`AT-11`, `AT-34`):** Rebuilds index a tenant-scoped snapshot into a new Qdrant collection generation and call fenced `POST /internal/v1/catalog/index/generations/{generationId}/promote`. Count or checksum mismatches preserve the previous active generation and fail the candidate. Qdrant outages or stale indexes degrade semantic queries to `NEEDS_REVIEW` while keeping the exact verified SQL path operational.

## Consequences

Hard negatives (such as `500 mg` vs `650 mg`, tablet vs capsule, IR vs XR, box 10 vs box 100, or archived SKUs) are blocked at both Python and Go boundaries. Tenant isolation holds across PostgreSQL RLS and Qdrant payload filters (`tenant_id`).

Match workers resolve supplier codes within the document's supplier and verify barcodes against current catalog records. When both identifiers resolve, they must agree. Go endorses the decision again against the current row and SKU revision. Ingredient codes and strengths come from document evidence or uniquely defined catalog synonyms for explicitly observed names. Contradictory values block acceptance.

The worker queries the active physical collection from Go and retrieves dense and sparse branches in a single Qdrant Query API batch. Application RRF retains independent branch ranks and the `k=60` convention. Candidate hydration is limited to 50 per row. SQL fuzzy candidates retain up to 10 slots so stale vector hits cannot consume the shortlist. Vector hits must match the hydrated SKU revision.

SQL fuzzy retrieval searches current active brand and generic names through tenant-scoped trigram indexes. It also searches verified tenant aliases and aliases for the document's supplier, grouping aliases by SKU before truncation. Each source contributes up to 60 candidates to the final ranking, which returns at most 30 per row.
Brand and generic searches order by indexed distance before truncation, so tied records at the source cutoff can vary. The final ranking breaks ties by SKU ID.

`bm25-vi-en-v2-qdrant-idf` uses the versioned `tokenize_for_bm25` normalization for Vietnamese accents and attached measurement units. The first 32 bits of SHA-256 identify sparse dimensions. Indexing weights terms with BM25 using `k1=1.5`, `b=0.75`, and the active generation's mean token length. Query weights are binary before Qdrant applies its IDF modifier. Legacy v1 projections serve dense results in degraded mode until rebuilt.

Index writes use a physical collection per generation and lease fence. The dispatcher repairs aliases from PostgreSQL and retains the active and two previous successful collections. It prunes abandoned fences and retired collections within the owning tenant's generation history.
