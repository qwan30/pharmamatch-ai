-- name: GetFirstActiveWarehouse :one
SELECT id, code, name FROM warehouses WHERE active = true ORDER BY created_at ASC, id ASC LIMIT 1;

-- name: GetWarehouseByID :one
SELECT id, code, name, active FROM warehouses WHERE id = $1;

-- name: InsertPurchaseRequest :one
INSERT INTO purchase_requests(
 id, tenant_id, request_no, warehouse_id, title, status, need_by_date, source_document_id, notes, created_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10
)
RETURNING id, request_no, version, status;

-- name: InsertPurchaseRequestLine :one
INSERT INTO purchase_request_lines(
 tenant_id, request_id, line_no, sku_id, sku_revision_id, order_unit, base_units_per_order_pack,
 requested_packs, allocated_packs, need_by_date, source_document_id, source_row_id, notes
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, 0, $9, $10, $11, $12
)
RETURNING id;

-- name: GetPurchaseRequestBySourceDocument :one
SELECT id, request_no, status, version FROM purchase_requests WHERE source_document_id = $1 LIMIT 1;

-- name: LockPurchaseRequest :one
SELECT id, request_no, version, warehouse_id, title, status, need_by_date, source_document_id, notes, created_by, created_at, updated_at
FROM purchase_requests
WHERE id = $1
FOR UPDATE;

-- name: GetPurchaseRequestByID :one
SELECT
 pr.id, pr.request_no, pr.version, pr.warehouse_id, w.name AS warehouse_name,
 pr.title, pr.status, pr.need_by_date, pr.source_document_id, pr.notes,
 pr.created_by, pr.created_at, pr.updated_at,
 COALESCE((SELECT COUNT(*) FROM purchase_request_lines l WHERE l.request_id = pr.id), 0)::bigint AS line_count,
 COALESCE((SELECT SUM(l.requested_packs) FROM purchase_request_lines l WHERE l.request_id = pr.id), 0)::bigint AS total_requested_packs,
 COALESCE((SELECT SUM(l.allocated_packs) FROM purchase_request_lines l WHERE l.request_id = pr.id), 0)::bigint AS total_allocated_packs
FROM purchase_requests pr
JOIN warehouses w ON w.tenant_id = pr.tenant_id AND w.id = pr.warehouse_id
WHERE pr.id = $1;

-- name: ListPurchaseRequests :many
SELECT
 pr.id, pr.request_no, pr.version, pr.warehouse_id, w.name AS warehouse_name,
 pr.title, pr.status, pr.need_by_date, pr.source_document_id, pr.notes,
 pr.created_by, pr.created_at, pr.updated_at,
 COALESCE((SELECT COUNT(*) FROM purchase_request_lines l WHERE l.request_id = pr.id), 0)::bigint AS line_count,
 COALESCE((SELECT SUM(l.requested_packs) FROM purchase_request_lines l WHERE l.request_id = pr.id), 0)::bigint AS total_requested_packs,
 COALESCE((SELECT SUM(l.allocated_packs) FROM purchase_request_lines l WHERE l.request_id = pr.id), 0)::bigint AS total_allocated_packs
FROM purchase_requests pr
JOIN warehouses w ON w.tenant_id = pr.tenant_id AND w.id = pr.warehouse_id
WHERE (sqlc.arg(status_filter)::text = '' OR pr.status = sqlc.arg(status_filter)::text)
  AND (sqlc.arg(warehouse_id_filter)::text = '' OR pr.warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(query_text)::text = '' OR pr.request_no ILIKE '%' || sqlc.arg(query_text)::text || '%' OR pr.title ILIKE '%' || sqlc.arg(query_text)::text || '%')
  AND pr.id > sqlc.arg(after_id)::uuid
