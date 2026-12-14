-- +goose Up
CREATE INDEX audit_timeline ON audit_events(tenant_id, created_at DESC, id DESC);

-- +goose Down
DROP INDEX audit_timeline;
