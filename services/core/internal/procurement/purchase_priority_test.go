package procurement

import "testing"

func TestRankPurchasePriorityIsDeterministicAndExplained(t *testing.T) {
	base := WeeklyDemandLine{SkuID: "sku-a", SkuCode: "A", WarehouseID: "wh-1", RequestedPacks: 4, RemainingPacks: 4, PriorityWeight: 10, MandatoryMinPacks: 1}
	got := RankPurchasePriority([]PurchasePriorityInput{{Demand: base, AvailableBaseUnits: 0, BaseUnitsPerPack: 10}})
	if len(got) != 1 || got[0].PriorityScore != 160 {
		t.Fatalf("unexpected recommendation: %+v", got)
	}
	if len(got[0].Reasons) != 2 {
		t.Fatalf("expected two reasons: %+v", got[0].Reasons)
	}
}

func TestRankPurchasePriorityExcludesCompleteDemand(t *testing.T) {
	got := RankPurchasePriority([]PurchasePriorityInput{{Demand: WeeklyDemandLine{SkuID: "done", RemainingPacks: 0}}})
	if len(got) != 0 {
		t.Fatalf("expected no recommendation, got %+v", got)
	}
}
