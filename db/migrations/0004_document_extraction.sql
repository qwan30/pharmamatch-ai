-- +goose Up
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_status_check;
ALTER TABLE documents ADD CONSTRAINT documents_status_check CHECK (
 status IN ('UPLOADING','QUARANTINED','QUEUED','PROCESSING','QUEUED_FOR_MATCH','NEEDS_REVIEW','READY','APPLIED','REJECTED','FAILED','CANCELLED')
);

ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_stage_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_stage_check CHECK (
 stage IN ('DOCUMENT_SCAN','DOCUMENT_EXTRACT','DOCUMENT_PARSE_CHUNK','DOCUMENT_EXTRACT_CHUNK','DOCUMENT_MATCH_CHUNK','DOCUMENT_FINALIZE','CATALOG_IMPORT','INDEX_BATCH','INDEX_PROMOTE','REPORT_EXPORT','EVAL_SHARD')
);

ALTER TABLE document_pages ADD COLUMN routing text NOT NULL DEFAULT 'PDF_NATIVE' CHECK (routing IN ('SHEET','PDF_NATIVE','PDF_OCR','IMAGE_OCR'));
ALTER TABLE document_pages ADD COLUMN rotation_deg integer NOT NULL DEFAULT 0 CHECK (rotation_deg IN (0, 90, 180, 270));
ALTER TABLE document_pages ADD COLUMN text_quality_bps integer NOT NULL DEFAULT 10000 CHECK (text_quality_bps BETWEEN 0 AND 10000);
GRANT UPDATE(routing,width_px,height_px,rotation_deg,checksum,artifact_key,text_quality_bps) ON document_pages TO pharmamatch_app;

CREATE TABLE document_runs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 run_no integer NOT NULL CHECK (run_no > 0),
 status text NOT NULL CHECK (status IN ('NEEDS_REVIEW','QUEUED_FOR_MATCH','EXTRACTION_INCOMPLETE','FAILED')),
 extraction_method text NOT NULL CHECK (extraction_method IN ('XLSX_DETERMINISTIC','CSV_DETERMINISTIC','PDF_NATIVE_DOCLING','PDF_OCR_PADDLE','PDF_MIXED_ROUTED','IMAGE_OCR_PADDLE','LLM_FALLBACK')),
 confidence_bps integer NOT NULL CHECK (confidence_bps BETWEEN 0 AND 10000),
 parser_version text NOT NULL CHECK (length(trim(parser_version)) BETWEEN 1 AND 80),
 model_version text NOT NULL CHECK (length(trim(model_version)) BETWEEN 1 AND 120),
 prompt_version text NOT NULL CHECK (length(trim(prompt_version)) BETWEEN 1 AND 80),
 is_current boolean NOT NULL DEFAULT true,
 warnings jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(warnings) = 'array'),
 prompt_injection_flags jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(prompt_injection_flags) = 'array'),
 issues jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(issues) = 'array'),
 evidence_anchors jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(evidence_anchors) = 'array'),
 created_at timestamptz NOT NULL DEFAULT now(),
 completed_at timestamptz,
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 UNIQUE (tenant_id, document_id, run_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX document_runs_doc ON document_runs(tenant_id, document_id, run_no DESC);

CREATE TABLE document_artifacts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 run_id uuid,
 stage text NOT NULL CHECK (length(trim(stage)) BETWEEN 1 AND 80),
 artifact_kind text NOT NULL CHECK (artifact_kind IN ('PAGE_PNG','DOCUMENT_IR','THUMBNAIL')),
 artifact_name text NOT NULL CHECK (length(trim(artifact_name)) BETWEEN 1 AND 128),
 object_key text NOT NULL CHECK (length(trim(object_key)) BETWEEN 1 AND 512),
 sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
 media_type text NOT NULL CHECK (length(trim(media_type)) BETWEEN 1 AND 160),
 size_bytes bigint NOT NULL CHECK (size_bytes > 0),
 schema_version text NOT NULL DEFAULT '1.0',
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, run_id) REFERENCES document_runs(tenant_id, id),
 UNIQUE (tenant_id, document_id, artifact_name),
 UNIQUE (tenant_id, id)
);

