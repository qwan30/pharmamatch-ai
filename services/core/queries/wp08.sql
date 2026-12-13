-- name: InsertGoodsReceipt :one
INSERT INTO goods_receipts(
 id, tenant_id, receipt_no, purchase_order_id, supplier_id, warehouse_id, status, delivery_note_ref, notes, created_by
) VALUES (
 $1, $2, $3, $4, $5, $6, 'DRAFT', $7, $8, $9
)
RETURNING id, receipt_no, version;

-- name: InsertReceiptLine :one
INSERT INTO receipt_lines(
 tenant_id, receipt_id, po_line_id, line_no, sku_id, sku_revision_id, order_unit,
 base_units_per_order_pack, received_packs, base_units, lot_number, expiry_date, disposition, inspection_note
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14
)
RETURNING id;

-- name: LockGoodsReceipt :one
SELECT id, receipt_no, version, purchase_order_id, supplier_id, warehouse_id, status, delivery_note_ref, notes,
 total_received_packs, accepted_base_units, quarantined_base_units, rejected_base_units,
 created_by, posted_by, posted_at, created_at, updated_at
FROM goods_receipts
WHERE id = $1
FOR UPDATE;

-- name: GetGoodsReceiptByID :one
SELECT
 gr.id, gr.receipt_no, gr.version, gr.purchase_order_id, po.po_no, po.status AS po_status,
 gr.supplier_id, gr.warehouse_id, w.name AS warehouse_name,
 gr.status, gr.delivery_note_ref, gr.notes,
 gr.total_received_packs, gr.accepted_base_units, gr.quarantined_base_units, gr.rejected_base_units,
 gr.created_by, gr.posted_by, gr.posted_at, gr.created_at, gr.updated_at
FROM goods_receipts gr
JOIN purchase_orders po ON po.tenant_id = gr.tenant_id AND po.id = gr.purchase_order_id
JOIN warehouses w ON w.tenant_id = gr.tenant_id AND w.id = gr.warehouse_id
WHERE gr.id = $1;

-- name: ListGoodsReceipts :many
SELECT
 gr.id, gr.receipt_no, gr.version, gr.purchase_order_id, po.po_no,
 gr.supplier_id, gr.warehouse_id, w.name AS warehouse_name,
 gr.status, gr.delivery_note_ref, gr.notes,
 gr.total_received_packs, gr.accepted_base_units, gr.quarantined_base_units, gr.rejected_base_units,
 gr.created_by, gr.posted_by, gr.posted_at, gr.created_at, gr.updated_at
FROM goods_receipts gr
JOIN purchase_orders po ON po.tenant_id = gr.tenant_id AND po.id = gr.purchase_order_id
JOIN warehouses w ON w.tenant_id = gr.tenant_id AND w.id = gr.warehouse_id
WHERE (sqlc.arg(po_id_filter)::text = '' OR gr.purchase_order_id = sqlc.arg(po_id_filter)::uuid)
  AND (sqlc.arg(warehouse_id_filter)::text = '' OR gr.warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(status_filter)::text = '' OR gr.status = sqlc.arg(status_filter)::text)
  AND gr.id > sqlc.arg(after_id)::uuid
ORDER BY gr.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: ListReceiptLinesByReceipt :many
SELECT
 rl.id, rl.receipt_id, rl.po_line_id, rl.line_no, rl.sku_id, rl.sku_revision_id,
 p.sku_code, r.brand AS sku_name, rl.order_unit, rl.base_units_per_order_pack,
 rl.received_packs, rl.base_units, rl.lot_id, rl.lot_number, rl.expiry_date, rl.disposition, rl.inspection_note
FROM receipt_lines rl
JOIN product_skus p ON p.tenant_id = rl.tenant_id AND p.id = rl.sku_id
JOIN sku_revisions r ON r.tenant_id = rl.tenant_id AND r.id = rl.sku_revision_id
WHERE rl.receipt_id = $1
ORDER BY rl.line_no ASC;

-- name: CancelGoodsReceipt :exec
UPDATE goods_receipts
SET status = 'CANCELLED', version = version + 1, updated_at = clock_timestamp()
WHERE id = $1 AND status = 'DRAFT';

