-- +goose Up
CREATE TABLE impact_observations (
 id uuid PRIMARY KEY,
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 actor_id uuid NOT NULL,
 case_id text NOT NULL CHECK (case_id ~ '^SYN-[0-9]{6}$'),
 arm text NOT NULL CHECK (arm IN ('MANUAL','TRADITIONAL','AI_ASSISTED')),
 measures jsonb NOT NULL CHECK (jsonb_typeof(measures)='object' AND measures @> '{"confirmed":true}'),
 created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
 FOREIGN KEY (tenant_id, actor_id) REFERENCES memberships(tenant_id,user_id),
 UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, case_id, arm),
 CHECK (measures->>'caseId'=case_id AND measures->>'arm'=arm)
);
CREATE INDEX impact_period ON impact_observations(tenant_id,created_at);
ALTER TABLE impact_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE impact_observations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON impact_observations TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON impact_observations TO pharmamatch_app;

-- +goose Down
DROP TABLE impact_observations;
