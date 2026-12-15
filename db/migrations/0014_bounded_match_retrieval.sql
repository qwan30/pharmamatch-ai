-- +goose Up
CREATE INDEX match_sku_code ON product_skus(tenant_id, upper(btrim(sku_code))) WHERE status = 'ACTIVE';
CREATE INDEX match_verified_barcode ON product_identifiers(tenant_id, upper(btrim(value)))
 WHERE verified AND revoked_at IS NULL AND kind IN ('BARCODE', 'GTIN');
CREATE INDEX match_generic_lookup ON sku_revisions USING gin(lower(generic_name) gin_trgm_ops);

-- +goose Down
DROP INDEX match_generic_lookup, match_verified_barcode, match_sku_code;
