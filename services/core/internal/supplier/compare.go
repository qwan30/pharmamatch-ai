package supplier

import (
	"cmp"
	"math"
	"slices"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/money"
)

const maxPacks = 1000000
const maxOffers = 100

type Revision struct {
	OfferID    string `json:"offerId"`
	RevisionID string `json:"revisionId"`
}

type CompareInput struct {
	SKUID             string     `json:"skuId"`
	QtyPacks          int64      `json:"qtyPacks"`
	WarehouseID       string     `json:"warehouseId"`
	ExpectedRevisions []Revision `json:"expectedRevisions,omitempty"`
}

type Quote struct {
	OfferID            string           `json:"offerId"`
	RevisionID         string           `json:"revisionId"`
	SupplierID         string           `json:"supplierId"`
	Price              money.VndAmount  `json:"priceVnd,string"`
	Shipping           *money.VndAmount `json:"shippingVnd,string"`
	AvailablePacks     *int64           `json:"availablePacks"`
	ValidTo            string           `json:"validTo"`
	LeadDays           int32            `json:"leadDays"`
	TaxBPS, MOQ        int64            `json:"-"`
	Discount           money.VndAmount  `json:"-"`
	ValidFrom, Blocked string           `json:"-"`
}

type ComparedOffer struct {
	Quote
	Net                  *money.VndAmount `json:"netVnd,string"`
	Tax                  *money.VndAmount `json:"taxVnd,string"`
	Total                *money.VndAmount `json:"totalVnd,string"`
	RequiresConfirmation bool             `json:"requiresConfirmation"`
	Eligible             bool             `json:"eligible"`
	Reason               string           `json:"reason"`
}

type Allocation struct {
	OfferID    string           `json:"offerId"`
	RevisionID string           `json:"revisionId"`
	QtyPacks   int64            `json:"qtyPacks"`
	Total      *money.VndAmount `json:"totalVnd,string"`
}

type Comparison struct {
	SKUID       string          `json:"skuId"`
	QtyPacks    int64           `json:"qtyPacks"`
	WarehouseID string          `json:"warehouseId"`
	AsOf        string          `json:"asOf"`
	Offers      []ComparedOffer `json:"offers"`
	Allocations []Allocation    `json:"allocations"`
	Feasible    bool            `json:"feasible"`
}

func (q Quote) evaluate(asOf string, qty int64) (ComparedOffer, error) {
	o := ComparedOffer{Quote: q, Reason: q.Blocked, RequiresConfirmation: q.AvailablePacks == nil || q.Shipping == nil}
	switch {
	case q.Blocked != "":
		return o, nil
	case asOf < q.ValidFrom:
		o.Reason = "NOT_YET_VALID"
	case asOf > q.ValidTo:
		o.Reason = "EXPIRED"
	case qty < q.MOQ:
		o.Reason = "MOQ"
	case q.AvailablePacks != nil && qty > *q.AvailablePacks:
		o.Reason = "INSUFFICIENT_STOCK"
	}
	if o.Reason != "" && o.Reason != "INSUFFICIENT_STOCK" {
		return o, nil
	}
	gross, err := money.LineTotal(q.Price, qty, int64(q.Discount), q.TaxBPS)
	if err != nil {
		return o, command.Problem("INVALID_AMOUNT", 422)
	}
	net := q.Price*money.VndAmount(qty) - q.Discount
	tax := gross - net
	o.Net, o.Tax = &net, &tax
	if q.Shipping != nil {
		if *q.Shipping > math.MaxInt64-gross {
			return o, command.Problem("INVALID_AMOUNT", 422)
		}
		total := gross + *q.Shipping
		o.Total = &total
	}
	o.Eligible = o.Reason == ""
	return o, nil
}