ORDER BY pr.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: ListPurchaseRequestLines :many
SELECT
 l.id, l.request_id, l.line_no, l.sku_id, l.sku_revision_id,
 p.sku_code, r.brand AS sku_name, l.order_unit, l.base_units_per_order_pack,
 l.requested_packs, l.allocated_packs, (l.requested_packs - l.allocated_packs)::int AS remaining_packs,
 l.need_by_date, l.source_document_id, l.source_row_id, l.notes
FROM purchase_request_lines l
JOIN product_skus p ON p.tenant_id = l.tenant_id AND p.id = l.sku_id
JOIN sku_revisions r ON r.tenant_id = l.tenant_id AND r.id = l.sku_revision_id
WHERE l.request_id = $1
ORDER BY l.line_no ASC;

-- name: LockPurchaseRequestLinesOrdered :many
SELECT id, request_id, line_no, sku_id, sku_revision_id, order_unit, base_units_per_order_pack, requested_packs, allocated_packs
FROM purchase_request_lines
WHERE request_id = $1 AND id = ANY(sqlc.arg(line_ids)::uuid[])
ORDER BY id ASC
FOR UPDATE;

-- name: AddPurchaseRequestLineAllocation :exec
UPDATE purchase_request_lines
SET allocated_packs = allocated_packs + $1,
    updated_at = clock_timestamp()
WHERE id = $2;

-- name: ReleaseSupplierPlanAllocations :execrows
UPDATE purchase_request_lines AS l
SET allocated_packs = l.allocated_packs - a.packs, updated_at = clock_timestamp()
FROM (
 SELECT tenant_id, request_line_id, SUM(allocated_packs)::int AS packs
 FROM sourcing_allocations
 WHERE plan_id = sqlc.arg(plan_id)::uuid AND supplier_id = sqlc.arg(supplier_id)::uuid
 GROUP BY tenant_id, request_line_id
) AS a
WHERE l.tenant_id = a.tenant_id AND l.id = a.request_line_id AND l.request_id = sqlc.arg(request_id)::uuid;

-- name: CancelEmptySourcingPlan :exec
UPDATE sourcing_plans AS p SET status = 'CANCELLED'
WHERE p.id = sqlc.arg(plan_id)::uuid AND NOT EXISTS (
 SELECT 1 FROM purchase_orders AS po
 WHERE po.tenant_id = p.tenant_id AND po.source_plan_id = p.id AND po.status <> 'CANCELLED'
);

-- name: UpdatePurchaseRequestStatus :one
UPDATE purchase_requests
SET status = $1,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $2
RETURNING id, version, status;

-- name: ListSourcingStock :many
SELECT il.sku_id, il.id AS lot_id, il.disposition, il.expiry_date::text AS expiry_date,
 il.version AS lot_version, COALESCE(sb.version,0)::bigint AS balance_version,
 COALESCE(sb.physical_base_units,0)::bigint AS physical_base_units
FROM inventory_lots il
LEFT JOIN stock_balances sb ON sb.tenant_id=il.tenant_id AND sb.lot_id=il.id
WHERE il.warehouse_id=sqlc.arg(warehouse_id)::uuid AND il.sku_id=ANY(sqlc.arg(sku_ids)::uuid[])
ORDER BY il.id;

