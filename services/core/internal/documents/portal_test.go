package documents

import (
	"github.com/jackc/pgx/v5/pgtype"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"testing"
)

func TestPortalBoundary(t *testing.T) {
	if p := db.Permissions([]string{"SupplierPortal"}); len(p) != 1 || p[0] != "portal.submit" {
		t.Fatalf("grants %v", p)
	}
	f := q.PortalConflictRow{Matches: 1, DigestTaken: pgtype.Bool{Valid: true}}
	if portalConflict(f, "A", "A") != "" || portalConflict(f, "A", "B") != "IDENTITY_CONFLICT" {
		t.Fatal("binding")
	}
	f.Matches = 2
	if portalConflict(f, "A", "A") != "AMBIGUOUS" {
		t.Fatal("ambiguous")
	}
	f.DigestTaken.Bool = true
	if portalConflict(f, "A", "A") != "DUPLICATE_CONTENT" {
		t.Fatal("digest")
	}
	f.DeliveryTaken = true
	if portalConflict(f, "A", "A") != "DUPLICATE_ID" {
		t.Fatal("external id")
	}
	code := "A"
	in := portalSubmission{SupplierCode: &code, ExternalID: "A", Filename: "a.pdf", ContentType: "application/pdf", DeclaredType: "SUPPLIER_QUOTE", Content: []byte("fake")}
	if in.valid() {
		t.Fatal("forged pdf")
	}
	in.Content = []byte("%PDF-1.4")
	if !in.valid() {
		t.Fatal("valid header")
	}
	in.Content = make([]byte, 2<<20+1)
	copy(in.Content, "%PDF-1.4")
	if in.valid() {
		t.Fatal("oversize")
	}
}
