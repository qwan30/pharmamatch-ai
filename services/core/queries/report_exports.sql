-- name: CreateReportExport :exec
INSERT INTO report_exports (id, tenant_id, actor_id, job_id, filters)
VALUES ($1, $2, $3, $4, $5);

-- name: GetReportExport :one
SELECT e.id, e.actor_id, e.job_id, e.filters, e.created_at, e.expires_at, e.object_key, e.sha256,
  j.version, CASE WHEN e.expires_at <= statement_timestamp() THEN 'EXPIRED' ELSE j.state END::text AS state
FROM report_exports e
JOIN jobs j ON j.tenant_id = e.tenant_id AND j.id = e.job_id
WHERE e.id = $1 AND e.actor_id = $2;

-- name: ListReportExports :many
SELECT jsonb_build_object(
 'id', e.id, 'jobId', e.job_id, 'version', j.version, 'filters', e.filters,
 'createdAt', e.created_at, 'expiresAt', e.expires_at,
 'state', CASE WHEN e.expires_at <= statement_timestamp() THEN 'EXPIRED' ELSE j.state END
) FROM report_exports e
JOIN jobs j ON j.tenant_id = e.tenant_id AND j.id = e.job_id
WHERE e.actor_id = sqlc.arg(actor_id)
  AND (sqlc.arg(after_id)::uuid = '00000000-0000-0000-0000-000000000000'::uuid
   OR (e.created_at, e.id) < (SELECT prev.created_at, prev.id FROM report_exports prev WHERE prev.id = sqlc.arg(after_id)::uuid))
ORDER BY e.created_at DESC, e.id DESC
LIMIT sqlc.arg(page_size);

-- name: AttachReportExport :execrows
UPDATE report_exports SET object_key = $2, sha256 = $3
WHERE id = $1 AND object_key IS NULL AND expires_at > clock_timestamp();

-- name: ProcurementExportOrders :many
SELECT po.po_no, sup.name AS supplier, wh.name AS warehouse, po.status,
 (po.created_at AT TIME ZONE 'UTC')::date::text AS order_date,
 po.total_vnd::text AS total_vnd
FROM purchase_orders po
JOIN suppliers sup ON sup.tenant_id = po.tenant_id AND sup.id = po.supplier_id
JOIN warehouses wh ON wh.tenant_id = po.tenant_id AND wh.id = po.warehouse_id
WHERE po.created_at >= (sqlc.arg(from_day)::date::timestamp AT TIME ZONE 'UTC')
 AND po.created_at < ((sqlc.arg(to_day)::date + 1)::timestamp AT TIME ZONE 'UTC')
 AND (sqlc.narg(warehouse_id)::uuid IS NULL OR po.warehouse_id = sqlc.narg(warehouse_id)::uuid)
 AND (sqlc.narg(supplier_id)::uuid IS NULL OR po.supplier_id = sqlc.narg(supplier_id)::uuid)
 AND (sqlc.arg(status_filter)::text = '' OR po.status = sqlc.arg(status_filter)::text)
ORDER BY po.created_at, po.id
LIMIT 10001;