-- name: SumPostedReceiptPacksByPOLines :many
SELECT rl.po_line_id, COALESCE(SUM(rl.received_packs), 0)::bigint AS posted_packs
FROM receipt_lines rl
JOIN goods_receipts gr ON gr.tenant_id = rl.tenant_id AND gr.id = rl.receipt_id
WHERE gr.status = 'POSTED'
  AND rl.disposition <> 'REJECTED_AT_DOCK'
  AND rl.po_line_id = ANY(sqlc.arg(po_line_ids)::uuid[])
GROUP BY rl.po_line_id;

-- name: ListPOLinesOrdered :many
SELECT id, purchase_order_id, revision_id, line_no, sku_id, sku_revision_id, order_unit, base_units_per_order_pack, qty_packs, unit_price_vnd, tax_bps, discount_vnd
FROM po_lines
WHERE revision_id = $1
ORDER BY id ASC;

-- name: UpsertInventoryLot :one
INSERT INTO inventory_lots(
 tenant_id, warehouse_id, sku_id, lot_number, expiry_date, disposition, source_receipt_id
) VALUES (
 $1, $2, $3, $4, $5, $6, $7
)
ON CONFLICT (tenant_id, warehouse_id, sku_id, lot_number, expiry_date) DO UPDATE SET
 updated_at = clock_timestamp(),
 version = inventory_lots.version + 1
WHERE inventory_lots.disposition = EXCLUDED.disposition
RETURNING id, disposition, version;

-- name: SetReceiptLineLotID :exec
UPDATE receipt_lines SET lot_id = $1 WHERE id = $2;

-- name: UpsertStockBalanceDelta :one
INSERT INTO stock_balances(
 tenant_id, warehouse_id, lot_id, sku_id, physical_base_units
) VALUES (
 $1, $2, $3, $4, $5
)
ON CONFLICT (tenant_id, warehouse_id, lot_id) DO UPDATE SET
 physical_base_units = stock_balances.physical_base_units + EXCLUDED.physical_base_units,
 updated_at = clock_timestamp(),
 version = stock_balances.version + 1
RETURNING id, physical_base_units, version;

-- name: LockStockBalanceByLot :one
SELECT id, warehouse_id, lot_id, sku_id, physical_base_units, version
FROM stock_balances
WHERE warehouse_id = $1 AND lot_id = $2
FOR UPDATE;

-- name: UpdateStockBalancePhysical :one
UPDATE stock_balances
SET physical_base_units = $1,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $2
RETURNING physical_base_units, version;

-- name: InsertStockMovement :one
INSERT INTO stock_movements(
 tenant_id, warehouse_id, lot_id, sku_id, movement_type, delta_base_units,
 balance_after_base_units, source_type, source_id, reason, actor_id
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11
)
RETURNING id, created_at;

-- name: MarkGoodsReceiptPosted :one
UPDATE goods_receipts
SET status = 'POSTED',
    total_received_packs = $1,
    accepted_base_units = $2,
    quarantined_base_units = $3,
    rejected_base_units = $4,
    posted_by = $5,
    posted_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $6
RETURNING id, version;

-- name: UpdatePurchaseOrderReceiptStatus :exec
UPDATE purchase_orders
SET status = $1,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $2;

-- name: ListInventoryStock :many
SELECT
 sb.warehouse_id,
 w.name AS warehouse_name,
 sb.sku_id,
 p.sku_code,
 r.brand AS sku_name,
 r.base_unit,
 SUM(sb.physical_base_units)::bigint AS physical_base_units,
 SUM(CASE WHEN il.disposition = 'AVAILABLE' AND il.expiry_date > CURRENT_DATE THEN sb.physical_base_units ELSE 0 END)::bigint AS available_base_units,
 SUM(CASE WHEN il.disposition = 'QUARANTINE' THEN sb.physical_base_units ELSE 0 END)::bigint AS quarantined_base_units,
 SUM(CASE WHEN il.disposition = 'EXPIRED' OR il.expiry_date <= CURRENT_DATE THEN sb.physical_base_units ELSE 0 END)::bigint AS expired_base_units,
 SUM(CASE WHEN il.disposition = 'DAMAGED' THEN sb.physical_base_units ELSE 0 END)::bigint AS damaged_base_units,
 COUNT(DISTINCT sb.lot_id)::bigint AS lot_count,
 MIN(il.expiry_date)::date AS earliest_expiry_date
