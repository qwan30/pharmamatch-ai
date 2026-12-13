-- +goose Up

CREATE TABLE copilot_threads (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 owner_id uuid NOT NULL,
 title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 100),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 deleted_at timestamptz,
 FOREIGN KEY (tenant_id, owner_id) REFERENCES memberships(tenant_id, user_id),
 UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, id, owner_id)
);
CREATE INDEX copilot_threads_owner ON copilot_threads(tenant_id, owner_id, id) WHERE deleted_at IS NULL;

CREATE TABLE copilot_messages (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 thread_id uuid NOT NULL,
 actor_id uuid NOT NULL,
 message text NOT NULL CHECK (length(message) BETWEEN 1 AND 4000),
 locale text NOT NULL CHECK (locale IN ('vi', 'en')),
 state text NOT NULL DEFAULT 'RUNNING' CHECK (state IN ('RUNNING', 'COMPLETED', 'CANCELLED', 'FAILED')),
 events jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(events) = 'array' AND jsonb_array_length(events) <= 40),
 tools_started smallint NOT NULL DEFAULT 0 CHECK (tools_started BETWEEN 0 AND 6),
 tools_in_flight smallint NOT NULL DEFAULT 0 CHECK (tools_in_flight BETWEEN 0 AND 2 AND tools_in_flight <= tools_started),
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 deadline timestamptz NOT NULL,
 FOREIGN KEY (tenant_id, thread_id, actor_id) REFERENCES copilot_threads(tenant_id, id, owner_id),
 CHECK (deadline > created_at AND deadline <= created_at + INTERVAL '45 seconds'),
 UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, id, thread_id, actor_id)
);
CREATE INDEX copilot_messages_thread ON copilot_messages(tenant_id, thread_id, created_at DESC, id);
CREATE INDEX copilot_messages_active ON copilot_messages(tenant_id, actor_id, deadline) WHERE state = 'RUNNING';

CREATE TABLE copilot_tool_runs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 turn_id uuid NOT NULL,
 tool_name text NOT NULL CHECK (tool_name IN (
  'search_catalog', 'get_sku', 'get_inventory', 'compare_offers', 'get_document_status',
  'list_review_tasks', 'get_purchase_status', 'get_invoice_exceptions',
  'preview_purchase_draft', 'propose_purchase_draft'
 )),
 request_key text NOT NULL CHECK (length(request_key) BETWEEN 1 AND 128),
 input_hash text NOT NULL CHECK (input_hash ~ '^[0-9a-f]{64}$'),
 state text NOT NULL DEFAULT 'RUNNING' CHECK (state IN ('RUNNING', 'SUCCEEDED', 'DENIED', 'FAILED')),
 result jsonb CHECK (result IS NULL OR (jsonb_typeof(result) = 'object' AND octet_length(result::text) <= 65536)),
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 finished_at timestamptz,
 FOREIGN KEY (tenant_id, turn_id) REFERENCES copilot_messages(tenant_id, id),
 UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, id, turn_id),
 UNIQUE (tenant_id, id, turn_id),
 UNIQUE (tenant_id, turn_id, request_key),
 CHECK ((state = 'RUNNING') = (finished_at IS NULL))
);

CREATE TABLE action_proposals (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES organizations(id),
 thread_id uuid NOT NULL,
 turn_id uuid NOT NULL,
 actor_id uuid NOT NULL,
 preview_run_id uuid NOT NULL,
 nonce uuid NOT NULL DEFAULT gen_random_uuid(),
 state text NOT NULL DEFAULT 'PENDING_CONFIRMATION'
  CHECK (state IN ('PENDING_CONFIRMATION', 'CONSUMED', 'EXPIRED', 'CANCELLED', 'STALE')),
 expected_hash text NOT NULL CHECK (expected_hash ~ '^[0-9a-f]{64}$'),
 inputs jsonb NOT NULL CHECK (jsonb_typeof(inputs) = 'object' AND octet_length(inputs::text) <= 32768),
 preview jsonb NOT NULL CHECK (jsonb_typeof(preview) = 'object' AND octet_length(preview::text) <= 32768),
 purchase_order_id uuid,
 version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 expires_at timestamptz NOT NULL,
 FOREIGN KEY (tenant_id, turn_id, thread_id, actor_id) REFERENCES copilot_messages(tenant_id, id, thread_id, actor_id),
 FOREIGN KEY (tenant_id, preview_run_id, turn_id) REFERENCES copilot_tool_runs(tenant_id, id, turn_id),
 FOREIGN KEY (tenant_id, purchase_order_id) REFERENCES purchase_orders(tenant_id, id),
 CHECK (expires_at > created_at AND expires_at <= created_at + INTERVAL '5 minutes'),
 CHECK ((state = 'CONSUMED') = (purchase_order_id IS NOT NULL)),
 UNIQUE (tenant_id, id),
 UNIQUE (tenant_id, turn_id),
 UNIQUE (tenant_id, nonce),
 UNIQUE (tenant_id, purchase_order_id)
);
CREATE INDEX action_proposals_owner ON action_proposals(tenant_id, actor_id, thread_id);

ALTER TABLE copilot_threads ENABLE ROW LEVEL SECURITY;
ALTER TABLE copilot_threads FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON copilot_threads TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE copilot_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE copilot_messages FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON copilot_messages TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE copilot_tool_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE copilot_tool_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON copilot_tool_runs TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

ALTER TABLE action_proposals ENABLE ROW LEVEL SECURITY;
ALTER TABLE action_proposals FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_boundary ON action_proposals TO pharmamatch_app
 USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

GRANT SELECT, INSERT ON copilot_threads, copilot_messages, copilot_tool_runs, action_proposals TO pharmamatch_app;
GRANT UPDATE (version, updated_at, deleted_at) ON copilot_threads TO pharmamatch_app;
GRANT UPDATE (state, events, tools_started, tools_in_flight, version) ON copilot_messages TO pharmamatch_app;
GRANT UPDATE (state, result, finished_at) ON copilot_tool_runs TO pharmamatch_app;
GRANT UPDATE (state, purchase_order_id, version) ON action_proposals TO pharmamatch_app;

-- +goose Down
DROP TABLE action_proposals, copilot_tool_runs, copilot_messages, copilot_threads;
