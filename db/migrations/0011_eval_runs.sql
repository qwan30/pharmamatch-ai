-- +goose Up
CREATE TABLE eval_runs (
 id uuid PRIMARY KEY,
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 requested_by uuid NOT NULL,
 dataset_sha256 text NOT NULL CHECK (dataset_sha256 ~ '^[0-9a-f]{64}$'),
 config_sha256 text NOT NULL CHECK (config_sha256 ~ '^[0-9a-f]{64}$'),
 commit_sha text NOT NULL CHECK (commit_sha ~ '^[0-9a-f]{40}$'),
 manifest_sha256 text NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
 created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
 UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, id, manifest_sha256),
 FOREIGN KEY (tenant_id, requested_by) REFERENCES memberships(tenant_id, user_id)
);
CREATE TABLE eval_results (
 tenant_id uuid NOT NULL,
 run_id uuid NOT NULL,
 id uuid GENERATED ALWAYS AS (run_id) STORED,
 CONSTRAINT eval_results_tenant_identity UNIQUE (tenant_id, id),
 manifest_sha256 text NOT NULL,
 manifest_text text NOT NULL CHECK (octet_length(manifest_text) BETWEEN 2 AND 524288),
 recorded_at timestamptz NOT NULL DEFAULT statement_timestamp(),
 PRIMARY KEY (tenant_id, run_id),
 FOREIGN KEY (tenant_id, run_id, manifest_sha256) REFERENCES eval_runs(tenant_id, id, manifest_sha256),
 CHECK (encode(sha256(convert_to(manifest_text, 'UTF8')), 'hex') = manifest_sha256),
 CHECK (jsonb_typeof(manifest_text::jsonb) = 'object')
);
ALTER TABLE eval_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE eval_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON eval_runs TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON eval_runs TO pharmamatch_app;
ALTER TABLE eval_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE eval_results FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON eval_results TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON eval_results TO pharmamatch_app;

-- +goose Down
DROP TABLE eval_results;
DROP TABLE eval_runs;
