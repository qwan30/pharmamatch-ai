-- name: DashboardSummary :one
SELECT jsonb_build_object(
  'asOf', statement_timestamp(),
  'openPurchaseOrders', (SELECT count(*) FROM purchase_orders WHERE status IN
      ('SUBMITTED','APPROVED','DISPATCH_PENDING','DISPATCHED','PARTIALLY_RECEIVED','RECEIVED')),
  'purchaseOrdersAwaitingApproval', (SELECT count(*) FROM purchase_orders WHERE status = 'SUBMITTED'),
  'postedReceipts', (SELECT count(*) FROM goods_receipts WHERE status = 'POSTED'),
  'invoiceExceptions', (SELECT count(*) FROM supplier_invoices WHERE status IN ('EXCEPTION','CORRECTION_REQUIRED')),
  'reviewBacklog', (SELECT count(*) FROM review_tasks WHERE status IN ('OPEN','IN_PROGRESS','ESCALATED')),
  'documentsReceived', (SELECT count(*) FROM documents WHERE status <> 'UPLOADING'),
  'nearExpiryLots', (
     SELECT count(*) FROM inventory_lots lot
     JOIN stock_balances balance ON balance.tenant_id = lot.tenant_id AND balance.lot_id = lot.id
     WHERE lot.disposition = 'AVAILABLE' AND balance.physical_base_units > 0
       AND lot.expiry_date > (statement_timestamp() AT TIME ZONE 'UTC')::date
       AND lot.expiry_date <= (statement_timestamp() AT TIME ZONE 'UTC')::date + 30
  )
) AS summary;

-- name: ProcurementReport :one
WITH scope AS (
  SELECT sqlc.arg(from_day)::date AS from_day, sqlc.arg(to_day)::date AS to_day
), orders AS (
  SELECT po.* FROM purchase_orders po
  WHERE (sqlc.narg(warehouse_id)::uuid IS NULL OR po.warehouse_id = sqlc.narg(warehouse_id)::uuid)
    AND (sqlc.narg(supplier_id)::uuid IS NULL OR po.supplier_id = sqlc.narg(supplier_id)::uuid)
    AND (sqlc.arg(status_filter)::text = '' OR po.status = sqlc.arg(status_filter)::text)
), window_orders AS (
  SELECT po.* FROM orders po CROSS JOIN scope s
  WHERE po.created_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
    AND po.created_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
), receipts AS (
  SELECT gr.* FROM goods_receipts gr
  JOIN orders po ON po.tenant_id = gr.tenant_id AND po.id = gr.purchase_order_id
  CROSS JOIN scope s
  WHERE gr.status = 'POSTED' AND gr.posted_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
    AND gr.posted_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
), accepted_invoices AS (
  SELECT si.* FROM supplier_invoices si
  JOIN orders po ON po.tenant_id = si.tenant_id AND po.id = si.purchase_order_id
  CROSS JOIN scope s
  WHERE si.status = 'ACCEPTED' AND si.accepted_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
    AND si.accepted_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
)
SELECT jsonb_build_object(
  'asOf', statement_timestamp(), 'startDate', s.from_day, 'endDate', s.to_day,
  'orders', (SELECT count(*) FROM window_orders),
  'openOrders', (SELECT count(*) FROM window_orders WHERE status IN
    ('SUBMITTED','APPROVED','DISPATCH_PENDING','DISPATCHED','PARTIALLY_RECEIVED','RECEIVED')),
  'committedVnd', COALESCE((SELECT sum(total_vnd) FROM window_orders WHERE status IN
    ('APPROVED','DISPATCH_PENDING','DISPATCHED','PARTIALLY_RECEIVED','RECEIVED','CLOSED')), 0)::text,
  'postedReceipts', (SELECT count(*) FROM receipts),
  'receivedPacks', COALESCE((SELECT sum(rl.received_packs) FROM receipt_lines rl
    JOIN receipts r ON r.tenant_id = rl.tenant_id AND r.id = rl.receipt_id
    WHERE rl.disposition <> 'REJECTED_AT_DOCK'), 0),
  'acceptedMerchandiseNetVnd', COALESCE((SELECT sum(rl.received_packs::numeric * pl.unit_price_vnd)
    FROM receipt_lines rl
    JOIN receipts r ON r.tenant_id = rl.tenant_id AND r.id = rl.receipt_id
    JOIN po_lines pl ON pl.tenant_id = rl.tenant_id AND pl.id = rl.po_line_id
    WHERE rl.disposition = 'ACCEPTED'), 0)::text,
  'acceptedInvoices', (SELECT count(*) FROM accepted_invoices),
  'invoicedVnd', COALESCE((SELECT sum(total_vnd) FROM accepted_invoices), 0)::text,
  'exceptions', (SELECT count(*) FROM supplier_invoices si
    JOIN orders o ON o.tenant_id = si.tenant_id AND o.id = si.purchase_order_id
    WHERE si.created_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
      AND si.created_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
      AND si.status IN ('EXCEPTION','CORRECTION_REQUIRED'))
) AS report FROM scope s;

-- name: AIQualityReport :one
WITH scope AS (
  SELECT sqlc.arg(from_day)::date AS from_day, sqlc.arg(to_day)::date AS to_day
), documents_in_window AS (
  SELECT d.* FROM documents d CROSS JOIN scope s
   WHERE d.created_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
     AND d.created_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
     AND d.status <> 'UPLOADING'
), decisions AS (
  SELECT m.* FROM match_decisions m CROSS JOIN scope s
  WHERE m.is_current AND m.created_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
    AND m.created_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
), usage AS (
  SELECT a.* FROM ai_usage_events a CROSS JOIN scope s
   WHERE a.created_at >= (s.from_day::timestamp AT TIME ZONE 'UTC')
     AND a.created_at < ((s.to_day + 1)::timestamp AT TIME ZONE 'UTC')
)
SELECT jsonb_build_object(
  'asOf', statement_timestamp(), 'startDate', s.from_day, 'endDate', s.to_day, 'mode', 'OPERATIONAL',
  'documents', (SELECT count(*) FROM documents_in_window),
  'currentMatchDecisions', (SELECT count(*) FROM decisions),
  'autoMatched', (SELECT count(*) FROM decisions WHERE decision = 'AUTO_MATCHED'),
  'humanReview', (SELECT count(*) FROM decisions WHERE decision = 'NEEDS_REVIEW'),
  'aiCalls', (SELECT count(*) FROM usage WHERE status <> 'BUDGET_BLOCKED'),
  'inputTokens', COALESCE((SELECT sum(input_tokens) FROM usage), 0)::text,
  'outputTokens', COALESCE((SELECT sum(output_tokens) FROM usage), 0)::text,
  'estimatedCostMicroUsd', COALESCE((SELECT sum(estimated_cost_micro_usd) FROM usage), 0)::text,
  'p95ProviderLatencyMs', (SELECT percentile_disc(0.95) WITHIN GROUP (ORDER BY latency_ms)
                           FROM usage WHERE status <> 'BUDGET_BLOCKED')
) AS report FROM scope s;
