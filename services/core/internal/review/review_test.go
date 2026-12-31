package review

import (
	"testing"

	"pharmamatch/core/internal/documents"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestApplyRequiresReviewedRevision(t *testing.T) {
	const revision = "10000000-0000-4000-8000-000000000001"
	row := q.ListCurrentDocumentRowsForApplyRow{
		SelectedSkuRevisionID: pgUUIDFromStr(revision),
		CurrentSkuRevisionID:  revision,
		SkuStatus:             "ACTIVE",
		RevisionActive:        true,
	}
	if err := validateApplySKU(row); err != nil {
		t.Fatal(err)
	}
	row.CurrentSkuRevisionID = "10000000-0000-4000-8000-000000000002"
	if err := validateApplySKU(row); err == nil || err.Status != 409 || err.Code != "STALE_SKU" {
		t.Fatalf("catalog changed after review, got %v", err)
	}
	row.CurrentSkuRevisionID = revision
	row.RevisionActive = false
	if err := validateApplySKU(row); err == nil || err.Code != "SKU_INACTIVE" {
		t.Fatalf("inactive revision, got %v", err)
	}
}

func TestReviewPermissionsMatrix(t *testing.T) {
	cases := []struct {
		roles  []string
		read   bool
		decide bool
		apply  bool
	}{
		{[]string{"Admin"}, true, true, true},
		{[]string{"Buyer"}, true, true, true},
		{[]string{"Reviewer"}, true, true, true},
		{[]string{"Catalog"}, true, true, false},
		{[]string{"Finance"}, true, false, false},
		{[]string{"Auditor"}, true, false, false},
		{[]string{"Warehouse"}, false, false, false},
	}
	for _, tc := range cases {
		perms := db.Permissions(tc.roles)
		has := func(target string) bool {
			for _, p := range perms {
				if p == target {
					return true
				}
			}
			return false
		}
		if has("review.read") != tc.read || has("review.decide") != tc.decide || has("review.apply") != tc.apply {
			t.Fatalf("roles=%v got read=%v decide=%v apply=%v, want %v/%v/%v",
				tc.roles, has("review.read"), has("review.decide"), has("review.apply"), tc.read, tc.decide, tc.apply)
		}
	}
}

func TestZeroOverrideRejectsUnknownOverrideField(t *testing.T) {
	var in ReviewDecisionInput
	err := command.Decode([]byte(`{"decision":"CONFIRM_MATCH","reason":"try override","override":true}`), &in)
	if err == nil {
		t.Fatalf("expected unknown override field to be rejected by strict JSON decoding")
	}
}

func TestVNDPatternValidation(t *testing.T) {
	valid := []string{"0", "1", "95000", "125000000"}
	for _, v := range valid {
		if amount, err := documents.ParseOptionalVnd(&v); err != nil || !amount.Valid {
			t.Fatalf("expected %q to match VND pattern", v)
		}
	}
	invalid := []string{"", "-100", "95000.50", "0123", "95,000"}
	for _, v := range invalid {
		if amount, err := documents.ParseOptionalVnd(&v); err == nil && amount.Valid {
			t.Fatalf("expected %q to be rejected by VND pattern", v)
		}
	}
}
