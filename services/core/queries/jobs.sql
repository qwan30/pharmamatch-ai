-- name: InsertJob :one
INSERT INTO jobs(
 tenant_id, entity_type, entity_id, run_id, stage, chunk_id, queue, state,
 generation, max_attempts, due_at, input_hash, payload, trace_id, traceparent, requested_by
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, 'PENDING',
 $8, $9, $10, $11, $12, $13, $14, $15
) RETURNING id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at;

-- name: GetJob :one
SELECT id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at
FROM jobs WHERE id = $1;

-- name: LockJobWithClock :one
SELECT id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at,
 (lease_until IS NOT NULL AND lease_until > clock_timestamp())::boolean AS lease_valid,
 (due_at <= clock_timestamp())::boolean AS is_due,
 clock_timestamp()::timestamptz AS db_now
FROM jobs WHERE id = $1 FOR UPDATE;

-- name: ClaimJobRow :one
UPDATE jobs
SET state = 'RUNNING',
    fence_token = fence_token + 1,
    attempt_count = attempt_count + 1,
    lease_owner = $1,
    lease_until = clock_timestamp() + make_interval(secs => sqlc.arg(lease_seconds)::int),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $2
RETURNING id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at;

-- name: InsertJobAttempt :one
INSERT INTO job_attempts(tenant_id, job_id, attempt_no, fence_token, worker_id, outcome, usage, started_at)
SELECT j.tenant_id, j.id, COALESCE((
  SELECT max(a.attempt_no) FROM job_attempts a WHERE a.tenant_id = j.tenant_id AND a.job_id = j.id
), 0) + 1, j.fence_token, j.lease_owner, 'RUNNING',
 jsonb_build_object('generation', j.generation, 'generationAttempt', j.attempt_count,
                    'queueWaitMs', GREATEST(0, floor(extract(epoch FROM j.updated_at - j.due_at) * 1000)::bigint)),
 j.updated_at
FROM jobs j WHERE j.id = sqlc.arg(job_id)::uuid AND j.state = 'RUNNING'
RETURNING id, job_id, attempt_no, fence_token, worker_id, outcome, error_code, error_message, started_at, finished_at;

-- name: HeartbeatJobRow :one
UPDATE jobs
SET lease_until = clock_timestamp() + make_interval(secs => sqlc.arg(lease_seconds)::int),
    updated_at = clock_timestamp()
WHERE id = $1
  AND state = 'RUNNING'
  AND lease_owner = $2
  AND fence_token = $3
  AND lease_until > clock_timestamp()
RETURNING id, fence_token, lease_owner, lease_until, state, version;

-- name: CompleteJobRow :one
UPDATE jobs
SET state = 'SUCCEEDED',
    lease_owner = NULL,
    lease_until = NULL,
    result_digest = $1,
    result = $2,
    last_error_code = NULL,
    last_error_message = NULL,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $3
  AND state = 'RUNNING'
  AND lease_owner = $4
  AND fence_token = $5
  AND lease_until > clock_timestamp()
RETURNING id, state, fence_token, attempt_count, updated_at, version;

-- name: FailJobRow :one
UPDATE jobs
SET state = $1,
    lease_owner = NULL,
    lease_until = NULL,
    due_at = $2,
    last_error_code = $3,
    last_error_message = $4,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $5
  AND state = 'RUNNING'
  AND lease_owner = $6
  AND fence_token = $7
  AND lease_until > clock_timestamp()
RETURNING id, state, fence_token, attempt_count, due_at, version;

-- name: FinishJobAttempt :exec
UPDATE job_attempts
SET outcome = $1,
    error_code = $2,
    error_message = $3,
    usage = usage || COALESCE(sqlc.narg(metrics)::jsonb, '{}'::jsonb),
    finished_at = clock_timestamp()
WHERE job_id = $4 AND fence_token = $5 AND outcome = 'RUNNING';

-- name: LatestDocumentJob :one
SELECT j.id FROM jobs j
JOIN documents d ON d.tenant_id = j.tenant_id AND d.id = j.entity_id
WHERE j.entity_id = $1 AND j.entity_type = 'DOCUMENT' AND d.retention_state = 'ACTIVE'
ORDER BY j.created_at DESC, j.id DESC
LIMIT 1;

-- name: CancelJobRow :one
UPDATE jobs
SET state = 'CANCELLED',
    fence_token = fence_token + 1,
    lease_owner = NULL,
    lease_until = NULL,
    last_error_code = 'CANCELLED',
    last_error_message = $1,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $2
  AND version = $3
  AND state IN ('PENDING', 'RETRY_WAIT', 'RUNNING')
RETURNING id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at;

-- name: CancelEntityActiveJobs :many
UPDATE jobs
SET state = 'CANCELLED',
    fence_token = fence_token + 1,
    lease_owner = NULL,
    lease_until = NULL,
    last_error_code = 'CANCELLED',
    last_error_message = $1,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE entity_id = $2
  AND state IN ('PENDING', 'RETRY_WAIT', 'RUNNING')
RETURNING id, fence_token;

