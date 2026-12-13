-- +goose Up
CREATE TABLE product_families (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 code text NOT NULL, label text NOT NULL, normalized_key text NOT NULL, description text NOT NULL DEFAULT '',
 UNIQUE(tenant_id,code), UNIQUE(tenant_id,normalized_key),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE TABLE ingredients (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 code text NOT NULL, canonical_name text NOT NULL, country text, aliases text[] NOT NULL DEFAULT '{}',
 version bigint NOT NULL DEFAULT 1, created_by uuid NOT NULL, FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id), UNIQUE(tenant_id,code),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE TABLE manufacturers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 code text NOT NULL, canonical_name text NOT NULL, country text, aliases text[] NOT NULL DEFAULT '{}',
 version bigint NOT NULL DEFAULT 1, created_by uuid NOT NULL, FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id), UNIQUE(tenant_id,code),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE TABLE product_skus (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 sku_code text NOT NULL, family_id uuid NOT NULL, current_revision_id uuid NOT NULL,
 status text NOT NULL CHECK(status IN ('DRAFT','ACTIVE','ARCHIVED')),
 version bigint NOT NULL DEFAULT 1 CHECK(version>0), updated_at timestamptz NOT NULL DEFAULT now(),
 created_by uuid NOT NULL, FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id), FOREIGN KEY(tenant_id,family_id) REFERENCES product_families(tenant_id,id), UNIQUE(tenant_id,sku_code),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE TABLE sku_revisions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 sku_id uuid NOT NULL, revision_no bigint NOT NULL CHECK(revision_no>0),
 brand text NOT NULL, generic_name text NOT NULL, dosage_form text NOT NULL, route text NOT NULL, release_type text NOT NULL,
 manufacturer_id uuid, base_unit text NOT NULL, order_unit text NOT NULL, base_units_per_order_pack bigint NOT NULL CHECK(base_units_per_order_pack>0),
 identity_signature text NOT NULL, provenance text NOT NULL, active boolean NOT NULL,
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 CHECK(NOT active OR (manufacturer_id IS NOT NULL AND length(identity_signature)=64 AND provenance<>'')),
 created_by uuid NOT NULL, FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id), FOREIGN KEY(tenant_id,sku_id) REFERENCES product_skus(tenant_id,id), FOREIGN KEY(tenant_id,manufacturer_id) REFERENCES manufacturers(tenant_id,id),
 UNIQUE(tenant_id,sku_id,id), UNIQUE(tenant_id,sku_id,revision_no),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
ALTER TABLE product_skus ADD CONSTRAINT sku_current_revision
 FOREIGN KEY(tenant_id,id,current_revision_id) REFERENCES sku_revisions(tenant_id,sku_id,id) DEFERRABLE INITIALLY DEFERRED;
