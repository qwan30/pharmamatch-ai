-- name: ClearCurrentDocumentRuns :exec
UPDATE document_runs SET is_current = false WHERE document_id = $1 AND is_current = true;

-- name: NextDocumentRunNo :one
SELECT COALESCE(MAX(run_no), 0)::int + 1 AS next_run_no FROM document_runs WHERE document_id = $1;

-- name: InsertDocumentRun :one
INSERT INTO document_runs(
 id, tenant_id, document_id, run_no, status, extraction_method, confidence_bps,
 parser_version, model_version, prompt_version, is_current,
 warnings, prompt_injection_flags, issues, evidence_anchors, completed_at
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, true, $11, $12, $13, $14, clock_timestamp()
) RETURNING id, document_id, run_no, status, extraction_method, confidence_bps,
 parser_version, model_version, prompt_version, is_current,
 warnings, prompt_injection_flags, issues, evidence_anchors, created_at, completed_at;

-- name: ListDocumentRuns :many
SELECT id, document_id, run_no, status, extraction_method, confidence_bps,
 parser_version, model_version, prompt_version, is_current,
 warnings, prompt_injection_flags, issues, evidence_anchors, created_at, completed_at
FROM document_runs
WHERE document_id = $1
ORDER BY run_no DESC;

-- name: UpsertDocumentPageExtracted :exec
INSERT INTO document_pages(
 tenant_id, document_id, page_no, routing, width_px, height_px, rotation_deg, checksum, artifact_key, text_quality_bps
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10
)
ON CONFLICT (tenant_id, document_id, page_no) DO UPDATE SET
 routing = EXCLUDED.routing,
 width_px = COALESCE(EXCLUDED.width_px, document_pages.width_px),
 height_px = COALESCE(EXCLUDED.height_px, document_pages.height_px),
 rotation_deg = EXCLUDED.rotation_deg,
 checksum = COALESCE(EXCLUDED.checksum, document_pages.checksum),
 artifact_key = COALESCE(EXCLUDED.artifact_key, document_pages.artifact_key),
 text_quality_bps = EXCLUDED.text_quality_bps;

-- name: ListDocumentPagesExtracted :many
SELECT id, document_id, page_no, routing, width_px, height_px, rotation_deg, checksum, artifact_key, text_quality_bps, created_at
FROM document_pages
WHERE document_id = $1
ORDER BY page_no ASC;

-- name: GetDocumentPageByNo :one
SELECT id, document_id, page_no, routing, width_px, height_px, rotation_deg, checksum, artifact_key, text_quality_bps, created_at
FROM document_pages
WHERE document_id = $1 AND page_no = $2;

-- name: InsertDocumentHeader :one
INSERT INTO document_headers(
 tenant_id, document_id, run_id, revision_no, document_type, supplier_name, reference_no,
 issue_date, valid_until, currency, net_total_vnd, tax_total_vnd, gross_total_vnd,
 evidence_ids, provenance, confidence_bps
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16
) RETURNING id, document_id, run_id, revision_no, document_type, supplier_name, reference_no,
 issue_date, valid_until, currency, net_total_vnd, tax_total_vnd, gross_total_vnd,
 evidence_ids, provenance, confidence_bps, created_at;

-- name: ListDocumentHeadersByRun :many
SELECT id, document_id, run_id, revision_no, document_type, supplier_name, reference_no,
 issue_date, valid_until, currency, net_total_vnd, tax_total_vnd, gross_total_vnd,
 evidence_ids, provenance, confidence_bps, created_at
FROM document_headers
WHERE run_id = $1
ORDER BY revision_no DESC;

-- name: InsertExtractedRow :one
INSERT INTO extracted_rows(tenant_id, document_id, run_id, source_row_key, ordinal, current_revision_no, disposition)
VALUES ($1, $2, $3, $4, $5, 1, $6)
RETURNING id, document_id, run_id, source_row_key, ordinal, current_revision_no, disposition, created_at, updated_at;

-- name: InsertRowRevision :one
INSERT INTO row_revisions(
 tenant_id, row_id, revision_no, raw_name, normalized_name, supplier_sku, barcode, brand,
 ingredients_raw, strength_raw, dosage_form, route, release_type, manufacturer, pack_raw,
 lot_number, expiry_date, qty_packs, order_unit, unit_price_vnd, price_basis, tax_bps,
 line_total_vnd, notes, provenance, confidence_bps, evidence_ids, warnings, issues, prompt_injection_flags
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26, $27, $28, $29, $30
) RETURNING id, row_id, revision_no;

-- name: ListExtractedRowsByRun :many
SELECT r.id, r.document_id, v.id AS row_revision_id, r.source_row_key, r.ordinal, r.current_revision_no,
 v.raw_name, v.normalized_name, v.supplier_sku, v.barcode, v.brand,
 v.ingredients_raw, v.strength_raw, v.dosage_form, v.route, v.release_type,
 v.manufacturer, v.pack_raw, v.lot_number, v.expiry_date, v.qty_packs,
 v.order_unit, v.unit_price_vnd, v.price_basis, v.tax_bps, v.line_total_vnd,
 v.notes, v.provenance, v.confidence_bps, v.evidence_ids, v.warnings,
 v.issues, v.prompt_injection_flags
FROM extracted_rows r
JOIN document_runs dr ON dr.tenant_id = r.tenant_id AND dr.id = r.run_id AND dr.document_id = r.document_id AND dr.is_current
JOIN row_revisions v ON v.tenant_id = r.tenant_id AND v.row_id = r.id AND v.revision_no = r.current_revision_no
WHERE r.run_id = $1
ORDER BY r.ordinal ASC;

-- name: UpsertDocumentArtifact :one
INSERT INTO document_artifacts(
 tenant_id, document_id, run_id, stage, artifact_kind, artifact_name, object_key, sha256, media_type, size_bytes, schema_version
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, '1.0'
)
ON CONFLICT (tenant_id, document_id, artifact_name) DO UPDATE SET
 sha256 = EXCLUDED.sha256,
 size_bytes = EXCLUDED.size_bytes,
 media_type = EXCLUDED.media_type,
 run_id = COALESCE(EXCLUDED.run_id, document_artifacts.run_id)
RETURNING id, document_id, object_key, artifact_name, artifact_kind, media_type, size_bytes, sha256;

-- name: GetDocumentArtifactByKey :one
SELECT id, document_id, object_key, artifact_name, artifact_kind, media_type, size_bytes, sha256
FROM document_artifacts
WHERE document_id = $1 AND object_key = $2;
