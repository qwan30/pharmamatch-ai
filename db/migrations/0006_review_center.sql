-- +goose Up

CREATE TABLE review_tasks (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 document_id uuid NOT NULL,
 row_id uuid NOT NULL,
 row_revision_id uuid NOT NULL,
 source_row_key text NOT NULL CHECK (length(trim(source_row_key)) BETWEEN 1 AND 160),
 status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','IN_PROGRESS','RESOLVED_MATCH','RESOLVED_EXCLUDED','ESCALATED','SUPERSEDED')),
 priority integer NOT NULL DEFAULT 100 CHECK (priority BETWEEN 1 AND 1000),
 reason_codes text[] NOT NULL DEFAULT '{}',
 claimed_by uuid,
 lease_until timestamptz,
 selected_sku_id uuid,
 selected_sku_revision_id uuid,
 exclusion_code text,
 resolution_reason text,
 resolved_by uuid,
 resolved_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
 FOREIGN KEY (tenant_id, row_id) REFERENCES extracted_rows(tenant_id, id),
 FOREIGN KEY (tenant_id, row_revision_id) REFERENCES row_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, claimed_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, resolved_by) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, selected_sku_id) REFERENCES product_skus(tenant_id, id),
 FOREIGN KEY (tenant_id, selected_sku_id, selected_sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id),
 UNIQUE (tenant_id, row_id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX review_tasks_queue ON review_tasks(tenant_id, status, priority ASC, created_at ASC);
CREATE INDEX review_tasks_doc ON review_tasks(tenant_id, document_id, status);
CREATE INDEX review_tasks_claim ON review_tasks(tenant_id, claimed_by, lease_until);

CREATE TABLE review_actions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 task_id uuid NOT NULL,
 actor_id uuid NOT NULL,
 action_type text NOT NULL CHECK (action_type IN ('CREATED','REOPENED','CLAIMED','CLAIM_CONFLICT','RELEASED','CORRECTED','CONFIRM_MATCH','EXCLUDE_ROW','ESCALATE')),
 row_revision_id uuid,
 selected_sku_id uuid,
 reason text NOT NULL DEFAULT '',
 metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (tenant_id, task_id) REFERENCES review_tasks(tenant_id, id),
 FOREIGN KEY (tenant_id, actor_id) REFERENCES memberships(tenant_id, user_id),
 FOREIGN KEY (tenant_id, row_revision_id) REFERENCES row_revisions(tenant_id, id),
 FOREIGN KEY (tenant_id, selected_sku_id) REFERENCES product_skus(tenant_id, id),
 UNIQUE (tenant_id, id)
);
CREATE INDEX review_actions_task ON review_actions(tenant_id, task_id, created_at ASC);

-- +goose StatementBegin
CREATE FUNCTION protect_review_actions() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'review actions are append only' USING ERRCODE = '42501';
END $$;
-- +goose StatementEnd
CREATE TRIGGER review_actions_locked BEFORE UPDATE OR DELETE OR TRUNCATE ON review_actions FOR EACH STATEMENT EXECUTE FUNCTION protect_review_actions();

ALTER TABLE offer_revisions
 ADD COLUMN source_document_id uuid,
 ADD COLUMN source_row_id uuid,
 ADD CONSTRAINT offer_revisions_source_document_fk FOREIGN KEY (tenant_id, source_document_id) REFERENCES documents(tenant_id, id),
 ADD CONSTRAINT offer_revisions_source_row_fk FOREIGN KEY (tenant_id, source_row_id) REFERENCES extracted_rows(tenant_id, id);

ALTER TABLE review_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE review_tasks FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON review_tasks TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE review_actions ENABLE ROW LEVEL SECURITY;
ALTER TABLE review_actions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON review_actions TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT, UPDATE ON review_tasks TO pharmamatch_app;
GRANT SELECT, INSERT ON review_actions TO pharmamatch_app;
GRANT UPDATE(decision, decision_reason, selected_sku_id, selected_sku_revision_id, row_revision_id) ON match_decisions TO pharmamatch_app;

-- +goose Down
ALTER TABLE offer_revisions
 DROP CONSTRAINT IF EXISTS offer_revisions_source_row_fk,
 DROP CONSTRAINT IF EXISTS offer_revisions_source_document_fk,
 DROP COLUMN IF EXISTS source_row_id,
 DROP COLUMN IF EXISTS source_document_id;
DROP TRIGGER IF EXISTS review_actions_locked ON review_actions;
DROP TABLE IF EXISTS review_actions;
DROP FUNCTION IF EXISTS protect_review_actions();
DROP TABLE IF EXISTS review_tasks;
