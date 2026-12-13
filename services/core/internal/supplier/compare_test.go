package supplier

import (
	"math"
	"reflect"
	"testing"

	"pharmamatch/core/internal/platform/money"
)

const businessDate = "2026-12-13"

func quote(id string, price money.VndAmount, capacity, moq int64) Quote {
	return Quote{
		OfferID: id, SupplierID: "supplier-" + id, RevisionID: "rev-" + id,
		Price: price, MOQ: moq, AvailablePacks: &capacity,
		Shipping: new(money.VndAmount), ValidFrom: businessDate, ValidTo: businessDate,
	}
}

func TestAT16Compare(t *testing.T) {
	expired := quote("expired", 1, 10, 1)
	expired.ValidTo = "2026-12-12"
	minimum := quote("minimum", 1, 20, 11)
	unknown := quote("unknown", 1, 0, 1)
	unknown.AvailablePacks = nil
	left := quote("left", 100, 7, 2)
	right := quote("right", 110, 6, 4)
	left.Discount, left.TaxBPS, *left.Shipping = 10, 500, 5
	input := CompareInput{QtyPacks: 10}
	got, err := Compare(input, businessDate, []Quote{expired, minimum, unknown, right, left})
	if err != nil {
		t.Fatal(err)
	}
	if !got.Feasible || len(got.Offers) != 5 {
		t.Fatalf("unexpected response %+v", got)
	}
	leftTotal, rightTotal := money.VndAmount(625), money.VndAmount(440)
	want := []Allocation{
		{OfferID: "left", RevisionID: "rev-left", QtyPacks: 6, Total: &leftTotal},
		{OfferID: "right", RevisionID: "rev-right", QtyPacks: 4, Total: &rightTotal},
	}
	if !reflect.DeepEqual(got.Allocations, want) {
		t.Fatalf("allocation %+v, want %+v", got.Allocations, want)
	}
	for _, o := range got.Offers {
		switch o.OfferID {
		case "expired":
			if o.Eligible || o.Reason != "EXPIRED" {
				t.Errorf("expired offer %+v", o)
			}
		case "minimum":
			if o.Eligible || o.Reason != "MOQ" {
				t.Errorf("MOQ %+v", o)
			}
		case "unknown":
			if !o.RequiresConfirmation || o.AvailablePacks != nil {
				t.Errorf("unknown availability %+v", o)
			}
		}
	}
	again, err := Compare(input, businessDate, []Quote{left, right, unknown, minimum, expired})
	if err != nil || !reflect.DeepEqual(again, got) {
		t.Fatalf("nondeterministic result %+v, %v", again, err)
	}
}

func TestAT16Money(t *testing.T) {
	a := quote("a", 95000, 20, 1)
	a.TaxBPS = 500
	b := quote("b", 93000, 20, 1)
	*b.Shipping = 150000
	c := quote("c", 20000, 20, 1)
	c.Shipping = nil
	out, err := Compare(CompareInput{QtyPacks: 20}, businessDate, []Quote{b, c, a})
	if err != nil {
		t.Fatal(err)
	}
	if out.Offers[0].OfferID != "a" || *out.Offers[0].Total != 1995000 || *out.Offers[0].Tax != 95000 ||
		out.Offers[1].OfferID != "b" || out.Offers[2].Total != nil || out.Offers[2].Shipping != nil {
		t.Fatalf("unexpected shipping order or tax %+v", out.Offers)
	}
	for _, q := range []Quote{quote("price", math.MaxInt64, 20, 1), quote("shipping", 1, 20, 1)} {
		*q.Shipping = math.MaxInt64
		if _, err := Compare(CompareInput{QtyPacks: 20}, businessDate, []Quote{q}); err == nil {
			t.Fatalf("accepted overflow %+v", q)
		}
	}
}

func TestAT16NoAllocation(t *testing.T) {
	blocked := quote("stale", 1, 100, 1)
	blocked.Blocked = "STALE_SKU"
	out, err := Compare(CompareInput{QtyPacks: 10}, businessDate, []Quote{blocked, quote("a", 20, 7, 6), quote("b", 22, 7, 6)})
	if err != nil || out.Feasible || len(out.Allocations) > 0 {
		t.Fatalf("impossible MOQ or stale identity allocated %+v, %v", out, err)
	}
	for _, expected := range []Revision{{OfferID: "stale", RevisionID: "old"}, {OfferID: "missing", RevisionID: "rev"}} {
		_, err := Compare(CompareInput{QtyPacks: 1, ExpectedRevisions: []Revision{expected}}, businessDate, []Quote{blocked})
		if err == nil {
			t.Fatalf("stale revision accepted %+v", expected)
		}
	}
}
