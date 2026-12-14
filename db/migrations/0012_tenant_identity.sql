-- +goose Up
-- Upgrade development databases already migrated before the composite IDs were added.
CREATE UNIQUE INDEX IF NOT EXISTS report_exports_tenant_identity ON report_exports (tenant_id, id);
ALTER TABLE eval_results ADD COLUMN IF NOT EXISTS id uuid GENERATED ALWAYS AS (run_id) STORED;
CREATE UNIQUE INDEX IF NOT EXISTS eval_results_tenant_identity ON eval_results (tenant_id, id);

-- +goose Down
-- Keep the same composite identities required by migrations 0010 and 0011.
SELECT 1;
