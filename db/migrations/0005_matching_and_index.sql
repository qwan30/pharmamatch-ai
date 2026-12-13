-- +goose Up
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_stage_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_stage_check CHECK (
 stage IN ('DOCUMENT_SCAN','DOCUMENT_EXTRACT','MATCH_ROWS','CATALOG_INDEX_REBUILD','DOCUMENT_PARSE_CHUNK','DOCUMENT_EXTRACT_CHUNK','DOCUMENT_MATCH_CHUNK','DOCUMENT_FINALIZE','CATALOG_IMPORT','INDEX_BATCH','INDEX_PROMOTE','REPORT_EXPORT','EVAL_SHARD')
);

CREATE TABLE catalog_index_generations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 generation_no integer NOT NULL CHECK (generation_no > 0),
 collection_name text NOT NULL CHECK (length(trim(collection_name)) BETWEEN 1 AND 160),
 status text NOT NULL DEFAULT 'BUILDING' CHECK (status IN ('BUILDING','ACTIVE','SUPERSEDED','FAILED')),
 expected_count integer NOT NULL DEFAULT 0 CHECK (expected_count >= 0),
 indexed_count integer NOT NULL DEFAULT 0 CHECK (indexed_count >= 0),
 checksum text CHECK (checksum IS NULL OR checksum ~ '^[a-f0-9]{64}$'),
 embedding_model text NOT NULL DEFAULT 'BAAI/bge-m3' CHECK (length(trim(embedding_model)) BETWEEN 1 AND 120),
 sparse_model text NOT NULL DEFAULT 'bm25-vi-en-v1' CHECK (length(trim(sparse_model)) BETWEEN 1 AND 120),
 reranker_model text NOT NULL DEFAULT 'BAAI/bge-reranker-v2-m3' CHECK (length(trim(reranker_model)) BETWEEN 1 AND 120),
 failure_reason text,
 activated_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 UNIQUE (tenant_id, generation_no),
 UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX catalog_index_single_active ON catalog_index_generations(tenant_id) WHERE status = 'ACTIVE';

CREATE TABLE match_runs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 document_run_id uuid NOT NULL,
 job_id uuid NOT NULL,
 policy_version text NOT NULL CHECK (length(trim(policy_version)) BETWEEN 1 AND 80),
 index_generation text,
 model_version text NOT NULL CHECK (length(trim(model_version)) BETWEEN 1 AND 120),
 calibrated_auto_enabled boolean NOT NULL DEFAULT false,
 retrieval_degraded boolean NOT NULL DEFAULT false,
 status text NOT NULL DEFAULT 'COMPLETED' CHECK (status IN ('RUNNING','COMPLETED','FAILED')),
 is_current boolean NOT NULL DEFAULT true,
 total_rows integer NOT NULL DEFAULT 0 CHECK (total_rows >= 0),
 auto_matched_count integer NOT NULL DEFAULT 0 CHECK (auto_matched_count >= 0),
 needs_review_count integer NOT NULL DEFAULT 0 CHECK (needs_review_count >= 0),
 unmatched_count integer NOT NULL DEFAULT 0 CHECK (unmatched_count >= 0),
 rejected_conflict_count integer NOT NULL DEFAULT 0 CHECK (rejected_conflict_count >= 0),
 manual_matched_count integer NOT NULL DEFAULT 0 CHECK (manual_matched_count >= 0),
 excluded_count integer NOT NULL DEFAULT 0 CHECK (excluded_count >= 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 completed_at timestamptz,
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, document_run_id) REFERENCES document_runs(tenant_id, id),
 FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX match_runs_doc ON match_runs(tenant_id, document_id, created_at DESC);

