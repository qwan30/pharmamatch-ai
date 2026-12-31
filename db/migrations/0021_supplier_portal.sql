-- +goose Up
ALTER TABLE memberships DROP CONSTRAINT memberships_roles_check;
ALTER TABLE memberships ADD CONSTRAINT memberships_roles_check CHECK (
 roles = ARRAY['SupplierPortal'] OR
 (cardinality(roles) BETWEEN 1 AND 9 AND roles <@ ARRAY['Admin','Buyer','Auditor','Approver','Reviewer','Catalog','Finance','Warehouse','Operator'])
);

CREATE TABLE portal_bindings (
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 UNIQUE (tenant_id,id),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 user_id uuid NOT NULL,
 supplier_id uuid NOT NULL,
 PRIMARY KEY (tenant_id,user_id),
 FOREIGN KEY (tenant_id,user_id) REFERENCES memberships(tenant_id,user_id),
 FOREIGN KEY (tenant_id,supplier_id) REFERENCES suppliers(tenant_id,id),
 UNIQUE (tenant_id,user_id,supplier_id)
);
CREATE TABLE portal_deliveries (
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 UNIQUE (tenant_id,id),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 user_id uuid NOT NULL,
 supplier_id uuid NOT NULL,
 external_id text NOT NULL CHECK (external_id ~ '^[A-Za-z0-9._-]{1,80}$'),
 claimed_code text NOT NULL,
 digest text NOT NULL CHECK (digest ~ '^[a-f0-9]{64}$'),
 state text NOT NULL CHECK (state IN ('HELD','RELEASED','REJECTED')),
 conflict text NOT NULL,
 reason text NOT NULL DEFAULT '',
 PRIMARY KEY (tenant_id,document_id),
 FOREIGN KEY (tenant_id,document_id) REFERENCES documents(tenant_id,id),
 FOREIGN KEY (tenant_id,user_id,supplier_id) REFERENCES portal_bindings(tenant_id,user_id,supplier_id),
 UNIQUE (tenant_id,user_id,external_id,digest)
);
CREATE UNIQUE INDEX portal_released_id ON portal_deliveries(tenant_id,supplier_id,external_id) WHERE state='RELEASED';
CREATE UNIQUE INDEX portal_released_digest ON portal_deliveries(tenant_id,digest) WHERE state='RELEASED';
CREATE TABLE invoice_pilot_attempts (
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 UNIQUE (tenant_id,id),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 invoice_id uuid NOT NULL,
 source_version bigint NOT NULL CHECK(source_version > 0),
 attempt integer NOT NULL CHECK(attempt > 0),
 total_vnd bigint NOT NULL CHECK(total_vnd > 0),
 actor_id uuid NOT NULL,
 status text NOT NULL CHECK(status IN ('FAILED','ACKNOWLEDGED')),
 reason text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (tenant_id,invoice_id,source_version,attempt),
 FOREIGN KEY (tenant_id,invoice_id) REFERENCES supplier_invoices(tenant_id,id),
 FOREIGN KEY (tenant_id,actor_id) REFERENCES memberships(tenant_id,user_id)
);
CREATE UNIQUE INDEX invoice_pilot_ack ON invoice_pilot_attempts(tenant_id,invoice_id) WHERE status='ACKNOWLEDGED';
GRANT SELECT ON portal_bindings TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE ON portal_deliveries TO pharmamatch_app;
GRANT SELECT, INSERT ON invoice_pilot_attempts TO pharmamatch_app;
ALTER TABLE portal_bindings ENABLE ROW LEVEL SECURITY;
ALTER TABLE portal_bindings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON portal_bindings TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
ALTER TABLE portal_deliveries ENABLE ROW LEVEL SECURITY;
ALTER TABLE portal_deliveries FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON portal_deliveries TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
ALTER TABLE invoice_pilot_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice_pilot_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON invoice_pilot_attempts TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
-- +goose Down
DROP TABLE invoice_pilot_attempts, portal_deliveries, portal_bindings;
ALTER TABLE memberships DROP CONSTRAINT memberships_roles_check;
ALTER TABLE memberships ADD CONSTRAINT memberships_roles_check CHECK(cardinality(roles) BETWEEN 1 AND 9 AND roles <@ ARRAY['Admin','Buyer','Auditor','Approver','Reviewer','Catalog','Finance','Warehouse','Operator']);
