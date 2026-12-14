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
