-- name: ResolveTraceJob :one
SELECT id, entity_type, entity_id FROM jobs WHERE id = $1;

-- name: ResolveTraceRequest :many
SELECT DISTINCT
  CASE WHEN d.id IS NOT NULL OR rt.id IS NOT NULL THEN 'DOCUMENT'
       WHEN j.id IS NOT NULL THEN j.entity_type ELSE 'REPORT_EXPORT' END AS entity_type,
  coalesce(d.id, rt.document_id, j.entity_id, e.entity_id)::uuid AS entity_id
FROM audit_events e
LEFT JOIN documents d ON d.tenant_id = e.tenant_id AND d.id = e.entity_id
 AND e.entity IN ('document', 'documents')
LEFT JOIN jobs j ON j.tenant_id = e.tenant_id AND j.id = e.entity_id
 AND e.entity IN ('job', 'jobs')
LEFT JOIN review_tasks rt ON rt.tenant_id = e.tenant_id AND rt.id = e.entity_id
 AND e.entity = 'review_task'
WHERE e.tenant_id = sqlc.arg(tenant_id) AND e.request_id = sqlc.arg(request_id)
 AND e.action <> 'denied'
 AND (d.id IS NOT NULL OR j.id IS NOT NULL OR rt.id IS NOT NULL OR
      (e.entity = 'report_export' AND EXISTS (
         SELECT 1 FROM jobs x WHERE x.tenant_id=e.tenant_id
         AND x.entity_type='REPORT_EXPORT' AND x.entity_id=e.entity_id)))
LIMIT 2;

-- name: TraceRequests :many
SELECT e.request_id, max(e.created_at) AS recorded_at
FROM audit_events e
WHERE e.tenant_id = sqlc.arg(tenant_id) AND e.request_id ~ '^[A-Za-z0-9._-]{1,80}$'
 AND e.action <> 'denied'
 AND ((e.entity_id = sqlc.arg(entity_id)::uuid AND (
       (sqlc.arg(entity_type)::text = 'DOCUMENT' AND e.entity IN ('document','documents'))
       OR (sqlc.arg(entity_type)::text = 'REPORT_EXPORT' AND e.entity = 'report_export')))
   OR (e.entity IN ('job','jobs') AND e.entity_id IN (
      SELECT j.id FROM jobs j WHERE j.tenant_id=e.tenant_id AND j.entity_type=sqlc.arg(entity_type)
       AND j.entity_id=sqlc.arg(entity_id)))
   OR (sqlc.arg(entity_type)::text='DOCUMENT' AND e.entity='review_task' AND e.entity_id IN (
      SELECT rt.id FROM review_tasks rt WHERE rt.tenant_id=e.tenant_id AND rt.document_id=sqlc.arg(entity_id))))
GROUP BY e.request_id ORDER BY recorded_at DESC, e.request_id
LIMIT 21;

-- name: TraceJobs :many
SELECT j.id, j.stage, j.state, j.run_id, j.trace_id, j.generation, j.created_at,
 j.version, a.history AS attempts
FROM (
 SELECT jj.* FROM jobs jj WHERE jj.tenant_id=sqlc.arg(tenant_id) AND jj.entity_type=sqlc.arg(entity_type)
  AND jj.entity_id=sqlc.arg(entity_id)
 ORDER BY (jj.id=sqlc.arg(selected_job)::uuid) DESC, jj.created_at DESC, jj.id DESC LIMIT 51
) j
CROSS JOIN LATERAL (
 SELECT coalesce(jsonb_agg(jsonb_build_object(
  'attemptNo', s.attempt_no, 'outcome', s.outcome, 'startedAt', s.started_at, 'finishedAt', s.finished_at,
  'errorCode', s.error_code, 'usage', s.usage
 ) ORDER BY s.attempt_no DESC), '[]'::jsonb)::jsonb AS history
 FROM (
  SELECT ja.attempt_no, ja.outcome, ja.started_at, ja.finished_at, ja.error_code, ja.usage
  FROM job_attempts ja WHERE ja.tenant_id=j.tenant_id AND ja.job_id=j.id
  ORDER BY ja.attempt_no DESC LIMIT 21
 ) s
) a
ORDER BY j.created_at DESC, j.id DESC;