CREATE TABLE document_headers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 run_id uuid NOT NULL,
 revision_no integer NOT NULL DEFAULT 1 CHECK (revision_no > 0),
 document_type text NOT NULL CHECK (document_type IN ('SUPPLIER_QUOTE','PURCHASE_LIST','SUPPLIER_INVOICE','UNKNOWN')),
 supplier_name text,
 reference_no text,
 issue_date text,
 valid_until text,
 currency text,
 net_total_vnd bigint CHECK (net_total_vnd >= 0),
 tax_total_vnd bigint CHECK (tax_total_vnd >= 0),
 gross_total_vnd bigint CHECK (gross_total_vnd >= 0),
 evidence_ids text[] NOT NULL DEFAULT '{}',
 provenance text NOT NULL CHECK (provenance IN ('DETERMINISTIC','OCR','MODEL_EXTRACTED','USER_VERIFIED')),
 confidence_bps integer NOT NULL CHECK (confidence_bps BETWEEN 0 AND 10000),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, run_id) REFERENCES document_runs(tenant_id, id),
 UNIQUE (tenant_id, run_id, revision_no),
 UNIQUE (tenant_id, id)
);

CREATE TABLE extracted_rows (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 run_id uuid NOT NULL,
 source_row_key text NOT NULL CHECK (length(trim(source_row_key)) BETWEEN 1 AND 160),
 ordinal integer NOT NULL CHECK (ordinal > 0),
 current_revision_no integer NOT NULL DEFAULT 1 CHECK (current_revision_no > 0),
 disposition text NOT NULL DEFAULT 'PENDING' CHECK (disposition IN ('PENDING','NEEDS_REVIEW','MATCHED','EXCLUDED')),
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, run_id) REFERENCES document_runs(tenant_id, id),
 UNIQUE (tenant_id, run_id, source_row_key),
 UNIQUE (tenant_id, id)
);
CREATE INDEX extracted_rows_run ON extracted_rows(tenant_id, run_id, ordinal ASC);

CREATE TABLE row_revisions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 row_id uuid NOT NULL,
 revision_no integer NOT NULL CHECK (revision_no > 0),
 raw_name text,
 normalized_name text,
 supplier_sku text,
 barcode text,
 brand text,
 ingredients_raw text[] NOT NULL DEFAULT '{}',
 strength_raw text[] NOT NULL DEFAULT '{}',
 dosage_form text,
 route text,
 release_type text,
 manufacturer text,
 pack_raw text,
 lot_number text,
 expiry_date text,
 qty_packs integer CHECK (qty_packs > 0),
 order_unit text,
 unit_price_vnd bigint CHECK (unit_price_vnd >= 0),
 price_basis text,
 tax_bps integer CHECK (tax_bps BETWEEN 0 AND 10000),
 line_total_vnd bigint CHECK (line_total_vnd >= 0),
 notes text,
 provenance text NOT NULL CHECK (provenance IN ('DETERMINISTIC','OCR','MODEL_EXTRACTED','USER_VERIFIED')),
 confidence_bps integer NOT NULL CHECK (confidence_bps BETWEEN 0 AND 10000),
 evidence_ids text[] NOT NULL DEFAULT '{}',
 warnings text[] NOT NULL DEFAULT '{}',
 issues text[] NOT NULL DEFAULT '{}',
 prompt_injection_flags text[] NOT NULL DEFAULT '{}',
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, row_id) REFERENCES extracted_rows(tenant_id, id),
 UNIQUE (tenant_id, row_id, revision_no),
 UNIQUE (tenant_id, id)
);

CREATE TABLE ai_daily_budgets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 budget_day date NOT NULL,
 daily_token_cap bigint NOT NULL CHECK (daily_token_cap >= 0),
 reserved_tokens bigint NOT NULL DEFAULT 0 CHECK (reserved_tokens >= 0),
 used_input_tokens bigint NOT NULL DEFAULT 0 CHECK (used_input_tokens >= 0),
 used_output_tokens bigint NOT NULL DEFAULT 0 CHECK (used_output_tokens >= 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 UNIQUE (tenant_id, budget_day),
 UNIQUE (tenant_id, id)
);

