-- +goose Up

CREATE TABLE purchase_requests (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 request_no text NOT NULL CHECK (length(trim(request_no)) BETWEEN 1 AND 64),
 warehouse_id uuid NOT NULL,
 title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
 status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('DRAFT','OPEN','PARTIALLY_ALLOCATED','ALLOCATED','CANCELLED','CLOSED')),
 need_by_date date,
 source_document_id uuid,
 notes text,
 created_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, source_document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, created_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, request_no),
 UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX purchase_requests_source_doc ON purchase_requests(tenant_id, source_document_id) WHERE source_document_id IS NOT NULL;
CREATE INDEX purchase_requests_status ON purchase_requests(tenant_id, status, created_at DESC);

CREATE TABLE purchase_request_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 request_id uuid NOT NULL,
 line_no integer NOT NULL CHECK (line_no > 0),
 sku_id uuid NOT NULL,
 sku_revision_id uuid NOT NULL,
 order_unit text NOT NULL CHECK (trim(order_unit) <> ''),
 base_units_per_order_pack bigint NOT NULL CHECK (base_units_per_order_pack > 0),
 requested_packs integer NOT NULL CHECK (requested_packs > 0),
 allocated_packs integer NOT NULL DEFAULT 0 CHECK (allocated_packs >= 0 AND allocated_packs <= requested_packs),
 need_by_date date,
 source_document_id uuid,
 source_row_id uuid,
 notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, request_id) REFERENCES purchase_requests(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id, sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id),
 FOREIGN KEY (tenant_id, source_document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, source_row_id) REFERENCES extracted_rows(tenant_id, id),
 UNIQUE (tenant_id, request_id, line_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX purchase_request_lines_req ON purchase_request_lines(tenant_id, request_id, line_no ASC);

CREATE TABLE sourcing_plans (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 request_id uuid NOT NULL,
 strategy text NOT NULL CHECK (strategy IN ('LOWEST_TOTAL_VND','FASTEST_LEAD','MANUAL','LOWEST_LANDED_COST','FASTEST_LEAD_TIME','BALANCED')),
 status text NOT NULL DEFAULT 'COMMITTED' CHECK (status IN ('COMMITTED','CANCELLED')),
 total_vnd bigint NOT NULL DEFAULT 0 CHECK (total_vnd >= 0),
 allocation_count integer NOT NULL DEFAULT 0 CHECK (allocation_count >= 0),
 notes text,
 created_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, request_id) REFERENCES purchase_requests(tenant_id, id),
 FOREIGN KEY (tenant_id, created_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX sourcing_plans_req ON sourcing_plans(tenant_id, request_id, created_at DESC);

CREATE TABLE sourcing_allocations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 plan_id uuid NOT NULL,
 request_line_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 offer_id uuid NOT NULL,
 offer_revision_id uuid NOT NULL,
 supplier_id uuid NOT NULL,
 allocated_packs integer NOT NULL CHECK (allocated_packs > 0),
 unit_price_vnd bigint NOT NULL CHECK (unit_price_vnd >= 0),
 tax_bps integer NOT NULL DEFAULT 0 CHECK (tax_bps BETWEEN 0 AND 10000),
 line_total_vnd bigint NOT NULL CHECK (line_total_vnd >= 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, plan_id) REFERENCES sourcing_plans(tenant_id, id),
 FOREIGN KEY (tenant_id, request_line_id) REFERENCES purchase_request_lines(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, offer_id) REFERENCES supplier_offers(tenant_id, id),
 FOREIGN KEY (tenant_id, offer_revision_id) REFERENCES offer_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers(tenant_id, id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX sourcing_allocations_plan ON sourcing_allocations(tenant_id, plan_id, created_at ASC);

CREATE TABLE purchase_orders (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 po_no text NOT NULL CHECK (length(trim(po_no)) BETWEEN 1 AND 64),
 supplier_id uuid NOT NULL,
 warehouse_id uuid NOT NULL,
 source_request_id uuid,
 source_plan_id uuid,
 status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','SUBMITTED','APPROVED','REJECTED','DISPATCH_PENDING','DISPATCHED','PARTIALLY_RECEIVED','RECEIVED','CLOSED','CANCELLED')),
 current_revision_id uuid NOT NULL,
 revision_no bigint NOT NULL DEFAULT 1 CHECK (revision_no > 0),
 snapshot_hash text NOT NULL CHECK (length(trim(snapshot_hash)) BETWEEN 1 AND 128),
 currency text NOT NULL DEFAULT 'VND' CHECK (currency = 'VND'),
 subtotal_vnd bigint NOT NULL DEFAULT 0 CHECK (subtotal_vnd >= 0),
 discount_vnd bigint NOT NULL DEFAULT 0 CHECK (discount_vnd >= 0),
 net_total_vnd bigint NOT NULL DEFAULT 0 CHECK (net_total_vnd >= 0),
 tax_vnd bigint NOT NULL DEFAULT 0 CHECK (tax_vnd >= 0),
 shipping_vnd bigint NOT NULL DEFAULT 0 CHECK (shipping_vnd >= 0),
 total_vnd bigint NOT NULL DEFAULT 0 CHECK (total_vnd >= 0),
 required_approvals integer NOT NULL DEFAULT 1 CHECK (required_approvals BETWEEN 1 AND 5),
 completed_approvals integer NOT NULL DEFAULT 0 CHECK (completed_approvals >= 0),
 external_ref text,
 notes text,
 created_by uuid NOT NULL,
 last_edited_by uuid NOT NULL,
 submitted_by uuid,
 submitted_at timestamptz,
 approved_at timestamptz,
 dispatched_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers(tenant_id, id),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, source_request_id) REFERENCES purchase_requests(tenant_id, id),
 FOREIGN KEY (tenant_id, source_plan_id) REFERENCES sourcing_plans(tenant_id, id),
 FOREIGN KEY (tenant_id, created_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, last_edited_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, submitted_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, po_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX purchase_orders_status ON purchase_orders(tenant_id, status, created_at DESC);
CREATE INDEX purchase_orders_req ON purchase_orders(tenant_id, source_request_id);

CREATE TABLE po_revisions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 purchase_order_id uuid NOT NULL,
 revision_no bigint NOT NULL CHECK (revision_no > 0),
 snapshot_hash text NOT NULL CHECK (length(trim(snapshot_hash)) BETWEEN 1 AND 128),
 formula_version text NOT NULL DEFAULT 'vnd-v1' CHECK (length(trim(formula_version)) BETWEEN 1 AND 40),
 currency text NOT NULL DEFAULT 'VND' CHECK (currency = 'VND'),
 subtotal_vnd bigint NOT NULL CHECK (subtotal_vnd >= 0),
 discount_vnd bigint NOT NULL CHECK (discount_vnd >= 0),
 net_total_vnd bigint NOT NULL CHECK (net_total_vnd >= 0),
 tax_vnd bigint NOT NULL CHECK (tax_vnd >= 0),
 shipping_vnd bigint NOT NULL CHECK (shipping_vnd >= 0),
 total_vnd bigint NOT NULL CHECK (total_vnd >= 0),
 required_approvals integer NOT NULL DEFAULT 1 CHECK (required_approvals BETWEEN 1 AND 5),
 approval_policy_id uuid,
 created_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, approval_policy_id) REFERENCES approval_policies(tenant_id, id),
 FOREIGN KEY (tenant_id, created_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, purchase_order_id, revision_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX po_revisions_po ON po_revisions(tenant_id, purchase_order_id, revision_no DESC);

ALTER TABLE purchase_orders ADD CONSTRAINT po_current_revision_fk
 FOREIGN KEY (tenant_id, current_revision_id) REFERENCES po_revisions(tenant_id, id) DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE po_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 purchase_order_id uuid NOT NULL,
 revision_id uuid NOT NULL,
 line_no integer NOT NULL CHECK (line_no > 0),
 sku_id uuid NOT NULL,
 sku_revision_id uuid NOT NULL,
 offer_id uuid,
 offer_revision_id uuid,
 source_request_line_id uuid,
 order_unit text NOT NULL CHECK (trim(order_unit) <> ''),
 base_units_per_order_pack bigint NOT NULL CHECK (base_units_per_order_pack > 0),
 qty_packs integer NOT NULL CHECK (qty_packs > 0),
 base_units bigint NOT NULL CHECK (base_units > 0),
 unit_price_vnd bigint NOT NULL CHECK (unit_price_vnd >= 0),
 tax_bps integer NOT NULL CHECK (tax_bps BETWEEN 0 AND 10000),
 discount_vnd bigint NOT NULL DEFAULT 0 CHECK (discount_vnd >= 0),
 line_subtotal_vnd bigint NOT NULL CHECK (line_subtotal_vnd >= 0),
 line_net_vnd bigint NOT NULL CHECK (line_net_vnd >= 0),
 line_tax_vnd bigint NOT NULL CHECK (line_tax_vnd >= 0),
 line_total_vnd bigint NOT NULL CHECK (line_total_vnd >= 0),
 notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, revision_id) REFERENCES po_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id, sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id),
 FOREIGN KEY (tenant_id, offer_id) REFERENCES supplier_offers(tenant_id, id),
 FOREIGN KEY (tenant_id, offer_revision_id) REFERENCES offer_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, source_request_line_id) REFERENCES purchase_request_lines(tenant_id, id),
 UNIQUE (tenant_id, revision_id, line_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX po_lines_rev ON po_lines(tenant_id, revision_id, line_no ASC);

CREATE TABLE po_approval_steps (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 purchase_order_id uuid NOT NULL,
 revision_id uuid NOT NULL,
 step_no integer NOT NULL CHECK (step_no BETWEEN 1 AND 5),
 required_role text NOT NULL DEFAULT 'Approver' CHECK (length(trim(required_role)) BETWEEN 1 AND 40),
 status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED','INVALIDATED')),
 approver_id uuid,
 reason text,
 decided_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, revision_id) REFERENCES po_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, approver_id) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, revision_id, step_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX po_approval_steps_status ON po_approval_steps(tenant_id, status, created_at ASC);
CREATE INDEX po_approval_steps_rev ON po_approval_steps(tenant_id, revision_id, step_no ASC);

CREATE TABLE dispatch_attempts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 purchase_order_id uuid NOT NULL,
 revision_id uuid NOT NULL,
 simulation_key text NOT NULL CHECK (length(trim(simulation_key)) BETWEEN 1 AND 160),
 status text NOT NULL CHECK (status IN ('DISPATCH_PENDING','DISPATCHED','CANCELLED','FAILED')),
 external_ref text,
 payload_digest text NOT NULL CHECK (length(trim(payload_digest)) BETWEEN 1 AND 128),
 error_code text,
 simulation boolean NOT NULL DEFAULT true CHECK (simulation = true),
 attempted_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, revision_id) REFERENCES po_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, attempted_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, simulation_key),
 UNIQUE (tenant_id, id)
);
CREATE INDEX dispatch_attempts_po ON dispatch_attempts(tenant_id, purchase_order_id, created_at DESC);