FROM stock_balances sb
JOIN inventory_lots il ON il.tenant_id = sb.tenant_id AND il.id = sb.lot_id
JOIN warehouses w ON w.tenant_id = sb.tenant_id AND w.id = sb.warehouse_id
JOIN product_skus p ON p.tenant_id = sb.tenant_id AND p.id = sb.sku_id
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
WHERE (sqlc.arg(warehouse_id_filter)::text = '' OR sb.warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(sku_id_filter)::text = '' OR sb.sku_id = sqlc.arg(sku_id_filter)::uuid)
  AND (sqlc.arg(query_text)::text = '' OR p.sku_code ILIKE '%' || sqlc.arg(query_text)::text || '%' OR r.brand ILIKE '%' || sqlc.arg(query_text)::text || '%')
GROUP BY sb.warehouse_id, w.name, sb.sku_id, p.sku_code, r.brand, r.base_unit
ORDER BY sb.warehouse_id ASC, p.sku_code ASC
LIMIT sqlc.arg(page_size)::int;

-- name: ListInventoryLots :many
SELECT
 il.id, il.version, il.warehouse_id, w.name AS warehouse_name,
 il.sku_id, p.sku_code, r.brand AS sku_name,
 il.lot_number, il.expiry_date, il.disposition,
 COALESCE(sb.physical_base_units, 0)::bigint AS physical_base_units,
 (CASE WHEN il.disposition = 'AVAILABLE' AND il.expiry_date > CURRENT_DATE THEN COALESCE(sb.physical_base_units, 0) ELSE 0 END)::bigint AS available_base_units,
 (il.expiry_date <= CURRENT_DATE OR il.disposition = 'EXPIRED')::bool AS is_expired,
 il.source_receipt_id, il.created_at, il.updated_at
FROM inventory_lots il
LEFT JOIN stock_balances sb ON sb.tenant_id = il.tenant_id AND sb.lot_id = il.id AND sb.warehouse_id = il.warehouse_id
JOIN warehouses w ON w.tenant_id = il.tenant_id AND w.id = il.warehouse_id
JOIN product_skus p ON p.tenant_id = il.tenant_id AND p.id = il.sku_id
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
WHERE (sqlc.arg(warehouse_id_filter)::text = '' OR il.warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(sku_id_filter)::text = '' OR il.sku_id = sqlc.arg(sku_id_filter)::uuid)
  AND (sqlc.arg(disposition_filter)::text = '' OR il.disposition = sqlc.arg(disposition_filter)::text)
  AND (sqlc.arg(near_expiry_days)::int = 0 OR il.expiry_date <= (CURRENT_DATE + (sqlc.arg(near_expiry_days)::int * interval '1 day'))::date)
  AND il.id > sqlc.arg(after_id)::uuid
ORDER BY il.expiry_date ASC, il.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: GetInventoryLotByID :one
SELECT
 il.id, il.version, il.warehouse_id, w.name AS warehouse_name,
 il.sku_id, p.sku_code, r.brand AS sku_name,
 il.lot_number, il.expiry_date, il.disposition,
 COALESCE(sb.physical_base_units, 0)::bigint AS physical_base_units,
 (CASE WHEN il.disposition = 'AVAILABLE' AND il.expiry_date > CURRENT_DATE THEN COALESCE(sb.physical_base_units, 0) ELSE 0 END)::bigint AS available_base_units,
 (il.expiry_date <= CURRENT_DATE OR il.disposition = 'EXPIRED')::bool AS is_expired,
 il.source_receipt_id, il.created_at, il.updated_at
FROM inventory_lots il
LEFT JOIN stock_balances sb ON sb.tenant_id = il.tenant_id AND sb.lot_id = il.id AND sb.warehouse_id = il.warehouse_id
JOIN warehouses w ON w.tenant_id = il.tenant_id AND w.id = il.warehouse_id
JOIN product_skus p ON p.tenant_id = il.tenant_id AND p.id = il.sku_id
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
WHERE il.id = $1;

-- name: LockInventoryLot :one
SELECT id, version, warehouse_id, sku_id, lot_number, expiry_date, disposition, (expiry_date <= CURRENT_DATE)::bool AS is_expired
FROM inventory_lots
WHERE id = $1
FOR UPDATE;

-- name: UpdateInventoryLotDisposition :one
UPDATE inventory_lots
SET disposition = $1,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $2
RETURNING id, version;

-- name: ListStockMovements :many
SELECT id, warehouse_id, lot_id, sku_id, movement_type, delta_base_units, balance_after_base_units,
 source_type, source_id, reason, actor_id, created_at
