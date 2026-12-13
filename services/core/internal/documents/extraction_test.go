package documents

import "testing"

func TestCanPreviewStatusBlocksUnscannedAndRejected(t *testing.T) {
	blocked := []string{"UPLOADING", "QUARANTINED", "REJECTED", "CANCELLED", "FAILED"}
	for _, st := range blocked {
		if CanPreviewStatus(st, false) {
			t.Fatalf("expected status %s (unscanned) to block preview", st)
		}
	}
	if !CanPreviewStatus("FAILED", true) {
		t.Fatalf("expected scanned FAILED document to allow preview")
	}
	allowed := []string{"QUEUED", "PROCESSING", "QUEUED_FOR_MATCH", "NEEDS_REVIEW", "READY", "APPLIED"}
	for _, st := range allowed {
		if !CanPreviewStatus(st, true) {
			t.Fatalf("expected status %s to allow preview", st)
		}
	}
}

func TestValidateArtifactNameAndVndString(t *testing.T) {
	if err := ValidateArtifactName("page-1.png"); err != nil {
		t.Fatalf("expected valid artifact name, got %v", err)
	}
	for _, bad := range []string{"", "../secret.png", "a/b.png", "a\\b.png", "bad name.png"} {
		if err := ValidateArtifactName(bad); err == nil {
			t.Fatalf("expected artifact name %q to fail", bad)
		}
	}
	if _, err := ParseOptionalVnd(ptrStr("1995000")); err != nil {
		t.Fatalf("expected valid VND string, got %v", err)
	}
	for _, bad := range []string{"-500", "95000.50", "0123", "abc"} {
		if _, err := ParseOptionalVnd(ptrStr(bad)); err == nil {
			t.Fatalf("expected invalid VND string %q to fail", bad)
		}
	}
}

func ptrStr(s string) *string { return &s }
