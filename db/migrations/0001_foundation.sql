-- +goose Up
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TABLE users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), oidc_issuer text NOT NULL, oidc_subject text NOT NULL,
 email text NOT NULL, name text NOT NULL, UNIQUE (oidc_issuer,oidc_subject), UNIQUE(oidc_issuer,email)
);
CREATE TABLE organizations (
 id uuid PRIMARY KEY, tenant_id uuid NOT NULL CHECK (tenant_id=id), name text NOT NULL,
 slug text NOT NULL UNIQUE, timezone text NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
 currency text NOT NULL DEFAULT 'VND' CHECK(currency='VND'), demo_mode boolean NOT NULL DEFAULT true CHECK(demo_mode),
 status text NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','SUSPENDED')),
 language text NOT NULL DEFAULT 'vi' CHECK(language IN ('vi','en')),
 token_limit int NOT NULL DEFAULT 100000 CHECK(token_limit BETWEEN 1 AND 10000000),
 concurrency int NOT NULL DEFAULT 2 CHECK(concurrency BETWEEN 1 AND 32), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version bigint NOT NULL DEFAULT 1 CHECK(version > 0), UNIQUE (tenant_id,id)
);
CREATE TABLE memberships (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id), user_id uuid NOT NULL REFERENCES users(id),
 display_name text NOT NULL, roles text[] NOT NULL CHECK(cardinality(roles) BETWEEN 1 AND 9 AND roles <@ ARRAY['Admin','Buyer','Auditor','Approver','Reviewer','Catalog','Finance','Warehouse','Operator']),
 status text NOT NULL CHECK(status IN ('ACTIVE','REVOKED')), UNIQUE(tenant_id,user_id), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version bigint NOT NULL DEFAULT 1 CHECK(version > 0), UNIQUE (tenant_id,id)
);
CREATE INDEX memberships_bootstrap ON memberships(user_id,tenant_id);
CREATE TABLE warehouses (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id), code text NOT NULL, name text NOT NULL, location text NOT NULL, active boolean NOT NULL DEFAULT true,
 UNIQUE (tenant_id,code), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version bigint NOT NULL DEFAULT 1 CHECK(version > 0), UNIQUE (tenant_id,id)
);
CREATE TABLE approval_policies (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id), name text NOT NULL, threshold_vnd bigint NOT NULL CHECK(threshold_vnd>0),
 approvers int NOT NULL CHECK(approvers BETWEEN 1 AND 5), required_role text NOT NULL DEFAULT 'Approver' CHECK(required_role='Approver'),
 enabled_at timestamptz, active boolean NOT NULL DEFAULT false CHECK(NOT active OR enabled_at IS NOT NULL), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version bigint NOT NULL DEFAULT 1 CHECK(version > 0), UNIQUE (tenant_id,id)
);
CREATE UNIQUE INDEX single_active_policy ON approval_policies(tenant_id) WHERE active;
CREATE TABLE idempotency_keys (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id), actor_id uuid NOT NULL, route text NOT NULL, key text NOT NULL, request_hash bytea NOT NULL,
 response bytea NOT NULL, status int NOT NULL CHECK(status BETWEEN 200 AND 299),
 expires_at timestamptz NOT NULL DEFAULT now()+interval '24 hours',
 FOREIGN KEY(tenant_id,actor_id) REFERENCES memberships(tenant_id,user_id),
 UNIQUE(tenant_id,actor_id,route,key), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version bigint NOT NULL DEFAULT 1 CHECK(version > 0), UNIQUE (tenant_id,id)
);
CREATE INDEX idempotency_expiration ON idempotency_keys(tenant_id,expires_at);
CREATE TABLE audit_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id), actor_type text NOT NULL DEFAULT 'USER', actor_id uuid NOT NULL, action text NOT NULL, entity text NOT NULL, entity_id uuid NOT NULL,
 reason text NOT NULL, diff jsonb NOT NULL DEFAULT '{}', request_id text NOT NULL, trace_id text NOT NULL,
 FOREIGN KEY(tenant_id,actor_id) REFERENCES memberships(tenant_id,user_id), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version bigint NOT NULL DEFAULT 1 CHECK(version > 0), UNIQUE (tenant_id,id)
);
CREATE INDEX audit_actor ON audit_events(tenant_id,actor_id,created_at);
CREATE INDEX audit_entity ON audit_events(tenant_id,entity_id,created_at);
-- +goose StatementBegin
CREATE FUNCTION protect_audit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'audit events are append only' USING ERRCODE='42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER audit_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE organizations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON organizations TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE memberships FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON memberships TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE warehouses ENABLE ROW LEVEL SECURITY;
ALTER TABLE warehouses FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON warehouses TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE approval_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE approval_policies FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON approval_policies TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE idempotency_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE idempotency_keys FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON idempotency_keys TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON audit_events TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE ON organizations,memberships,warehouses TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(active,enabled_at,version,updated_at) ON approval_policies TO pharmamatch_app;
GRANT SELECT, INSERT, DELETE ON idempotency_keys TO pharmamatch_app;
GRANT SELECT, INSERT ON audit_events TO pharmamatch_app;

-- +goose StatementBegin
CREATE FUNCTION pm_identity(iss text, sub text) RETURNS TABLE(uid uuid, display_name text, grants jsonb)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog,public AS $$
 SELECT u.id,u.name,coalesce((SELECT jsonb_agg(jsonb_build_object('id',o.id,'name',o.name,'slug',o.slug,'version',o.version,'roles',m.roles,'active',m.status='ACTIVE') ORDER BY o.id)
 FROM public.memberships m JOIN public.organizations o ON o.id=m.tenant_id
 WHERE m.user_id=u.id AND o.status='ACTIVE'),'[]'::jsonb)
 FROM public.users u WHERE u.oidc_issuer=iss AND u.oidc_subject=sub
$$;
-- +goose StatementEnd
-- +goose StatementBegin
CREATE FUNCTION pm_invitee(iss text, mail text) RETURNS TABLE(uid uuid, display_name text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog,public AS $$
 SELECT u.id,u.name FROM public.users u WHERE u.oidc_issuer=iss AND u.email=mail
$$;
-- +goose StatementEnd
REVOKE ALL ON FUNCTION pm_identity(text,text),pm_invitee(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pm_identity(text,text) TO pharmamatch_login;
GRANT EXECUTE ON FUNCTION pm_invitee(text,text) TO pharmamatch_app;

-- +goose Down
DROP FUNCTION pm_identity(text,text),pm_invitee(text,text);
DROP TABLE audit_events,idempotency_keys,approval_policies,warehouses,memberships,organizations,users;
DROP FUNCTION protect_audit();
