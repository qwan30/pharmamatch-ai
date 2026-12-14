-- +goose Up
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE INDEX match_current_brand_knn
 ON sku_revisions USING gist(tenant_id, lower(brand) gist_trgm_ops(siglen=32)) WHERE active;
CREATE INDEX match_current_generic_knn
 ON sku_revisions USING gist(tenant_id, lower(generic_name) gist_trgm_ops(siglen=32)) WHERE active;
CREATE INDEX match_verified_alias_knn
 ON product_aliases USING gist(tenant_id, normalized_alias gist_trgm_ops(siglen=32)) WHERE status = 'VERIFIED';

-- +goose Down
DROP INDEX match_verified_alias_knn, match_current_generic_knn, match_current_brand_knn;
