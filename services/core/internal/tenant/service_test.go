package tenant

import (
	"crypto/rand"
	"encoding/json"
	"testing"
)

func TestPendingApprovalCursor(t *testing.T) {
	s := Service{CursorKey: []byte(rand.Text())}
	r := Request{Operation: "listPendingApprovals", Limit: 1}
	rows := []json.RawMessage{
		json.RawMessage(`{"stepId":"11111111-1111-4111-8111-111111111111"}`),
		json.RawMessage(`{"stepId":"22222222-2222-4222-8222-222222222222"}`),
	}
	page, err := s.page(r, rows)
	if err != nil || page.Meta.Next == nil {
		t.Fatalf("expected a next page, got %v", err)
	}
	r.Cursor = *page.Meta.Next
	if after, failure := s.start(r); failure != nil || after != "11111111-1111-4111-8111-111111111111" {
		t.Fatalf("cursor returned %q, %v", after, failure)
	}
	r.Tenant = "other"
	if _, failure := s.start(r); failure == nil {
		t.Fatal("approval cursor accepted for another tenant")
	}
}
