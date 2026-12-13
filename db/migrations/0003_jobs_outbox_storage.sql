-- +goose Up
CREATE TABLE documents (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 supplier_id uuid,
 uploaded_by uuid NOT NULL,
 filename text NOT NULL CHECK (length(trim(filename)) BETWEEN 1 AND 255),
 declared_type text NOT NULL CHECK (declared_type IN ('SUPPLIER_QUOTE','PURCHASE_LIST','SUPPLIER_INVOICE','UNKNOWN')),
 content_type text NOT NULL CHECK (length(trim(content_type)) BETWEEN 1 AND 160),
 detected_mime text,
 size_bytes bigint NOT NULL CHECK (size_bytes BETWEEN 1 AND 26214400),
 uploaded_size_bytes bigint CHECK (uploaded_size_bytes IS NULL OR uploaded_size_bytes BETWEEN 1 AND 26214400),
 client_sha256 text CHECK (client_sha256 IS NULL OR client_sha256 ~ '^[a-f0-9]{64}$'),
 sha256 text CHECK (sha256 IS NULL OR sha256 ~ '^[a-f0-9]{64}$'),
 object_key text NOT NULL CHECK (length(trim(object_key)) BETWEEN 1 AND 512),
 status text NOT NULL DEFAULT 'UPLOADING' CHECK (status IN ('UPLOADING','QUARANTINED','QUEUED','PROCESSING','NEEDS_REVIEW','READY','APPLIED','REJECTED','FAILED','CANCELLED')),
 duplicate_of_id uuid,
 page_count integer CHECK (page_count IS NULL OR page_count >= 0),
 rejection_reason text,
 retention_state text NOT NULL DEFAULT 'ACTIVE' CHECK (retention_state IN ('ACTIVE','QUARANTINE_PURGE_PENDING','PURGED')),
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, uploaded_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers(tenant_id, id),
 FOREIGN KEY (tenant_id, duplicate_of_id) REFERENCES documents(tenant_id, id),
 UNIQUE (tenant_id, object_key),
 UNIQUE (tenant_id, id)
);
CREATE INDEX documents_listing ON documents(tenant_id, status, created_at DESC, id);
CREATE INDEX documents_dedup ON documents(tenant_id, sha256, declared_type) WHERE sha256 IS NOT NULL AND status NOT IN ('UPLOADING','REJECTED','CANCELLED');

CREATE TABLE document_pages (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 page_no integer NOT NULL CHECK (page_no > 0),
 width_px integer CHECK (width_px IS NULL OR width_px > 0),
 height_px integer CHECK (height_px IS NULL OR height_px > 0),
 checksum text CHECK (checksum IS NULL OR checksum ~ '^[a-f0-9]{64}$'),
 artifact_key text,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 UNIQUE (tenant_id, document_id, page_no),
 UNIQUE (tenant_id, id)
);

CREATE TABLE jobs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 entity_type text NOT NULL CHECK (length(trim(entity_type)) BETWEEN 1 AND 80),
 entity_id uuid NOT NULL,
 run_id uuid NOT NULL,
 stage text NOT NULL CHECK (stage IN ('DOCUMENT_SCAN','DOCUMENT_PARSE_CHUNK','DOCUMENT_EXTRACT_CHUNK','DOCUMENT_MATCH_CHUNK','DOCUMENT_FINALIZE','CATALOG_IMPORT','INDEX_BATCH','INDEX_PROMOTE','REPORT_EXPORT','EVAL_SHARD')),
 chunk_id text NOT NULL DEFAULT '0' CHECK (length(trim(chunk_id)) BETWEEN 1 AND 80),
 queue text NOT NULL CHECK (queue IN ('scan','ocr','extract','match','index','general','eval')),
 state text NOT NULL DEFAULT 'PENDING' CHECK (state IN ('PENDING','RUNNING','RETRY_WAIT','SUCCEEDED','DEAD_LETTER','CANCELLED')),
 generation integer NOT NULL DEFAULT 1 CHECK (generation > 0),
 fence_token bigint NOT NULL DEFAULT 0 CHECK (fence_token >= 0),
 attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
 max_attempts integer NOT NULL DEFAULT 4 CHECK (max_attempts BETWEEN 1 AND 20),
 CHECK (attempt_count <= max_attempts),
 lease_owner text,
 lease_until timestamptz,
 CHECK (state <> 'RUNNING' OR (lease_owner IS NOT NULL AND lease_until IS NOT NULL AND fence_token > 0 AND attempt_count > 0)),
 due_at timestamptz NOT NULL DEFAULT now(),
 last_dispatched_at timestamptz,
 input_hash text NOT NULL CHECK (length(trim(input_hash)) BETWEEN 1 AND 128),
 payload jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(payload) = 'object'),
 result_digest text CHECK (result_digest IS NULL OR result_digest ~ '^[a-f0-9]{64}$'),
 result jsonb,
 last_error_code text,
 last_error_message text,
 trace_id text NOT NULL DEFAULT '',
 traceparent text NOT NULL DEFAULT '',
 requested_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, requested_by) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, entity_id, run_id, stage, chunk_id, input_hash, generation),
 UNIQUE (tenant_id, id)
);
CREATE INDEX jobs_listing ON jobs(tenant_id, state, created_at DESC, id);
CREATE INDEX jobs_entity_lookup ON jobs(tenant_id, entity_id, created_at DESC);
CREATE INDEX jobs_due_sched ON jobs(state, due_at) WHERE state IN ('PENDING','RETRY_WAIT');
CREATE INDEX jobs_lease_expiry ON jobs(state, lease_until) WHERE state = 'RUNNING';

