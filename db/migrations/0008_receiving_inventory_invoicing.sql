-- +goose Up

CREATE TABLE goods_receipts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 receipt_no text NOT NULL CHECK (length(trim(receipt_no)) BETWEEN 1 AND 64),
 purchase_order_id uuid NOT NULL,
 supplier_id uuid NOT NULL,
 warehouse_id uuid NOT NULL,
 status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','POSTED','CANCELLED')),
 delivery_note_ref text,
 notes text,
 total_received_packs integer NOT NULL DEFAULT 0 CHECK (total_received_packs >= 0),
 accepted_base_units bigint NOT NULL DEFAULT 0 CHECK (accepted_base_units >= 0),
 quarantined_base_units bigint NOT NULL DEFAULT 0 CHECK (quarantined_base_units >= 0),
 rejected_base_units bigint NOT NULL DEFAULT 0 CHECK (rejected_base_units >= 0),
 created_by uuid NOT NULL,
 posted_by uuid,
 posted_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers(tenant_id, id),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, created_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, posted_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, receipt_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX goods_receipts_po ON goods_receipts(tenant_id, purchase_order_id, created_at DESC);

CREATE TABLE inventory_lots (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 warehouse_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 lot_number text NOT NULL CHECK (length(trim(lot_number)) BETWEEN 1 AND 80),
 expiry_date date NOT NULL,
 disposition text NOT NULL DEFAULT 'AVAILABLE' CHECK (disposition IN ('AVAILABLE','QUARANTINE','DAMAGED','EXPIRED')),
 source_receipt_id uuid,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, source_receipt_id) REFERENCES goods_receipts(tenant_id, id),
 UNIQUE (tenant_id, warehouse_id, sku_id, lot_number, expiry_date),
 UNIQUE (tenant_id, id)
);
CREATE INDEX inventory_lots_fefo ON inventory_lots(tenant_id, warehouse_id, sku_id, expiry_date ASC);