-- name: TraceDocument :one
SELECT d.status, d.declared_type, d.page_count, d.size_bytes, d.version,
 dr.id AS run_id, dr.extraction_method, dr.parser_version, dr.model_version,
 dr.confidence_bps, mr.retrieval_degraded,
 ARRAY(SELECT DISTINCT i->>'code' FROM jsonb_array_elements(dr.issues) i
       WHERE i->>'scope' NOT LIKE 'row:%' AND i->>'severity'='BLOCKING'
       ORDER BY 1 LIMIT 32)::text[] AS document_reasons
FROM documents d
LEFT JOIN document_runs dr ON dr.tenant_id=d.tenant_id AND dr.document_id=d.id AND dr.is_current
LEFT JOIN match_runs mr ON mr.tenant_id=d.tenant_id AND mr.document_run_id=dr.id AND mr.is_current
WHERE d.id=$1;

-- name: TraceRows :many
SELECT er.ordinal, rv.confidence_bps, cardinality(rv.evidence_ids)::int AS evidence_count,
 (rv.issues || coalesce(md.reason_codes, '{}'))::text[] AS reasons, md.decision,
 coalesce(md.used_exact_fast_path, false)::bool AS exact,
 coalesce(c.candidate_count,0)::int AS candidate_count, coalesce(c.top_score,0)::int AS top_score, c.gates
FROM extracted_rows er
JOIN row_revisions rv ON rv.tenant_id=er.tenant_id AND rv.row_id=er.id AND rv.revision_no=er.current_revision_no
LEFT JOIN match_decisions md ON md.tenant_id=er.tenant_id AND md.row_revision_id=rv.id AND md.is_current
LEFT JOIN LATERAL (
 SELECT count(*) OVER ()::int AS candidate_count, mc.reranker_score_bps AS top_score, mc.gates
 FROM match_candidates mc
 WHERE mc.tenant_id=er.tenant_id AND mc.match_run_id=md.match_run_id AND mc.row_id=er.id AND mc.row_revision_id=rv.id
 ORDER BY mc.rank_ordinal, mc.id LIMIT 1
) c ON true
WHERE er.run_id=$1
ORDER BY er.ordinal, er.id LIMIT 101;

-- name: TraceRowCount :one
SELECT count(*)::bigint FROM extracted_rows WHERE run_id=$1;

-- name: TraceUsage :one
SELECT count(*)::bigint AS calls, coalesce(sum(u.input_tokens),0)::bigint AS input_tokens,
 coalesce(sum(u.output_tokens),0)::bigint AS output_tokens,
 coalesce(sum(least(u.cache_tokens,u.input_tokens)),0)::bigint AS cache_tokens,
 coalesce(sum(u.estimated_cost_micro_usd),0)::bigint AS cost,
 count(*) FILTER (WHERE u.fallback_used)::bigint AS fallback_calls,
 count(*) FILTER (WHERE u.repair_used)::bigint AS repair_calls
FROM ai_usage_events u
WHERE u.tenant_id=sqlc.arg(tenant_id) AND (
 (sqlc.arg(entity_type)::text='DOCUMENT' AND u.document_id=sqlc.arg(entity_id)::uuid) OR
 (u.document_id IS NULL AND u.job_id IN (SELECT j.id FROM jobs j WHERE j.tenant_id=u.tenant_id
     AND j.entity_type=sqlc.arg(entity_type) AND j.entity_id=sqlc.arg(entity_id)))
);

-- name: TraceProviderCalls :many
SELECT u.job_id, u.provider, u.model, u.status, u.latency_ms, u.attempt_no,
 u.fallback_used, u.repair_used, u.error_code, u.input_tokens, u.output_tokens,
 least(u.cache_tokens,u.input_tokens)::bigint AS cache_tokens, u.estimated_cost_micro_usd
FROM ai_usage_events u
WHERE u.tenant_id=sqlc.arg(tenant_id) AND (
 (sqlc.arg(entity_type)::text='DOCUMENT' AND u.document_id=sqlc.arg(entity_id)::uuid) OR
 (u.document_id IS NULL AND u.job_id IN (SELECT j.id FROM jobs j WHERE j.tenant_id=u.tenant_id
     AND j.entity_type=sqlc.arg(entity_type) AND j.entity_id=sqlc.arg(entity_id)))
)
ORDER BY u.created_at DESC, u.id DESC LIMIT 51;
