package outbox

import (
	"encoding/json"
	"regexp"
	"testing"
)

var traceparentRe = regexp.MustCompile(`^00-[a-f0-9]{32}-[a-f0-9]{16}-[a-f0-9]{2}$`)

func TestBuildEnvelopeMatchesContract(t *testing.T) {
	env, raw, err := BuildEnvelope(
		"11111111-1111-4111-8111-111111111111",
		"document.upload.finalized.v1",
		"DOCUMENT",
		"22222222-2222-4222-8222-222222222222",
		2,
		"not-a-valid-traceparent",
		map[string]any{
			"document_id": "22222222-2222-4222-8222-222222222222",
			"job_id":      "33333333-3333-4333-8333-333333333333",
			"stage":       "DOCUMENT_SCAN",
			"queue":       "scan",
			"sha256":      "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
		},
	)
	if err != nil {
		t.Fatalf("BuildEnvelope failed: %v", err)
	}
	if !traceparentRe.MatchString(env.Traceparent) {
		t.Fatalf("normalized traceparent invalid: %q", env.Traceparent)
	}
	var decoded map[string]any
	if err := json.Unmarshal(raw, &decoded); err != nil {
		t.Fatalf("unmarshal failed: %v", err)
	}
	if decoded["event_type"] != "document.upload.finalized.v1" || decoded["aggregate_type"] != "DOCUMENT" {
		t.Fatalf("unexpected envelope payload: %v", decoded)
	}
	if decoded["schema_version"] != float64(1) {
		t.Fatalf("unexpected schema_version: %v", decoded["schema_version"])
	}
}
