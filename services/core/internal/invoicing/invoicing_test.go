package invoicing

import (
	"math"
	"testing"

	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestStableIntegerShippingShares(t *testing.T) {
	const shipping = 5_000_000_000
	lines := []q.ListPOLinesOrderedRow{
		{ID: "z", QtyPacks: math.MaxInt32},
		{ID: "b", QtyPacks: math.MaxInt32},
		{ID: "a", QtyPacks: math.MaxInt32},
	}
	shares := shippingByLine(shipping, lines)
	if shares["a"] != 1_666_666_667 || shares["b"] != 1_666_666_667 || shares["z"] != 1_666_666_666 {
		t.Fatalf("wrong shares: %v", shares)
	}
	if first, second := proration(1, 2, 0, 1), proration(1, 2, 1, 1); first != 0 || second != 1 {
		t.Fatalf("incorrect one-VND remainder: %d then %d", first, second)
	}
}

func TestNormalizeInvoiceNo(t *testing.T) {
	cases := []struct {
		in   string
		want string
	}{
		{"INV-2026-0001", "INV20260001"},
		{" inv 2026 / 0001 ", "INV20260001"},
		{"  ", "UNKNOWN"},
	}
	for _, tc := range cases {
		if got := NormalizeInvoiceNo(tc.in); got != tc.want {
			t.Fatalf("NormalizeInvoiceNo(%q) = %q, want %q", tc.in, got, tc.want)
		}
	}
}

func TestWP08PermissionsMatrix(t *testing.T) {
	cases := []struct {
		roles      []string
		recWrite   bool
		invApprove bool
		billWrite  bool
		billApp    bool
	}{
		{[]string{"Admin"}, true, true, true, true},
		{[]string{"Warehouse"}, true, false, false, false},
		{[]string{"Buyer"}, false, false, false, false},
		{[]string{"Finance"}, false, false, true, true},
		{[]string{"Approver"}, false, true, false, false},
		{[]string{"Auditor"}, false, false, false, false},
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
		if has("receiving.write") != tc.recWrite || has("inventory.approve") != tc.invApprove || has("invoice.write") != tc.billWrite || has("invoice.approve") != tc.billApp {
			t.Fatalf("roles=%v mismatch: %v", tc.roles, perms)
		}
	}
}
