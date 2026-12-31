package procurement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math/big"
	"slices"
	"strconv"
	"time"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/money"
)

const landed = "LOWEST_LANDED_COST"

func decisionLimit(strategy string, raw *string) (int64, error) {
	if raw == nil && strategy != landed {
		return 0, nil
	}
	if raw == nil || strategy != landed {
		return 0, command.Problem("INVALID", 422)
	}
	limit, err := strconv.ParseInt(*raw, 10, 64)
	if err != nil || limit < 1 || limit > MaxWeeklyBudgetVnd || vndStr(limit) != *raw {
		return 0, command.Problem("INVALID", 422)
	}
	return limit, nil
}

func sourceDecision(ctx context.Context, tx *db.TenantTx, id string, in SourcingPreviewInput, day time.Time, limit int64) (SourcingPlanPreviewView, error) {
	var empty SourcingPlanPreviewView
	pr, err := tx.Queries().GetPurchaseRequestByID(ctx, id)
	if err != nil {
		return empty, err
	}
	if limit > 0 && pr.Status != "OPEN" && pr.Status != "PARTIALLY_ALLOCATED" && pr.Status != "DRAFT" {
		return empty, command.Problem("INVALID_STATE", 409)
	}
	lines, err := tx.Queries().ListPurchaseRequestLines(ctx, id)
	if err != nil {
		return empty, err
	}
	ids := make([]string, len(lines))
	for i, line := range lines {
		ids[i] = line.SkuID
	}
	offers, err := tx.Queries().ListCandidateOffersForSkus(ctx, q.ListCandidateOffersForSkusParams{WarehouseID: pr.WarehouseID, SkuIds: ids})
	if err != nil {
		return empty, err
	}
	var lots []q.ListSourcingStockRow
	if limit > 0 {
		lots, err = tx.Queries().ListSourcingStock(ctx, q.ListSourcingStockParams{WarehouseID: pr.WarehouseID, SkuIds: ids})
		if err != nil {
			return empty, err
		}
	}
	plan, err := buildDecision(lines, offers, lots, day, in, limit)
	if err != nil {
		return empty, err
	}
	plan.RequestID, plan.RequestVersion = pr.ID, pr.Version
	if limit > 0 {
		fast, err := buildDecision(lines, offers, lots, day, SourcingPreviewInput{Strategy: "FASTEST_LEAD"}, limit)
		if err != nil {
			return empty, err
		}
		compareBasket(&plan, fast)
		if err := attachEvidence(ctx, tx, &plan, pr.WarehouseID, ids, lots, day); err != nil {
			return empty, err
		}
		raw, err := json.Marshal([]any{tx.ID(), pr.WarehouseID, plan, lots})
		if err != nil {
			return empty, err
		}
		sum := sha256.Sum256(raw)
		plan.RecommendationHash = hex.EncodeToString(sum[:])
	}
	return plan, nil
}

func verifyDecision(ctx context.Context, tx *db.TenantTx, id string, in CommitSourcingPlanInput, day time.Time, limit int64) (string, error) {
	if in.RecommendationHash == nil || len(*in.RecommendationHash) != 64 {
		return "", command.Problem("INVALID", 422)
	}
	p, err := sourceDecision(ctx, tx, id, SourcingPreviewInput{Strategy: landed, BudgetVnd: in.BudgetVnd}, day, limit)
	if err != nil {
		return "", err
	}
	var expected []CommitSourcingAllocationInput
	for _, l := range p.Lines {
		for _, a := range l.ProposedAllocations {
			expected = append(expected, CommitSourcingAllocationInput{RequestLineID: l.RequestLineID, OfferID: a.OfferID, OfferRevisionID: a.OfferRevisionID, AllocatedPacks: a.AllocatedPacks})
		}
	}
	if p.RecommendationHash != *in.RecommendationHash || !slices.Equal(in.Allocations, expected) {
		return "", command.Problem("RECOMMENDATION_STALE", 409)
	}
	return p.TotalVnd, nil
}

