package procurement

import (
	"context"
	"testing"
	"time"
)

func testWeeklyBaseReq() WeeklyOptimizeRequest {
	ship := int64(5_000_000)
	avail := int32(10)
	return WeeklyOptimizeRequest{
		ActorRole:            "Buyer",
		PermittedWarehouses:  []string{"wh-1"},
		PermittedDocumentIDs: []string{"doc-1"},
		WarehouseID:          "wh-1",
		WeekStartVN:          "2026-12-07",
		AsOfUTC:              time.Date(2026, 12, 10, 4, 0, 0, 0, time.UTC),
		BudgetCapVnd:         MaxWeeklyBudgetVnd,
		DemandLines: []WeeklyDemandLine{
			{
				RequestID:             "pr-1",
				RequestLineID:         "rl-1",
				WarehouseID:           "wh-1",
				SkuID:                 "sku-1",
				SkuRevisionID:         "sku-1-r1",
				SkuCode:               "SYN-001",
				OrderUnit:             "BOX",
				BaseUnitsPerOrderPack: 10,
				RequestedPacks:        10,
				AllocatedPacks:        0,
				RemainingPacks:        10,
				MandatoryMinPacks:     1,
				PriorityWeight:        100,
				NeedByDate:            "2026-12-18",
				RequestStatus:         "OPEN",
			},
		},
		QuoteDocs: []WeeklyQuoteDoc{
			{
				DocumentID: "doc-1",
				SupplierID: "sup-1",
				IssueDate:  "2026-12-08",
				RecordedAt: time.Date(2026, 12, 8, 5, 0, 0, 0, time.UTC),
				Processed:  true,
			},
		},
		Offers: []WeeklyCandidateOffer{
			{
				OfferID:                "off-1",
				OfferRevisionID:        "off-1-r1",
				SupplierID:             "sup-1",
				SkuID:                  "sku-1",
				SkuRevisionID:          "sku-1-r1",
				WarehouseIDs:           []string{"wh-1"},
				SourceDocumentID:       "doc-1",
				CreatedViaCreateOffers: true,
				GatesPassed:            true,
				OfferStatus:            "ACTIVE",
				SupplierStatus:         "ACTIVE",
				SkuStatus:              "ACTIVE",
				OrderUnit:              "BOX",
				BaseUnitsPerOrderPack:  10,
				PriceVndPerOrderPack:   45_000_000,
				TaxBps:                 1000,
				DiscountVnd:            0,
				ShippingVnd:            &ship,
				Moq:                    1,
				AvailableQtySnapshot:   &avail,
				LeadDays:               2,
				ValidFrom:              "2026-12-01",
				ValidTo:                "2026-12-31",
				ShelfLifeOK:            true,
			},
		},
		ReadCount:      1,
		PermittedCount: 1,
	}
}

func TestOptimizeWeeklyExact500MCapAndOverCapBoundary(t *testing.T) {
	req := testWeeklyBaseReq()
	pkt := OptimizeWeeklyProcurement(context.Background(), req)
	if pkt.Status != "FEASIBLE" || pkt.Certificate != "OPTIMAL" {
		t.Fatalf("expected FEASIBLE/OPTIMAL, got %+v", pkt)
	}
	if pkt.TotalVnd == nil || *pkt.TotalVnd != "500000000" {
		t.Fatalf("expected exact 500000000 VND, got %v", pkt.TotalVnd)
	}
	if !pkt.DraftEligible || pkt.IsMultiSupplier {
		t.Fatalf("expected single-supplier draftEligible, got multi=%v draft=%v", pkt.IsMultiSupplier, pkt.DraftEligible)
	}

	shipOver := int64(5_000_001)
	req.Offers[0].ShippingVnd = &shipOver
	overPkt := OptimizeWeeklyProcurement(context.Background(), req)
	if overPkt.Status != "FEASIBLE" || len(overPkt.Allocations) != 1 || overPkt.Allocations[0].QtyPacks != 9 {
		t.Fatalf("expected downscale to 9 packs under 500M cap, got %+v", overPkt)
	}
}