CREATE INDEX sku_brand_lookup ON sku_revisions USING gin(lower(brand) gin_trgm_ops);
CREATE INDEX sku_signature_lookup ON sku_revisions(tenant_id,identity_signature);
CREATE INDEX sku_listing ON product_skus(tenant_id,status,id);
CREATE TABLE sku_components (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 revision_id uuid NOT NULL, ingredient_id uuid NOT NULL, ordinal integer NOT NULL CHECK(ordinal>0),
 amount numeric(20,8) NOT NULL CHECK(amount>0), unit text NOT NULL,
 denominator_amount numeric(20,8) NOT NULL CHECK(denominator_amount>0), denominator_unit text NOT NULL,
 FOREIGN KEY(tenant_id,revision_id) REFERENCES sku_revisions(tenant_id,id), FOREIGN KEY(tenant_id,ingredient_id) REFERENCES ingredients(tenant_id,id),
 UNIQUE(tenant_id,revision_id,ordinal), UNIQUE(tenant_id,revision_id,ingredient_id),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE TABLE sku_pack_levels (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 revision_id uuid NOT NULL, level text NOT NULL, count bigint NOT NULL CHECK(count>0),
 child text NOT NULL CHECK(level<>child), ordinal integer NOT NULL CHECK(ordinal>0),
 base_units_per_order_pack bigint NOT NULL CHECK(base_units_per_order_pack>0),
 FOREIGN KEY(tenant_id,revision_id) REFERENCES sku_revisions(tenant_id,id), UNIQUE(tenant_id,revision_id,level),
 UNIQUE(tenant_id,revision_id,child), UNIQUE(tenant_id,revision_id,ordinal),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
-- +goose StatementBegin
CREATE FUNCTION check_pack_chain() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE expected text;
BEGIN
 SELECT CASE WHEN NEW.ordinal=1 THEN r.order_unit ELSE p.child END INTO expected
 FROM sku_revisions r LEFT JOIN sku_pack_levels p ON p.tenant_id=r.tenant_id AND p.revision_id=r.id AND p.ordinal=NEW.ordinal-1
 WHERE r.tenant_id=NEW.tenant_id AND r.id=NEW.revision_id AND r.base_unit<>NEW.level;
 IF expected IS DISTINCT FROM NEW.level OR EXISTS (
  SELECT 1 FROM sku_pack_levels WHERE tenant_id=NEW.tenant_id AND revision_id=NEW.revision_id AND level=NEW.child
 ) THEN RAISE EXCEPTION 'invalid pack hierarchy' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
-- +goose StatementEnd
CREATE TRIGGER pack_chain BEFORE INSERT ON sku_pack_levels FOR EACH ROW EXECUTE FUNCTION check_pack_chain();

CREATE TABLE product_identifiers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 sku_id uuid NOT NULL, kind text NOT NULL, value text NOT NULL, source text NOT NULL, verified boolean NOT NULL, revoked_at timestamptz,
 FOREIGN KEY(tenant_id,sku_id) REFERENCES product_skus(tenant_id,id),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE UNIQUE INDEX verified_identifier ON product_identifiers(tenant_id,kind,value) WHERE verified AND revoked_at IS NULL;
CREATE INDEX sku_identifiers ON product_identifiers(tenant_id,sku_id);

CREATE TABLE suppliers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 code text NOT NULL CHECK(length(trim(code)) BETWEEN 1 AND 160),
 name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160),
 status text NOT NULL CHECK(status IN ('ACTIVE','INACTIVE','ARCHIVED')),
 contact text NOT NULL DEFAULT '', external_ref text NOT NULL DEFAULT '', notes text NOT NULL DEFAULT '',
 lead_days integer NOT NULL CHECK(lead_days >= 0),
 currency text NOT NULL DEFAULT 'VND' CHECK(currency='VND'),
 created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK(version > 0),
 FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id),
 UNIQUE(tenant_id,id), UNIQUE(tenant_id,code)
);

CREATE TABLE supplier_warehouses (
 id uuid NOT NULL DEFAULT gen_random_uuid(), UNIQUE(tenant_id,id),
 tenant_id uuid NOT NULL, supplier_id uuid NOT NULL, warehouse_id uuid NOT NULL,
 PRIMARY KEY(tenant_id,supplier_id,warehouse_id),
 FOREIGN KEY(tenant_id,supplier_id) REFERENCES suppliers(tenant_id,id),
 FOREIGN KEY(tenant_id,warehouse_id) REFERENCES warehouses(tenant_id,id)
);

CREATE TABLE supplier_sku_mappings (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL, supplier_id uuid NOT NULL,
 supplier_sku_code text NOT NULL CHECK(length(trim(supplier_sku_code)) BETWEEN 1 AND 160),
 sku_id uuid NOT NULL, sku_revision_id uuid NOT NULL,
 identity_signature text NOT NULL CHECK(identity_signature NOT IN ('','UNKNOWN')),
 source text NOT NULL CHECK(length(trim(source)) BETWEEN 1 AND 160),
 status text NOT NULL DEFAULT 'PROPOSED' CHECK(status IN ('PROPOSED','VERIFIED','REVOKED')),
 proposed_by uuid NOT NULL, verified_by uuid, verification_reason text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK(version > 0),
 CHECK(proposed_by <> verified_by),
 CHECK(status <> 'VERIFIED' OR (verified_by IS NOT NULL AND nullif(trim(verification_reason),'') IS NOT NULL)),
 FOREIGN KEY(tenant_id,supplier_id) REFERENCES suppliers(tenant_id,id),
 FOREIGN KEY(tenant_id,sku_id,sku_revision_id) REFERENCES sku_revisions(tenant_id,sku_id,id),
 FOREIGN KEY(tenant_id,proposed_by) REFERENCES memberships(tenant_id,user_id),
 FOREIGN KEY(tenant_id,verified_by) REFERENCES memberships(tenant_id,user_id),
 UNIQUE(tenant_id,id)
);
CREATE UNIQUE INDEX supplier_verified_code ON supplier_sku_mappings(tenant_id,supplier_id,upper(supplier_sku_code))
 WHERE status='VERIFIED';