CREATE TABLE job_attempts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 job_id uuid NOT NULL,
 attempt_no integer NOT NULL CHECK (attempt_no > 0),
 fence_token bigint NOT NULL CHECK (fence_token > 0),
 worker_id text NOT NULL CHECK (length(trim(worker_id)) BETWEEN 1 AND 160),
 outcome text NOT NULL DEFAULT 'RUNNING' CHECK (outcome IN ('RUNNING','SUCCEEDED','RETRYABLE_FAILURE','PERMANENT_FAILURE','LEASE_EXPIRED','CANCELLED')),
 error_code text,
 error_message text,
 usage jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(usage) = 'object'),
 started_at timestamptz NOT NULL DEFAULT now(),
 finished_at timestamptz,
 FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id),
 UNIQUE (tenant_id, job_id, attempt_no),
 UNIQUE (tenant_id, job_id, fence_token),
 UNIQUE (tenant_id, id)
);

CREATE TABLE file_scan_results (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 job_id uuid NOT NULL,
 verdict text NOT NULL CHECK (verdict IN ('CLEAN','REJECTED','FAILED')),
 detected_mime text NOT NULL DEFAULT '',
 server_sha256 text NOT NULL CHECK (server_sha256 ~ '^[a-f0-9]{64}$'),
 size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
 page_count integer CHECK (page_count IS NULL OR page_count >= 0),
 reason_codes text[] NOT NULL DEFAULT '{}',
 scanner_version text NOT NULL CHECK (length(trim(scanner_version)) BETWEEN 1 AND 80),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX file_scan_results_doc ON file_scan_results(tenant_id, document_id, created_at DESC);

CREATE TABLE outbox_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 event_id uuid NOT NULL,
 aggregate_type text NOT NULL CHECK (length(trim(aggregate_type)) BETWEEN 1 AND 80),
 aggregate_id uuid NOT NULL,
 aggregate_version bigint NOT NULL CHECK (aggregate_version > 0),
 event_type text NOT NULL CHECK (length(trim(event_type)) BETWEEN 1 AND 120),
 schema_version integer NOT NULL DEFAULT 1 CHECK (schema_version > 0),
 job_id uuid,
 queue text CHECK (queue IS NULL OR queue IN ('scan','ocr','extract','match','index','general','eval')),
 payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
 traceparent text NOT NULL DEFAULT '',
 status text NOT NULL DEFAULT 'UNPUBLISHED' CHECK (status IN ('UNPUBLISHED','CLAIMED','PUBLISHED')),
 available_at timestamptz NOT NULL DEFAULT now(),
 claim_owner text,
 claim_until timestamptz,
 publish_attempts integer NOT NULL DEFAULT 0 CHECK (publish_attempts >= 0),
 published_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id),
 UNIQUE (tenant_id, event_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX outbox_dispatch_due ON outbox_events(status, available_at) WHERE status IN ('UNPUBLISHED','CLAIMED');

-- +goose StatementBegin
CREATE FUNCTION protect_scan_result() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'file scan results are immutable' USING ERRCODE='42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER file_scan_results_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON file_scan_results FOR EACH STATEMENT EXECUTE FUNCTION protect_scan_result();

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON documents TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE document_pages ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_pages FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON document_pages TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE file_scan_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE file_scan_results FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON file_scan_results TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON jobs TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE job_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON job_attempts TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE outbox_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE outbox_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON outbox_events TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE(status,detected_mime,uploaded_size_bytes,sha256,duplicate_of_id,page_count,rejection_reason,retention_state,updated_at,version) ON documents TO pharmamatch_app;
GRANT SELECT, INSERT ON document_pages, file_scan_results TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(state,generation,fence_token,attempt_count,max_attempts,lease_owner,lease_until,due_at,last_dispatched_at,result_digest,result,last_error_code,last_error_message,updated_at,version) ON jobs TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(outcome,error_code,error_message,usage,finished_at) ON job_attempts TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(status,available_at,claim_owner,claim_until,publish_attempts,published_at) ON outbox_events TO pharmamatch_app;

-- +goose StatementBegin
CREATE FUNCTION pm_due_tenants() RETURNS TABLE(tenant_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
 SELECT DISTINCT o.tenant_id FROM public.outbox_events o
  WHERE (o.status = 'UNPUBLISHED' AND o.available_at <= clock_timestamp())
     OR (o.status = 'CLAIMED' AND o.claim_until <= clock_timestamp())
 UNION
 SELECT DISTINCT j.tenant_id FROM public.jobs j
  WHERE (j.state = 'RUNNING' AND j.lease_until <= clock_timestamp())
     OR (j.state = 'RETRY_WAIT' AND j.due_at <= clock_timestamp())
     OR (j.state = 'PENDING' AND j.due_at <= clock_timestamp() AND (j.last_dispatched_at IS NULL OR j.last_dispatched_at <= clock_timestamp() - interval '15 seconds'))
$$;
-- +goose StatementEnd
-- +goose StatementBegin
CREATE FUNCTION pm_job_tenant(p_job_id uuid) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
 SELECT j.tenant_id FROM public.jobs j WHERE j.id = p_job_id
$$;
-- +goose StatementEnd
-- +goose StatementBegin
CREATE FUNCTION pm_document_tenant(p_document_id uuid) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
 SELECT d.tenant_id FROM public.documents d WHERE d.id = p_document_id
$$;
-- +goose StatementEnd

REVOKE ALL ON FUNCTION pm_due_tenants(), pm_job_tenant(uuid), pm_document_tenant(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pm_due_tenants(), pm_job_tenant(uuid), pm_document_tenant(uuid) TO pharmamatch_login;

-- +goose Down
DROP FUNCTION pm_due_tenants(), pm_job_tenant(uuid), pm_document_tenant(uuid);
DROP TABLE outbox_events, file_scan_results, job_attempts, jobs, document_pages, documents;
DROP FUNCTION protect_scan_result();
