-- +goose Up
-- +goose StatementBegin
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['portal_bindings','portal_deliveries','invoice_pilot_attempts','local_invoice_imports'] LOOP
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema=current_schema() AND table_name=t AND column_name='id') THEN
   EXECUTE format('ALTER TABLE %I ADD COLUMN id uuid NOT NULL DEFAULT gen_random_uuid(), ADD UNIQUE (tenant_id,id)',t);
  END IF;
 END LOOP;
END $$;
-- +goose StatementEnd
-- +goose Down
SELECT 1;