-- name: ListCandidateOffersForSkus :many
SELECT
 o.id AS offer_id,
 o.current_revision_id AS offer_revision_id,
 o.status AS offer_status,
 o.supplier_id,
 s.code AS supplier_code,
 s.name AS supplier_name,
 s.status AS supplier_status,
 o.sku_id,
 r.sku_revision_id,
 p.status AS sku_status,
 p.current_revision_id AS sku_current_revision_id,
 r.order_unit,
 r.base_units_per_order_pack,
 r.price_vnd_per_order_pack,
 r.tax_bps,
 r.discount_vnd,
 COALESCE(r.shipping_vnd, 0)::bigint AS shipping_vnd,
 r.moq,
 r.available_qty_snapshot,
 r.lead_days,
 r.valid_from,
 r.valid_to,
 (r.shipping_vnd IS NULL)::bool AS shipping_unknown,
 COALESCE(r.source_document_id::text, '')::text AS source_document_id,
 COALESCE(r.source_row_id::text, '')::text AS source_row_id,
 (rr.tax_bps IS NULL AND r.confirmed_tax_bps IS NULL)::bool AS tax_unknown,
 COALESCE(d.status = 'APPLIED' AND d.declared_type = 'SUPPLIER_QUOTE' AND d.supplier_id = o.supplier_id
   AND dr.is_current AND er.disposition <> 'EXCLUDED'
   AND md.decision IN ('AUTO_MATCHED','MANUAL_MATCHED')
   AND md.selected_sku_id = o.sku_id AND md.selected_sku_revision_id = r.sku_revision_id
   AND rr.unit_price_vnd > 0 AND rr.unit_price_vnd = r.price_vnd_per_order_pack
   AND COALESCE(rr.tax_bps, r.confirmed_tax_bps) = r.tax_bps
   AND rr.qty_packs = r.available_qty_snapshot, false)::bool AS verified_quote,
 (NOT EXISTS(SELECT 1 FROM supplier_warehouses sw WHERE sw.tenant_id=o.tenant_id AND sw.supplier_id=o.supplier_id)
  OR EXISTS(SELECT 1 FROM supplier_warehouses sw WHERE sw.tenant_id=o.tenant_id AND sw.supplier_id=o.supplier_id
            AND sw.warehouse_id=sqlc.arg(warehouse_id)::uuid))::bool AS warehouse_eligible,
 (sr.active AND sr.identity_signature NOT IN ('', 'UNKNOWN')
  AND sr.order_unit = r.order_unit AND sr.base_units_per_order_pack = r.base_units_per_order_pack
  AND NOT EXISTS(SELECT 1 FROM supplier_sku_mappings m WHERE m.tenant_id=o.tenant_id AND m.supplier_id=o.supplier_id
     AND m.status='VERIFIED' AND upper(m.supplier_sku_code)=upper(o.offer_key)
     AND (m.sku_id <> o.sku_id OR m.identity_signature <> sr.identity_signature)))::bool AS gates_passed
FROM supplier_offers o
JOIN offer_revisions r ON r.tenant_id = o.tenant_id AND r.id = o.current_revision_id
JOIN suppliers s ON s.tenant_id = o.tenant_id AND s.id = o.supplier_id
JOIN product_skus p ON p.tenant_id = o.tenant_id AND p.id = o.sku_id
JOIN sku_revisions sr ON sr.tenant_id=o.tenant_id AND sr.id=r.sku_revision_id AND sr.sku_id=o.sku_id
LEFT JOIN documents d ON d.tenant_id=o.tenant_id AND d.id=r.source_document_id
LEFT JOIN extracted_rows er ON er.tenant_id=d.tenant_id AND er.document_id=d.id AND er.id=r.source_row_id
LEFT JOIN document_runs dr ON dr.tenant_id=er.tenant_id AND dr.id=er.run_id
LEFT JOIN row_revisions rr ON rr.tenant_id=er.tenant_id AND rr.row_id=er.id AND rr.revision_no=er.current_revision_no
LEFT JOIN match_decisions md ON md.tenant_id=er.tenant_id AND md.row_id=er.id AND md.row_revision_id=rr.id AND md.is_current
WHERE o.sku_id = ANY(sqlc.arg(sku_ids)::uuid[])
ORDER BY o.sku_id ASC, r.price_vnd_per_order_pack ASC, r.lead_days ASC, o.id ASC;

-- name: GetOfferRevisionForProcurement :one
SELECT
 o.id AS offer_id,
 r.id AS offer_revision_id,
 o.current_revision_id,
 o.status AS offer_status,
 o.supplier_id,
 s.code AS supplier_code,
 s.name AS supplier_name,
 s.status AS supplier_status,
 o.sku_id,
 r.sku_revision_id,
 p.status AS sku_status,
 p.current_revision_id AS sku_current_revision_id,
 r.order_unit,
 r.base_units_per_order_pack,
 r.price_vnd_per_order_pack,
 r.tax_bps,
 r.discount_vnd,
 COALESCE(r.shipping_vnd, 0)::bigint AS shipping_vnd,
 r.moq,
 r.available_qty_snapshot,
 r.lead_days,
 r.valid_from,
 r.valid_to
