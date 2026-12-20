-- name: UpsertReviewTaskFromMatch :one
INSERT INTO review_tasks(
 tenant_id, document_id, row_id, row_revision_id, source_row_key, status, priority, reason_codes
) VALUES (
 $1, $2, $3, $4, $5, 'OPEN', $6, $7
)
ON CONFLICT (tenant_id, row_id) DO UPDATE SET
 row_revision_id = EXCLUDED.row_revision_id,
 source_row_key = EXCLUDED.source_row_key,
 status = 'OPEN',
 priority = EXCLUDED.priority,
 reason_codes = EXCLUDED.reason_codes,
 claimed_by = NULL,
 lease_until = NULL,
 selected_sku_id = NULL,
 selected_sku_revision_id = NULL,
 exclusion_code = NULL,
 resolution_reason = NULL,
 resolved_by = NULL,
 resolved_at = NULL,
 updated_at = clock_timestamp(),
 version = review_tasks.version + 1
RETURNING id, version, status;

-- name: ResolveReviewTaskByRowAutoMatch :exec
UPDATE review_tasks
SET status = 'RESOLVED_MATCH',
    row_revision_id = $1,
    selected_sku_id = $2,
    selected_sku_revision_id = $3,
    claimed_by = NULL,
    lease_until = NULL,
    exclusion_code = NULL,
    resolution_reason = 'AUTO_MATCHED',
    resolved_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE row_id = $4 AND status IN ('OPEN','IN_PROGRESS','ESCALATED');

-- name: ListReviewTasks :many
SELECT
 rt.id,
 rt.version,
 rt.document_id,
 d.filename AS document_filename,
 rt.row_id,
 rt.row_revision_id,
 rt.source_row_key,
 rt.status,
 rt.priority,
 rt.reason_codes,
 rt.claimed_by,
 m.display_name AS claimed_by_name,
 rt.lease_until,
 rt.selected_sku_id,
 rt.selected_sku_revision_id,
 rt.exclusion_code,
 rt.resolution_reason,
 rt.resolved_by,
 rt.resolved_at,
 rt.created_at,
 rt.updated_at
FROM review_tasks rt
JOIN documents d ON d.tenant_id = rt.tenant_id AND d.id = rt.document_id
JOIN row_revisions rr ON rr.tenant_id = rt.tenant_id AND rr.id = rt.row_revision_id
LEFT JOIN memberships m ON m.tenant_id = rt.tenant_id AND m.user_id = rt.claimed_by
WHERE (sqlc.arg(status_filter)::text = '' OR rt.status = sqlc.arg(status_filter)::text)
  AND (sqlc.arg(document_id_filter)::text = '' OR rt.document_id = sqlc.arg(document_id_filter)::uuid)
  AND (sqlc.arg(assigned_to_user_id)::text = '' OR (rt.claimed_by = sqlc.arg(assigned_to_user_id)::uuid AND rt.lease_until > clock_timestamp()))
  AND (sqlc.arg(query_text)::text = '' OR rt.source_row_key ILIKE '%' || sqlc.arg(query_text)::text || '%' OR d.filename ILIKE '%' || sqlc.arg(query_text)::text || '%' OR COALESCE(rr.raw_name, '') ILIKE '%' || sqlc.arg(query_text)::text || '%')
  AND rt.id > sqlc.arg(after_id)::uuid
ORDER BY rt.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: GetReviewTaskByID :one
SELECT
 rt.id,
 rt.version,
 rt.document_id,
 d.filename AS document_filename,
 rt.row_id,
 rt.row_revision_id,
 rt.source_row_key,
 rt.status,
 rt.priority,
 rt.reason_codes,
 rt.claimed_by,
 m.display_name AS claimed_by_name,
 rt.lease_until,
 rt.selected_sku_id,
 rt.selected_sku_revision_id,
 rt.exclusion_code,
 rt.resolution_reason,
 rt.resolved_by,
 rt.resolved_at,
 rt.created_at,
 rt.updated_at
FROM review_tasks rt
JOIN documents d ON d.tenant_id = rt.tenant_id AND d.id = rt.document_id
LEFT JOIN memberships m ON m.tenant_id = rt.tenant_id AND m.user_id = rt.claimed_by
WHERE rt.id = $1;

-- name: LockReviewTaskWithClock :one
SELECT
 id, version, document_id, row_id, row_revision_id, source_row_key, status, priority, reason_codes,
 claimed_by, lease_until, selected_sku_id, selected_sku_revision_id, exclusion_code,
 resolution_reason, resolved_by, resolved_at, created_at, updated_at,
 clock_timestamp()::timestamptz AS db_now,
 (lease_until IS NOT NULL AND lease_until > clock_timestamp()) AS lease_active
FROM review_tasks
WHERE id = $1
FOR UPDATE;

-- name: ClaimReviewTask :one
UPDATE review_tasks
SET status = 'IN_PROGRESS',
    claimed_by = $1,
    lease_until = clock_timestamp() + ($2::int * interval '1 minute'),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $3
