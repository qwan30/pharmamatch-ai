-- name: CreateCopilotThread :one
INSERT INTO copilot_threads (tenant_id, owner_id, title)
VALUES ($1, $2, $3)
RETURNING id, title, version, created_at, updated_at;

-- name: GetCopilotThread :one
SELECT id, title, version, created_at, updated_at
FROM copilot_threads WHERE id = $1 AND owner_id = $2 AND deleted_at IS NULL;

-- name: ListCopilotThreads :many
SELECT id, title, version, created_at, updated_at
FROM copilot_threads
WHERE owner_id = $1 AND deleted_at IS NULL AND id > $2
ORDER BY id
LIMIT $3;

-- name: DeleteCopilotThread :one
UPDATE copilot_threads
SET deleted_at = clock_timestamp(), updated_at = clock_timestamp(), version = version + 1
WHERE id = $1 AND owner_id = $2 AND version = $3 AND deleted_at IS NULL
RETURNING id, title, version, created_at, updated_at;

-- name: CreateCopilotMessage :one
INSERT INTO copilot_messages (tenant_id, thread_id, actor_id, message, locale, created_at, deadline, events)
SELECT t.tenant_id, t.id, t.owner_id, sqlc.arg(message), sqlc.arg(locale),
      statement_timestamp(), statement_timestamp() + INTERVAL '45 seconds', sqlc.arg(events)
FROM copilot_threads t
WHERE t.id = sqlc.arg(thread_id) AND t.owner_id = sqlc.arg(actor_id) AND t.deleted_at IS NULL
AND 2 > (SELECT COUNT(*) FROM copilot_messages m
         WHERE m.tenant_id = t.tenant_id AND m.actor_id = t.owner_id
           AND m.state = 'RUNNING' AND m.deadline > clock_timestamp())
AND 10 > (SELECT COUNT(*) FROM copilot_messages m
          WHERE m.tenant_id = t.tenant_id AND m.actor_id = t.owner_id
            AND m.created_at > clock_timestamp() - INTERVAL '1 minute')
RETURNING id, thread_id, message, locale, state, version, events, created_at, deadline;

-- name: GetCopilotMessage :one
SELECT m.id, m.thread_id, m.message, m.locale, m.state, m.version, m.events, m.created_at, m.deadline
FROM copilot_messages m
JOIN copilot_threads t ON t.tenant_id = m.tenant_id AND t.id = m.thread_id
WHERE m.id = $1 AND m.thread_id = $2 AND m.actor_id = $3 AND t.deleted_at IS NULL;

-- name: ListCopilotMessages :many
SELECT m.id, m.thread_id, m.message, m.locale, m.state, m.version, m.events, m.created_at, m.deadline
FROM copilot_messages m
JOIN copilot_threads t ON t.tenant_id = m.tenant_id AND t.id = m.thread_id
WHERE m.thread_id = $1 AND m.actor_id = $2 AND t.deleted_at IS NULL
ORDER BY m.created_at DESC, m.id
LIMIT 50;

-- name: CancelCopilotMessage :one
UPDATE copilot_messages m
SET state = 'CANCELLED', version = m.version + 1,
    events = m.events || jsonb_build_array(sqlc.arg(event)::jsonb ||
        jsonb_build_object('id', jsonb_array_length(m.events) + 1))
FROM copilot_threads t
WHERE t.tenant_id = m.tenant_id AND t.id = m.thread_id AND t.deleted_at IS NULL
  AND m.id = sqlc.arg(id) AND m.thread_id = sqlc.arg(thread_id) AND m.actor_id = sqlc.arg(actor_id)
  AND m.version = sqlc.arg(version) AND m.state = 'RUNNING'
RETURNING m.id, m.thread_id, m.message, m.locale, m.state, m.version, m.events, m.created_at, m.deadline;

-- name: CancelProposalsForThread :exec
UPDATE action_proposals
SET state = 'CANCELLED', version = version + 1
WHERE thread_id = $1 AND actor_id = $2 AND state = 'PENDING_CONFIRMATION';

-- name: GetCopilotProposal :one
SELECT p.id, p.thread_id, p.version, p.state, p.preview, p.purchase_order_id, p.expires_at
FROM action_proposals p
JOIN copilot_threads t ON t.tenant_id = p.tenant_id AND t.id = p.thread_id
WHERE p.id = $1 AND p.actor_id = $2 AND t.deleted_at IS NULL;

-- name: LockCopilotProposal :one
SELECT p.id, p.thread_id, p.turn_id, p.version, p.state, p.preview, p.inputs, p.expected_hash,
       p.purchase_order_id, p.expires_at, p.expires_at <= clock_timestamp() AS expired
