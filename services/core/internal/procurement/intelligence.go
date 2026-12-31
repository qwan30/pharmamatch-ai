package procurement

import (
	"context"
	"maps"
	"strconv"
	"time"

	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type QuotePricePoint struct {
	Day        string `json:"day"`
	PriceVnd   string `json:"priceVnd"`
	DocumentID string `json:"documentId"`
	RowID      string `json:"rowId"`
}
type SupplierTrackRecord struct {
	PriceDeltaVnd string            `json:"priceDeltaVnd,omitempty"`
	Receipts      int32             `json:"receipts"`
	CleanReceipts int32             `json:"cleanReceipts"`
	PriorPrices   []QuotePricePoint `json:"priorPrices"`
}

func lateDelivery(o offerRow, l demandRow, day time.Time) bool {
	return l.NeedByDate.Valid && day.AddDate(0, 0, int(o.LeadDays)).After(l.NeedByDate.Time)
}

func compareBasket(p *SourcingPlanPreviewView, other SourcingPlanPreviewView) {
	if len(p.Lines) != len(other.Lines) || p.TotalVnd == "0" {
		return
	}
	distinct := false
	quantities := func(l SourcingPreviewLineView) map[string]int32 {
		packs := make(map[string]int32, len(l.ProposedAllocations))
		for _, a := range l.ProposedAllocations {
			packs[a.OfferRevisionID] += a.AllocatedPacks
		}
		return packs
	}
	for i, l := range p.Lines {
		b := other.Lines[i]
		if l.RequestLineID != b.RequestLineID || l.RemainingPacks != b.RemainingPacks || l.UnallocatedPacks != b.UnallocatedPacks {
			return
		}
		distinct = distinct || !maps.Equal(quantities(l), quantities(b))
	}
	if !distinct {
		return
	}
	a, e := strconv.ParseInt(p.TotalVnd, 10, 64)
	b, f := strconv.ParseInt(other.TotalVnd, 10, 64)
	if e == nil && f == nil && a >= 0 && b >= 0 {
		p.FastestTotalVnd = other.TotalVnd
		p.SavingsVnd = vndStr(b - a)
	}
}

func attachEvidence(ctx context.Context, tx *db.TenantTx, p *SourcingPlanPreviewView, warehouse string, ids []string, lots []q.ListSourcingStockRow, day time.Time) error {
	prices, err := tx.Queries().SupplierEvidence(ctx, q.SupplierEvidenceParams{WarehouseID: warehouse, SkuIds: ids})
	if err != nil {
		return err
	}
	exposure, err := tx.Queries().DemandExposure(ctx, q.DemandExposureParams{WarehouseID: warehouse, RequestID: p.RequestID})
	if err != nil {
		return err
	}
	history := map[string][]q.SupplierEvidenceRow{}
	for _, r := range prices {
		history[r.RevisionID] = append(history[r.RevisionID], r)
	}
	byLine := map[string]q.DemandExposureRow{}
	for _, r := range exposure {
		byLine[r.LineID] = r
	}
	expiring := map[string]int64{}
	horizon := day.AddDate(0, 0, 30).Format(time.DateOnly)
	for _, lot := range lots {
		if lot.Disposition == "AVAILABLE" && lot.ExpiryDate > p.AsOfDate && lot.ExpiryDate <= horizon {
			expiring[lot.SkuID] += lot.PhysicalBaseUnits
		}
	}
	for i := range p.Lines {
		l := &p.Lines[i]
		r := byLine[l.RequestLineID]
		l.OtherOpenRequests = r.OpenRequests
		l.OpenOrderedPacks = vndStr(r.Ordered)
		l.ExpiringBaseUnits = vndStr(expiring[l.SkuID])
		if r.OpenRequests > 0 || r.Ordered > 0 {
			l.Warnings = append(l.Warnings, "CHECK_DUPLICATE")
		}
		if l.RemainingPacks > 0 && r.Ordered >= int64(l.RemainingPacks) {
			l.Warnings = append(l.Warnings, "CHECK_EXCESS")
		}
		for j := range l.Candidates {
			c := &l.Candidates[j]
			rows := history[c.OfferRevisionID]
			if len(rows) == 0 {
				continue
			}
			t := &SupplierTrackRecord{Receipts: rows[0].Receipts, CleanReceipts: rows[0].Clean, PriorPrices: []QuotePricePoint{}}
			for _, x := range rows {
				if x.DocumentID == "" {
					continue
				}
				if len(t.PriorPrices) == 0 {
					price, err := strconv.ParseInt(c.PriceVndPerOrderPack, 10, 64)
					if err != nil {
						return err
					}
					t.PriceDeltaVnd = vndStr(price - x.Price)
				}
				t.PriorPrices = append(t.PriorPrices, QuotePricePoint{x.Day, vndStr(x.Price), x.DocumentID, x.RowID})
			}
			c.TrackRecord = t
		}
	}
	return nil
}