CREATE TABLE match_candidates (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 match_run_id uuid NOT NULL,
 row_id uuid NOT NULL,
 row_revision_id uuid NOT NULL,
 sku_id uuid NOT NULL,
 sku_revision_id uuid NOT NULL,
 sku_code text NOT NULL CHECK (length(trim(sku_code)) BETWEEN 1 AND 120),
 sku_revision_no bigint NOT NULL CHECK (sku_revision_no > 0),
 brand text NOT NULL DEFAULT '',
 exact_match boolean NOT NULL DEFAULT false,
 bm25_rank integer CHECK (bm25_rank IS NULL OR bm25_rank >= 1),
 dense_rank integer CHECK (dense_rank IS NULL OR dense_rank >= 1),
 fuzzy_rank integer CHECK (fuzzy_rank IS NULL OR fuzzy_rank >= 1),
 rrf_score_bps integer NOT NULL DEFAULT 0 CHECK (rrf_score_bps BETWEEN 0 AND 10000),
 reranker_score_bps integer NOT NULL DEFAULT 0 CHECK (reranker_score_bps BETWEEN 0 AND 10000),
 calibrated_p_bps integer CHECK (calibrated_p_bps IS NULL OR calibrated_p_bps BETWEEN 0 AND 10000),
 gates jsonb NOT NULL CHECK (jsonb_typeof(gates) = 'object'),
 eligible_for_auto boolean NOT NULL DEFAULT false,
 rejection_reasons text[] NOT NULL DEFAULT '{}',
 rank_ordinal integer NOT NULL DEFAULT 1 CHECK (rank_ordinal > 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, match_run_id) REFERENCES match_runs(tenant_id, id),
 FOREIGN KEY (tenant_id, row_id) REFERENCES extracted_rows(tenant_id, id),
 FOREIGN KEY (tenant_id, row_revision_id) REFERENCES row_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, sku_id, sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id),
 UNIQUE (tenant_id, match_run_id, row_revision_id, sku_revision_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX match_candidates_run_row ON match_candidates(tenant_id, match_run_id, row_id, rank_ordinal ASC);

CREATE TABLE match_decisions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 match_run_id uuid NOT NULL,
 row_id uuid NOT NULL,
 row_revision_id uuid NOT NULL,
 source_row_key text NOT NULL CHECK (length(trim(source_row_key)) BETWEEN 1 AND 160),
 decision text NOT NULL CHECK (decision IN ('AUTO_MATCHED','NEEDS_REVIEW','UNMATCHED','REJECTED_CONFLICT','MANUAL_MATCHED','EXCLUDED')),
 decision_reason text NOT NULL CHECK (length(trim(decision_reason)) BETWEEN 1 AND 80),
 selected_sku_id uuid,
 selected_sku_revision_id uuid,
 calibrated_p_bps integer CHECK (calibrated_p_bps IS NULL OR calibrated_p_bps BETWEEN 0 AND 10000),
 used_exact_fast_path boolean NOT NULL DEFAULT false,
 used_semantic_retrieval boolean NOT NULL DEFAULT false,
 reason_codes text[] NOT NULL DEFAULT '{}',
 policy_version text NOT NULL CHECK (length(trim(policy_version)) BETWEEN 1 AND 80),
 is_current boolean NOT NULL DEFAULT true,
 CHECK (decision NOT IN ('AUTO_MATCHED','MANUAL_MATCHED') OR (selected_sku_id IS NOT NULL AND selected_sku_revision_id IS NOT NULL)),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, match_run_id) REFERENCES match_runs(tenant_id, id),
 FOREIGN KEY (tenant_id, row_id) REFERENCES extracted_rows(tenant_id, id),
 FOREIGN KEY (tenant_id, row_revision_id) REFERENCES row_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, selected_sku_id, selected_sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id),
 UNIQUE (tenant_id, match_run_id, row_revision_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX match_decisions_run ON match_decisions(tenant_id, match_run_id, created_at ASC);

ALTER TABLE catalog_index_generations ENABLE ROW LEVEL SECURITY;
ALTER TABLE catalog_index_generations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON catalog_index_generations TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE match_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE match_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON match_runs TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE match_candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE match_candidates FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON match_candidates TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE match_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE match_decisions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON match_decisions TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE(status,expected_count,indexed_count,checksum,embedding_model,sparse_model,reranker_model,failure_reason,activated_at,updated_at,version) ON catalog_index_generations TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(is_current,status,completed_at) ON match_runs TO pharmamatch_app;
GRANT SELECT, INSERT ON match_candidates TO pharmamatch_app;
GRANT SELECT, INSERT, UPDATE(is_current) ON match_decisions TO pharmamatch_app;

-- +goose Down
DROP TABLE match_decisions, match_candidates, match_runs, catalog_index_generations;
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_stage_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_stage_check CHECK (
 stage IN ('DOCUMENT_SCAN','DOCUMENT_EXTRACT','DOCUMENT_PARSE_CHUNK','DOCUMENT_EXTRACT_CHUNK','DOCUMENT_MATCH_CHUNK','DOCUMENT_FINALIZE','CATALOG_IMPORT','INDEX_BATCH','INDEX_PROMOTE','REPORT_EXPORT','EVAL_SHARD')
);
