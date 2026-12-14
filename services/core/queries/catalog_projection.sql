-- name: ListCatalogProjectionGenerations :many
SELECT g.id, g.collection_name, g.status,
       COALESCE(job.fence_token, 0)::bigint AS fence_token,
       COALESCE(job.state, '') AS job_state
FROM catalog_index_generations g
LEFT JOIN LATERAL (
 SELECT j.fence_token, j.state
 FROM jobs j
 WHERE j.tenant_id = g.tenant_id AND j.entity_id = g.id
   AND j.entity_type = 'CATALOG_INDEX' AND j.stage = 'CATALOG_INDEX_REBUILD'
 ORDER BY j.generation DESC, j.created_at DESC, j.id DESC
 LIMIT 1
) job ON true
ORDER BY g.generation_no DESC;