FROM action_proposals p
JOIN copilot_threads t ON t.tenant_id = p.tenant_id AND t.id = p.thread_id
WHERE p.id = $1 AND p.actor_id = $2 AND t.deleted_at IS NULL
FOR UPDATE OF p;

-- name: ReserveCopilotTool :one
UPDATE copilot_messages m
SET tools_started = m.tools_started + 1, tools_in_flight = m.tools_in_flight + 1,
    version = m.version + 1,
    events = m.events || jsonb_build_array(sqlc.arg(event)::jsonb ||
        jsonb_build_object('id', jsonb_array_length(m.events) + 1))
FROM copilot_threads t
WHERE t.tenant_id = m.tenant_id AND t.id = m.thread_id AND t.deleted_at IS NULL
  AND m.id = sqlc.arg(turn_id) AND m.thread_id = sqlc.arg(thread_id) AND m.actor_id = sqlc.arg(actor_id)
  AND m.state = 'RUNNING' AND m.deadline > clock_timestamp()
  AND m.tools_started < 6 AND m.tools_in_flight < 2
RETURNING m.id;

-- name: InsertCopilotToolRun :one
INSERT INTO copilot_tool_runs (tenant_id, turn_id, tool_name, request_key, input_hash)
VALUES ($1, $2, $3, $4, $5)
RETURNING id;

-- name: FindCopilotToolRun :one
SELECT id, input_hash, state, result
FROM copilot_tool_runs WHERE turn_id = $1 AND request_key = $2;

-- name: GetCopilotDraftPreview :one
SELECT result FROM copilot_tool_runs
WHERE id = $1 AND turn_id = $2 AND tool_name = 'preview_purchase_draft' AND state = 'SUCCEEDED';

-- name: FinishCopilotToolRun :execrows
UPDATE copilot_tool_runs
SET result = sqlc.arg(result), state = sqlc.arg(state), finished_at = clock_timestamp()
WHERE id = sqlc.arg(id) AND turn_id = sqlc.arg(turn_id) AND state = 'RUNNING';

-- name: RecordCopilotToolCompletion :one
UPDATE copilot_messages
SET tools_in_flight = tools_in_flight - 1, version = version + 1,
    events = events || jsonb_build_array(sqlc.arg(event)::jsonb ||
        jsonb_build_object('id', jsonb_array_length(events) + 1))
WHERE id = sqlc.arg(turn_id)
  AND state = 'RUNNING' AND deadline > clock_timestamp() AND tools_in_flight > 0
RETURNING id;

-- name: AppendCopilotEvent :one
UPDATE copilot_messages
SET events = events || jsonb_build_array(sqlc.arg(event)::jsonb ||
        jsonb_build_object('id', jsonb_array_length(events) + 1)),
    version = version + 1
WHERE id = sqlc.arg(turn_id) AND state = 'RUNNING' AND deadline > clock_timestamp()
RETURNING id;

-- name: FinishCopilotTurn :one
UPDATE copilot_messages m
SET state = sqlc.arg(state), version = m.version + 1, tools_in_flight = 0,
    events = m.events || jsonb_build_array(sqlc.arg(event)::jsonb ||
        jsonb_build_object('id', jsonb_array_length(m.events) + 1))
FROM copilot_threads t
WHERE t.tenant_id = m.tenant_id AND t.id = m.thread_id AND t.deleted_at IS NULL
  AND m.id = sqlc.arg(turn_id) AND m.actor_id = sqlc.arg(actor_id)
  AND m.state = 'RUNNING'
  AND (sqlc.arg(state) = 'FAILED' OR m.deadline > clock_timestamp())
RETURNING m.version;

-- name: CreateCopilotProposal :one
INSERT INTO action_proposals (
 tenant_id, thread_id, turn_id, actor_id, preview_run_id, expected_hash, inputs, preview, created_at, expires_at
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, statement_timestamp(), statement_timestamp() + INTERVAL '5 minutes')
RETURNING id, thread_id, version, state, preview, purchase_order_id, expires_at;

-- name: GetCurrentCopilotOffer :one
SELECT o.id AS offer_id, r.id AS revision_id, r.price_vnd_per_order_pack, r.tax_bps,
       r.discount_vnd, r.shipping_vnd, r.moq, r.available_qty_snapshot, p.sku_code, s.name AS supplier_name
