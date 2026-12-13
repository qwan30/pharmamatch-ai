package auth

import (
	"testing"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

func TestWorkloadScopeVerification(t *testing.T) {
	secret := "0123456789abcdef0123456789abcdef"
	a := &Auth{workload: []byte(secret)}

	tokWorker, err := SignWorkload([]byte(secret), "worker-scan", "pm-internal", "jobs.worker documents.scan")
	if err != nil {
		t.Fatalf("sign failed: %v", err)
	}
	if !a.WorkloadScope("Bearer "+tokWorker, "jobs.worker") {
		t.Fatalf("expected jobs.worker scope to pass")
	}
	if !a.WorkloadScope("Bearer "+tokWorker, "documents.scan") {
		t.Fatalf("expected documents.scan scope to pass")
	}
	if a.WorkloadScope("Bearer "+tokWorker, "health.read") {
		t.Fatalf("expected health.read to fail for worker-scan")
	}

	tokAIHealth, err := SignWorkload([]byte(secret), "ai", "pm-internal", "health.read")
	if err != nil {
		t.Fatalf("sign ai health failed: %v", err)
	}
	if !a.Workload("Bearer " + tokAIHealth) {
		t.Fatalf("expected ai health.read to pass")
	}

	now := time.Now().UTC()
	badTenant, _ := jwt.NewWithClaims(jwt.SigningMethodHS256, jwt.MapClaims{
		"iss":       "pm-workload",
		"sub":       "worker-scan",
		"aud":       "pm-internal",
		"scope":     "jobs.worker",
		"tenant_id": "11111111-1111-4111-8111-111111111111",
		"iat":       now.Unix(),
		"exp":       now.Add(30 * time.Second).Unix(),
	}).SignedString([]byte(secret))
	if a.WorkloadScope("Bearer "+badTenant, "jobs.worker") {
		t.Fatalf("expected tenant_id override claim to fail")
	}

	badTTL, _ := jwt.NewWithClaims(jwt.SigningMethodHS256, jwt.MapClaims{
		"iss":   "pm-workload",
		"sub":   "worker-scan",
		"aud":   "pm-internal",
		"scope": "jobs.worker",
		"iat":   now.Unix(),
		"exp":   now.Add(90 * time.Second).Unix(),
	}).SignedString([]byte(secret))
	if a.WorkloadScope("Bearer "+badTTL, "jobs.worker") {
		t.Fatalf("expected >60s ttl token to fail")
	}
}
