-- name: PortalBinding :one
SELECT s.id,s.code FROM portal_bindings b JOIN suppliers s ON (s.tenant_id,s.id)=(b.tenant_id,b.supplier_id)
WHERE b.user_id=$1 AND s.status='ACTIVE' FOR SHARE OF s;

-- name: PortalConflict :one
SELECT
 EXISTS (SELECT 1 FROM portal_deliveries p WHERE p.document_id<>sqlc.arg(doc)::uuid AND p.supplier_id=sqlc.arg(supplier)::uuid AND p.external_id=sqlc.arg(external_id)::text AND p.state='RELEASED') AS delivery_taken,
 EXISTS (SELECT 1 FROM documents d WHERE d.id<>sqlc.arg(doc)::uuid AND d.sha256=sqlc.arg(digest)::text AND d.status NOT IN ('UPLOADING','REJECTED','CANCELLED')) OR
 EXISTS (SELECT 1 FROM portal_deliveries p WHERE p.document_id<>sqlc.arg(doc)::uuid AND p.digest=sqlc.arg(digest)::text AND p.state='RELEASED') AS digest_taken,
 (SELECT count(*) FROM suppliers s WHERE lower(s.code)=lower(sqlc.arg(claimed)::text) AND s.status='ACTIVE') AS matches;

-- name: ExistingDelivery :one
SELECT document_id FROM portal_deliveries WHERE user_id=$1 AND external_id=$2 AND digest=$3;

-- name: InsertPortalDelivery :exec
INSERT INTO portal_deliveries(tenant_id,document_id,user_id,supplier_id,external_id,claimed_code,digest,state,conflict)
VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9);

-- name: IsPortalDelivery :one
SELECT EXISTS(SELECT 1 FROM portal_deliveries WHERE document_id=$1);

-- name: GetPortalDelivery :one
SELECT * FROM portal_deliveries WHERE document_id=$1 FOR UPDATE;

-- name: ResolvePortalDelivery :exec
UPDATE portal_deliveries SET state=$2, reason=$3 WHERE document_id=$1;

-- name: PortalDeliveryViews :many
SELECT jsonb_build_object('id',d.id,'version',d.version,'supplierId',s.id,'supplierCode',s.code,'claimedCode',p.claimed_code,
 'externalId',p.external_id,'filename',d.filename,'sha256',p.digest,'status',CASE WHEN p.state='RELEASED' THEN d.status ELSE p.state END,
 'conflict',p.conflict,'reason',p.reason,'createdAt',d.created_at)::jsonb
FROM portal_deliveries p JOIN documents d ON (d.tenant_id,d.id)=(p.tenant_id,p.document_id)
JOIN suppliers s ON (s.tenant_id,s.id)=(p.tenant_id,p.supplier_id)
WHERE (sqlc.arg(one_doc)::text='' OR d.id=NULLIF(sqlc.arg(one_doc)::text,'')::uuid)
AND (sqlc.arg(actor)::text='' OR p.user_id=NULLIF(sqlc.arg(actor)::text,'')::uuid)
AND (NOT sqlc.arg(held_only)::boolean OR p.state='HELD')
AND d.id>sqlc.arg(after_id)::uuid ORDER BY d.id LIMIT sqlc.arg(page_size)::int;

-- name: LockPilotInvoice :one
SELECT i.id,i.version,i.supplier_id,i.total_vnd,i.net_total_vnd,i.tax_vnd,i.shipping_vnd,i.invoice_no,i.invoice_date,coalesce(i.purchase_order_id::text,'')::text AS po,i.currency,
 (i.status='ACCEPTED' AND i.accepted_by IS NOT NULL AND i.purchase_order_id IS NOT NULL AND i.blocking_issue_count=0
 AND NOT EXISTS(SELECT 1 FROM invoice_lines l WHERE l.invoice_id=i.id AND (
  l.line_net_vnd::numeric+l.line_tax_vnd<>l.line_total_vnd OR l.line_subtotal_vnd-l.discount_vnd<>l.line_net_vnd
  OR (SELECT coalesce(sum(a.allocated_packs),0) FROM invoice_allocations a WHERE a.invoice_line_id=l.id AND a.invoice_id=i.id)<>l.billed_packs))
 AND i.currency='VND' AND i.total_vnd>0 AND i.subtotal_vnd-i.discount_vnd=i.net_total_vnd
 AND i.net_total_vnd::numeric+i.tax_vnd+i.shipping_vnd=i.total_vnd
 AND EXISTS(SELECT 1 FROM invoice_lines l WHERE l.invoice_id=i.id GROUP BY l.invoice_id
 HAVING sum(l.line_subtotal_vnd)=i.subtotal_vnd AND sum(l.discount_vnd)=i.discount_vnd AND sum(l.line_total_vnd)+i.shipping_vnd=i.total_vnd AND sum(l.line_net_vnd)=i.net_total_vnd AND sum(l.line_tax_vnd)=i.tax_vnd))::boolean AS eligible
FROM supplier_invoices i WHERE i.id=$1 FOR UPDATE;

-- name: PilotHistory :one
SELECT count(*) AS attempts, count(*) FILTER(WHERE status='ACKNOWLEDGED') AS acknowledged
FROM invoice_pilot_attempts WHERE invoice_id=$1 AND source_version=$2;

-- name: RecordPilotAttempt :exec
INSERT INTO invoice_pilot_attempts(tenant_id,invoice_id,source_version,attempt,total_vnd,actor_id,status,reason)
VALUES ($1,$2,$3,$4,$5,$6,$7,$8);

-- name: ImportPilotInvoice :one
INSERT INTO local_invoice_imports(tenant_id,event_id,invoice_id,source_version,attempt,supplier_id,purchase_order_id,invoice_no,invoice_date,currency,net_vnd,tax_vnd,freight_vnd,gross_vnd)
VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14) RETURNING receipt_id;

-- name: GetPilotReceipt :one
SELECT receipt_id FROM local_invoice_imports WHERE invoice_id=$1 AND source_version=$2 AND event_id=$3;