FROM stock_movements
WHERE (sqlc.arg(warehouse_id_filter)::text = '' OR warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(sku_id_filter)::text = '' OR sku_id = sqlc.arg(sku_id_filter)::uuid)
  AND (sqlc.arg(lot_id_filter)::text = '' OR lot_id = sqlc.arg(lot_id_filter)::uuid)
  AND id > sqlc.arg(after_id)::uuid
ORDER BY id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: InsertInventoryAdjustment :one
INSERT INTO inventory_adjustments(
 id, tenant_id, warehouse_id, lot_id, sku_id, adjustment_type, delta_base_units, status, reason, requested_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, 'PENDING', $8, $9
)
RETURNING id, version;

-- name: GetInventoryAdjustmentByID :one
SELECT
 a.id, a.version, a.warehouse_id, a.lot_id, a.sku_id, il.lot_number,
 a.adjustment_type, a.delta_base_units, a.status, a.reason,
 a.requested_by, a.decided_by, a.decision_reason, a.decided_at, a.created_at, a.updated_at
FROM inventory_adjustments a
JOIN inventory_lots il ON il.tenant_id = a.tenant_id AND il.id = a.lot_id
WHERE a.id = $1;

-- name: LockInventoryAdjustment :one
SELECT id, version, warehouse_id, lot_id, sku_id, adjustment_type, delta_base_units, status, reason, requested_by
FROM inventory_adjustments
WHERE id = $1
FOR UPDATE;

-- name: ListInventoryAdjustments :many
SELECT
 a.id, a.version, a.warehouse_id, a.lot_id, a.sku_id, il.lot_number,
 a.adjustment_type, a.delta_base_units, a.status, a.reason,
 a.requested_by, a.decided_by, a.decision_reason, a.decided_at, a.created_at, a.updated_at
FROM inventory_adjustments a
JOIN inventory_lots il ON il.tenant_id = a.tenant_id AND il.id = a.lot_id
WHERE (sqlc.arg(warehouse_id_filter)::text = '' OR a.warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(status_filter)::text = '' OR a.status = sqlc.arg(status_filter)::text)
  AND a.id > sqlc.arg(after_id)::uuid
ORDER BY a.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: DecideInventoryAdjustment :one
UPDATE inventory_adjustments
SET status = $1,
    decided_by = $2,
    decision_reason = $3,
    decided_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $4
RETURNING id, version;

-- name: InsertInventoryReturn :one
INSERT INTO inventory_returns(
 id, tenant_id, return_no, purchase_order_id, receipt_id, warehouse_id, lot_id, sku_id, return_base_units, status, reason, requested_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, 'PENDING', $10, $11
)
RETURNING id, version;

-- name: GetInventoryReturnByID :one
SELECT id, version, return_no, purchase_order_id, receipt_id, warehouse_id, lot_id, sku_id,
 return_base_units, status, reason, requested_by, decided_by, decision_reason, decided_at, created_at, updated_at
FROM inventory_returns
WHERE id = $1;

-- name: ReturnableReceiptLot :one
SELECT (COALESCE(SUM(rl.base_units), 0)::bigint -
       COALESCE((SELECT SUM(r.return_base_units)
         FROM inventory_returns r
         WHERE r.receipt_id = sqlc.arg(receipt_id)::uuid
           AND r.lot_id = sqlc.arg(lot_id)::uuid AND r.status = 'APPROVED'), 0)::bigint)::bigint
FROM goods_receipts gr
JOIN receipt_lines rl ON rl.tenant_id = gr.tenant_id AND rl.receipt_id = gr.id
WHERE gr.id = sqlc.arg(receipt_id)::uuid AND gr.status = 'POSTED'
  AND gr.purchase_order_id = sqlc.arg(purchase_order_id)::uuid
  AND gr.warehouse_id = sqlc.arg(warehouse_id)::uuid
  AND rl.lot_id = sqlc.arg(lot_id)::uuid
  AND rl.disposition <> 'REJECTED_AT_DOCK'
HAVING COUNT(*) > 0;

-- name: LockInventoryReturn :one
SELECT id, version, return_no, purchase_order_id, receipt_id, warehouse_id, lot_id, sku_id, return_base_units, status, reason, requested_by
FROM inventory_returns
WHERE id = $1
FOR UPDATE;

