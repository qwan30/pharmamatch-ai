package procurement

import "sort"

// PurchasePriorityInput contains verified operational facts used to order open demand.
// It intentionally excludes clinical or inferred product equivalence.
type PurchasePriorityInput struct {
	Demand             WeeklyDemandLine
	AvailableBaseUnits int64
	BaseUnitsPerPack   int64
	NearExpiry         bool
}

type PurchasePriorityRecommendation struct {
	SkuID          string   `json:"skuId"`
	SkuCode        string   `json:"skuCode"`
	WarehouseID    string   `json:"warehouseId"`
	RequestedPacks int32    `json:"requestedPacks"`
	RemainingPacks int32    `json:"remainingPacks"`
	PriorityScore  int64    `json:"priorityScore"`
	Reasons        []string `json:"reasons"`
}

// RankPurchasePriority is deterministic and explainable. It ranks existing open demand
// only. Callers must supply verified inventory snapshots and must still obtain approval.
func RankPurchasePriority(inputs []PurchasePriorityInput) []PurchasePriorityRecommendation {
	out := make([]PurchasePriorityRecommendation, 0, len(inputs))
	for _, in := range inputs {
		if in.Demand.RemainingPacks <= 0 {
			continue
		}
		score := in.Demand.PriorityWeight
		reasons := []string{}
		if in.BaseUnitsPerPack > 0 && in.AvailableBaseUnits < int64(in.Demand.RemainingPacks)*in.BaseUnitsPerPack {
			score += 100
			reasons = append(reasons, "INSUFFICIENT_AVAILABLE_STOCK")
		}
		if in.NearExpiry {
			score -= 25
			reasons = append(reasons, "NEAR_EXPIRY_STOCK")
		}
		if in.Demand.MandatoryMinPacks > 0 {
			score += 50
			reasons = append(reasons, "MANDATORY_MINIMUM")
		}
		out = append(out, PurchasePriorityRecommendation{
			SkuID: in.Demand.SkuID, SkuCode: in.Demand.SkuCode, WarehouseID: in.Demand.WarehouseID,
			RequestedPacks: in.Demand.RequestedPacks, RemainingPacks: in.Demand.RemainingPacks,
			PriorityScore: score, Reasons: reasons,
		})
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].PriorityScore != out[j].PriorityScore {
			return out[i].PriorityScore > out[j].PriorityScore
		}
		if out[i].SkuID != out[j].SkuID {
			return out[i].SkuID < out[j].SkuID
		}
		return out[i].WarehouseID < out[j].WarehouseID
	})
	return out
}
