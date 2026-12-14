-- name: OperationsGauges :one
WITH movements AS (
    SELECT tenant_id, warehouse_id, lot_id, SUM(delta_base_units) AS units
    FROM stock_movements GROUP BY tenant_id, warehouse_id, lot_id
), index_inputs AS (
    SELECT updated_at FROM product_skus WHERE status IN ('ACTIVE','ARCHIVED')
    UNION ALL
    SELECT a.updated_at FROM product_aliases a
    JOIN product_skus s ON s.tenant_id = a.tenant_id AND s.id = a.sku_id
    WHERE s.status = 'ACTIVE' AND a.status IN ('VERIFIED','REVOKED','STALE')
), current_index AS (
    SELECT max(created_at) AS built FROM catalog_index_generations WHERE status = 'ACTIVE'
)
SELECT
    (SELECT count(*) FROM organizations) AS organizations_seen,
    (SELECT count(*) FROM stock_balances b FULL JOIN movements m USING (tenant_id, warehouse_id, lot_id)
        WHERE b.id IS NULL OR b.physical_base_units <> COALESCE(m.units, 0)) AS stock_mismatch,
    (SELECT GREATEST(0, EXTRACT(EPOCH FROM now() - MIN(available_at))) FROM outbox_events
        WHERE status IN ('UNPUBLISHED','CLAIMED'))::float8 AS outbox_lag,
    (SELECT GREATEST(0, EXTRACT(EPOCH FROM now() - MIN(s.updated_at))) FROM index_inputs s CROSS JOIN current_index i
        WHERE i.built IS NULL OR s.updated_at > i.built)::float8 AS index_stale,
    (SELECT COALESCE(MAX(CASE WHEN daily_token_cap = 0 THEN 1.0 ELSE
        (reserved_tokens::numeric + used_input_tokens + used_output_tokens) / daily_token_cap END),0)
        FROM ai_daily_budgets WHERE budget_day = (now() AT TIME ZONE 'UTC')::date)::float8 AS daily_ratio;

-- name: OperationsQueues :many
SELECT j.stage,
       count(*) FILTER (WHERE j.state IN ('PENDING','RETRY_WAIT')) AS waiting,
       count(*) FILTER (WHERE j.state = 'DEAD_LETTER') AS dead_letters,
       GREATEST(0,EXTRACT(EPOCH FROM now() - MIN(j.due_at) FILTER (WHERE j.state IN ('PENDING','RETRY_WAIT'))))::float8 AS oldest_age
FROM jobs j GROUP BY j.stage;

-- name: OperationsExpiredLeases :many
SELECT j.stage, count(*) AS expired FROM job_attempts a
JOIN jobs j ON j.tenant_id = a.tenant_id AND j.id = a.job_id
WHERE a.outcome = 'LEASE_EXPIRED' GROUP BY j.stage;

-- name: OperationsDecisions :many
SELECT decision, count(*) AS decisions FROM match_decisions WHERE is_current GROUP BY decision;

-- name: OperationsProviders :many
SELECT (CASE WHEN provider IN ('stub-primary','stub-fallback') THEN provider ELSE 'other' END)::text AS source,
       (CASE WHEN error_code = 'PROVIDER_429' THEN '429'
             WHEN error_code ~ '^PROVIDER_5[0-9][0-9]$' THEN right(error_code,3)
             WHEN status = 'SUCCEEDED' THEN 'success' ELSE 'other' END)::text AS outcome,
       count(*) AS calls, sum(input_tokens::numeric + output_tokens)::bigint AS tokens,
       sum(estimated_cost_micro_usd)::bigint AS micro_usd
FROM ai_usage_events WHERE status <> 'BUDGET_BLOCKED' GROUP BY 1,2;

-- name: OperationsEvents :many
SELECT 'order'::text AS family, split_part(event_type, '.', 2)::text AS category, count(*) AS samples
FROM outbox_events WHERE event_type IN ('purchase_order.submitted.v1','purchase_order.approved.v1',
   'purchase_order.dispatched.v1','purchase_order.closed.v1') GROUP BY 2
UNION ALL
SELECT 'invoice'::text, status::text, count(*) FROM supplier_invoices
WHERE status IN ('NEEDS_LINK','EXCEPTION','CORRECTION_REQUIRED') GROUP BY status
UNION ALL
SELECT 'tool'::text, 'denied'::text, count(*) FROM copilot_tool_runs WHERE state = 'DENIED'
UNION ALL
SELECT 'tool'::text, (CASE WHEN reason IN ('TOOL_SCOPE','ROLE_CHANGED','MEMBERSHIP_CHANGED')
    THEN reason ELSE 'other' END)::text, count(*) FROM audit_events WHERE action = 'denyCopilotTool' GROUP BY 2
UNION ALL
SELECT 'document'::text, outcome::text, count(*) FROM job_attempts a
JOIN jobs j ON a.tenant_id = j.tenant_id AND a.job_id = j.id
WHERE j.stage = 'DOCUMENT_EXTRACT' AND a.outcome <> 'RUNNING' GROUP BY outcome
UNION ALL
SELECT 'reason'::text, (CASE WHEN decision_reason IN ('VERIFIED_IDENTIFIER','CALIBRATED_AUTO',
   'HARD_GATE_CONFLICT','INDEX_UNAVAILABLE','NO_CANDIDATES') THEN decision_reason ELSE 'other' END)::text, count(*)
FROM match_decisions WHERE is_current GROUP BY 2;

-- name: OperationsDurations :many
WITH measurements AS (
    SELECT j.stage AS stage, extract(epoch FROM a.finished_at - a.started_at)::float8 AS duration_s
    FROM job_attempts a JOIN jobs j ON j.tenant_id = a.tenant_id AND j.id = a.job_id
    WHERE a.finished_at >= a.started_at
    UNION ALL
    SELECT 'APPROVAL', extract(epoch FROM decided_at - created_at)::float8
    FROM po_approval_steps WHERE decided_at >= created_at
)
SELECT stage, (CASE WHEN duration_s <= 0.1 THEN '0.1' WHEN duration_s <= 0.5 THEN '0.5'
        WHEN duration_s <= 1 THEN '1' WHEN duration_s <= 2 THEN '2'
        WHEN duration_s <= 5 THEN '5' WHEN duration_s <= 10 THEN '10'
        WHEN duration_s <= 30 THEN '30' WHEN duration_s <= 60 THEN '60'
        WHEN duration_s <= 300 THEN '300' WHEN duration_s <= 3600 THEN '3600'
        WHEN duration_s <= 86400 THEN '86400' ELSE '+Inf' END)::text AS upper_bound,
        count(*) AS samples, sum(duration_s)::float8 AS seconds
FROM measurements GROUP BY 1,2;