-- name: CancelRunningAttemptsForEntity :exec
UPDATE job_attempts
SET outcome = 'CANCELLED',
    error_code = 'CANCELLED',
    error_message = $1,
    finished_at = clock_timestamp()
WHERE job_id = $2 AND outcome = 'RUNNING';

-- name: RetryJobRow :one
UPDATE jobs
SET state = 'PENDING',
    generation = generation + 1,
    fence_token = fence_token + 1,
    attempt_count = 0,
    lease_owner = NULL,
    lease_until = NULL,
    due_at = clock_timestamp(),
    last_dispatched_at = NULL,
    last_error_code = NULL,
    last_error_message = NULL,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $1
  AND version = $2
  AND state = 'DEAD_LETTER'
RETURNING id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at;

-- name: ListJobs :many
SELECT id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at
FROM jobs
WHERE (sqlc.arg(after_id)::uuid = '00000000-0000-0000-0000-000000000000'::uuid
   OR (created_at, id) < (SELECT prev.created_at, prev.id FROM jobs prev WHERE prev.id = sqlc.arg(after_id)::uuid))
  AND (sqlc.arg(state_filter)::text = '' OR state = sqlc.arg(state_filter)::text)
  AND (sqlc.arg(stage_filter)::text = '' OR stage = sqlc.arg(stage_filter)::text)
  AND (sqlc.arg(entity_filter)::text = '' OR entity_id = NULLIF(sqlc.arg(entity_filter)::text, '')::uuid)
ORDER BY created_at DESC, id DESC
LIMIT sqlc.arg(page_size)::int;

-- name: ListEntityJobs :many
SELECT id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at
FROM jobs
WHERE entity_id = $1
ORDER BY created_at DESC, id DESC;

-- name: MaxJobGenerationForEntityStage :one
SELECT COALESCE(MAX(generation), 0)::int AS max_gen
FROM jobs
WHERE entity_id = $1 AND stage = $2;

-- name: ListJobAttempts :many
SELECT id, job_id, attempt_no, fence_token, worker_id, outcome, error_code, error_message, started_at, finished_at
FROM job_attempts
WHERE job_id = $1
ORDER BY attempt_no ASC;

-- name: ListExpiredRunningJobs :many
SELECT id, tenant_id, version, entity_type, entity_id, run_id, stage, chunk_id,
 queue, state, generation, fence_token, attempt_count, max_attempts,
 lease_owner, lease_until, due_at, last_dispatched_at, input_hash, payload,
 result_digest, last_error_code, last_error_message, trace_id, traceparent,
 requested_by, created_at, updated_at
FROM jobs
WHERE state = 'RUNNING' AND lease_until <= clock_timestamp()
ORDER BY lease_until ASC
LIMIT 50
FOR UPDATE SKIP LOCKED;

-- name: ReclaimExpiredJob :one
UPDATE jobs
SET state = $1,
    fence_token = fence_token + 1,
    lease_owner = NULL,
    lease_until = NULL,
    due_at = $2,
    last_error_code = 'LEASE_EXPIRED',
    last_error_message = 'Worker lease expired before completion',
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id = $3 AND state = 'RUNNING' AND lease_until <= clock_timestamp()
RETURNING id, version, state, generation, fence_token, attempt_count, stage, queue, entity_type, entity_id, requested_by, trace_id, traceparent;

-- name: PromoteDueRetryJobs :many
UPDATE jobs
SET state = 'PENDING',
    last_dispatched_at = NULL,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE id IN (
  SELECT id FROM jobs
  WHERE state = 'RETRY_WAIT' AND due_at <= clock_timestamp()
  ORDER BY due_at ASC
  LIMIT 50
  FOR UPDATE SKIP LOCKED
)
RETURNING id, tenant_id, version, entity_type, entity_id, run_id, stage, queue, generation, trace_id, traceparent;

-- name: ListUnclaimedPendingJobsForRedrive :many
SELECT id, tenant_id, version, entity_type, entity_id, run_id, stage, queue, generation, trace_id, traceparent
FROM jobs
WHERE state = 'PENDING'
  AND due_at <= clock_timestamp()
  AND (
    (last_dispatched_at IS NULL AND updated_at <= clock_timestamp() - make_interval(secs => sqlc.arg(grace_seconds)::int))
    OR (last_dispatched_at IS NOT NULL AND last_dispatched_at <= clock_timestamp() - make_interval(secs => sqlc.arg(cooldown_seconds)::int))
  )
ORDER BY due_at ASC
LIMIT 25
FOR UPDATE SKIP LOCKED;

-- name: MarkJobDispatched :exec
UPDATE jobs
SET last_dispatched_at = clock_timestamp(),
    updated_at = clock_timestamp()
WHERE id = $1 AND state = 'PENDING';

-- name: RecordSystemAudit :exec
INSERT INTO audit_events(tenant_id, actor_type, actor_id, action, entity, entity_id, version, reason, diff, request_id, trace_id)
VALUES ($1, 'SYSTEM', $2, $3, $4, $5, $6, $7, $8, $9, $10);
