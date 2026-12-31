-- name: NextCatalogIndexGenerationNo :one
SELECT COALESCE(MAX(generation_no), 0)::int + 1 AS next_gen_no FROM catalog_index_generations;

-- name: InsertCatalogIndexGeneration :one
INSERT INTO catalog_index_generations(
 id, tenant_id, generation_no, collection_name, status, expected_count, indexed_count,
 embedding_model, sparse_model, reranker_model
) VALUES (
 $1, $2, $3, $4, 'BUILDING', $5, 0, $6, $7, $8
) RETURNING id, generation_no, collection_name, status, expected_count, indexed_count, checksum,
 embedding_model, sparse_model, reranker_model, failure_reason, activated_at, created_at, updated_at, version;

-- name: GetActiveCatalogIndexGeneration :one
SELECT id, generation_no, collection_name, status, expected_count, indexed_count, checksum,
 embedding_model, sparse_model, reranker_model, failure_reason, activated_at, created_at, updated_at, version
FROM catalog_index_generations
WHERE status = 'ACTIVE'
ORDER BY generation_no DESC
LIMIT 1;

-- name: GetLatestCatalogIndexGeneration :one
SELECT id, generation_no, collection_name, status, expected_count, indexed_count, checksum,
 embedding_model, sparse_model, reranker_model, failure_reason, activated_at, created_at, updated_at, version
FROM catalog_index_generations
ORDER BY generation_no DESC
LIMIT 1;

-- name: LockCatalogIndexGeneration :one
SELECT id, generation_no, collection_name, status, expected_count, indexed_count, checksum,
 embedding_model, sparse_model, reranker_model, failure_reason, activated_at, created_at, updated_at, version
FROM catalog_index_generations
WHERE id = $1 FOR UPDATE;

-- name: SupersedeActiveCatalogIndexGenerations :exec
UPDATE catalog_index_generations
SET status = 'SUPERSEDED', updated_at = now(), version = version + 1
WHERE status = 'ACTIVE' AND id <> $1;

-- name: ActivateCatalogIndexGeneration :one
UPDATE catalog_index_generations
SET status = 'ACTIVE',
    expected_count = $1,
    indexed_count = $2,
    checksum = $3,
    embedding_model = $4,
    sparse_model = $5,
    reranker_model = $6,
    collection_name = $7,
    failure_reason = NULL,
    activated_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $8
RETURNING id, generation_no, collection_name, status, expected_count, indexed_count, checksum, activated_at, version;

-- name: FailCatalogIndexGeneration :one
UPDATE catalog_index_generations
SET status = 'FAILED',
    expected_count = $1,
    indexed_count = $2,
    checksum = $3,
    failure_reason = $4,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $5
RETURNING id, generation_no, collection_name, status, failure_reason, version;

-- name: CountCatalogSkusByStatus :one
SELECT
 COUNT(*) FILTER (WHERE status = 'ACTIVE')::bigint AS active_count,
 COUNT(*) FILTER (WHERE status = 'ARCHIVED')::bigint AS archived_count
FROM product_skus;

-- name: CatalogSnapshotSummary :one
SELECT
 COUNT(*) FILTER (WHERE p.status = 'ACTIVE')::bigint AS active_count,
 COUNT(*) FILTER (WHERE p.status = 'ARCHIVED')::bigint AS archived_count,
 encode(sha256(convert_to(COALESCE(string_agg(
     p.id::text || ':' || p.current_revision_id::text || ':' || r.identity_signature || E'\n',
     '' ORDER BY p.id) FILTER (WHERE p.status = 'ACTIVE'), ''), 'UTF8')), 'hex')::text AS checksum
FROM product_skus p
LEFT JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id;

-- name: ListCatalogSnapshotSkus :many
SELECT
 p.id AS sku_id,
 p.current_revision_id AS sku_revision_id,
 r.revision_no AS sku_revision_no,
 p.sku_code,
 r.brand,
 r.generic_name,
 r.dosage_form,
 r.route,
 r.release_type,
 COALESCE(m.code, '') AS manufacturer_code,
 r.order_unit,
 r.base_unit,
 r.base_units_per_order_pack,
 p.status,
 r.identity_signature