CREATE INDEX supplier_mapping_list ON supplier_sku_mappings(tenant_id,supplier_id,id);

CREATE TABLE supplier_offers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL, supplier_id uuid NOT NULL, sku_id uuid NOT NULL,
 offer_key text NOT NULL CHECK(length(trim(offer_key)) BETWEEN 1 AND 160),
 current_revision_id uuid NOT NULL, status text NOT NULL CHECK(status IN ('ACTIVE','INACTIVE')),
 created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK(version > 0),
 FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id),
 FOREIGN KEY(tenant_id,supplier_id) REFERENCES suppliers(tenant_id,id),
 FOREIGN KEY(tenant_id,sku_id) REFERENCES product_skus(tenant_id,id),
 UNIQUE(tenant_id,id), UNIQUE(tenant_id,id,sku_id)
);
CREATE UNIQUE INDEX supplier_offer_key ON supplier_offers(tenant_id,supplier_id,upper(offer_key));
CREATE INDEX supplier_offer_sku ON supplier_offers(tenant_id,supplier_id,sku_id);
CREATE INDEX sku_offer_list ON supplier_offers(tenant_id,sku_id,id);

CREATE TABLE offer_revisions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL, offer_id uuid NOT NULL,
 revision_no bigint NOT NULL CHECK(revision_no > 0), sku_id uuid NOT NULL, sku_revision_id uuid NOT NULL,
 order_unit text NOT NULL CHECK(trim(order_unit) <> ''), base_units_per_order_pack bigint NOT NULL CHECK(base_units_per_order_pack>0),
 currency text NOT NULL DEFAULT 'VND' CHECK(currency='VND'),
 price_vnd_per_order_pack bigint NOT NULL CHECK(price_vnd_per_order_pack >= 0),
 tax_bps integer NOT NULL CHECK(tax_bps BETWEEN 0 AND 10000),
 discount_vnd bigint NOT NULL DEFAULT 0 CHECK(discount_vnd>=0),
 shipping_vnd bigint CHECK(shipping_vnd>=0),
 moq integer NOT NULL CHECK(moq BETWEEN 1 AND 1000000),
 available_qty_snapshot integer CHECK(available_qty_snapshot BETWEEN 0 AND 1000000),
 valid_from date NOT NULL, valid_to date NOT NULL CHECK(valid_to >= valid_from),
 lead_days integer NOT NULL CHECK(lead_days>=0),
 source text NOT NULL CHECK(length(trim(source)) BETWEEN 1 AND 160),
 created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 CHECK(discount_vnd <= price_vnd_per_order_pack::numeric * moq),
 FOREIGN KEY(tenant_id,created_by) REFERENCES memberships(tenant_id,user_id),
 FOREIGN KEY(tenant_id,offer_id,sku_id) REFERENCES supplier_offers(tenant_id,id,sku_id),
 FOREIGN KEY(tenant_id,sku_id,sku_revision_id) REFERENCES sku_revisions(tenant_id,sku_id,id),
 UNIQUE(tenant_id,id), UNIQUE(tenant_id,offer_id,revision_no), UNIQUE(tenant_id,offer_id,id,revision_no)
);
ALTER TABLE supplier_offers ADD CONSTRAINT offer_current_revision
 FOREIGN KEY(tenant_id,id,current_revision_id,version)
 REFERENCES offer_revisions(tenant_id,offer_id,id,revision_no) DEFERRABLE INITIALLY DEFERRED;