type offerRow = q.ListCandidateOffersForSkusRow
type demandRow = q.ListPurchaseRequestLinesRow
type amount = money.VndAmount

type terms struct {
	sub, discount, net, tax, freight, total, landed amount
}

func (t *terms) add(v terms) error {
	var err error
	for _, pair := range []struct {
		dst *amount
		v   amount
	}{
		{&t.sub, v.sub}, {&t.discount, v.discount}, {&t.net, v.net}, {&t.tax, v.tax}, {&t.freight, v.freight}, {&t.total, v.total}, {&t.landed, v.landed},
	} {
		*pair.dst, err = money.CheckedAdd(*pair.dst, pair.v)
		if err != nil {
			return command.Problem("INVALID", 422)
		}
	}
	return nil
}

func priceTerms(price, discount, shipping int64, tax, qty int32) (terms, error) {
	t := terms{discount: amount(discount), freight: amount(shipping)}
	var err error
	t.sub, t.net, t.tax, t.total, err = money.LineBreakdown(amount(price), int64(qty), discount, int64(tax))
	if err == nil {
		t.landed, err = money.CheckedAdd(t.total, t.freight)
	}
	if err != nil {
		return terms{}, command.Problem("INVALID", 422)
	}
	return t, nil
}

type lotChoice struct {
	offer offerRow
	qty   int32
	cost  terms
}

func affordable(o offerRow, remaining int32, limit amount) lotChoice {
	upper := remaining
	if o.AvailableQtySnapshot.Valid {
		upper = min(upper, o.AvailableQtySnapshot.Int32)
	}
	lower := int64(o.Moq)
	if o.PriceVndPerOrderPack > 0 && o.DiscountVnd > 0 {
		lower = max(lower, (o.DiscountVnd-1)/o.PriceVndPerOrderPack+1)
	}
	best := lotChoice{offer: o}
	for hi := int64(upper); lower <= hi; {
		mid := (lower + hi) / 2
		cost, err := priceTerms(o.PriceVndPerOrderPack, o.DiscountVnd, o.ShippingVnd, o.TaxBps, int32(mid))
		if err != nil || cost.landed > limit {
			hi = mid - 1
			continue
		}
		best.qty, best.cost = int32(mid), cost
		lower = mid + 1
	}
	return best
}

func prefer(a, b lotChoice, fast bool) bool {
	if fast && a.offer.LeadDays != b.offer.LeadDays {
		return a.offer.LeadDays < b.offer.LeadDays
	}
	left := new(big.Int).Mul(big.NewInt(int64(a.cost.landed)), big.NewInt(int64(b.qty)))
	right := new(big.Int).Mul(big.NewInt(int64(b.cost.landed)), big.NewInt(int64(a.qty)))
	if cmp := left.Cmp(right); cmp != 0 {
		return cmp < 0
	}
	if a.offer.LeadDays != b.offer.LeadDays {
		return a.offer.LeadDays < b.offer.LeadDays
	}
	return a.offer.OfferID < b.offer.OfferID
}

func eligible(o offerRow, l demandRow, day time.Time, budgeted, used bool) SourcingCandidateOfferView {
	v := evaluateCandidateOffer(o, l, day, l.RemainingPacks)
	v.ShippingUnknown = o.ShippingUnknown
	if used {
		v.IneligibilityReasons = append(v.IneligibilityReasons, "OFFER_ALREADY_USED")
	}
	if l.SkuRevisionID != o.SkuRevisionID {
		v.IneligibilityReasons = append(v.IneligibilityReasons, "IDENTITY_CONFLICT")
	}
	if budgeted {
		v.SourceDocumentID, v.SourceRowID = o.SourceDocumentID, o.SourceRowID
		v.TaxUnknown = o.TaxUnknown
		for _, rule := range []struct {
			reject bool
			reason string
		}{
			{lateDelivery(o, l, day), "LATE_DELIVERY"}, {!o.VerifiedQuote, "QUOTE_UNVERIFIED"}, {o.TaxUnknown, "TAX_UNKNOWN"}, {o.ShippingUnknown, "SHIPPING_UNKNOWN"}, {v.AvailabilityUnknown, "AVAILABILITY_UNKNOWN"},
			{!o.WarehouseEligible, "WAREHOUSE_UNSUPPORTED"}, {!o.GatesPassed && l.SkuRevisionID == o.SkuRevisionID, "IDENTITY_CONFLICT"},
		} {
			if rule.reject {
				v.IneligibilityReasons = append(v.IneligibilityReasons, rule.reason)
			}
		}
	}
	v.Eligible = len(v.IneligibilityReasons) == 0
	return v
}

