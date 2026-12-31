-- +goose Up

ALTER TABLE ai_usage_events
  ADD COLUMN fallback_reason text,
  ADD COLUMN attempt_count integer NOT NULL DEFAULT 1 CHECK (attempt_count > 0),
  ADD COLUMN policy_version text NOT NULL DEFAULT 'provider-policy-v1'
    CHECK (length(trim(policy_version)) BETWEEN 1 AND 80);

-- +goose Down

ALTER TABLE ai_usage_events
  DROP COLUMN policy_version,
  DROP COLUMN attempt_count,
  DROP COLUMN fallback_reason;