FROM supplier_offers o
JOIN offer_revisions r ON r.tenant_id = o.tenant_id AND r.offer_id = o.id
JOIN suppliers s ON s.tenant_id = o.tenant_id AND s.id = o.supplier_id
JOIN product_skus p ON p.tenant_id = o.tenant_id AND p.id = o.sku_id
WHERE o.id = $1 AND r.id = $2;

-- name: InsertSourcingPlan :one
INSERT INTO sourcing_plans(
 id, tenant_id, request_id, strategy, status, total_vnd, allocation_count, notes, created_by, budget_vnd, recommendation_hash
) VALUES (
 $1, $2, $3, $4, 'COMMITTED', $5, $6, $7, $8, $9, $10
)
RETURNING id, request_id, strategy, status, total_vnd, allocation_count, created_by, created_at;

-- name: InsertSourcingAllocation :exec
INSERT INTO sourcing_allocations(
 tenant_id, plan_id, request_line_id, sku_id, offer_id, offer_revision_id, supplier_id,
 allocated_packs, unit_price_vnd, tax_bps, line_total_vnd
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11
);

-- name: ListSourcingPlansByRequest :many
SELECT id, request_id, strategy, status, total_vnd, allocation_count, created_by, created_at,
 COALESCE(budget_vnd::text, '')::text AS budget_vnd, COALESCE(recommendation_hash, '')::text AS recommendation_hash
FROM sourcing_plans
WHERE request_id = $1
ORDER BY created_at DESC, id DESC;

-- name: GetActiveApprovalPolicy :one
SELECT id, name, threshold_vnd, approvers, required_role
FROM approval_policies
WHERE active = true
LIMIT 1;

-- name: InsertPurchaseOrder :one
INSERT INTO purchase_orders(
 id, tenant_id, po_no, supplier_id, warehouse_id, source_request_id, source_plan_id,
 status, current_revision_id, revision_no, snapshot_hash, currency,
 subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 required_approvals, completed_approvals, notes, created_by, last_edited_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7,
 'DRAFT', $8, 1, $9, 'VND',
 $10, $11, $12, $13, $14, $15,
 $16, 0, $17, $18, $19
)
RETURNING id, version;

-- name: InsertPORevision :one
INSERT INTO po_revisions(
 id, tenant_id, purchase_order_id, revision_no, snapshot_hash, formula_version, currency,
 subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 required_approvals, approval_policy_id, created_by
) VALUES (
 $1, $2, $3, $4, $5, 'vnd-v1', 'VND',
 $6, $7, $8, $9, $10, $11,
 $12, $13, $14
)
RETURNING id, revision_no;

-- name: InsertPOLine :exec
INSERT INTO po_lines(
 tenant_id, purchase_order_id, revision_id, line_no, sku_id, sku_revision_id,
 offer_id, offer_revision_id, source_request_line_id, order_unit, base_units_per_order_pack,
 qty_packs, base_units, unit_price_vnd, tax_bps, discount_vnd,
 line_subtotal_vnd, line_net_vnd, line_tax_vnd, line_total_vnd, notes
) VALUES (
 $1, $2, $3, $4, $5, $6,
 $7, $8, $9, $10, $11,
 $12, $13, $14, $15, $16,
 $17, $18, $19, $20, $21
);

-- name: LockPurchaseOrder :one
SELECT
 id, po_no, version, revision_no, current_revision_id, snapshot_hash,
 supplier_id, warehouse_id, source_request_id, source_plan_id, status, currency,
 subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 required_approvals, completed_approvals, external_ref, notes,
 created_by, last_edited_by, submitted_by, submitted_at, approved_at, dispatched_at,
 created_at, updated_at
