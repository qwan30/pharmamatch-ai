package procurement

import (
	"slices"
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgtype"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestBudgetedDecision(t *testing.T) {
	line := q.ListPurchaseRequestLinesRow{ID: "one", SkuID: "sku", SkuRevisionID: "rev", OrderUnit: "pack", BaseUnitsPerOrderPack: 5, RemainingPacks: 6, RequestedPacks: 6}
	a := q.ListCandidateOffersForSkusRow{
		OfferID: "a", OfferRevisionID: "a1", SupplierID: "s", OfferStatus: "ACTIVE", SupplierStatus: "ACTIVE", SkuStatus: "ACTIVE",
		SkuID: "sku", SkuRevisionID: "rev", SkuCurrentRevisionID: "rev", OrderUnit: "pack", BaseUnitsPerOrderPack: 5,
		PriceVndPerOrderPack: 90, ShippingVnd: 130, Moq: 1, AvailableQtySnapshot: pgtype.Int4{Int32: 10, Valid: true},
		VerifiedQuote: true, WarehouseEligible: true, GatesPassed: true,
	}
	b := a
	b.OfferID, b.OfferRevisionID, b.SupplierID = "b", "b1", "t"
	b.PriceVndPerOrderPack, b.ShippingVnd, b.DiscountVnd, b.TaxBps = 100, 10, 20, 500
	b.AvailableQtySnapshot.Int32 = 3
	run := func(cap int64, candidates ...q.ListCandidateOffersForSkusRow) SourcingPlanPreviewView {
		t.Helper()
		plan, err := buildDecision([]q.ListPurchaseRequestLinesRow{line}, candidates, nil, time.Now(), SourcingPreviewInput{Strategy: landed}, cap)
		if err != nil {
			t.Fatal(err)
		}
		return plan
	}
	plan := run(615, a, b)
	if plan.TotalVnd != "614" || plan.RemainingBudgetVnd != "1" || plan.Lines[0].UnallocatedPacks != 1 || plan.SupplierCount != 2 || plan.Lines[0].ProposedAllocations[0].OfferID != "b" {
		t.Fatalf("unexpected split %+v", plan)
	}
	if !slices.Contains(plan.Lines[0].Warnings, "BUDGET_LIMIT") {
		t.Error("missing budget shortfall explanation")
	}
	for _, reject := range []func(*q.ListCandidateOffersForSkusRow){
		func(c *q.ListCandidateOffersForSkusRow) { c.ShippingUnknown = true },
		func(c *q.ListCandidateOffersForSkusRow) { c.TaxUnknown = true },
		func(c *q.ListCandidateOffersForSkusRow) { c.WarehouseEligible = false },
		func(c *q.ListCandidateOffersForSkusRow) { c.VerifiedQuote = false },
		func(c *q.ListCandidateOffersForSkusRow) { c.AvailableQtySnapshot.Valid = false },
		func(c *q.ListCandidateOffersForSkusRow) { c.GatesPassed = false },
		func(c *q.ListCandidateOffersForSkusRow) { c.Moq = 4 },
		func(c *q.ListCandidateOffersForSkusRow) { c.SkuRevisionID = "old" },
		func(c *q.ListCandidateOffersForSkusRow) { c.BaseUnitsPerOrderPack = 7 },
	} {
		changed := b
		reject(&changed)
		if p := run(900, changed); p.TotalVnd != "0" || p.Lines[0].UnallocatedPacks != 6 {
			t.Fatal(p)
		}
	}
	b.Moq = 3
	if p := run(303, b); p.TotalVnd != "0" {
		t.Fatal(p)
	}
	if p := run(304, b); p.TotalVnd != "304" {
		t.Fatal(p)
	}
}

func TestOfferUsedOnceAcrossLines(t *testing.T) {
	first := demandRow{ID: "one", SkuID: "s", SkuRevisionID: "r", RemainingPacks: 3, RequestedPacks: 3, BaseUnitsPerOrderPack: 10}
	second := first
	second.ID = "two"
	offer := offerRow{OfferID: "o", OfferRevisionID: "r1", SkuID: "s", SkuRevisionID: "r", SkuCurrentRevisionID: "r", OfferStatus: "ACTIVE", SkuStatus: "ACTIVE", SupplierStatus: "ACTIVE", PriceVndPerOrderPack: 10, DiscountVnd: 5, ShippingVnd: 1, BaseUnitsPerOrderPack: 10, Moq: 1, AvailableQtySnapshot: pgtype.Int4{Int32: 4, Valid: true}, VerifiedQuote: true, WarehouseEligible: true, GatesPassed: true}
	for _, capVnd := range []int64{0, 100} {
		p, err := buildDecision([]demandRow{first, second}, []offerRow{offer}, nil, time.Now(), SourcingPreviewInput{}, capVnd)
		if err != nil || p.TotalVnd != "26" || p.Lines[1].UnallocatedPacks != 3 || p.Lines[1].Candidates[0].Eligible {
			t.Fatalf("cap %d duplicated terms: %+v %v", capVnd, p, err)
		}
	}
}

func TestStockExcludesExpiredAndQuarantinedLots(t *testing.T) {
	lines := []demandRow{{ID: "one", SkuID: "s", RemainingPacks: 2, BaseUnitsPerOrderPack: 10}}
	lots := []q.ListSourcingStockRow{
		{SkuID: "s", Disposition: "AVAILABLE", ExpiryDate: "2026-12-16", PhysicalBaseUnits: 10},
		{SkuID: "s", Disposition: "QUARANTINED", ExpiryDate: "2027-01-01", PhysicalBaseUnits: 50},
		{SkuID: "s", Disposition: "AVAILABLE", ExpiryDate: "2026-12-17", PhysicalBaseUnits: 19},
	}
	day := time.Date(2026, 12, 16, 0, 0, 0, 0, time.UTC)
	p, err := buildDecision(lines, nil, lots, day, SourcingPreviewInput{}, 100)
	if err != nil || p.Lines[0].AvailableBaseUnits != "19" || p.Lines[0].UnallocatedPacks != 2 {
		t.Fatal(p, err)
	}
}
