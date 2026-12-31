-- name: GetOrgTokenLimit :one
SELECT token_limit FROM organizations WHERE id = $1 FOR SHARE;

-- name: EnsureDailyBudget :exec
INSERT INTO ai_daily_budgets(tenant_id, budget_day, daily_token_cap)
VALUES ($1, $2, $3)
ON CONFLICT (tenant_id, budget_day) DO UPDATE SET
 daily_token_cap = EXCLUDED.daily_token_cap,
 updated_at = now();

-- name: LockDailyBudget :one
SELECT id, tenant_id, budget_day, daily_token_cap, reserved_tokens, used_input_tokens, used_output_tokens, version
FROM ai_daily_budgets
WHERE budget_day = $1 FOR UPDATE;

-- name: GetDailyBudget :one
SELECT id, tenant_id, budget_day, daily_token_cap, reserved_tokens, used_input_tokens, used_output_tokens, version
FROM ai_daily_budgets
WHERE budget_day = $1;

-- name: AddReservedTokens :one
UPDATE ai_daily_budgets
SET reserved_tokens = reserved_tokens + $1,
    updated_at = now(),
    version = version + 1
WHERE id = $2
RETURNING id, budget_day, daily_token_cap, reserved_tokens, used_input_tokens, used_output_tokens, version;

-- name: AddUsedTokens :exec
UPDATE ai_daily_budgets
SET used_input_tokens = used_input_tokens + $1,
    used_output_tokens = used_output_tokens + $2,
    updated_at = now(),
    version = version + 1
WHERE budget_day = $3;

-- name: DocumentRunExists :one
SELECT EXISTS(SELECT 1 FROM document_runs WHERE id = $1)::boolean;

-- name: InsertAiUsageEvent :one
INSERT INTO ai_usage_events(
 tenant_id, document_id, job_id, run_id, call_id, attempt_no, attempt_count, stage, provider, model, prompt_version,
 status, input_tokens, output_tokens, cache_tokens, latency_ms, estimated_cost_micro_usd,
 fallback_used, fallback_reason, repair_used, policy_version, error_code
) VALUES (
 $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22
)
ON CONFLICT (tenant_id, call_id, attempt_no) DO NOTHING
RETURNING id, document_id, job_id, run_id, call_id, attempt_no, attempt_count, stage, provider, model, prompt_version,
 status, input_tokens, output_tokens, cache_tokens, latency_ms, estimated_cost_micro_usd,
 fallback_used, fallback_reason, repair_used, policy_version, error_code, created_at;

-- name: GetAiUsageEventByCall :one
SELECT id, document_id, job_id, run_id, call_id, attempt_no, attempt_count, stage, provider, model, prompt_version,
 status, input_tokens, output_tokens, cache_tokens, latency_ms, estimated_cost_micro_usd,
 fallback_used, fallback_reason, repair_used, policy_version, error_code, created_at
FROM ai_usage_events
WHERE call_id = $1 AND attempt_no = $2;

-- name: ListAiUsageEvents :many
SELECT id, document_id, job_id, run_id, call_id, attempt_no, attempt_count, stage, provider, model, prompt_version,
 status, input_tokens, output_tokens, cache_tokens, latency_ms, estimated_cost_micro_usd,
 fallback_used, fallback_reason, repair_used, policy_version, error_code, created_at
FROM ai_usage_events
WHERE id > sqlc.arg(after_id)::uuid
  AND (sqlc.arg(day_filter)::text = '' OR (created_at AT TIME ZONE 'UTC')::date = NULLIF(sqlc.arg(day_filter)::text, '')::date)
  AND (sqlc.arg(stage_filter)::text = '' OR stage = sqlc.arg(stage_filter)::text)
ORDER BY id
LIMIT sqlc.arg(page_size)::int;

-- name: SummarizeAiUsageForDay :one
SELECT
 COUNT(*)::bigint AS total_calls,
 COALESCE(SUM(input_tokens), 0)::bigint AS sum_input_tokens,
 COALESCE(SUM(output_tokens), 0)::bigint AS sum_output_tokens,
 COALESCE(SUM(estimated_cost_micro_usd), 0)::bigint AS sum_cost_micro_usd
FROM ai_usage_events
WHERE (created_at AT TIME ZONE 'UTC')::date = $1
  AND (sqlc.arg(stage_filter)::text = '' OR stage = sqlc.arg(stage_filter)::text);
