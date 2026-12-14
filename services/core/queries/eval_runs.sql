-- name: CreateEvalRun :exec
INSERT INTO eval_runs (id, tenant_id, requested_by, dataset_sha256, config_sha256, commit_sha, manifest_sha256)
VALUES ($1, $2, $3, $4, $5, $6, $7);

-- name: GetEvalRun :one
SELECT r.*, e.recorded_at, e.manifest_text
FROM eval_runs r LEFT JOIN eval_results e ON e.tenant_id = r.tenant_id AND e.run_id = r.id
WHERE r.id = $1;

-- name: ListEvalRuns :many
SELECT jsonb_strip_nulls(jsonb_build_object(
 'id', r.id, 'version', CASE WHEN e.run_id IS NULL THEN 1 ELSE 2 END,
 'state', CASE WHEN e.run_id IS NULL THEN 'PENDING' ELSE 'RECORDED' END,
 'createdAt', r.created_at, 'recordedAt', e.recorded_at,
 'datasetSha256', r.dataset_sha256, 'configSha256', r.config_sha256,
 'commitSha', r.commit_sha, 'manifestSha256', r.manifest_sha256
)) FROM eval_runs r LEFT JOIN eval_results e ON e.tenant_id = r.tenant_id AND e.run_id = r.id
WHERE r.id > sqlc.arg(after_id)::uuid ORDER BY r.id LIMIT sqlc.arg(page_size);

-- name: RecordEvalResult :execrows
INSERT INTO eval_results (tenant_id, run_id, manifest_sha256, manifest_text)
VALUES ($1, $2, $3, $4)
ON CONFLICT (tenant_id, run_id) DO NOTHING;