FROM offer_revisions r
JOIN supplier_offers o ON o.tenant_id = r.tenant_id AND o.id = r.offer_id AND o.current_revision_id = r.id
JOIN suppliers s ON s.tenant_id = o.tenant_id AND s.id = o.supplier_id
JOIN product_skus p ON p.tenant_id = o.tenant_id AND p.id = o.sku_id AND p.current_revision_id = r.sku_revision_id
JOIN sku_revisions sr ON sr.tenant_id = p.tenant_id AND sr.id = p.current_revision_id
WHERE r.id = sqlc.arg(revision_id) AND o.supplier_id = sqlc.arg(supplier_id)
  AND o.sku_id = sqlc.arg(sku_id) AND r.sku_revision_id = sqlc.arg(sku_revision_id)
  AND p.status = 'ACTIVE' AND o.status = 'ACTIVE' AND s.status = 'ACTIVE'
  AND sr.order_unit = r.order_unit AND sr.base_units_per_order_pack = r.base_units_per_order_pack
  AND (clock_timestamp() AT TIME ZONE 'UTC')::date BETWEEN r.valid_from AND r.valid_to
FOR SHARE OF o, s, p;

-- name: ChangeCopilotProposal :one
UPDATE action_proposals
SET state = $1, purchase_order_id = $2, version = version + 1
WHERE id = $3 AND actor_id = $4 AND state = 'PENDING_CONFIRMATION' AND version = $5
  AND expires_at > clock_timestamp()
RETURNING id, thread_id, version, state, preview, purchase_order_id, expires_at;

-- name: GetWeeklyInventoryDigest :many
SELECT il.id AS lot_id, il.sku_id, il.disposition, il.expiry_date::text AS expiry_date,
       il.version AS lot_version,
       COALESCE(sb.version, 0)::bigint AS balance_version,
       COALESCE(sb.physical_base_units, 0)::bigint AS physical_base_units
FROM inventory_lots il
LEFT JOIN stock_balances sb ON sb.tenant_id = il.tenant_id AND sb.lot_id = il.id
WHERE il.warehouse_id = $1
ORDER BY il.id ASC;

-- name: ListWeeklyOpenPurchaseRequestLines :many
SELECT pr.id AS request_id, pr.request_no, pr.version AS request_version, pr.status AS request_status,
       pr.warehouse_id, COALESCE(COALESCE(prl.need_by_date, pr.need_by_date)::text, '')::text AS effective_need_by_date,
       prl.id AS request_line_id, prl.line_no, prl.sku_id, prl.sku_revision_id,
       p.sku_code, prl.order_unit, prl.base_units_per_order_pack,
       prl.requested_packs, prl.allocated_packs,
       (prl.requested_packs - prl.allocated_packs)::int AS remaining_packs
FROM purchase_requests pr
JOIN purchase_request_lines prl ON prl.tenant_id = pr.tenant_id AND prl.request_id = pr.id
JOIN product_skus p ON p.tenant_id = prl.tenant_id AND p.id = prl.sku_id
WHERE pr.warehouse_id = $1 AND (sqlc.arg(scope_request)::text = '' OR pr.id::text = sqlc.arg(scope_request)::text)
  AND pr.status IN ('OPEN', 'PARTIALLY_ALLOCATED')
  AND prl.requested_packs > prl.allocated_packs
ORDER BY pr.created_at ASC, pr.id ASC, prl.line_no ASC
LIMIT sqlc.arg(page_limit)::int;

-- name: ListWeeklyQuoteDocuments :many
SELECT d.id AS document_id, d.supplier_id, d.status, d.version,
       d.created_at AS recorded_at,
       COALESCE(dh.issue_date, '')::text AS issue_date
FROM documents d
LEFT JOIN LATERAL (
  SELECT h.issue_date
  FROM document_runs dr
  JOIN document_headers h ON h.tenant_id = dr.tenant_id AND h.run_id = dr.id
  WHERE dr.tenant_id = d.tenant_id AND dr.document_id = d.id AND dr.is_current = true
  ORDER BY h.revision_no DESC
  LIMIT 1
) dh ON true
WHERE d.declared_type = 'SUPPLIER_QUOTE'
  AND d.status NOT IN ('REJECTED','CANCELLED','UPLOADING')
  AND NOT EXISTS (SELECT 1 FROM portal_deliveries pd WHERE pd.tenant_id=d.tenant_id AND pd.document_id=d.id AND pd.state<>'RELEASED')
  AND d.created_at <= sqlc.arg(as_of)::timestamptz
  AND (
    EXISTS (
      SELECT 1 FROM supplier_offers o
      JOIN offer_revisions r ON r.tenant_id=o.tenant_id AND r.id=o.current_revision_id
      WHERE o.tenant_id=d.tenant_id AND o.sku_id=ANY(sqlc.arg(sku_ids)::uuid[])
        AND (r.source_document_id=d.id OR (d.status <> 'APPLIED' AND o.supplier_id=d.supplier_id))
    ) OR EXISTS (
      SELECT 1 FROM extracted_rows er
      JOIN match_decisions md ON md.tenant_id=er.tenant_id AND md.row_id=er.id AND md.is_current
      WHERE er.tenant_id=d.tenant_id AND er.document_id=d.id AND er.disposition <> 'EXCLUDED'
        AND md.selected_sku_id=ANY(sqlc.arg(sku_ids)::uuid[])
    )
  )
