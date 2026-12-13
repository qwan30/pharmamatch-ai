-- name: CreateCatalogImport :one
INSERT INTO catalog_imports (tenant_id,actor_id,filename,content,checksum,mapping_version)
VALUES ($1,$2,$3,$4,$5,$6) RETURNING id;

-- name: GetCatalogImport :one
SELECT id,filename,checksum,mapping_version,status,version,selection_hash FROM catalog_imports
WHERE id=$1 AND actor_id=$2 FOR SHARE;

-- name: CatalogUpload :one
SELECT content FROM catalog_imports WHERE id=$1;

-- name: ImportPreview :exec
INSERT INTO catalog_import_rows (tenant_id,import_id,row_number,sku_code,status,issues,snapshot)
SELECT $1,$2,(v->>'rowNumber')::integer,v->>'code',v->>'status',
       ARRAY(SELECT jsonb_array_elements_text(v->'issues')),v->'snapshot'
FROM jsonb_array_elements(sqlc.arg(preview)::jsonb) AS v;

-- name: CatalogImportRows :many
SELECT row_number,sku_code,status,issues,outcome,coalesce(sku_id::text,'')::text AS sku_id
FROM catalog_import_rows WHERE import_id=$1 ORDER BY row_number;

-- name: ExcludeImportRows :exec
UPDATE catalog_import_rows SET outcome='EXCLUDED',version=version+1,updated_at=now()
WHERE import_id=$1 AND outcome='PENDING' AND NOT (row_number=ANY(sqlc.arg(selected)::int[]));

-- name: PendingImportRows :many
SELECT row_number,snapshot,issues FROM catalog_import_rows WHERE import_id=$1 AND outcome='PENDING'
ORDER BY row_number LIMIT sqlc.arg(chunk_size)::int;

-- name: ApplyImportRow :execrows
UPDATE catalog_import_rows SET outcome=$1,issues=$2,sku_id=nullif(sqlc.arg(sku)::text,'')::uuid,
 version=version+1,updated_at=now()
WHERE import_id=sqlc.arg(batch) AND row_number=sqlc.arg(row_no) AND outcome='PENDING';

-- name: AdvanceCatalogImport :one
UPDATE catalog_imports SET status=$1,selection_hash=$2,version=version+1,updated_at=now()
WHERE id=$3 AND version=$4 RETURNING version;

-- name: CreateCatalogExport :one
INSERT INTO catalog_exports (tenant_id,actor_id,status_filter,search_term)
VALUES ($1,$2,$3,$4) RETURNING id;

-- name: GetCatalogExport :one
SELECT id,version,status,expires_at,csv FROM catalog_exports
WHERE id=$1 AND actor_id=$2 AND expires_at>now();

-- name: LockCatalogExport :one
SELECT status,status_filter,search_term FROM catalog_exports
WHERE id=$1 AND actor_id=$2 AND expires_at>now() FOR UPDATE;

-- name: FinishCatalogExport :exec
UPDATE catalog_exports SET status=$1,csv=$2,updated_at=now(),version=version+1
WHERE id=$3 AND status='QUEUED';