RETURNING id, version;

-- name: ReleaseReviewTask :one
UPDATE review_tasks
SET status = 'OPEN',
    claimed_by = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $1
RETURNING id, version;

-- name: UpdateReviewTaskRowRevision :one
UPDATE review_tasks
SET row_revision_id = $1,
    reason_codes = (SELECT rr.issues FROM row_revisions rr WHERE rr.id = $1 AND rr.tenant_id = review_tasks.tenant_id AND rr.row_id = review_tasks.row_id),
    updated_at = clock_timestamp(),
    version = review_tasks.version + 1
WHERE review_tasks.id = $2
RETURNING review_tasks.id, review_tasks.version;

-- name: DecideReviewTask :one
UPDATE review_tasks
SET status = $1,
    selected_sku_id = $2,
    selected_sku_revision_id = $3,
    exclusion_code = $4,
    resolution_reason = $5,
    resolved_by = $6,
    resolved_at = CASE WHEN $1 IN ('RESOLVED_MATCH','RESOLVED_EXCLUDED') THEN clock_timestamp() ELSE NULL END,
    claimed_by = CASE WHEN $1 IN ('RESOLVED_MATCH','RESOLVED_EXCLUDED') THEN NULL ELSE claimed_by END,
    lease_until = CASE WHEN $1 IN ('RESOLVED_MATCH','RESOLVED_EXCLUDED') THEN NULL ELSE lease_until END,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $7
RETURNING id, version;

-- name: InsertReviewAction :one
INSERT INTO review_actions(
 tenant_id, task_id, actor_id, action_type, row_revision_id, selected_sku_id, reason, metadata
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8
)
RETURNING id, task_id, actor_id, action_type, row_revision_id, selected_sku_id, reason, metadata, created_at;

-- name: ListReviewActionsByTask :many
SELECT id, task_id, actor_id, action_type, row_revision_id, selected_sku_id, reason, metadata, created_at
FROM review_actions
WHERE task_id = $1
ORDER BY created_at ASC, id ASC;

-- name: GetExtractedRowByID :one
SELECT
 er.id,
 er.document_id,
 er.run_id,
 er.source_row_key,
 er.ordinal,
 er.current_revision_no,
 er.disposition,
 rr.id AS row_revision_id,
 rr.revision_no,
 rr.raw_name,
 rr.normalized_name,
 rr.supplier_sku,
 rr.barcode,
 rr.brand,
 rr.ingredients_raw,
 rr.strength_raw,
 rr.dosage_form,
 rr.route,
 rr.release_type,
 rr.manufacturer,
 rr.pack_raw,
 rr.lot_number,
 rr.expiry_date,
 rr.qty_packs,
 rr.order_unit,
 rr.unit_price_vnd,
 rr.price_basis,
 rr.tax_bps,
 rr.line_total_vnd,
 rr.notes,
 rr.provenance,
 rr.confidence_bps,
 rr.evidence_ids,
 rr.warnings,
 rr.issues,
 rr.prompt_injection_flags,
 rr.created_at
FROM extracted_rows er
JOIN row_revisions rr ON rr.tenant_id = er.tenant_id AND rr.row_id = er.id AND rr.revision_no = er.current_revision_no
WHERE er.id = $1;

-- name: ListRowRevisionsByRowID :many
SELECT
 er.id,
 er.source_row_key,
 er.ordinal,
 er.disposition,
 rr.id AS row_revision_id,
 rr.revision_no,
 rr.raw_name,
 rr.normalized_name,
 rr.supplier_sku,
 rr.barcode,
 rr.brand,
 rr.ingredients_raw,
 rr.strength_raw,
 rr.dosage_form,
 rr.route,
 rr.release_type,
 rr.manufacturer,
 rr.pack_raw,
 rr.lot_number,
 rr.expiry_date,
 rr.qty_packs,
 rr.order_unit,
 rr.unit_price_vnd,
 rr.price_basis,
 rr.tax_bps,
 rr.line_total_vnd,
 rr.notes,
 rr.provenance,
 rr.confidence_bps,
 rr.evidence_ids,
 rr.warnings,
 rr.issues,
 rr.prompt_injection_flags,
 rr.created_at
FROM extracted_rows er
JOIN row_revisions rr ON rr.tenant_id = er.tenant_id AND rr.row_id = er.id
WHERE er.id = $1
ORDER BY rr.revision_no ASC;

-- name: AdvanceExtractedRowRevision :exec
UPDATE extracted_rows
SET current_revision_no = $1,
    updated_at = clock_timestamp()
WHERE id = $2;

-- name: CountUnresolvedReviewTasksForDocument :one
SELECT COUNT(*)::bigint
FROM review_tasks
WHERE document_id = $1
  AND status IN ('OPEN','IN_PROGRESS','ESCALATED');

-- name: UpdateMatchDecisionFromReview :exec
UPDATE match_decisions
SET decision = $1,
    decision_reason = $2,
    selected_sku_id = $3,
    selected_sku_revision_id = $4,
    row_revision_id = $5
