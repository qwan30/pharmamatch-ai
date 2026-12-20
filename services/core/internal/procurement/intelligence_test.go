package procurement

import (
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgtype"
)

func TestSavingsMatchEveryLine(t *testing.T) {
	a := SourcingPlanPreviewView{TotalVnd: "300", Lines: []SourcingPreviewLineView{{RequestLineID: "a", UnallocatedPacks: 1}, {RequestLineID: "b"}}}
	b := SourcingPlanPreviewView{TotalVnd: "200", Lines: []SourcingPreviewLineView{{RequestLineID: "a"}, {RequestLineID: "b", UnallocatedPacks: 1}}}
	compareBasket(&a, b)
	if a.SavingsVnd != "" {
		t.Fatal("different demand compared")
	}
	a.Lines[0].ProposedAllocations = []SourcingAllocationItemView{{OfferRevisionID: "one", AllocatedPacks: 1}, {OfferRevisionID: "two", AllocatedPacks: 1}}
	b.Lines = append([]SourcingPreviewLineView(nil), a.Lines...)
	b.Lines[0].ProposedAllocations = []SourcingAllocationItemView{{OfferRevisionID: "two", AllocatedPacks: 1}, {OfferRevisionID: "one", AllocatedPacks: 1}}
	compareBasket(&a, b)
	if a.SavingsVnd != "" || a.FastestTotalVnd != "" {
		t.Fatal("identical basket")
	}
	b.Lines[0].ProposedAllocations = []SourcingAllocationItemView{{OfferRevisionID: "other", AllocatedPacks: 2}}
	b.TotalVnd = "300"
	compareBasket(&a, b)
	if a.SavingsVnd != "0" {
		t.Fatal("missing equal cost comparison")
	}
	b.TotalVnd = "200"
	compareBasket(&a, b)
	if a.SavingsVnd != "-100" {
		t.Fatalf("loss hidden %q", a.SavingsVnd)
	}
}
func TestBudgetDeliveryDeadline(t *testing.T) {
	day := time.Date(2026, 12, 1, 0, 0, 0, 0, time.UTC)
	line := demandRow{NeedByDate: pgtype.Date{Valid: true, Time: day}, RemainingPacks: 1}
	o := offerRow{LeadDays: 1}
	if !lateDelivery(o, line, day) {
		t.Fatal("missed deadline")
	}
	o.LeadDays = 0
	if lateDelivery(o, line, day) {
		t.Fatal("same-day delivery")
	}
}

func TestDeliveryComparatorAndAffordablePacks(t *testing.T) {
	line := demandRow{ID: "request-line", SkuID: "sku", SkuRevisionID: "rev", RemainingPacks: 4, RequestedPacks: 4, OrderUnit: "pack", BaseUnitsPerOrderPack: 1}
	slow := offerRow{OfferID: "a", OfferRevisionID: "a1", SupplierID: "s", OfferStatus: "ACTIVE", SupplierStatus: "ACTIVE", SkuStatus: "ACTIVE",
		SkuID: "sku", SkuRevisionID: "rev", SkuCurrentRevisionID: "rev", OrderUnit: "pack", BaseUnitsPerOrderPack: 1,
		PriceVndPerOrderPack: 90, Moq: 2, LeadDays: 4, ShippingVnd: 15, AvailableQtySnapshot: pgtype.Int4{Int32: 4, Valid: true}, VerifiedQuote: true, WarehouseEligible: true, GatesPassed: true}
	fast := slow
	fast.OfferID, fast.OfferRevisionID, fast.LeadDays, fast.PriceVndPerOrderPack = "b", "b1", 1, 110
	for capVnd := int64(1); capVnd <= 500; capVnd++ {
		var best int32
		for qty := int32(2); qty <= 4; qty++ {
			if int64(qty)*90+15 <= capVnd {
				best = qty
			}
		}
		if c := affordable(slow, 4, amount(capVnd)); c.qty != best {
			t.Fatalf("cap %d got %d want %d", capVnd, c.qty, best)
		}
	}
	calc := func(strategy string) SourcingPlanPreviewView {
		plan, err := buildDecision([]demandRow{line}, []offerRow{slow, fast}, nil, time.Now(), SourcingPreviewInput{Strategy: strategy}, 500)
		if err != nil {
			t.Fatal(err)
		}
		return plan
	}
	p := calc(landed)
	compareBasket(&p, calc("FASTEST_LEAD"))
	if p.TotalVnd != "375" || p.FastestTotalVnd != "455" || p.SavingsVnd != "80" {
		t.Fatal(p)
	}
}

func TestSourcingDayVn(t *testing.T) {
	midnight := time.Date(2027, 1, 1, 17, 0, 0, 0, time.UTC)
	if sourcingDay(midnight).Format(time.DateOnly) != "2027-01-02" || sourcingDay(midnight.Add(-time.Second)).Format(time.DateOnly) != "2027-01-01" {
		t.Fatal("wrong local sourcing day")
	}
}
