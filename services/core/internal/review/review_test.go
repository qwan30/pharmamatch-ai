package review

import (
	"testing"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
)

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
		if !vndStringPattern.MatchString(v) {
			t.Fatalf("expected %q to match VND pattern", v)
		}
	}
	invalid := []string{"", "-100", "95000.50", "0123", "95,000"}
	for _, v := range invalid {
		if vndStringPattern.MatchString(v) {
			t.Fatalf("expected %q to be rejected by VND pattern", v)
		}
	}
}