func TestOptimizeWeeklyMultiSupplierViewOnlyAndGuards(t *testing.T) {
	req := testWeeklyBaseReq()
	req.DemandLines = []WeeklyDemandLine{
		{
			RequestID: "pr-1", RequestLineID: "rl-1", WarehouseID: "wh-1",
			SkuID: "sku-1", SkuRevisionID: "sku-1-r1", SkuCode: "SYN-001",
			OrderUnit: "BOX", BaseUnitsPerOrderPack: 10,
			RequestedPacks: 4, RemainingPacks: 4, MandatoryMinPacks: 2, PriorityWeight: 50,
			NeedByDate: "2026-12-18", RequestStatus: "OPEN",
		},
		{
			RequestID: "pr-1", RequestLineID: "rl-2", WarehouseID: "wh-1",
			SkuID: "sku-2", SkuRevisionID: "sku-2-r1", SkuCode: "SYN-002",
			OrderUnit: "BOX", BaseUnitsPerOrderPack: 10,
			RequestedPacks: 4, RemainingPacks: 4, MandatoryMinPacks: 2, PriorityWeight: 50,
			NeedByDate: "2026-12-18", RequestStatus: "OPEN",
		},
	}
	ship1 := int64(100_000)
	avail1 := int32(4)
	req.PermittedDocumentIDs = []string{"doc-1", "doc-2"}
	req.QuoteDocs = append(req.QuoteDocs, WeeklyQuoteDoc{
		DocumentID: "doc-2", SupplierID: "sup-2", IssueDate: "2026-12-09",
		RecordedAt: time.Date(2026, 12, 9, 5, 0, 0, 0, time.UTC), Processed: true,
	})
	req.Offers[0].PriceVndPerOrderPack = 10_000_000
	req.Offers[0].TaxBps = 0
	req.Offers[0].ShippingVnd = &ship1
	req.Offers[0].AvailableQtySnapshot = &avail1
	req.Offers = append(req.Offers, WeeklyCandidateOffer{
		OfferID: "off-2", OfferRevisionID: "off-2-r1", SupplierID: "sup-2",
		SkuID: "sku-2", SkuRevisionID: "sku-2-r1", WarehouseIDs: []string{"wh-1"},
		SourceDocumentID: "doc-2", CreatedViaCreateOffers: true, GatesPassed: true,
		OfferStatus: "ACTIVE", SupplierStatus: "ACTIVE", SkuStatus: "ACTIVE",
		OrderUnit: "BOX", BaseUnitsPerOrderPack: 10, PriceVndPerOrderPack: 12_000_000,
		TaxBps: 0, DiscountVnd: 0, ShippingVnd: &ship1, Moq: 1, AvailableQtySnapshot: &avail1,
		LeadDays: 2, ValidFrom: "2026-12-01", ValidTo: "2026-12-31", ShelfLifeOK: true,
	})
	multi := OptimizeWeeklyProcurement(context.Background(), req)
	if multi.Status != "FEASIBLE" || !multi.IsMultiSupplier || multi.DraftEligible {
		t.Fatalf("multi-supplier plan must be view-only, got %+v", multi)
	}

	req.PermittedWarehouses = []string{"wh-other"}
	req.WeekStartVN = ""
	forbid := OptimizeWeeklyProcurement(context.Background(), req)
	if forbid.Status != "FORBIDDEN" {
		t.Fatalf("expected FORBIDDEN before CLARIFY, got %+v", forbid)
	}

	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	timed := OptimizeWeeklyProcurement(ctx, testWeeklyBaseReq())
	if timed.Status != "INCOMPLETE" || timed.Certificate != "TIMEOUT" {
		t.Fatalf("expected INCOMPLETE/TIMEOUT on cancelled context, got %+v", timed)
	}

	emptyPermReq := testWeeklyBaseReq()
	emptyPermReq.PermittedDocumentIDs = []string{}
	denied := OptimizeWeeklyProcurement(context.Background(), emptyPermReq)
	if denied.Status != "INFEASIBLE" || len(denied.ExcludedOffers) != 1 || denied.ExcludedOffers[0].Reasons[0] != "DOCUMENT_FORBIDDEN" {
		t.Fatalf("expected empty non-nil PermittedDocumentIDs to reject offer, got %+v", denied)
	}
}

