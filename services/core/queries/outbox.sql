-- name: InsertOutboxEvent :one
INSERT INTO outbox_events(
 tenant_id, event_id, aggregate_type, aggregate_id, aggregate_version,
 event_type, schema_version, job_id, queue, payload, traceparent, available_at
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12
) RETURNING id, tenant_id, event_id, aggregate_type, aggregate_id, aggregate_version,
 event_type, schema_version, job_id, queue, payload, traceparent, status,
 available_at, claim_owner, claim_until, publish_attempts, published_at, created_at;

-- name: ClaimDueOutboxEvents :many
UPDATE outbox_events
SET status = 'CLAIMED',
    claim_owner = sqlc.arg(owner)::text,
    claim_until = clock_timestamp() + make_interval(secs => sqlc.arg(claim_seconds)::int),
    publish_attempts = publish_attempts + 1
WHERE id IN (
  SELECT id FROM outbox_events
  WHERE status = 'UNPUBLISHED' AND available_at <= clock_timestamp()
  ORDER BY available_at ASC, id ASC
  LIMIT sqlc.arg(batch_size)::int
  FOR UPDATE SKIP LOCKED
)
RETURNING id, tenant_id, event_id, aggregate_type, aggregate_id, aggregate_version,
 event_type, schema_version, job_id, queue, payload, traceparent, status,
 available_at, claim_owner, claim_until, publish_attempts, published_at, created_at;

-- name: MarkOutboxPublished :exec
UPDATE outbox_events
SET status = 'PUBLISHED',
    claim_owner = NULL,
    claim_until = NULL,
    published_at = clock_timestamp()
WHERE id = $1 AND status = 'CLAIMED' AND claim_owner = $2;

-- name: ReleaseOutboxForRetry :exec
UPDATE outbox_events
SET status = 'UNPUBLISHED',
    claim_owner = NULL,
    claim_until = NULL,
    available_at = clock_timestamp() + make_interval(secs => sqlc.arg(backoff_seconds)::int)
WHERE id = $1 AND status = 'CLAIMED' AND claim_owner = $2;

-- name: ResetStaleOutboxClaims :exec
UPDATE outbox_events
SET status = 'UNPUBLISHED',
    claim_owner = NULL,
    claim_until = NULL,
    available_at = clock_timestamp()
WHERE status = 'CLAIMED' AND claim_until <= clock_timestamp();