ALTER TABLE suppliers ENABLE ROW LEVEL SECURITY;
ALTER TABLE suppliers FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON suppliers TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE supplier_warehouses ENABLE ROW LEVEL SECURITY;
ALTER TABLE supplier_warehouses FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON supplier_warehouses TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE supplier_sku_mappings ENABLE ROW LEVEL SECURITY;
ALTER TABLE supplier_sku_mappings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON supplier_sku_mappings TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE supplier_offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE supplier_offers FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON supplier_offers TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE offer_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_revisions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON offer_revisions TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE(code,name,status,contact,external_ref,notes,lead_days,updated_at,version) ON suppliers TO pharmamatch_app;
GRANT SELECT, INSERT, DELETE ON supplier_warehouses TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(status,verified_by,verification_reason,updated_at,version) ON supplier_sku_mappings TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(current_revision_id,status,updated_at,version) ON supplier_offers TO pharmamatch_app;
GRANT SELECT, INSERT ON offer_revisions TO pharmamatch_app;

CREATE TABLE product_aliases (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 sku_id uuid NOT NULL, supplier_id uuid, raw_alias text NOT NULL, normalized_alias text NOT NULL,
 scope text GENERATED ALWAYS AS (coalesce(supplier_id::text,'TENANT')) STORED,
 identity_signature text NOT NULL, proposed_by uuid NOT NULL, verified_by uuid, CHECK(proposed_by<>verified_by),
 status text NOT NULL CHECK(status IN ('PROPOSED','VERIFIED','REVOKED','STALE')),
 CHECK(status<>'VERIFIED' OR verified_by IS NOT NULL), version bigint NOT NULL DEFAULT 1,
 updated_at timestamptz NOT NULL DEFAULT now(), FOREIGN KEY(tenant_id,supplier_id) REFERENCES suppliers(tenant_id,id), FOREIGN KEY(tenant_id,sku_id) REFERENCES product_skus(tenant_id,id),
 FOREIGN KEY(tenant_id,proposed_by) REFERENCES memberships(tenant_id,user_id),
 FOREIGN KEY(tenant_id,verified_by) REFERENCES memberships(tenant_id,user_id),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);
CREATE UNIQUE INDEX verified_alias ON product_aliases(tenant_id,scope,normalized_alias) WHERE status='VERIFIED';
CREATE INDEX alias_search ON product_aliases USING gin(normalized_alias gin_trgm_ops);
CREATE TABLE catalog_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 name text NOT NULL CHECK(name IN ('catalog.sku.revised.v1','catalog.alias.changed.v1')),
 entity_id uuid NOT NULL, version bigint NOT NULL, sku_id uuid NOT NULL, revision_id uuid NOT NULL,
 FOREIGN KEY(tenant_id,sku_id,revision_id) REFERENCES sku_revisions(tenant_id,sku_id,id),
 UNIQUE(tenant_id,name,entity_id,version),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(tenant_id,id)
);

CREATE TABLE catalog_imports (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 actor_id uuid NOT NULL, filename text NOT NULL CHECK(length(filename) BETWEEN 1 AND 160),
 content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 2097152),
 checksum text NOT NULL CHECK(checksum=encode(sha256(content),'hex')), mapping_version text NOT NULL CHECK(mapping_version='v1'),
 selection_hash text NOT NULL DEFAULT '',
 status text NOT NULL DEFAULT 'UPLOADED' CHECK(status IN ('UPLOADED','PREVIEW','PARTIALLY_COMMITTED','COMMITTED')),
 CHECK((status IN ('COMMITTED','PARTIALLY_COMMITTED')) = (length(selection_hash)=64)),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES memberships(tenant_id,user_id),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK(version>0), UNIQUE(tenant_id,id)
);

CREATE TABLE catalog_import_rows (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 import_id uuid NOT NULL, row_number integer NOT NULL CHECK(row_number BETWEEN 2 AND 1048576),
 sku_code text NOT NULL, snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 status text NOT NULL CHECK(status IN ('VALID','WARNING','INVALID')), issues text[] NOT NULL,
 outcome text NOT NULL DEFAULT 'PENDING' CHECK(outcome IN ('PENDING','COMMITTED','UNCHANGED','EXCLUDED','CONFLICT')),
 sku_id uuid, resolved_at timestamptz,
 CHECK(status<>'INVALID' OR outcome IN ('PENDING','EXCLUDED')),
 CHECK((outcome='COMMITTED') = (sku_id IS NOT NULL)),
 FOREIGN KEY(tenant_id,import_id) REFERENCES catalog_imports(tenant_id,id),
 FOREIGN KEY(tenant_id,sku_id) REFERENCES product_skus(tenant_id,id),
 UNIQUE(tenant_id,import_id,row_number), UNIQUE(tenant_id,id),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK(version>0)
);
CREATE INDEX catalog_import_conflicts ON catalog_import_rows(tenant_id,sku_code)
 WHERE 'IDENTITY_CONFLICT'=ANY(issues) AND resolved_at IS NULL;