func TestUsableLotBaseUnitsExcludesExpiredAndHeldInventory(t *testing.T) {
	asOf := time.Date(2026, 12, 10, 4, 0, 0, 0, time.UTC)
	lots := []WeeklyInventoryLot{
		{LotID: "usable", WarehouseID: "wh-1", SkuID: "sku-1", Disposition: "AVAILABLE", ExpiryDate: "2027-01-01", AvailableBaseUnits: 12},
		{LotID: "expired", WarehouseID: "wh-1", SkuID: "sku-1", Disposition: "AVAILABLE", ExpiryDate: "2026-12-10", AvailableBaseUnits: 20},
		{LotID: "held", WarehouseID: "wh-1", SkuID: "sku-1", Disposition: "HELD", ExpiryDate: "2027-01-01", AvailableBaseUnits: 30},
		{LotID: "other-warehouse", WarehouseID: "wh-2", SkuID: "sku-1", Disposition: "AVAILABLE", ExpiryDate: "2027-01-01", AvailableBaseUnits: 40},
	}
	got, excluded := UsableLotBaseUnits(lots, "wh-1", "sku-1", asOf)
	if got != 12 {
		t.Fatalf("expected only usable stock to count, got %d", got)
	}
	if len(excluded) != 2 {
		t.Fatalf("expected expired and held lots excluded, got %+v", excluded)
	}
}

func TestInventoryPriorityFactsAggregatesUsableAndNearExpiryLots(t *testing.T) {
	asOf := time.Date(2026, 12, 10, 4, 0, 0, 0, time.UTC)
	lots := []WeeklyInventoryLot{
		{WarehouseID: "wh-1", SkuID: "sku-1", Disposition: "AVAILABLE", ExpiryDate: "2027-01-01", AvailableBaseUnits: 12},
		{WarehouseID: "wh-1", SkuID: "sku-1", Disposition: "QUARANTINE", ExpiryDate: "2027-01-01", AvailableBaseUnits: 20},
		{WarehouseID: "wh-1", SkuID: "sku-3", Disposition: "AVAILABLE", ExpiryDate: "2027-01-01", AvailableBaseUnits: 0},
		{WarehouseID: "wh-1", SkuID: "sku-2", Disposition: "AVAILABLE", ExpiryDate: "2027-04-01", AvailableBaseUnits: 30},
	}
	available, nearExpiry := InventoryPriorityFacts(lots, "wh-1", asOf)
	if available["sku-1"] != 12 || available["sku-2"] != 30 {
		t.Fatalf("unexpected usable inventory: %+v", available)
	}
	if !nearExpiry["sku-1"] || nearExpiry["sku-2"] || nearExpiry["sku-3"] {
		t.Fatalf("unexpected near-expiry facts: %+v", nearExpiry)
	}
}

func TestWeeklyPartialSharedRevision(t *testing.T) {
	req := testWeeklyBaseReq()
	req.DemandLines[0].RemainingPacks = 3
	line := req.DemandLines[0]
	line.RequestID = "pr-2"
	line.RequestLineID = "rl-2"
	req.DemandLines = append(req.DemandLines, line)
	req.Offers[0].Moq = 4
	req.BudgetCapVnd = 203000000
	packet := OptimizeWeeklyProcurement(context.Background(), req)
	if packet.DraftEligible || len(packet.Allocations) != 2 || *packet.TotalVnd != "203000000" {
		t.Fatalf("%+v", packet)
	}
	req.Offers[0].PriceVndPerOrderPack = 0
	if got := OptimizeWeeklyProcurement(context.Background(), req); got.Status == "FEASIBLE" {
		t.Fatal("free quote accepted")
	}
}

func TestWeeklyUnusedPairDoesNotLoseFreight(t *testing.T) {
	req := testWeeklyBaseReq()
	req.DemandLines[0].MandatoryMinPacks = 0
	line := req.DemandLines[0]
	line.RequestID = "pr-2"
	line.RequestLineID = "rl-2"
	req.DemandLines = append(req.DemandLines, line)
	req.BudgetCapVnd = 54500000
	packet := OptimizeWeeklyProcurement(context.Background(), req)
	if packet.DraftEligible || packet.Scope.RequestID != nil || len(packet.Allocations) != 1 || packet.Allocations[0].LineTotalVnd != "54500000" {
		t.Fatalf("%+v", packet)
	}
}
