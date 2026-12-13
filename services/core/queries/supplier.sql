-- name: SupplierPage :many
SELECT jsonb_build_object('id', s.id, 'version', s.version, 'code', s.code, 'name', s.name,
 'status',s.status, 'contact',s.contact, 'externalRef',s.external_ref, 'leadDays',s.lead_days, 'notes',s.notes,
 'warehouseIds', ARRAY(SELECT w.warehouse_id FROM supplier_warehouses w
  WHERE w.tenant_id=s.tenant_id AND w.supplier_id=s.id ORDER BY w.warehouse_id))::jsonb AS item
FROM suppliers s
WHERE s.id > sqlc.arg(after_id)::uuid AND (sqlc.arg(item_id)::text='' OR s.id=nullif(sqlc.arg(item_id),'')::uuid)
ORDER BY s.id LIMIT sqlc.arg(page_size)::int;

-- name: SupplierState :one
SELECT version,status FROM suppliers WHERE id=$1 FOR SHARE;

-- name: AddSupplier :one
INSERT INTO suppliers(tenant_id,code,name,status,contact,external_ref,lead_days,notes,created_by)
VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id;

-- name: UpdateSupplier :one
UPDATE suppliers SET code=$1,name=$2,status=$3,contact=$4,external_ref=$5,lead_days=$6,notes=$7,
 updated_at=now(),version=version+1
WHERE id=$8 AND version=$9 RETURNING id;

-- name: ClearSupplierWarehouses :exec
DELETE FROM supplier_warehouses WHERE supplier_id=$1;

-- name: SetSupplierWarehouses :execrows
INSERT INTO supplier_warehouses(tenant_id,supplier_id,warehouse_id)
SELECT w.tenant_id,sqlc.arg(supplier_id)::uuid,w.id FROM warehouses w
WHERE w.active AND w.id=ANY(sqlc.arg(warehouse_ids)::uuid[]);

-- name: MappingPage :many
SELECT jsonb_build_object('id',m.id,'version',m.version,'supplierId',m.supplier_id,
 'supplierSkuCode',m.supplier_sku_code,'skuId',m.sku_id,'skuRevisionId',m.sku_revision_id,
 'identitySignature',m.identity_signature,'status',m.status,'source',m.source,
 'proposedBy',m.proposed_by,'verifiedBy',m.verified_by)::jsonb AS item
FROM supplier_sku_mappings m WHERE m.supplier_id=sqlc.arg(supplier_id)
 AND m.id > sqlc.arg(after_id)::uuid AND (sqlc.arg(item_id)::text='' OR m.id=nullif(sqlc.arg(item_id),'')::uuid)
ORDER BY m.id LIMIT sqlc.arg(page_size)::int;

-- name: SupplierSKU :one
SELECT s.status,r.id AS revision_id,r.identity_signature,r.order_unit,r.base_units_per_order_pack
FROM product_skus s JOIN sku_revisions r ON r.tenant_id=s.tenant_id AND r.id=s.current_revision_id
WHERE s.id=$1 FOR SHARE OF s;

-- name: AddSupplierMapping :one
INSERT INTO supplier_sku_mappings(tenant_id,supplier_id,supplier_sku_code,sku_id,sku_revision_id,identity_signature,source,proposed_by)
VALUES($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id;

-- name: SupplierMappingState :one
SELECT status,version,proposed_by,sku_id,identity_signature,supplier_sku_code
FROM supplier_sku_mappings WHERE id=$1 AND supplier_id=$2 FOR UPDATE;

-- name: VerifySupplierMapping :one
UPDATE supplier_sku_mappings SET verified_by=$1, verification_reason=$2,status='VERIFIED',version=version+1,updated_at=now()
WHERE id=$3 AND supplier_id=$4 AND version=$5 AND status='PROPOSED' RETURNING id;

-- name: SupplierCodeConflict :one
SELECT EXISTS(SELECT FROM supplier_sku_mappings m WHERE m.supplier_id=sqlc.arg(supplier_id)::uuid
 AND upper(m.supplier_sku_code)=upper(sqlc.arg(code)::text) AND m.status='VERIFIED'
 AND (m.sku_id<>sqlc.arg(sku_id)::uuid OR m.identity_signature<>sqlc.arg(signature)::text))
 OR EXISTS(SELECT FROM supplier_offers o WHERE o.supplier_id=sqlc.arg(supplier_id)::uuid
 AND upper(o.offer_key)=upper(sqlc.arg(code)::text) AND o.sku_id<>sqlc.arg(sku_id)::uuid) AS conflict;