FROM product_skus p
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
LEFT JOIN manufacturers m ON m.tenant_id = r.tenant_id AND m.id = r.manufacturer_id
WHERE p.id > sqlc.arg(after_id)::uuid AND p.status IN ('ACTIVE','ARCHIVED')
ORDER BY p.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: ListSkuComponentsForRevisions :many
WITH labels AS (
 SELECT i.tenant_id, i.id, upper(btrim(regexp_replace(normalize(label, NFKC), '[[:space:]]+', ' ', 'g'))) AS label
 FROM ingredients i
 CROSS JOIN LATERAL unnest(ARRAY[i.code, i.canonical_name] || i.aliases) AS l(label)
 WHERE btrim(label) <> ''
), unique_labels AS (
 SELECT tenant_id, label, min(id::text)::uuid AS ingredient_id
 FROM labels
 GROUP BY tenant_id, label
 HAVING count(DISTINCT id) = 1
), by_ingredient AS (
 SELECT tenant_id, ingredient_id, array_agg(label ORDER BY label) AS names
 FROM unique_labels
 GROUP BY tenant_id, ingredient_id
)
SELECT
 c.revision_id,
 i.code AS ingredient_code,
 c.amount::text AS amount,
 c.unit,
 c.denominator_amount::text AS denominator_amount,
 c.denominator_unit,
 COALESCE(n.names, '{}'::text[])::text[] AS ingredient_names
FROM sku_components c
JOIN ingredients i ON i.tenant_id = c.tenant_id AND i.id = c.ingredient_id
LEFT JOIN by_ingredient n ON n.tenant_id = c.tenant_id AND n.ingredient_id = c.ingredient_id
WHERE c.revision_id = ANY(sqlc.arg(revision_ids)::uuid[])
ORDER BY c.revision_id, c.ordinal ASC;

-- name: ListVerifiedIdentifiersForSkus :many
SELECT sku_id, value FROM product_identifiers
WHERE sku_id = ANY(sqlc.arg(sku_ids)::uuid[])
  AND verified = true
  AND revoked_at IS NULL
UNION
SELECT sm.sku_id, sm.supplier_sku_code AS value
FROM supplier_sku_mappings sm
JOIN product_skus p ON p.tenant_id = sm.tenant_id AND p.id = sm.sku_id
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
WHERE sm.sku_id = ANY(sqlc.arg(sku_ids)::uuid[])
  AND sm.status = 'VERIFIED'
  AND p.status = 'ACTIVE'
  AND p.current_revision_id = sm.sku_revision_id
  AND r.identity_signature = sm.identity_signature
ORDER BY sku_id, value;

-- name: ListVerifiedAliasesForSkus :many
SELECT sku_id, raw_alias, normalized_alias FROM product_aliases
WHERE sku_id = ANY(sqlc.arg(sku_ids)::uuid[])
  AND status = 'VERIFIED'
ORDER BY sku_id, raw_alias;

-- name: GetSkuRevisionForGateCheck :one
SELECT
 p.id AS sku_id,
 r.id AS sku_revision_id,
 r.revision_no,
 p.sku_code,
 r.brand,
 r.dosage_form,
 r.route,
 r.release_type,
 COALESCE(m.code, '') AS manufacturer_code,
 r.order_unit,
 r.base_unit,
 r.base_units_per_order_pack,
 p.status,
 r.active AS revision_active,
 (p.current_revision_id = r.id)::boolean AS is_current_revision
FROM product_skus p
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.sku_id = p.id
LEFT JOIN manufacturers m ON m.tenant_id = r.tenant_id AND m.id = r.manufacturer_id
WHERE p.id = $1 AND r.id = $2;

-- name: ClearCurrentMatchRuns :exec
UPDATE match_runs SET is_current = false WHERE document_id = $1 AND is_current = true;

-- name: ClearCurrentMatchDecisionsForDocument :exec
UPDATE match_decisions
SET is_current = false
WHERE row_id IN (SELECT id FROM extracted_rows WHERE document_id = $1) AND is_current = true;