-- +goose StatementBegin
CREATE FUNCTION protect_po_revisions() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'po revisions are immutable' USING ERRCODE = '42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER po_revisions_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON po_revisions FOR EACH STATEMENT EXECUTE FUNCTION protect_po_revisions();
CREATE TRIGGER po_lines_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON po_lines FOR EACH STATEMENT EXECUTE FUNCTION protect_po_revisions();

ALTER TABLE purchase_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_requests FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON purchase_requests TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE purchase_request_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_request_lines FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON purchase_request_lines TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE sourcing_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE sourcing_plans FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON sourcing_plans TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE sourcing_allocations ENABLE ROW LEVEL SECURITY;
ALTER TABLE sourcing_allocations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON sourcing_allocations TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE purchase_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_orders FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON purchase_orders TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE po_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE po_revisions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON po_revisions TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE po_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE po_lines FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON po_lines TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE po_approval_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE po_approval_steps FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON po_approval_steps TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE dispatch_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON dispatch_attempts TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE ON purchase_requests, purchase_request_lines, sourcing_plans, purchase_orders, po_approval_steps, dispatch_attempts TO pharmamatch_app;
GRANT SELECT, INSERT ON sourcing_allocations, po_revisions, po_lines TO pharmamatch_app;

-- +goose Down
ALTER TABLE purchase_orders DROP CONSTRAINT IF EXISTS po_current_revision_fk;
DROP TRIGGER IF EXISTS po_lines_locked ON po_lines;
DROP TRIGGER IF EXISTS po_revisions_locked ON po_revisions;
DROP TABLE IF EXISTS dispatch_attempts, po_approval_steps, po_lines, po_revisions, purchase_orders, sourcing_allocations, sourcing_plans, purchase_request_lines, purchase_requests;
DROP FUNCTION IF EXISTS protect_po_revisions();