WHERE row_id = $6 AND is_current = true;

-- name: GetCurrentSkuForGateEval :one
SELECT
 p.id AS sku_id,
 p.sku_code,
 p.status,
 p.current_revision_id AS sku_revision_id,
 r.revision_no,
 r.brand,
 r.generic_name,
 r.dosage_form,
 r.route,
 r.release_type,
 COALESCE(m.code, '') AS manufacturer_code,
 r.order_unit,
 r.base_unit,
 r.base_units_per_order_pack,
 r.active AS revision_active,
 r.identity_signature
FROM product_skus p
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
LEFT JOIN manufacturers m ON m.tenant_id = r.tenant_id AND m.id = r.manufacturer_id
WHERE p.id = $1;

-- name: CountVerifiedIdentifierConflict :one
SELECT (
 (SELECT COUNT(*) FROM product_identifiers pi
  JOIN product_skus p ON p.tenant_id = pi.tenant_id AND p.id = pi.sku_id
  WHERE upper(trim(pi.value)) = upper(trim(sqlc.arg(id_value)::text))
    AND pi.verified = true AND pi.revoked_at IS NULL
    AND p.status = 'ACTIVE' AND pi.sku_id <> sqlc.arg(sku_id)::uuid)
 +
 (SELECT COUNT(*) FROM supplier_sku_mappings sm
  JOIN product_skus p ON p.tenant_id = sm.tenant_id AND p.id = sm.sku_id
  WHERE upper(trim(sm.supplier_sku_code)) = upper(trim(sqlc.arg(id_value)::text))
    AND sm.status = 'VERIFIED'
    AND p.status = 'ACTIVE' AND sm.sku_id <> sqlc.arg(sku_id)::uuid)
)::bigint;

-- name: ListCurrentDocumentRowsForApply :many
SELECT
 er.id AS row_id,
 er.source_row_key,
 er.ordinal,
 er.disposition,
 rr.id AS row_revision_id,
 rr.raw_name,
 rr.barcode,
 rr.brand,
 rr.ingredients_raw,
 rr.strength_raw,
 rr.dosage_form,
 rr.route,
 rr.release_type,
 rr.manufacturer,
 rr.pack_raw,
 rr.supplier_sku,
 rr.qty_packs,
 rr.order_unit,
 rr.unit_price_vnd,
 rr.price_basis,
 rr.line_total_vnd,
 rr.evidence_ids,
 rr.issues,
 rr.prompt_injection_flags,
 rr.tax_bps,
 md.decision,
 md.selected_sku_id,
 md.selected_sku_revision_id,
 COALESCE(p.status, '')::text AS sku_status,
 COALESCE(p.sku_code, '')::text AS sku_code,
 COALESCE(p.current_revision_id::text, '')::text AS current_sku_revision_id,
 COALESCE(sr.active, false)::boolean AS revision_active,
 COALESCE(sr.order_unit, '')::text AS sku_order_unit,
 COALESCE(sr.base_units_per_order_pack, 0)::bigint AS base_units_per_order_pack
FROM extracted_rows er
JOIN document_runs dr ON dr.tenant_id = er.tenant_id AND dr.id = er.run_id AND dr.is_current = true
JOIN row_revisions rr ON rr.tenant_id = er.tenant_id AND rr.row_id = er.id AND rr.revision_no = er.current_revision_no
LEFT JOIN match_decisions md ON md.tenant_id = er.tenant_id AND md.row_id = er.id AND md.row_revision_id = rr.id AND md.is_current = true
LEFT JOIN product_skus p ON p.tenant_id = er.tenant_id AND p.id = md.selected_sku_id
LEFT JOIN sku_revisions sr ON sr.tenant_id = p.tenant_id AND sr.sku_id = p.id AND sr.id = p.current_revision_id
WHERE er.document_id = $1
ORDER BY er.ordinal ASC;

-- name: FindSupplierOfferByKey :one
SELECT id, sku_id, status, version, current_revision_id
FROM supplier_offers
WHERE supplier_id = $1 AND upper(offer_key) = upper($2)
FOR UPDATE;

-- name: AddOfferRevisionWithProvenance :exec
INSERT INTO offer_revisions(
 id, tenant_id, offer_id, revision_no, sku_id, sku_revision_id, order_unit, base_units_per_order_pack,
 price_vnd_per_order_pack, tax_bps, discount_vnd, shipping_vnd, moq, available_qty_snapshot,
 valid_from, valid_to, lead_days, source, created_by, source_document_id, source_row_id, confirmed_tax_bps
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8,
 $9, $10, $11, $12, $13, $14,
 $15, $16, $17, $18, $19, $20, $21, $22
);

-- name: ListOfferIDsAppliedFromDocument :many
SELECT DISTINCT offer_id
FROM offer_revisions
WHERE source_document_id = $1
ORDER BY offer_id ASC;

-- name: GetSupplierLeadDays :one
SELECT id, status, lead_days
FROM suppliers
WHERE id = $1;