func compareCost(a, b ComparedOffer) int {
	switch {
	case a.Total != nil && b.Total == nil:
		return -1
	case a.Total == nil && b.Total != nil:
		return 1
	case a.Total != nil && *a.Total != *b.Total:
		return cmp.Compare(*a.Total, *b.Total)
	default:
		return cmp.Compare(a.OfferID, b.OfferID)
	}
}

func Compare(input CompareInput, asOf string, quotes []Quote) (Comparison, error) {
	out := Comparison{
		SKUID: input.SKUID, WarehouseID: input.WarehouseID, QtyPacks: input.QtyPacks, AsOf: asOf,
		Offers: make([]ComparedOffer, 0, len(quotes)), Allocations: []Allocation{},
	}
	if input.QtyPacks < 1 || input.QtyPacks > maxPacks || len(input.ExpectedRevisions) > maxOffers {
		return out, command.Problem("INVALID", 422)
	}
	if len(quotes) > maxOffers {
		return out, command.Problem("TOO_MANY_OFFERS", 422)
	}
	current := make(map[string]string, len(quotes))
	for _, q := range quotes {
		o, err := q.evaluate(asOf, input.QtyPacks)
		if err != nil {
			return out, err
		}
		if o.Eligible || o.Reason == "INSUFFICIENT_STOCK" || o.Reason == "MOQ" {
			current[q.OfferID] = q.RevisionID
		}
		out.Offers = append(out.Offers, o)
	}
	for _, rev := range input.ExpectedRevisions {
		if live, ok := current[rev.OfferID]; !ok || live != rev.RevisionID {
			return out, command.Problem("STALE_OFFER", 409)
		}
	}
	slices.SortFunc(out.Offers, func(a, b ComparedOffer) int {
		if a.Eligible != b.Eligible {
			if a.Eligible {
				return -1
			}
			return 1
		}
		return compareCost(a, b)
	})
	candidates := make([]ComparedOffer, 0, len(out.Offers))
	for _, o := range out.Offers {
		if o.AvailablePacks != nil && *o.AvailablePacks >= o.MOQ && (o.Eligible || o.Reason == "INSUFFICIENT_STOCK") {
			candidates = append(candidates, o)
		}
	}
	slices.SortFunc(candidates, compareCost)
	if len(candidates) == 0 {
		return out, nil
	}
	allocations, err := allocate(candidates, asOf, input.QtyPacks)
	if err != nil {
		return out, err
	}
	if len(allocations) > 0 {
		out.Allocations = allocations
		out.Feasible = true
	}
	return out, nil
}

// Fill each reachable quantity once, in cost order. Descending quantities keep
// the current offer out of its own predecessor chain.
func allocate(offers []ComparedOffer, asOf string, qty int64) ([]Allocation, error) {
	type step struct {
		offer    int
		previous int64
	}
	path := make([]step, qty+1)
	for i, o := range offers {
		previous := qty
		for k := qty; k >= o.MOQ; k-- {
			if path[k].offer != 0 {
				continue
			}
			previous = min(previous, k-o.MOQ)
			for previous > 0 && path[previous].offer == 0 {
				previous--
			}
			if k-previous <= *o.AvailablePacks {
				path[k] = step{i + 1, previous}
			}
		}
		if path[qty].offer != 0 {
			break
		}
	}
	if path[qty].offer == 0 {
		return nil, nil
	}
	result := []Allocation{}
	var sum money.VndAmount
	for qty > 0 {
		s := path[qty]
		n := qty - s.previous
		o, err := offers[s.offer-1].evaluate(asOf, n)
		if err != nil {
			return nil, err
		}
		if o.Total != nil {
			if *o.Total > math.MaxInt64-sum {
				return nil, command.Problem("INVALID_AMOUNT", 422)
			}
			sum += *o.Total
		}
		result = append(result, Allocation{OfferID: o.OfferID, RevisionID: o.RevisionID, QtyPacks: n, Total: o.Total})
		qty = s.previous
	}
	slices.Reverse(result)
	return result, nil
}