CREATE TABLE catalog_exports (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
 actor_id uuid NOT NULL, status_filter text NOT NULL, search_term text NOT NULL,
 status text NOT NULL DEFAULT 'QUEUED' CHECK(status IN ('QUEUED','READY','FAILED')),
 csv text NOT NULL DEFAULT '', CHECK((status='READY')=(csv<>'')),
 expires_at timestamptz NOT NULL DEFAULT now()+interval '24 hours',
 FOREIGN KEY(tenant_id,actor_id) REFERENCES memberships(tenant_id,user_id), UNIQUE(tenant_id,id),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK(version>0)
);

ALTER TABLE catalog_imports ENABLE ROW LEVEL SECURITY;
ALTER TABLE catalog_imports FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON catalog_imports TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE catalog_import_rows ENABLE ROW LEVEL SECURITY;
ALTER TABLE catalog_import_rows FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON catalog_import_rows TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE catalog_exports ENABLE ROW LEVEL SECURITY;
ALTER TABLE catalog_exports FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON catalog_exports TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE(status,selection_hash,version,updated_at) ON catalog_imports TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(outcome,sku_id,issues,resolved_at,version,updated_at) ON catalog_import_rows TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(status,csv,version,updated_at) ON catalog_exports TO pharmamatch_app;

ALTER TABLE product_families ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_families FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON product_families TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE ingredients ENABLE ROW LEVEL SECURITY;
ALTER TABLE ingredients FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON ingredients TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE manufacturers ENABLE ROW LEVEL SECURITY;
ALTER TABLE manufacturers FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON manufacturers TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE product_skus ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_skus FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON product_skus TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE sku_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE sku_revisions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON sku_revisions TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE sku_components ENABLE ROW LEVEL SECURITY;
ALTER TABLE sku_components FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON sku_components TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE sku_pack_levels ENABLE ROW LEVEL SECURITY;
ALTER TABLE sku_pack_levels FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON sku_pack_levels TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE product_identifiers ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_identifiers FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON product_identifiers TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE product_aliases ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_aliases FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON product_aliases TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE catalog_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE catalog_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON catalog_events TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT ON product_families,ingredients,manufacturers,product_skus,sku_revisions,sku_components,sku_pack_levels,product_identifiers,product_aliases,catalog_events TO pharmamatch_app;
GRANT UPDATE(status,version,updated_at,current_revision_id,family_id) ON product_skus TO pharmamatch_app;
GRANT UPDATE(revoked_at) ON product_identifiers TO pharmamatch_app;
GRANT UPDATE(status,verified_by,version,updated_at) ON product_aliases TO pharmamatch_app;
-- +goose StatementBegin
CREATE FUNCTION protect_revision() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'revision is immutable' USING ERRCODE='42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER sku_revisions_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON sku_revisions FOR EACH STATEMENT EXECUTE FUNCTION protect_revision();
CREATE TRIGGER sku_components_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON sku_components FOR EACH STATEMENT EXECUTE FUNCTION protect_revision();
CREATE TRIGGER sku_pack_levels_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON sku_pack_levels FOR EACH STATEMENT EXECUTE FUNCTION protect_revision();
CREATE TRIGGER offer_revisions_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON offer_revisions FOR EACH STATEMENT EXECUTE FUNCTION protect_revision();
CREATE TRIGGER catalog_events_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON catalog_events FOR EACH STATEMENT EXECUTE FUNCTION protect_revision();

-- +goose Down
DROP TABLE catalog_exports,catalog_import_rows,catalog_imports,offer_revisions,supplier_offers,supplier_sku_mappings,supplier_warehouses,suppliers,
 catalog_events,product_aliases,product_identifiers,sku_pack_levels,sku_components,sku_revisions,product_skus,manufacturers,ingredients,product_families;
DROP FUNCTION check_pack_chain();
DROP FUNCTION protect_revision();
