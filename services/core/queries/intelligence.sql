-- name: SupplierEvidence :many
WITH receipts AS (
 SELECT supplier_id, count(*)::int AS receipts,
 count(*) FILTER (WHERE accepted_base_units>0 AND rejected_base_units=0 AND quarantined_base_units=0)::int AS clean
 FROM goods_receipts WHERE status='POSTED' AND warehouse_id=sqlc.arg(warehouse_id)::uuid GROUP BY supplier_id
)
SELECT c.id AS revision_id, coalesce(g.receipts,0)::int AS receipts, coalesce(g.clean,0)::int AS clean,
 coalesce(h.document_id::text,'')::text AS document_id, coalesce(h.row_id::text,'')::text AS row_id,
 coalesce(h.price,0)::bigint AS price, coalesce(h.day,'')::text AS day
FROM supplier_offers o JOIN offer_revisions c ON c.tenant_id=o.tenant_id AND c.id=o.current_revision_id
LEFT JOIN receipts g ON g.supplier_id=o.supplier_id
LEFT JOIN LATERAL (
 SELECT r.created_at, r.id, r.source_document_id AS document_id, r.source_row_id AS row_id, r.price_vnd_per_order_pack AS price,
 (r.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date::text AS day
 FROM offer_revisions r JOIN supplier_offers s ON s.tenant_id=r.tenant_id AND s.id=r.offer_id
 JOIN documents d ON d.tenant_id=r.tenant_id AND d.id=r.source_document_id AND d.supplier_id=s.supplier_id
 JOIN extracted_rows er ON er.tenant_id=d.tenant_id AND er.document_id=d.id AND er.id=r.source_row_id
 WHERE r.tenant_id=o.tenant_id AND s.supplier_id=o.supplier_id AND r.sku_revision_id=c.sku_revision_id
 AND r.order_unit=c.order_unit AND r.base_units_per_order_pack=c.base_units_per_order_pack
 AND d.status='APPLIED' AND d.declared_type='SUPPLIER_QUOTE' AND r.created_at<c.created_at
 AND r.source_document_id IS DISTINCT FROM c.source_document_id
 ORDER BY r.created_at DESC,r.id DESC LIMIT 5
) h ON true
WHERE o.sku_id=ANY(sqlc.arg(sku_ids)::uuid[])
ORDER BY c.id,h.created_at DESC,h.id DESC;

-- name: DemandExposure :many
SELECT l.id AS line_id,
 (SELECT count(DISTINCT r.id)::int FROM purchase_requests r JOIN purchase_request_lines x ON x.tenant_id=r.tenant_id AND x.request_id=r.id
 WHERE r.tenant_id=l.tenant_id AND r.warehouse_id=sqlc.arg(warehouse_id)::uuid AND r.id<>l.request_id AND r.status IN ('OPEN','PARTIALLY_ALLOCATED')
 AND x.sku_id=l.sku_id AND x.allocated_packs<x.requested_packs)::int AS open_requests,
 (SELECT coalesce(sum(GREATEST(0,x.qty_packs - (SELECT coalesce(sum(rl.received_packs),0)
 FROM receipt_lines rl JOIN goods_receipts gr ON gr.tenant_id=rl.tenant_id AND gr.id=rl.receipt_id
 WHERE rl.tenant_id=x.tenant_id AND rl.po_line_id=x.id AND gr.status='POSTED' AND rl.disposition<>'REJECTED_AT_DOCK'))),0)::bigint FROM purchase_orders o JOIN po_lines x ON x.tenant_id=o.tenant_id AND x.revision_id=o.current_revision_id
 WHERE o.tenant_id=l.tenant_id AND o.warehouse_id=sqlc.arg(warehouse_id)::uuid AND o.status IN ('DRAFT','SUBMITTED','APPROVED','DISPATCH_PENDING','DISPATCHED','PARTIALLY_RECEIVED')
 AND x.sku_revision_id=l.sku_revision_id AND x.order_unit=l.order_unit AND x.base_units_per_order_pack=l.base_units_per_order_pack)::bigint AS ordered
FROM purchase_request_lines l WHERE l.request_id=sqlc.arg(request_id)::uuid ORDER BY l.id;