func buildDecision(lines []demandRow, offers []offerRow, lots []q.ListSourcingStockRow, day time.Time, in SourcingPreviewInput, capVnd int64) (SourcingPlanPreviewView, error) {
	p := SourcingPlanPreviewView{Strategy: in.Strategy, AsOfDate: day.Format(time.DateOnly), Lines: []SourcingPreviewLineView{}, Warnings: []string{}}
	stock := map[string]amount{}
	for _, lot := range lots {
		if lot.Disposition == "AVAILABLE" && lot.ExpiryDate > p.AsOfDate {
			n, e := money.CheckedAdd(stock[lot.SkuID], amount(lot.PhysicalBaseUnits))
			if e != nil {
				return p, command.Problem("INVALID", 422)
			}
			stock[lot.SkuID] = n
		}
	}
	bySKU := map[string][]offerRow{}
	for _, o := range offers {
		bySKU[o.SkuID] = append(bySKU[o.SkuID], o)
	}
	overrides := map[string][]SourcingPreviewAllocationOverride{}
	for _, a := range in.Allocations {
		overrides[a.RequestLineID] = append(overrides[a.RequestLineID], a)
	}
	used := map[string]bool{}
	suppliers := map[string]bool{}
	var totals terms
	limit := amount(1<<63 - 1)
	if capVnd > 0 {
		limit = amount(capVnd)
		p.BudgetVnd = vndStr(capVnd)
	}
	n := 0
	for _, l := range lines {
		view := SourcingPreviewLineView{RequestLineID: l.ID, SkuID: l.SkuID, SkuCode: l.SkuCode, SkuName: l.SkuName, RequestedPacks: l.RequestedPacks, RemainingPacks: l.RemainingPacks, OrderUnit: l.OrderUnit, BaseUnitsPerOrderPack: l.BaseUnitsPerOrderPack, UnallocatedPacks: l.RemainingPacks, Candidates: []SourcingCandidateOfferView{}, ProposedAllocations: []SourcingAllocationItemView{}, Warnings: []string{}}
		if capVnd > 0 {
			view.AvailableBaseUnits = vndStr(int64(stock[l.SkuID]))
			if l.RemainingPacks > 0 && l.BaseUnitsPerOrderPack > 0 && int64(stock[l.SkuID])/l.BaseUnitsPerOrderPack >= int64(l.RemainingPacks) {
				view.Warnings = append(view.Warnings, "STOCK_COVERS_DEMAND")
			}
		}
		pool := []offerRow{}
		for _, o := range bySKU[l.SkuID] {
			cv := eligible(o, l, day, capVnd > 0, used[o.OfferRevisionID])
			view.Candidates = append(view.Candidates, cv)
			if cv.Eligible {
				pool = append(pool, o)
			}
		}
		limited := false
		manual := overrides[l.ID]
		delete(overrides, l.ID)
		fast := in.Strategy == "FASTEST_LEAD" || in.Strategy == "FASTEST_LEAD_TIME"
		for view.UnallocatedPacks > 0 && len(pool) > 0 {
			if n >= 200 {
				view.Warnings = append(view.Warnings, "ALLOCATION_LIMIT")
				break
			}
			var best lotChoice
			budgetLimited := false
			for _, o := range pool {
				qty := view.UnallocatedPacks
				if len(manual) > 0 {
					a := manual[0]
					if a.OfferRevisionID != o.OfferRevisionID || a.OfferID != o.OfferID || a.AllocatedPacks < 1 || a.AllocatedPacks > qty {
						continue
					}
					qty = a.AllocatedPacks
				}
				c := affordable(o, qty, limit-totals.landed)
				if capVnd > 0 && min(qty, o.AvailableQtySnapshot.Int32) >= o.Moq && c.qty < min(qty, o.AvailableQtySnapshot.Int32) {
					budgetLimited = true
				}
				if c.qty > 0 && (len(manual) == 0 || c.qty == qty) && (best.qty == 0 || prefer(c, best, fast)) {
					best = c
				}
			}
			if best.qty == 0 {
				limited = limited || budgetLimited
				break
			}
			c := best

			o, t := c.offer, c.cost
			if err := totals.add(t); err != nil {
				return p, err
			}
			used[o.OfferRevisionID], suppliers[o.SupplierID] = true, true
			n++
			view.UnallocatedPacks -= c.qty
			if capVnd > 0 && view.UnallocatedPacks > 0 && c.qty < o.AvailableQtySnapshot.Int32 {
				limited = true
			}
			if !o.AvailableQtySnapshot.Valid {
				view.Warnings = append(view.Warnings, "AVAILABILITY_UNKNOWN")
			}
			if o.ShippingUnknown {
				view.Warnings = append(view.Warnings, "SHIPPING_UNKNOWN")
			}
			view.ProposedAllocations = append(view.ProposedAllocations, SourcingAllocationItemView{
				RequestLineID: l.ID, SkuID: l.SkuID, OfferID: o.OfferID, OfferRevisionID: o.OfferRevisionID, SupplierID: o.SupplierID, SupplierName: o.SupplierName,
				AllocatedPacks: c.qty, PriceVndPerOrderPack: vndStr(o.PriceVndPerOrderPack), TaxBps: o.TaxBps, LeadDays: o.LeadDays,
				LineSubtotalVnd: vndStr(int64(t.sub)), LineTaxVnd: vndStr(int64(t.tax)), LineTotalVnd: vndStr(int64(t.total)), DiscountVnd: vndStr(o.DiscountVnd), ShippingVnd: vndStr(o.ShippingVnd), LandedTotalVnd: vndStr(int64(t.landed)),
			})
			if len(manual) > 0 {
				manual = manual[1:]
				if len(manual) == 0 {
					break
				}
			}
			pool = slices.DeleteFunc(pool, func(x offerRow) bool { return x.OfferRevisionID == o.OfferRevisionID })
		}
		if len(manual) > 0 {
			return p, command.Problem("INVALID", 422)
		}
		if view.UnallocatedPacks > 0 {
			if limited {
				view.Warnings = append(view.Warnings, "BUDGET_LIMIT")
			} else {
				view.Warnings = append(view.Warnings, "PARTIAL_ALLOCATION")
			}
			if !slices.Contains(p.Warnings, "UNALLOCATED_DEMAND") {
				p.Warnings = append(p.Warnings, "UNALLOCATED_DEMAND")
			}
		}
		p.Lines = append(p.Lines, view)
	}
	if len(overrides) > 0 {
		return p, command.Problem("INVALID", 422)
	}
	p.SubtotalVnd, p.DiscountVnd, p.NetTotalVnd = vndStr(int64(totals.sub)), vndStr(int64(totals.discount)), vndStr(int64(totals.net))
	p.TaxVnd, p.ShippingVnd, p.TotalVnd = vndStr(int64(totals.tax)), vndStr(int64(totals.freight)), vndStr(int64(totals.landed))
	p.SupplierCount = int64(len(suppliers))
	if capVnd > 0 {
		p.RemainingBudgetVnd = vndStr(capVnd - int64(totals.landed))
	}
	return p, nil
}