-- name: ListInventoryReturns :many
SELECT id, version, return_no, purchase_order_id, receipt_id, warehouse_id, lot_id, sku_id,
 return_base_units, status, reason, requested_by, decided_by, decision_reason, decided_at, created_at, updated_at
FROM inventory_returns
WHERE (sqlc.arg(po_id_filter)::text = '' OR purchase_order_id = sqlc.arg(po_id_filter)::uuid)
  AND (sqlc.arg(status_filter)::text = '' OR status = sqlc.arg(status_filter)::text)
  AND id > sqlc.arg(after_id)::uuid
ORDER BY id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: DecideInventoryReturn :one
UPDATE inventory_returns
SET status = $1,
    decided_by = $2,
    decision_reason = $3,
    decided_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $4
RETURNING id, version;

-- name: InsertSupplierInvoice :one
INSERT INTO supplier_invoices(
 id, tenant_id, invoice_no, normalized_invoice_no, supplier_id, purchase_order_id, source_document_id,
 invoice_date, status, currency, subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 blocking_issue_count, payment_initiated, notes, created_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7,
 $8, $9, 'VND', $10, $11, $12, $13, $14, $15,
 0, false, $16, $17
)
RETURNING id, version;

-- name: InsertInvoiceLine :one
INSERT INTO invoice_lines(
 tenant_id, invoice_id, line_no, sku_id, po_line_id, billed_packs, unit_price_vnd, tax_bps, discount_vnd,
 line_subtotal_vnd, line_net_vnd, line_tax_vnd, line_total_vnd, notes
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14
)
RETURNING id;

-- name: GetSupplierInvoiceBySourceDocument :one
SELECT id, status, version FROM supplier_invoices WHERE source_document_id = $1 LIMIT 1;

-- name: LockSupplierInvoice :one
SELECT id, version, invoice_no, normalized_invoice_no, supplier_id, purchase_order_id, source_document_id,
 invoice_date, status, currency, subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 blocking_issue_count, payment_initiated, notes, created_by, accepted_by, accepted_at, created_at, updated_at
FROM supplier_invoices
WHERE id = $1
FOR UPDATE;

-- name: GetSupplierInvoiceByID :one
SELECT
 inv.id, inv.version, inv.invoice_no, inv.normalized_invoice_no,
 inv.supplier_id, s.name AS supplier_name, inv.purchase_order_id, inv.source_document_id,
 inv.invoice_date, inv.status, inv.currency,
 inv.subtotal_vnd, inv.discount_vnd, inv.net_total_vnd, inv.tax_vnd, inv.shipping_vnd, inv.total_vnd,
 inv.blocking_issue_count, inv.payment_initiated, inv.created_by, inv.accepted_by, inv.accepted_at,
 inv.notes, inv.created_at, inv.updated_at
FROM supplier_invoices inv
JOIN suppliers s ON s.tenant_id = inv.tenant_id AND s.id = inv.supplier_id
WHERE inv.id = $1;

-- name: ListSupplierInvoices :many
SELECT
 inv.id, inv.version, inv.invoice_no, inv.normalized_invoice_no,
 inv.supplier_id, s.name AS supplier_name, inv.purchase_order_id, inv.source_document_id,
 inv.invoice_date, inv.status, inv.currency,
 inv.subtotal_vnd, inv.discount_vnd, inv.net_total_vnd, inv.tax_vnd, inv.shipping_vnd, inv.total_vnd,
 inv.blocking_issue_count, inv.payment_initiated, inv.created_by, inv.accepted_by, inv.accepted_at,
 inv.notes, inv.created_at, inv.updated_at
FROM supplier_invoices inv
JOIN suppliers s ON s.tenant_id = inv.tenant_id AND s.id = inv.supplier_id
WHERE (sqlc.arg(supplier_id_filter)::text = '' OR inv.supplier_id = sqlc.arg(supplier_id_filter)::uuid)
  AND (sqlc.arg(po_id_filter)::text = '' OR inv.purchase_order_id = sqlc.arg(po_id_filter)::uuid)
  AND (sqlc.arg(status_filter)::text = '' OR inv.status = sqlc.arg(status_filter)::text)
  AND inv.id > sqlc.arg(after_id)::uuid
ORDER BY inv.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: ListInvoiceLinesByInvoice :many
SELECT
 il.id, il.invoice_id, il.line_no, il.sku_id, p.sku_code, r.brand AS sku_name,
 il.po_line_id, il.billed_packs, il.unit_price_vnd, il.tax_bps, il.discount_vnd,
 il.line_subtotal_vnd, il.line_net_vnd, il.line_tax_vnd, il.line_total_vnd, il.notes