ORDER BY d.created_at ASC, d.id ASC
LIMIT sqlc.arg(page_limit)::int;

-- name: ListWeeklyActiveOffers :many
SELECT o.id AS offer_id, r.id AS offer_revision_id, o.supplier_id, o.status AS offer_status,
       v.status AS supplier_status, s.status AS sku_status, s.sku_code,
       o.sku_id, r.sku_revision_id, s.current_revision_id AS sku_current_revision_id,
       r.order_unit, r.base_units_per_order_pack,
       r.price_vnd_per_order_pack, r.tax_bps, r.discount_vnd, r.shipping_vnd,
       r.moq, r.available_qty_snapshot, r.valid_from::text AS valid_from, r.valid_to::text AS valid_to,
       r.lead_days, r.source_document_id, r.source_row_id,
       (NOT EXISTS(SELECT 1 FROM supplier_warehouses sw WHERE sw.tenant_id = o.tenant_id AND sw.supplier_id = o.supplier_id)
        OR EXISTS(SELECT 1 FROM supplier_warehouses sw WHERE sw.tenant_id = o.tenant_id AND sw.supplier_id = o.supplier_id AND sw.warehouse_id = sqlc.arg(warehouse_id)::uuid))::bool AS warehouse_eligible,
       (COALESCE(d.status = 'APPLIED' AND d.declared_type = 'SUPPLIER_QUOTE' AND d.supplier_id = o.supplier_id
   AND dr.is_current AND er.disposition <> 'EXCLUDED'
   AND md.decision IN ('AUTO_MATCHED','MANUAL_MATCHED')
   AND md.selected_sku_id = o.sku_id AND md.selected_sku_revision_id = r.sku_revision_id
   AND rr.unit_price_vnd > 0 AND rr.unit_price_vnd = r.price_vnd_per_order_pack
   AND COALESCE(rr.tax_bps, r.confirmed_tax_bps) = r.tax_bps
   AND rr.qty_packs = r.available_qty_snapshot, false)::bool
        AND sr.active AND sr.identity_signature NOT IN ('', 'UNKNOWN')
        AND s.current_revision_id = r.sku_revision_id
        AND sr.order_unit = r.order_unit
        AND sr.base_units_per_order_pack = r.base_units_per_order_pack
        AND NOT EXISTS(SELECT 1 FROM supplier_sku_mappings m WHERE m.tenant_id = o.tenant_id AND m.supplier_id = o.supplier_id AND m.status = 'VERIFIED' AND upper(m.supplier_sku_code) = upper(o.offer_key) AND (m.sku_id <> o.sku_id OR m.identity_signature <> sr.identity_signature)))::bool AS gates_passed
FROM supplier_offers o
JOIN offer_revisions r ON r.tenant_id = o.tenant_id AND r.id = o.current_revision_id
JOIN suppliers v ON v.tenant_id = o.tenant_id AND v.id = o.supplier_id
JOIN product_skus s ON s.tenant_id = o.tenant_id AND s.id = o.sku_id
JOIN sku_revisions sr ON sr.tenant_id = o.tenant_id AND sr.id = r.sku_revision_id
LEFT JOIN documents d ON d.tenant_id=o.tenant_id AND d.id=r.source_document_id
LEFT JOIN extracted_rows er ON er.tenant_id=d.tenant_id AND er.document_id=d.id AND er.id=r.source_row_id
LEFT JOIN document_runs dr ON dr.tenant_id=er.tenant_id AND dr.id=er.run_id
LEFT JOIN row_revisions rr ON rr.tenant_id=er.tenant_id AND rr.row_id=er.id AND rr.revision_no=er.current_revision_no
LEFT JOIN match_decisions md ON md.tenant_id=er.tenant_id AND md.row_id=er.id AND md.row_revision_id=rr.id AND md.is_current
WHERE o.sku_id = ANY(sqlc.arg(sku_ids)::uuid[])
ORDER BY o.sku_id ASC, r.price_vnd_per_order_pack ASC, r.id ASC
LIMIT sqlc.arg(page_limit)::int;
