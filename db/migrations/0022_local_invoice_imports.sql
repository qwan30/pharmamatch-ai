-- +goose Up
CREATE TABLE local_invoice_imports (
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 UNIQUE (tenant_id,id),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 receipt_id uuid NOT NULL DEFAULT gen_random_uuid(),
 event_id text NOT NULL,
 invoice_id uuid NOT NULL,
 source_version bigint NOT NULL,
 attempt integer NOT NULL,
 supplier_id uuid NOT NULL,
 purchase_order_id uuid NOT NULL,
 invoice_no text NOT NULL CHECK(length(trim(invoice_no)) BETWEEN 1 AND 80),
 invoice_date date NOT NULL,
 currency text NOT NULL CHECK(currency='VND'),
 net_vnd bigint NOT NULL CHECK(net_vnd>=0),
 tax_vnd bigint NOT NULL CHECK(tax_vnd>=0),
 freight_vnd bigint NOT NULL CHECK(freight_vnd>=0),
 gross_vnd bigint NOT NULL CHECK(gross_vnd>0) CHECK(gross_vnd=net_vnd::numeric+tax_vnd+freight_vnd),
 acknowledged_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (tenant_id,receipt_id),
 UNIQUE (tenant_id,event_id),
 UNIQUE (tenant_id,invoice_id),
 FOREIGN KEY (tenant_id,invoice_id,source_version,attempt) REFERENCES invoice_pilot_attempts(tenant_id,invoice_id,source_version,attempt),
 FOREIGN KEY (tenant_id,supplier_id) REFERENCES suppliers(tenant_id,id),
 FOREIGN KEY (tenant_id,purchase_order_id) REFERENCES purchase_orders(tenant_id,id)
);
ALTER TABLE local_invoice_imports ENABLE ROW LEVEL SECURITY;
ALTER TABLE local_invoice_imports FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON local_invoice_imports TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON local_invoice_imports TO pharmamatch_app;
-- +goose Down
DROP TABLE local_invoice_imports;