FROM invoice_lines il
JOIN product_skus p ON p.tenant_id = il.tenant_id AND p.id = il.sku_id
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
WHERE il.invoice_id = $1
ORDER BY il.line_no ASC;

-- name: CountDuplicateActiveInvoices :one
SELECT COUNT(*)::bigint
FROM supplier_invoices
WHERE supplier_id = $1
  AND normalized_invoice_no = $2
  AND id <> $3
  AND status <> 'REJECTED';

-- name: DeleteInvoiceAllocationsByInvoice :exec
DELETE FROM invoice_allocations WHERE invoice_id = $1;

-- name: InsertInvoiceAllocation :exec
INSERT INTO invoice_allocations(
 tenant_id, invoice_id, invoice_line_id, po_line_id, receipt_line_id, allocated_packs
) VALUES (
 $1, $2, $3, $4, $5, $6
);

-- name: ListInvoiceAllocationsByInvoice :many
SELECT id, invoice_line_id, po_line_id, receipt_line_id, allocated_packs
FROM invoice_allocations
WHERE invoice_id = $1
ORDER BY created_at ASC, id ASC;

-- name: ListEligibleReceiptLinesForPO :many
WITH receipt_capacity AS (
 SELECT rl.*, gr.posted_at, lot.disposition AS lot_disposition,
        GREATEST(0, rl.base_units -
          GREATEST(0, COALESCE((
            SELECT SUM(r.return_base_units) FROM inventory_returns r
            WHERE r.tenant_id = rl.tenant_id AND r.receipt_id = rl.receipt_id
              AND r.lot_id = rl.lot_id AND r.status = 'APPROVED'
          ), 0) - COALESCE(SUM(rl.base_units) OVER (
            PARTITION BY rl.tenant_id, rl.receipt_id, rl.lot_id ORDER BY rl.line_no
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
          ), 0)))::bigint AS remaining_base_units
 FROM receipt_lines rl
 JOIN goods_receipts gr ON gr.tenant_id = rl.tenant_id AND gr.id = rl.receipt_id
 JOIN inventory_lots lot ON lot.tenant_id = rl.tenant_id AND lot.id = rl.lot_id
 WHERE gr.purchase_order_id = sqlc.arg(purchase_order_id)::uuid
   AND gr.status = 'POSTED' AND rl.disposition <> 'REJECTED_AT_DOCK'
)
SELECT
 rl.id AS receipt_line_id,
 rl.po_line_id,
 CASE WHEN rl.lot_disposition = 'AVAILABLE'
      THEN (rl.remaining_base_units / rl.base_units_per_order_pack)::integer
      ELSE 0 END::integer AS eligible_packs,
 (rl.remaining_base_units > 0 AND rl.lot_disposition <> 'AVAILABLE')::boolean AS unresolved,
 COALESCE((
  SELECT SUM(ia.allocated_packs)
  FROM invoice_allocations ia
  JOIN supplier_invoices si ON si.tenant_id = ia.tenant_id AND si.id = ia.invoice_id
  WHERE ia.tenant_id = rl.tenant_id AND ia.receipt_line_id = rl.id
    AND ia.invoice_id <> sqlc.arg(exclude_invoice_id)::uuid
    AND si.status <> 'REJECTED'
 ), 0)::bigint AS already_allocated_packs,
 COALESCE((
  SELECT SUM(ia.allocated_packs)
  FROM invoice_allocations ia
  JOIN supplier_invoices si ON si.tenant_id = ia.tenant_id AND si.id = ia.invoice_id
  WHERE ia.tenant_id = rl.tenant_id AND ia.receipt_line_id = rl.id
    AND si.status = 'ACCEPTED'
 ), 0)::bigint AS accepted_allocated_packs
FROM receipt_capacity rl
ORDER BY rl.posted_at ASC, rl.receipt_id ASC, rl.line_no ASC;

-- name: LockPOReceiptLotsForRead :many
SELECT lot.id
FROM inventory_lots lot
WHERE EXISTS (
 SELECT 1
 FROM receipt_lines rl
 JOIN goods_receipts gr ON gr.tenant_id = rl.tenant_id AND gr.id = rl.receipt_id
 WHERE rl.tenant_id = lot.tenant_id AND rl.lot_id = lot.id
   AND gr.purchase_order_id = $1 AND gr.status = 'POSTED'
)
ORDER BY lot.sku_id, lot.lot_number COLLATE "C", lot.expiry_date
FOR SHARE;