-- name: InsertMatchRun :one
INSERT INTO match_runs(
 id, tenant_id, document_id, document_run_id, job_id, policy_version, index_generation,
 model_version, calibrated_auto_enabled, retrieval_degraded, status, is_current,
 total_rows, auto_matched_count, needs_review_count, unmatched_count,
 rejected_conflict_count, manual_matched_count, excluded_count, completed_at
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'COMPLETED', true,
 $11, $12, $13, $14, $15, $16, $17, clock_timestamp()
) RETURNING id, document_id, document_run_id, policy_version, index_generation, calibrated_auto_enabled,
 retrieval_degraded, total_rows, auto_matched_count, needs_review_count, unmatched_count,
 rejected_conflict_count, manual_matched_count, excluded_count, created_at, completed_at;

-- name: InsertMatchCandidate :exec
INSERT INTO match_candidates(
 tenant_id, match_run_id, row_id, row_revision_id, sku_id, sku_revision_id,
 sku_code, sku_revision_no, brand, exact_match, bm25_rank, dense_rank, fuzzy_rank,
 rrf_score_bps, reranker_score_bps, calibrated_p_bps, gates, eligible_for_auto,
 rejection_reasons, rank_ordinal
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20
);

-- name: InsertMatchDecision :exec
INSERT INTO match_decisions(
 tenant_id, match_run_id, row_id, row_revision_id, source_row_key, decision,
 decision_reason, selected_sku_id, selected_sku_revision_id, calibrated_p_bps,
 used_exact_fast_path, used_semantic_retrieval, reason_codes, policy_version, is_current
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, true
);

-- name: UpdateExtractedRowDisposition :exec
UPDATE extracted_rows
SET disposition = $1, updated_at = now()
WHERE id = $2;

-- name: GetCurrentMatchRun :one
SELECT id, document_id, document_run_id, policy_version, index_generation, calibrated_auto_enabled,
 retrieval_degraded, total_rows, auto_matched_count, needs_review_count, unmatched_count,
 rejected_conflict_count, manual_matched_count, excluded_count, created_at, completed_at
FROM match_runs
WHERE document_id = $1 AND is_current = true
ORDER BY created_at DESC
LIMIT 1;

-- name: ListMatchDecisionsByRun :many
SELECT id, row_id, row_revision_id, source_row_key, decision, decision_reason,
 selected_sku_id, selected_sku_revision_id, calibrated_p_bps, used_exact_fast_path,
 used_semantic_retrieval, reason_codes
FROM match_decisions
WHERE match_run_id = $1
ORDER BY created_at ASC, id ASC;

-- name: ListMatchCandidatesByRun :many
SELECT id, row_id, row_revision_id, sku_id, sku_revision_id, sku_code, sku_revision_no,
 brand, exact_match, bm25_rank, dense_rank, fuzzy_rank, rrf_score_bps, reranker_score_bps,
 calibrated_p_bps, gates, eligible_for_auto, rejection_reasons, rank_ordinal
FROM match_candidates
WHERE match_run_id = $1
ORDER BY row_id, rank_ordinal ASC;

-- name: LockMatchReviewTasks :many
SELECT rt.row_revision_id AS task_revision_id, md.row_id, md.row_revision_id, md.decision, md.decision_reason,
 md.selected_sku_id, md.selected_sku_revision_id, md.reason_codes,
 (rt.claimed_by IS NOT NULL AND rt.lease_until IS NOT NULL AND rt.lease_until > clock_timestamp())::boolean AS lease_active
FROM review_tasks rt
JOIN match_decisions md ON md.tenant_id = rt.tenant_id AND md.row_id = rt.row_id
 AND md.is_current
WHERE rt.document_id = $1
ORDER BY rt.id
FOR UPDATE OF rt, md;

-- name: CurrentMatchInputRun :one
SELECT dr.id FROM document_runs dr
WHERE dr.document_id = sqlc.arg(document_id)::uuid AND dr.is_current AND dr.status = 'QUEUED_FOR_MATCH'
 AND NOT EXISTS (
    SELECT 1 FROM jobs j
    WHERE j.tenant_id = dr.tenant_id AND j.run_id = dr.id AND j.entity_id = dr.document_id
      AND j.stage = 'MATCH_ROWS' AND j.generation > sqlc.arg(generation)::int
 );