CREATE TABLE ai_usage_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid,
 job_id uuid,
 run_id uuid,
 call_id text NOT NULL CHECK (length(trim(call_id)) BETWEEN 1 AND 128),
 attempt_no integer NOT NULL CHECK (attempt_no > 0),
 stage text NOT NULL CHECK (stage IN ('DOCUMENT_SCAN','DOCUMENT_EXTRACT','DOCUMENT_PARSE_CHUNK','DOCUMENT_EXTRACT_CHUNK','DOCUMENT_MATCH_CHUNK','DOCUMENT_FINALIZE','CATALOG_IMPORT','INDEX_BATCH','INDEX_PROMOTE','REPORT_EXPORT','EVAL_SHARD')),
 provider text NOT NULL CHECK (length(trim(provider)) BETWEEN 1 AND 80),
 model text NOT NULL CHECK (length(trim(model)) BETWEEN 1 AND 120),
 prompt_version text NOT NULL CHECK (length(trim(prompt_version)) BETWEEN 1 AND 80),
 status text NOT NULL CHECK (status IN ('SUCCEEDED','FAILED','FALLBACK','BUDGET_BLOCKED')),
 input_tokens bigint NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
 output_tokens bigint NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
 cache_tokens bigint NOT NULL DEFAULT 0 CHECK (cache_tokens >= 0),
 latency_ms integer NOT NULL DEFAULT 0 CHECK (latency_ms >= 0),
 estimated_cost_micro_usd bigint NOT NULL DEFAULT 0 CHECK (estimated_cost_micro_usd >= 0),
 fallback_used boolean NOT NULL DEFAULT false,
 repair_used boolean NOT NULL DEFAULT false,
 error_code text,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id),
 FOREIGN KEY (tenant_id, run_id) REFERENCES document_runs(tenant_id, id),
 UNIQUE (tenant_id, call_id, attempt_no),
 UNIQUE (tenant_id, id)
);
CREATE INDEX ai_usage_events_day ON ai_usage_events(tenant_id, created_at DESC, id);

-- +goose StatementBegin
CREATE FUNCTION protect_row_revision() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'row revisions are immutable' USING ERRCODE='42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER row_revisions_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON row_revisions FOR EACH STATEMENT EXECUTE FUNCTION protect_row_revision();

ALTER TABLE document_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON document_runs TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE document_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_artifacts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON document_artifacts TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE document_headers ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_headers FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON document_headers TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE extracted_rows ENABLE ROW LEVEL SECURITY;
ALTER TABLE extracted_rows FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON extracted_rows TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE row_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE row_revisions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON row_revisions TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE ai_daily_budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_daily_budgets FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON ai_daily_budgets TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE ai_usage_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_usage_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON ai_usage_events TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE(is_current,status,completed_at) ON document_runs TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(sha256,size_bytes,media_type,run_id) ON document_artifacts TO pharmamatch_app;
GRANT SELECT, INSERT ON document_headers TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(current_revision_no,disposition,updated_at) ON extracted_rows TO pharmamatch_app;
GRANT SELECT, INSERT ON row_revisions TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(daily_token_cap,reserved_tokens,used_input_tokens,used_output_tokens,updated_at,version) ON ai_daily_budgets TO pharmamatch_app;
GRANT SELECT, INSERT ON ai_usage_events TO pharmamatch_app;

-- +goose Down
DROP TABLE ai_usage_events, ai_daily_budgets, row_revisions, extracted_rows, document_headers, document_artifacts, document_runs;
DROP FUNCTION protect_row_revision();
ALTER TABLE document_pages DROP COLUMN IF EXISTS text_quality_bps;
ALTER TABLE document_pages DROP COLUMN IF EXISTS rotation_deg;
ALTER TABLE document_pages DROP COLUMN IF EXISTS routing;
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_stage_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_stage_check CHECK (
 stage IN ('DOCUMENT_SCAN','DOCUMENT_PARSE_CHUNK','DOCUMENT_EXTRACT_CHUNK','DOCUMENT_MATCH_CHUNK','DOCUMENT_FINALIZE','CATALOG_IMPORT','INDEX_BATCH','INDEX_PROMOTE','REPORT_EXPORT','EVAL_SHARD')
);
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_status_check;
ALTER TABLE documents ADD CONSTRAINT documents_status_check CHECK (
 status IN ('UPLOADING','QUARANTINED','QUEUED','PROCESSING','NEEDS_REVIEW','READY','APPLIED','REJECTED','FAILED','CANCELLED')
);