-- name: CountPendingReturnsForPO :one
SELECT COUNT(*)::bigint FROM inventory_returns WHERE purchase_order_id = $1 AND status = 'PENDING';

-- name: CountQuarantinedReceiptLinesForPO :one
SELECT COUNT(*)::bigint
FROM receipt_lines rl
JOIN goods_receipts gr ON gr.tenant_id = rl.tenant_id AND gr.id = rl.receipt_id
LEFT JOIN inventory_lots il ON il.tenant_id = rl.tenant_id AND il.id = rl.lot_id
WHERE gr.purchase_order_id = $1
  AND gr.status = 'POSTED'
  AND rl.disposition = 'QUARANTINE'
  AND (il.id IS NULL OR il.disposition = 'QUARANTINE');

-- name: ResolveOpenReconciliationIssuesForInvoice :exec
UPDATE reconciliation_issues
SET status = 'RESOLVED',
    resolution_reason = 'Superseded by new reconciliation run',
    resolved_at = clock_timestamp(),
    updated_at = clock_timestamp()
WHERE invoice_id = $1 AND status = 'OPEN';

-- name: InsertReconciliationIssue :exec
INSERT INTO reconciliation_issues(
 tenant_id, invoice_id, invoice_line_id, issue_code, severity, waivable, status, expected_value, actual_value, detail
) VALUES (
 $1, $2, $3, $4, $5, $6, 'OPEN', $7, $8, $9
);

-- name: ListReconciliationIssuesByInvoice :many
SELECT id, invoice_id, invoice_line_id, issue_code, severity, waivable, status,
 expected_value, actual_value, detail, resolved_by, resolution_reason, resolved_at
FROM reconciliation_issues
WHERE invoice_id = $1
ORDER BY created_at ASC, id ASC;

-- name: LockReconciliationIssue :one
SELECT id, invoice_id, invoice_line_id, issue_code, severity, waivable, status
FROM reconciliation_issues
WHERE id = $1 AND invoice_id = $2
FOR UPDATE;

-- name: ResolveReconciliationIssue :exec
UPDATE reconciliation_issues
SET status = $1,
    resolved_by = $2,
    resolution_reason = $3,
    resolved_at = clock_timestamp(),
    updated_at = clock_timestamp()
WHERE id = $4;

-- name: CountOpenBlockingIssuesForInvoice :one
SELECT COUNT(*)::bigint
FROM reconciliation_issues
WHERE invoice_id = $1 AND severity = 'BLOCKING' AND status = 'OPEN';

-- name: UpdateSupplierInvoiceState :one
UPDATE supplier_invoices
SET purchase_order_id = COALESCE($1, purchase_order_id),
    status = $2,
    blocking_issue_count = $3,
    accepted_by = CASE WHEN $2 = 'ACCEPTED' THEN $4 ELSE accepted_by END,
    accepted_at = CASE WHEN $2 = 'ACCEPTED' THEN clock_timestamp() ELSE accepted_at END,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $5
RETURNING id, version;

-- name: GetPOClosureChecks :one
SELECT
 (SELECT COUNT(*) FROM goods_receipts g WHERE g.purchase_order_id = $1 AND g.status = 'DRAFT')::bigint AS draft_receipts,
 (SELECT COUNT(*) FROM inventory_returns r WHERE r.purchase_order_id = $1 AND r.status = 'PENDING')::bigint AS pending_returns,
 (SELECT COUNT(*) FROM supplier_invoices si WHERE si.purchase_order_id = $1 AND si.status NOT IN ('ACCEPTED','REJECTED'))::bigint AS open_invoices,
 (SELECT COUNT(*) FROM supplier_invoices si2 WHERE si2.purchase_order_id = $1 AND si2.status = 'ACCEPTED')::bigint AS accepted_invoices,
 COALESCE((SELECT SUM(rl.received_packs) FROM receipt_lines rl JOIN goods_receipts gr ON gr.tenant_id = rl.tenant_id AND gr.id = rl.receipt_id WHERE gr.purchase_order_id = $1 AND gr.status = 'POSTED' AND rl.disposition <> 'REJECTED_AT_DOCK'), 0)::bigint AS posted_received_packs;
