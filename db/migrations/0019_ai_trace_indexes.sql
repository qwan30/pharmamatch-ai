-- +goose Up
CREATE INDEX audit_request_trace ON audit_events(tenant_id, request_id) WHERE action <> 'denied';
CREATE INDEX ai_usage_document_trace ON ai_usage_events(tenant_id, document_id, created_at DESC, id);
CREATE INDEX ai_usage_job_trace ON ai_usage_events(tenant_id, job_id) WHERE document_id IS NULL;

-- +goose Down
DROP INDEX audit_request_trace, ai_usage_document_trace, ai_usage_job_trace;
