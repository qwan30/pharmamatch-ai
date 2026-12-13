package procurement

import (
	"regexp"
	"testing"

	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/money"
)

func TestProcurementPermissionsMatrix(t *testing.T) {
	cases := []struct {
		roles    []string
		read     bool
		write    bool
		approve  bool
		dispatch bool
	}{
		{[]string{"Admin"}, true, true, true, true},
		{[]string{"Buyer"}, true, true, false, true},
		{[]string{"Approver"}, true, false, true, false},
		{[]string{"Finance"}, true, false, false, false},
		{[]string{"Auditor"}, true, false, false, false},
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
		if has("procurement.read") != tc.read || has("procurement.write") != tc.write || has("po.approve") != tc.approve || has("po.dispatch") != tc.dispatch {
			t.Fatalf("roles=%v mismatch: got %v", tc.roles, perms)
		}
	}
}

func TestSimulationSupplierAdapterRefFormatAndDeterminism(t *testing.T) {
	pattern := regexp.MustCompile(`^SIM-PO-[A-Za-z0-9_-]{6,64}$`)
	adapter := SimulationSupplierAdapter{}
	ref1 := adapter.ExternalRef("sim:po-1:rev-1")
	ref2 := adapter.ExternalRef("sim:po-1:rev-1")
	ref3 := adapter.ExternalRef("sim:po-1:rev-2")
	if !pattern.MatchString(ref1) {
		t.Fatalf("external ref %q does not match SIM-PO-* contract", ref1)
	}
	if ref1 != ref2 {
		t.Fatalf("expected deterministic external ref for same simulationKey: %q vs %q", ref1, ref2)
	}
	if ref1 == ref3 {
		t.Fatalf("expected distinct external ref for distinct revision")
	}
}

func TestIntegerVNDLineBreakdownAndSnapshotHash(t *testing.T) {
	sub, net, tax, tot, err := money.LineBreakdown(money.VndAmount(125000), 200, 500000, 800)
	if err != nil {
		t.Fatalf("LineBreakdown failed: %v", err)
	}
	if sub != 25000000 || net != 24500000 || tax != 1960000 || tot != 26460000 {
		t.Fatalf("unexpected VND breakdown: sub=%d net=%d tax=%d tot=%d", sub, net, tax, tot)
	}
	h1 := computePOSnapshotHash("po-1", "sup-1", "wh-1", 1, int64(sub), 500000, int64(net), int64(tax), 0, int64(tot), []canonicalSnapshotLine{
		{LineNo: 1, SkuID: "sku-1", SkuRevisionID: "rev-1", QtyPacks: 200, UnitPriceVnd: 125000, DiscountVnd: 500000, TaxBps: 800, LineTotalVnd: int64(tot)},
	})
	h2 := computePOSnapshotHash("po-1", "sup-1", "wh-1", 1, int64(sub), 500000, int64(net), int64(tax), 0, int64(tot), []canonicalSnapshotLine{
		{LineNo: 1, SkuID: "sku-1", SkuRevisionID: "rev-1", QtyPacks: 200, UnitPriceVnd: 125000, DiscountVnd: 500000, TaxBps: 800, LineTotalVnd: int64(tot)},
	})
	if len(h1) != 64 || h1 != h2 {
		t.Fatalf("expected deterministic 64-char SHA-256 snapshotHash, got %q vs %q", h1, h2)
	}
}
