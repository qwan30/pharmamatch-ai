-- +goose Up
WITH legacy_names AS (
 SELECT left(replace(id::text, '-', ''), 12) AS suffix
 FROM catalog_index_generations
 GROUP BY 1
 HAVING count(*) = 1
)
UPDATE catalog_index_generations AS g
SET collection_name = 'pm_catalog_v1_gen_' || legacy_names.suffix
FROM legacy_names
WHERE left(replace(g.id::text, '-', ''), 12) = legacy_names.suffix
  AND g.collection_name = 'pm_catalog_v1_' || left(replace(g.tenant_id::text, '-', ''), 12) || '_gen_' || g.generation_no::text;

GRANT UPDATE(collection_name) ON catalog_index_generations TO pharmamatch_app;

-- +goose StatementBegin
CREATE FUNCTION pm_catalog_projection_tenants() RETURNS TABLE(tenant_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
 SELECT DISTINCT g.tenant_id FROM public.catalog_index_generations g ORDER BY g.tenant_id
$$;
-- +goose StatementEnd

REVOKE ALL ON FUNCTION pm_catalog_projection_tenants() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pm_catalog_projection_tenants() TO pharmamatch_login;

-- +goose Down
DROP FUNCTION pm_catalog_projection_tenants();
REVOKE UPDATE(collection_name) ON catalog_index_generations FROM pharmamatch_app;
