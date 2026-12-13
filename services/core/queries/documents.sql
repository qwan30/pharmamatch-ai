-- name: InsertDocument :one
INSERT INTO documents(
 id, tenant_id, supplier_id, uploaded_by, filename, declared_type, content_type,
 size_bytes, client_sha256, object_key, status
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'UPLOADING'
) RETURNING id, version, filename, declared_type, content_type, detected_mime,
 size_bytes, uploaded_size_bytes, client_sha256, sha256, object_key, status,
 supplier_id, duplicate_of_id, uploaded_by, page_count, rejection_reason,
 created_at, updated_at;

-- name: GetDocumentForUpdate :one
SELECT id, version, filename, declared_type, content_type, detected_mime,
 size_bytes, uploaded_size_bytes, client_sha256, sha256, object_key, status,
 supplier_id, duplicate_of_id, uploaded_by, page_count, rejection_reason,
 created_at, updated_at
FROM documents WHERE id = $1 FOR UPDATE;

-- name: GetDocument :one
SELECT id, version, filename, declared_type, content_type, detected_mime,
 size_bytes, uploaded_size_bytes, client_sha256, sha256, object_key, status,
 supplier_id, duplicate_of_id, uploaded_by, page_count, rejection_reason,
 created_at, updated_at
FROM documents WHERE id = $1;

-- name: RecordDocumentUpload :one
UPDATE documents
SET uploaded_size_bytes = $1, sha256 = $2, updated_at = now()
WHERE id = $3 AND status = 'UPLOADING'
RETURNING id, object_key, uploaded_size_bytes, sha256, content_type, updated_at;

-- name: FindDuplicateDocument :one
SELECT id FROM documents
WHERE id <> $1
  AND sha256 = $2
  AND declared_type = $3
  AND supplier_id IS NOT DISTINCT FROM $4
  AND status NOT IN ('UPLOADING', 'REJECTED', 'CANCELLED')
ORDER BY created_at ASC
LIMIT 1;

-- name: CountActiveDocuments :one
SELECT count(*) FROM documents
WHERE status IN ('QUARANTINED', 'PROCESSING');

-- name: FinalizeDocumentRow :one
UPDATE documents
SET status = 'QUARANTINED',
    sha256 = $1,
    uploaded_size_bytes = $2,
    duplicate_of_id = $3,
    rejection_reason = NULL,
    updated_at = now(),
    version = version + 1
WHERE id = $4 AND version = $5 AND status = 'UPLOADING'
RETURNING id, version, filename, declared_type, content_type, detected_mime,
 size_bytes, uploaded_size_bytes, client_sha256, sha256, object_key, status,
 supplier_id, duplicate_of_id, uploaded_by, page_count, rejection_reason,
 created_at, updated_at;

-- name: UpdateDocumentStatus :one
UPDATE documents
SET status = $1,
    detected_mime = COALESCE($2, detected_mime),
    sha256 = COALESCE($3, sha256),
    page_count = COALESCE($4, page_count),
    rejection_reason = $5,
    retention_state = $6,
    updated_at = now(),
    version = version + 1
WHERE id = $7
RETURNING id, version, filename, declared_type, content_type, detected_mime,
 size_bytes, uploaded_size_bytes, client_sha256, sha256, object_key, status,
 supplier_id, duplicate_of_id, uploaded_by, page_count, rejection_reason,
 created_at, updated_at;

-- name: ListDocuments :many
SELECT id, version, filename, declared_type, content_type, detected_mime,
 size_bytes, uploaded_size_bytes, client_sha256, sha256, object_key, status,
 supplier_id, duplicate_of_id, uploaded_by, page_count, rejection_reason,
 created_at, updated_at
FROM documents
WHERE id > sqlc.arg(after_id)::uuid
  AND (sqlc.arg(status_filter)::text = '' OR status = sqlc.arg(status_filter)::text)
  AND (sqlc.arg(declared_type_filter)::text = '' OR declared_type = sqlc.arg(declared_type_filter)::text)
  AND (sqlc.arg(supplier_filter)::text = '' OR supplier_id = NULLIF(sqlc.arg(supplier_filter)::text, '')::uuid)
  AND (sqlc.arg(search_term)::text = '' OR lower(filename) LIKE '%' || lower(sqlc.arg(search_term)::text) || '%')
ORDER BY id
LIMIT sqlc.arg(page_size)::int;

-- name: InsertDocumentPage :exec
INSERT INTO document_pages(tenant_id, document_id, page_no, width_px, height_px, checksum, artifact_key)
VALUES ($1, $2, $3, $4, $5, $6, $7)
ON CONFLICT (tenant_id, document_id, page_no) DO NOTHING;

-- name: ListDocumentPages :many
SELECT id, document_id, page_no, width_px, height_px, checksum, artifact_key, created_at
FROM document_pages
WHERE document_id = $1
ORDER BY page_no ASC;

-- name: InsertFileScanResult :one
INSERT INTO file_scan_results(
 tenant_id, document_id, job_id, verdict, detected_mime, server_sha256,
 size_bytes, page_count, reason_codes, scanner_version
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
RETURNING id, document_id, job_id, verdict, detected_mime, server_sha256,
 size_bytes, page_count, reason_codes, scanner_version, created_at;

-- name: ListDocumentScanResults :many
SELECT id, document_id, job_id, verdict, detected_mime, server_sha256,
 size_bytes, page_count, reason_codes, scanner_version, created_at
FROM file_scan_results
WHERE document_id = $1
ORDER BY created_at DESC, id DESC;
