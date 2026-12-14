-- +goose Up
CREATE TABLE report_exports (
 id uuid PRIMARY KEY,
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 actor_id uuid NOT NULL,
 job_id uuid NOT NULL,
 filters jsonb NOT NULL CHECK (jsonb_typeof(filters) = 'object'),
 object_key text,
 sha256 text CHECK (sha256 ~ '^[a-f0-9]{64}$'),
 created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
 expires_at timestamptz NOT NULL DEFAULT statement_timestamp() + INTERVAL '24 hours',
 CHECK ((object_key IS NULL) = (sha256 IS NULL)),
 CHECK (object_key IS NULL OR object_key LIKE 'tenants/' || tenant_id::text || '/report-exports/' || id::text || '/%'),
 CHECK (expires_at > created_at),
 FOREIGN KEY (tenant_id, actor_id) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id),
 CONSTRAINT report_exports_tenant_identity UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, job_id)
);
CREATE INDEX report_exports_by_actor ON report_exports(tenant_id, actor_id, id);
ALTER TABLE report_exports ENABLE ROW LEVEL SECURITY;
ALTER TABLE report_exports FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON report_exports TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON report_exports TO pharmamatch_app;
GRANT UPDATE (object_key, sha256) ON report_exports TO pharmamatch_app;

-- +goose Down
DROP TABLE report_exports;
