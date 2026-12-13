-- name: OfferPage :many
SELECT jsonb_build_object('id',o.id,'version',o.version,'revisionId',r.id,'revision',r.revision_no,
 'supplierId',o.supplier_id,'supplierSkuCode',o.offer_key,'skuId',o.sku_id,'skuRevisionId',r.sku_revision_id,
 'status',o.status,'source',r.source,'orderUnit',r.order_unit,'baseUnitsPerOrderPack',r.base_units_per_order_pack,
 'currency',r.currency,'priceVnd',r.price_vnd_per_order_pack::text,'discountVnd',r.discount_vnd::text,
 'shippingVnd',r.shipping_vnd::text,'taxBps',r.tax_bps,'moq',r.moq,'availablePacks',r.available_qty_snapshot,
 'leadDays',r.lead_days,'validFrom',r.valid_from,'validTo',r.valid_to)::jsonb AS item
FROM supplier_offers o JOIN offer_revisions r ON r.tenant_id=o.tenant_id AND r.id=o.current_revision_id
WHERE o.id > sqlc.arg(after_id)::uuid
 AND (sqlc.arg(item_id)::text='' OR o.id=nullif(sqlc.arg(item_id),'')::uuid)
 AND (sqlc.arg(sku_id)::text='' OR o.sku_id=nullif(sqlc.arg(sku_id),'')::uuid)
 AND (sqlc.arg(supplier_id)::text='' OR o.supplier_id=nullif(sqlc.arg(supplier_id),'')::uuid)
ORDER BY o.id LIMIT sqlc.arg(page_size)::int;

-- name: AddOffer :one
INSERT INTO supplier_offers(tenant_id,supplier_id,sku_id,offer_key,current_revision_id,status,created_by)
VALUES($1,$2,$3,$4,$5,$6,$7) RETURNING id;

-- name: OfferState :one
SELECT version,sku_id,supplier_id,offer_key FROM supplier_offers WHERE id=$1 FOR UPDATE;

-- name: UpdateOffer :one
UPDATE supplier_offers SET current_revision_id=$1,status=$2,version=version+1,updated_at=now()
WHERE id=$3 AND version=$4 RETURNING id;

-- name: AddOfferRevision :exec
INSERT INTO offer_revisions(tenant_id,id,offer_id,revision_no,sku_id,sku_revision_id,
 order_unit,base_units_per_order_pack,price_vnd_per_order_pack,tax_bps,discount_vnd,shipping_vnd,
 moq,available_qty_snapshot,valid_from,valid_to,lead_days,source,created_by)
VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19);

-- name: OfferComparisonDate :one
SELECT (now() AT TIME ZONE org.timezone)::date::text AS as_of
FROM product_skus s JOIN organizations org ON org.id=s.tenant_id
JOIN warehouses w ON w.tenant_id=s.tenant_id
WHERE s.id=sqlc.arg(sku_id)::uuid AND w.id=sqlc.arg(warehouse_id)::uuid AND w.active FOR SHARE OF s,w;

-- name: OfferComparison :many
SELECT o.id AS offer_id,r.id AS revision_id,o.supplier_id,
 r.price_vnd_per_order_pack AS price,r.tax_bps,r.discount_vnd,r.shipping_vnd,r.moq,
 r.available_qty_snapshot,r.valid_from::text AS valid_from,r.valid_to::text AS valid_to,r.lead_days,
 CASE
 WHEN v.status<>'ACTIVE' OR o.status<>'ACTIVE' THEN 'INACTIVE'
 WHEN s.status<>'ACTIVE' OR s.current_revision_id<>r.sku_revision_id OR sr.identity_signature IN ('','UNKNOWN')
  OR sr.order_unit<>r.order_unit OR sr.base_units_per_order_pack<>r.base_units_per_order_pack THEN 'STALE_SKU'
 WHEN EXISTS(SELECT FROM supplier_warehouses a WHERE a.tenant_id=o.tenant_id AND a.supplier_id=o.supplier_id)
  AND NOT EXISTS(SELECT FROM supplier_warehouses a WHERE a.tenant_id=o.tenant_id AND a.supplier_id=o.supplier_id
    AND a.warehouse_id=sqlc.arg(warehouse_id)::uuid) THEN 'WAREHOUSE'
 WHEN EXISTS(SELECT FROM supplier_sku_mappings m WHERE m.tenant_id=o.tenant_id AND m.supplier_id=o.supplier_id
  AND m.status='VERIFIED' AND upper(m.supplier_sku_code)=upper(o.offer_key)
  AND (m.sku_id<>o.sku_id OR m.identity_signature<>sr.identity_signature)) THEN 'CODE_CONFLICT'
 ELSE '' END::text AS blocked
FROM supplier_offers o JOIN offer_revisions r ON r.tenant_id=o.tenant_id AND r.id=o.current_revision_id
JOIN suppliers v ON v.tenant_id=o.tenant_id AND v.id=o.supplier_id
JOIN product_skus s ON s.tenant_id=o.tenant_id AND s.id=o.sku_id
JOIN sku_revisions sr ON sr.tenant_id=o.tenant_id AND sr.id=r.sku_revision_id
WHERE o.sku_id=sqlc.arg(sku_id)::uuid ORDER BY o.id LIMIT 101;