FROM purchase_orders
WHERE id = $1
FOR UPDATE;

-- name: GetPurchaseOrderByID :one
SELECT
 po.id, po.po_no, po.version, po.revision_no, po.current_revision_id, po.snapshot_hash,
 po.supplier_id, s.code AS supplier_code, s.name AS supplier_name,
 po.warehouse_id, w.name AS warehouse_name,
 po.source_request_id, po.status, po.currency,
 po.subtotal_vnd, po.discount_vnd, po.net_total_vnd, po.tax_vnd, po.shipping_vnd, po.total_vnd,
 po.required_approvals, po.completed_approvals, po.external_ref,
 po.created_by, po.last_edited_by, po.submitted_by, po.submitted_at, po.approved_at, po.dispatched_at,
 po.notes, po.created_at, po.updated_at
FROM purchase_orders po
JOIN suppliers s ON s.tenant_id = po.tenant_id AND s.id = po.supplier_id
JOIN warehouses w ON w.tenant_id = po.tenant_id AND w.id = po.warehouse_id
WHERE po.id = $1;

-- name: ListPurchaseOrders :many
SELECT
 po.id, po.po_no, po.version, po.revision_no, po.current_revision_id, po.snapshot_hash,
 po.supplier_id, s.code AS supplier_code, s.name AS supplier_name,
 po.warehouse_id, w.name AS warehouse_name,
 po.source_request_id, po.status, po.currency,
 po.subtotal_vnd, po.discount_vnd, po.net_total_vnd, po.tax_vnd, po.shipping_vnd, po.total_vnd,
 po.required_approvals, po.completed_approvals, po.external_ref,
 po.created_by, po.last_edited_by, po.submitted_by, po.submitted_at, po.approved_at, po.dispatched_at,
 po.notes, po.created_at, po.updated_at
FROM purchase_orders po
JOIN suppliers s ON s.tenant_id = po.tenant_id AND s.id = po.supplier_id
JOIN warehouses w ON w.tenant_id = po.tenant_id AND w.id = po.warehouse_id
WHERE (sqlc.arg(status_filter)::text = '' OR po.status = sqlc.arg(status_filter)::text)
  AND (sqlc.arg(supplier_id_filter)::text = '' OR po.supplier_id = sqlc.arg(supplier_id_filter)::uuid)
  AND (sqlc.arg(warehouse_id_filter)::text = '' OR po.warehouse_id = sqlc.arg(warehouse_id_filter)::uuid)
  AND (sqlc.arg(request_id_filter)::text = '' OR po.source_request_id = sqlc.arg(request_id_filter)::uuid)
  AND (sqlc.arg(query_text)::text = '' OR po.po_no ILIKE '%' || sqlc.arg(query_text)::text || '%' OR s.name ILIKE '%' || sqlc.arg(query_text)::text || '%')
  AND po.id > sqlc.arg(after_id)::uuid
ORDER BY po.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: ListPurchaseOrdersByRequest :many
SELECT
 po.id, po.po_no, po.version, po.revision_no, po.current_revision_id, po.snapshot_hash,
 po.supplier_id, s.code AS supplier_code, s.name AS supplier_name,
 po.warehouse_id, w.name AS warehouse_name,
 po.source_request_id, po.status, po.currency,
 po.subtotal_vnd, po.discount_vnd, po.net_total_vnd, po.tax_vnd, po.shipping_vnd, po.total_vnd,
 po.required_approvals, po.completed_approvals, po.external_ref,
 po.created_by, po.last_edited_by, po.submitted_by, po.submitted_at, po.approved_at, po.dispatched_at,
 po.notes, po.created_at, po.updated_at
FROM purchase_orders po
JOIN suppliers s ON s.tenant_id = po.tenant_id AND s.id = po.supplier_id
JOIN warehouses w ON w.tenant_id = po.tenant_id AND w.id = po.warehouse_id
WHERE po.source_request_id = $1
ORDER BY po.created_at DESC, po.id ASC;

