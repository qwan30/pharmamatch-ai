-- name: RecordImpact :execrows
INSERT INTO impact_observations(id,tenant_id,actor_id,case_id,arm,measures)
SELECT sqlc.arg(id)::uuid, sqlc.arg(tenant_id)::uuid, sqlc.arg(actor_id)::uuid,
       sqlc.arg(case_id)::text, sqlc.arg(arm)::text, sqlc.arg(measures)::jsonb
WHERE NOT EXISTS (
 SELECT 1 FROM impact_observations i WHERE i.case_id=sqlc.arg(case_id)
 AND (i.measures->'rows' <> sqlc.arg(measures)::jsonb->'rows'
   OR i.measures->'knownDiscrepancies' <> sqlc.arg(measures)::jsonb->'knownDiscrepancies')
)
ON CONFLICT (tenant_id,case_id,arm) DO NOTHING;

-- name: ImpactCases :many
SELECT measures FROM impact_observations
WHERE created_at >= sqlc.arg(start_at)::timestamptz AND created_at < sqlc.arg(end_at)::timestamptz;

-- name: LiveImpact :one
WITH scope AS (
 SELECT sqlc.arg(start_at)::timestamptz AS lo, sqlc.arg(end_at)::timestamptz AS hi
), docs AS (
 SELECT d.tenant_id,d.id,d.created_at,
 CASE WHEN d.status IN ('READY','APPLIED') THEN greatest(
   (SELECT max(j.updated_at) FROM jobs j WHERE j.tenant_id=d.tenant_id AND j.entity_type='DOCUMENT'
    AND j.entity_id=d.id AND j.stage='MATCH_ROWS' AND j.state='SUCCEEDED'),
   (SELECT max(t.resolved_at) FROM review_tasks t WHERE t.tenant_id=d.tenant_id AND t.document_id=d.id)
 ) END AS ready_at
 FROM documents d CROSS JOIN scope s WHERE d.created_at>=s.lo AND d.created_at<s.hi AND d.status<>'UPLOADING'
), orders AS (
 SELECT po.created_at,(SELECT min(g.posted_at) FROM goods_receipts g WHERE g.tenant_id=po.tenant_id
 AND g.purchase_order_id=po.id AND g.status='POSTED' AND g.posted_at>=po.created_at) AS received_at
 FROM purchase_orders po CROSS JOIN scope s WHERE po.created_at>=s.lo AND po.created_at<s.hi
), reviews AS (
 SELECT t.created_at,t.resolved_at FROM review_tasks t CROSS JOIN scope s WHERE t.created_at>=s.lo AND t.created_at<s.hi
), decisions AS (
 SELECT m.decision,t.resolved_at FROM docs d
 JOIN document_runs r ON r.tenant_id=d.tenant_id AND r.document_id=d.id AND r.is_current
 JOIN extracted_rows e ON e.tenant_id=r.tenant_id AND e.run_id=r.id
 LEFT JOIN match_decisions m ON m.tenant_id=e.tenant_id AND m.row_id=e.id AND m.is_current
 LEFT JOIN review_tasks t ON t.tenant_id=e.tenant_id AND t.row_id=e.id
), usage AS (
 SELECT a.estimated_cost_micro_usd FROM ai_usage_events a CROSS JOIN scope s
 WHERE a.created_at>=s.lo AND a.created_at<s.hi AND a.status<>'BUDGET_BLOCKED'
)
SELECT jsonb_build_object(
 'documents',(SELECT count(*) FROM docs),
 'readyDocuments',(SELECT count(*) FROM docs WHERE ready_at>=created_at),
 'documentSeconds',(SELECT coalesce(round(sum(extract(epoch FROM ready_at-created_at))),0) FROM docs WHERE ready_at>=created_at),
 'orders',(SELECT count(*) FROM orders),
 'receivedOrders',(SELECT count(received_at) FROM orders),
 'orderSeconds',(SELECT coalesce(round(sum(extract(epoch FROM received_at-created_at))),0) FROM orders),
 'reviews',(SELECT count(*) FROM reviews),
 'resolvedReviews',(SELECT count(*) FROM reviews WHERE resolved_at>=created_at),
 'reviewSeconds',(SELECT coalesce(round(sum(extract(epoch FROM resolved_at-created_at))),0) FROM reviews WHERE resolved_at>=created_at),
 'rows',(SELECT count(*) FROM decisions),
 'autoMatched',(SELECT count(*) FROM decisions WHERE decision='AUTO_MATCHED'),
 'reviewed',(SELECT count(resolved_at) FROM decisions),
 'calls',(SELECT count(*) FROM usage),
 'estimatedMicroUsd',(SELECT coalesce(sum(estimated_cost_micro_usd),0)::text FROM usage)
) AS report;