CREATE TABLE receipt_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 receipt_id uuid NOT NULL,
 po_line_id uuid NOT NULL,
 line_no integer NOT NULL CHECK (line_no > 0),
 sku_id uuid NOT NULL,
 sku_revision_id uuid NOT NULL,
 order_unit text NOT NULL CHECK (trim(order_unit) <> ''),
 base_units_per_order_pack bigint NOT NULL CHECK (base_units_per_order_pack > 0),
 received_packs integer NOT NULL CHECK (received_packs > 0),
 base_units bigint NOT NULL CHECK (base_units > 0),
 lot_id uuid,
 lot_number text NOT NULL CHECK (length(trim(lot_number)) BETWEEN 1 AND 80),
 expiry_date date NOT NULL,
 disposition text NOT NULL CHECK (disposition IN ('ACCEPTED','QUARANTINE','REJECTED_AT_DOCK')),
 inspection_note text,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, receipt_id) REFERENCES goods_receipts(tenant_id, id),
 FOREIGN KEY (tenant_id, po_line_id) REFERENCES po_lines(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id, sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id),
 FOREIGN KEY (tenant_id, lot_id) REFERENCES inventory_lots(tenant_id, id),
 UNIQUE (tenant_id, receipt_id, line_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX receipt_lines_po_line ON receipt_lines(tenant_id, po_line_id);

CREATE TABLE stock_balances (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 warehouse_id uuid NOT NULL,
 lot_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 physical_base_units bigint NOT NULL DEFAULT 0 CHECK (physical_base_units >= 0),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, lot_id) REFERENCES inventory_lots(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 UNIQUE (tenant_id, warehouse_id, lot_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX stock_balances_wh_sku ON stock_balances(tenant_id, warehouse_id, sku_id);

CREATE TABLE stock_movements (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 warehouse_id uuid NOT NULL,
 lot_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 movement_type text NOT NULL CHECK (movement_type IN ('RECEIPT_ACCEPTED','RECEIPT_QUARANTINE','QUARANTINE_RELEASE','LOT_DISPOSITION_CHANGE','RETURN_TO_SUPPLIER','ADJUSTMENT_GAIN','ADJUSTMENT_LOSS')),
 delta_base_units bigint NOT NULL,
 balance_after_base_units bigint NOT NULL CHECK (balance_after_base_units >= 0),
 source_type text NOT NULL CHECK (length(trim(source_type)) BETWEEN 1 AND 64),
 source_id uuid NOT NULL,
 reason text,
 actor_id uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, lot_id) REFERENCES inventory_lots(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, actor_id) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX stock_movements_lot ON stock_movements(tenant_id, lot_id, created_at ASC);

CREATE TABLE inventory_adjustments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 warehouse_id uuid NOT NULL,
 lot_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 adjustment_type text NOT NULL CHECK (adjustment_type IN ('COUNT_GAIN','COUNT_LOSS','DAMAGE','CORRECTION')),
 delta_base_units bigint NOT NULL CHECK (delta_base_units <> 0),
 status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED')),
 reason text NOT NULL CHECK (length(trim(reason)) BETWEEN 1 AND 500),
 requested_by uuid NOT NULL,
 decided_by uuid,
 decision_reason text,
 decided_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, lot_id) REFERENCES inventory_lots(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, requested_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, decided_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX inventory_adjustments_status ON inventory_adjustments(tenant_id, status, created_at DESC);

CREATE TABLE inventory_returns (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 return_no text NOT NULL CHECK (length(trim(return_no)) BETWEEN 1 AND 64),
 purchase_order_id uuid NOT NULL,
 receipt_id uuid NOT NULL,
 warehouse_id uuid NOT NULL,
 lot_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 return_base_units bigint NOT NULL CHECK (return_base_units > 0),
 status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED')),
 reason text NOT NULL CHECK (length(trim(reason)) BETWEEN 1 AND 500),
 requested_by uuid NOT NULL,
 decided_by uuid,
 decision_reason text,
 decided_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, receipt_id) REFERENCES goods_receipts(tenant_id, id),
 FOREIGN KEY (tenant_id, warehouse_id) REFERENCES warehouses(tenant_id, id),
 FOREIGN KEY (tenant_id, lot_id) REFERENCES inventory_lots(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, requested_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, decided_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, return_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX inventory_returns_po ON inventory_returns(tenant_id, purchase_order_id, status);

CREATE TABLE supplier_invoices (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 invoice_no text NOT NULL CHECK (length(trim(invoice_no)) BETWEEN 1 AND 80),
 normalized_invoice_no text NOT NULL CHECK (length(trim(normalized_invoice_no)) BETWEEN 1 AND 80),
 supplier_id uuid NOT NULL,
 purchase_order_id uuid,
 source_document_id uuid,
 invoice_date date NOT NULL,
 status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','NEEDS_LINK','RECONCILING','EXCEPTION','READY_FOR_ACCEPTANCE','ACCEPTED','REJECTED','CORRECTION_REQUIRED')),
 currency text NOT NULL DEFAULT 'VND' CHECK (currency = 'VND'),
 subtotal_vnd bigint NOT NULL DEFAULT 0 CHECK (subtotal_vnd >= 0),
 discount_vnd bigint NOT NULL DEFAULT 0 CHECK (discount_vnd >= 0),
 net_total_vnd bigint NOT NULL DEFAULT 0 CHECK (net_total_vnd >= 0),
 tax_vnd bigint NOT NULL DEFAULT 0 CHECK (tax_vnd >= 0),
 shipping_vnd bigint NOT NULL DEFAULT 0 CHECK (shipping_vnd >= 0),
 total_vnd bigint NOT NULL DEFAULT 0 CHECK (total_vnd >= 0),
 blocking_issue_count integer NOT NULL DEFAULT 0 CHECK (blocking_issue_count >= 0),
 payment_initiated boolean NOT NULL DEFAULT false CHECK (payment_initiated = false),
 notes text,
 created_by uuid NOT NULL,
 accepted_by uuid,
 accepted_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers(tenant_id, id),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 FOREIGN KEY (tenant_id, source_document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, created_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, accepted_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX supplier_invoices_source_doc ON supplier_invoices(tenant_id, source_document_id) WHERE source_document_id IS NOT NULL;
CREATE INDEX supplier_invoices_norm_no ON supplier_invoices(tenant_id, supplier_id, normalized_invoice_no);
CREATE INDEX supplier_invoices_po ON supplier_invoices(tenant_id, purchase_order_id, status);

CREATE TABLE invoice_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 invoice_id uuid NOT NULL,
 line_no integer NOT NULL CHECK (line_no > 0),
 sku_id uuid NOT NULL,
 po_line_id uuid,
 billed_packs integer NOT NULL CHECK (billed_packs > 0),
 unit_price_vnd bigint NOT NULL CHECK (unit_price_vnd >= 0),
 tax_bps integer NOT NULL CHECK (tax_bps BETWEEN 0 AND 10000),
 discount_vnd bigint NOT NULL DEFAULT 0 CHECK (discount_vnd >= 0),
 line_subtotal_vnd bigint NOT NULL CHECK (line_subtotal_vnd >= 0),
 line_net_vnd bigint NOT NULL CHECK (line_net_vnd >= 0),
 line_tax_vnd bigint NOT NULL CHECK (line_tax_vnd >= 0),
 line_total_vnd bigint NOT NULL CHECK (line_total_vnd >= 0),
 notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, invoice_id) REFERENCES supplier_invoices(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, po_line_id) REFERENCES po_lines(tenant_id, id),
 UNIQUE (tenant_id, invoice_id, line_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX invoice_lines_inv ON invoice_lines(tenant_id, invoice_id, line_no ASC);

CREATE TABLE invoice_allocations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 invoice_id uuid NOT NULL,
 invoice_line_id uuid NOT NULL,
 po_line_id uuid NOT NULL,
 receipt_line_id uuid NOT NULL,
 allocated_packs integer NOT NULL CHECK (allocated_packs > 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, invoice_id) REFERENCES supplier_invoices(tenant_id, id),
 FOREIGN KEY (tenant_id, invoice_line_id) REFERENCES invoice_lines(tenant_id, id),
 FOREIGN KEY (tenant_id, po_line_id) REFERENCES po_lines(tenant_id, id),
 FOREIGN KEY (tenant_id, receipt_line_id) REFERENCES receipt_lines(tenant_id, id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX invoice_allocations_receipt_line ON invoice_allocations(tenant_id, receipt_line_id);
CREATE INDEX invoice_allocations_inv ON invoice_allocations(tenant_id, invoice_id);

CREATE TABLE reconciliation_issues (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 invoice_id uuid NOT NULL,
 invoice_line_id uuid,
 issue_code text NOT NULL CHECK (issue_code IN ('INVOICE_DUPLICATE','SUPPLIER_MISMATCH','SKU_MISMATCH','PACK_MISMATCH','NO_PO_LINK','NO_ELIGIBLE_RECEIPT','QTY_OVER_RECEIPT','QTY_OVER_PO','ALREADY_BILLED','UNIT_PRICE_VARIANCE','TAX_VARIANCE','TOTAL_VARIANCE','RETURN_PENDING','QUARANTINE_PENDING','MISSING_EVIDENCE','HEADER_TOTAL_MISMATCH')),
 severity text NOT NULL CHECK (severity IN ('BLOCKING','WARNING')),
 waivable boolean NOT NULL DEFAULT false,
 status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','WAIVED','RESOLVED')),
 expected_value text,
 actual_value text,
 detail text NOT NULL CHECK (length(trim(detail)) BETWEEN 1 AND 500),
 resolved_by uuid,
 resolution_reason text,
 resolved_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, invoice_id) REFERENCES supplier_invoices(tenant_id, id),
 FOREIGN KEY (tenant_id, invoice_line_id) REFERENCES invoice_lines(tenant_id, id),
 FOREIGN KEY (tenant_id, resolved_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX reconciliation_issues_inv ON reconciliation_issues(tenant_id, invoice_id, status);

-- +goose StatementBegin
CREATE FUNCTION protect_stock_movements() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'stock movements are append only' USING ERRCODE = '42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER stock_movements_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON stock_movements FOR EACH STATEMENT EXECUTE FUNCTION protect_stock_movements();

-- +goose StatementBegin
CREATE FUNCTION protect_posted_receipts() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.status = 'POSTED' THEN
  RAISE EXCEPTION 'posted goods receipts are immutable' USING ERRCODE = '42501';
 END IF;
 RETURN NEW;
END $$;
-- +goose StatementEnd
CREATE TRIGGER goods_receipts_posted_locked BEFORE UPDATE OR DELETE ON goods_receipts FOR EACH ROW EXECUTE FUNCTION protect_posted_receipts();

ALTER TABLE goods_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE goods_receipts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON goods_receipts TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE receipt_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE receipt_lines FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON receipt_lines TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE inventory_lots ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_lots FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON inventory_lots TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE stock_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE stock_balances FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON stock_balances TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE stock_movements ENABLE ROW LEVEL SECURITY;
ALTER TABLE stock_movements FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON stock_movements TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE inventory_adjustments ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_adjustments FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON inventory_adjustments TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE inventory_returns ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_returns FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON inventory_returns TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE supplier_invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE supplier_invoices FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON supplier_invoices TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE invoice_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice_lines FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON invoice_lines TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE invoice_allocations ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice_allocations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON invoice_allocations TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE reconciliation_issues ENABLE ROW LEVEL SECURITY;
ALTER TABLE reconciliation_issues FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON reconciliation_issues TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE ON goods_receipts, receipt_lines, inventory_lots, stock_balances, inventory_adjustments, inventory_returns, supplier_invoices, reconciliation_issues TO pharmamatch_app;
GRANT SELECT, INSERT, DELETE ON invoice_allocations TO pharmamatch_app;
GRANT SELECT, INSERT ON stock_movements, invoice_lines TO pharmamatch_app;

-- +goose Down
DROP TRIGGER IF EXISTS goods_receipts_posted_locked ON goods_receipts;
DROP TRIGGER IF EXISTS stock_movements_locked ON stock_movements;
DROP TABLE IF EXISTS reconciliation_issues, invoice_allocations, invoice_lines, supplier_invoices, inventory_returns, inventory_adjustments, stock_movements, stock_balances, receipt_lines, inventory_lots, goods_receipts;
DROP FUNCTION IF EXISTS protect_posted_receipts();
DROP FUNCTION IF EXISTS protect_stock_movements();