-- name: GetPORevisionByID :one
SELECT id, purchase_order_id, revision_no, snapshot_hash, formula_version, currency,
 subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 required_approvals, approval_policy_id, created_by, created_at
FROM po_revisions
WHERE id = $1;

-- name: ListPORevisions :many
SELECT id, purchase_order_id, revision_no, snapshot_hash, formula_version, currency,
 subtotal_vnd, discount_vnd, net_total_vnd, tax_vnd, shipping_vnd, total_vnd,
 required_approvals, approval_policy_id, created_by, created_at
FROM po_revisions
WHERE purchase_order_id = $1
ORDER BY revision_no DESC;

-- name: ListPOLinesByRevision :many
SELECT
 l.id, l.purchase_order_id, l.revision_id, l.line_no,
 l.sku_id, l.sku_revision_id, p.sku_code, r.brand AS sku_name,
 l.offer_id, l.offer_revision_id, l.source_request_line_id,
 l.order_unit, l.base_units_per_order_pack, l.qty_packs, l.base_units,
 l.unit_price_vnd, l.tax_bps, l.discount_vnd,
 l.line_subtotal_vnd, l.line_net_vnd, l.line_tax_vnd, l.line_total_vnd, l.notes
FROM po_lines l
JOIN product_skus p ON p.tenant_id = l.tenant_id AND p.id = l.sku_id
JOIN sku_revisions r ON r.tenant_id = l.tenant_id AND r.id = l.sku_revision_id
WHERE l.revision_id = $1
ORDER BY l.line_no ASC;

-- name: UpdatePurchaseOrderHeader :one
UPDATE purchase_orders
SET warehouse_id = $1,
    current_revision_id = $2,
    revision_no = $3,
    snapshot_hash = $4,
    subtotal_vnd = $5,
    discount_vnd = $6,
    net_total_vnd = $7,
    tax_vnd = $8,
    shipping_vnd = $9,
    total_vnd = $10,
    required_approvals = $11,
    completed_approvals = 0,
    status = $12,
    notes = $13,
    last_edited_by = $14,
    submitted_by = $15,
    submitted_at = $16,
    approved_at = NULL,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $17
RETURNING id, version;

-- name: UpdatePurchaseOrderApprovalState :one
UPDATE purchase_orders
SET status = $1,
    completed_approvals = $2,
    approved_at = CASE WHEN $1 = 'APPROVED' THEN clock_timestamp() ELSE approved_at END,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $3
RETURNING id, version;

-- name: UpdatePurchaseOrderDispatchState :one
UPDATE purchase_orders
SET status = $1,
    external_ref = COALESCE($2, external_ref),
    dispatched_at = CASE WHEN $1 = 'DISPATCHED' THEN clock_timestamp() ELSE dispatched_at END,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $3
RETURNING id, version;

-- name: InsertPOApprovalStep :exec
INSERT INTO po_approval_steps(
 tenant_id, purchase_order_id, revision_id, step_no, required_role, status
) VALUES (
 $1, $2, $3, $4, $5, 'PENDING'
);

-- name: ListPOApprovalStepsByRevision :many
SELECT
 st.id, st.purchase_order_id, st.revision_id, st.step_no, st.required_role,
 st.status, st.approver_id, m.display_name AS approver_name, st.reason, st.decided_at
FROM po_approval_steps st
LEFT JOIN memberships m ON m.tenant_id = st.tenant_id AND m.user_id = st.approver_id
WHERE st.revision_id = $1
ORDER BY st.step_no ASC;

-- name: LockPOApprovalStepsByRevision :many
SELECT id, purchase_order_id, revision_id, step_no, required_role, status, approver_id, reason, decided_at
FROM po_approval_steps
WHERE revision_id = $1
ORDER BY step_no ASC
FOR UPDATE;

-- name: DecidePOApprovalStep :exec
UPDATE po_approval_steps
SET status = $1,
    approver_id = $2,
    reason = $3,
    decided_at = clock_timestamp(),
    updated_at = clock_timestamp()
WHERE id = $4;

-- name: InvalidatePOApprovalSteps :exec
UPDATE po_approval_steps
SET status = 'INVALIDATED',
    reason = COALESCE(reason, $1),
    updated_at = clock_timestamp()
WHERE purchase_order_id = $2 AND status IN ('PENDING','APPROVED');

-- name: ListPendingApprovalQueue :many
SELECT
 EXISTS (
   SELECT 1 FROM po_approval_steps prior
   WHERE prior.tenant_id = st.tenant_id AND prior.purchase_order_id = st.purchase_order_id
     AND prior.revision_id = st.revision_id AND prior.status = 'APPROVED'
     AND prior.approver_id = sqlc.arg(actor_id)::uuid
 ) AS already_approved,
 st.id AS step_id,
 po.id AS purchase_order_id,
 po.po_no,
 po.version AS po_version,
 po.current_revision_id AS revision_id,
 po.revision_no,
 po.snapshot_hash,
 s.name AS supplier_name,
 w.name AS warehouse_name,
 po.total_vnd,
 st.step_no,
 po.required_approvals,
 po.completed_approvals,
 st.required_role,
 st.status,
 po.created_by,
 po.last_edited_by,
 po.submitted_by,
 po.submitted_at
FROM po_approval_steps st
JOIN purchase_orders po ON po.tenant_id = st.tenant_id AND po.id = st.purchase_order_id AND po.current_revision_id = st.revision_id
JOIN suppliers s ON s.tenant_id = po.tenant_id AND s.id = po.supplier_id
JOIN warehouses w ON w.tenant_id = po.tenant_id AND w.id = po.warehouse_id
WHERE (sqlc.arg(status_filter)::text = '' OR st.status = sqlc.arg(status_filter)::text)
  AND (st.status <> 'PENDING' OR (po.status = 'SUBMITTED' AND st.step_no = po.completed_approvals + 1))
  AND st.id > sqlc.arg(after_id)::uuid
ORDER BY st.id ASC
LIMIT sqlc.arg(page_size)::int;

-- name: FindDispatchAttemptByKey :one
SELECT id, purchase_order_id, revision_id, simulation_key, status, external_ref, payload_digest, error_code, simulation, attempted_by, created_at, updated_at
FROM dispatch_attempts
WHERE simulation_key = $1
FOR UPDATE;

-- name: GetLatestPendingDispatchAttempt :one
SELECT id, purchase_order_id, revision_id, simulation_key, status, external_ref, payload_digest, error_code, simulation, attempted_by, created_at, updated_at
FROM dispatch_attempts
WHERE purchase_order_id = $1 AND revision_id = $2 AND status = 'DISPATCH_PENDING'
ORDER BY created_at DESC
LIMIT 1
FOR UPDATE;

-- name: InsertDispatchAttempt :one
INSERT INTO dispatch_attempts(
 id, tenant_id, purchase_order_id, revision_id, simulation_key, status, external_ref, payload_digest, error_code, simulation, attempted_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, true, $10
)
RETURNING id, purchase_order_id, revision_id, simulation_key, status, external_ref, payload_digest, error_code, simulation, attempted_by, created_at, updated_at;

-- name: UpdateDispatchAttempt :one
UPDATE dispatch_attempts
SET status = $1,
    external_ref = COALESCE($2, external_ref),
    error_code = $3,
    updated_at = clock_timestamp()
WHERE id = $4
RETURNING id, purchase_order_id, revision_id, simulation_key, status, external_ref, payload_digest, error_code, simulation, attempted_by, created_at, updated_at;

-- name: ListDispatchAttemptsByPO :many
SELECT id, purchase_order_id, revision_id, simulation_key, status, external_ref, payload_digest, error_code, simulation, attempted_by, created_at, updated_at
FROM dispatch_attempts
WHERE purchase_order_id = $1
ORDER BY created_at DESC, id DESC;
