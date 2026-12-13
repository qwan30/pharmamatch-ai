package supplier

import (
	"context"
	"encoding/json"
	"regexp"
	"strconv"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/money"
)

var vndPattern = regexp.MustCompile("^(0|[1-9][0-9]{0,18})$")

func parseVND(s string) (money.VndAmount, error) {
	if !vndPattern.MatchString(s) {
		return 0, invalid
	}
	n, err := strconv.ParseInt(s, 10, 64)
	if err != nil {
		return 0, invalid
	}
	return money.VndAmount(n), nil
}

type offerInput struct {
	SupplierID, SKUID, SKURevisionID, SupplierSKUCode, OrderUnit string
	BaseUnitsPerOrderPack                                        int64
	PriceVND, ValidFrom, ValidTo, Source                         string
	Status, DiscountVND                                          string
	ShippingVND                                                  *string
	TaxBPS, LeadDays, AvailablePacks                             *int32
	MOQ                                                          int32
}

func (v offerInput) revision() (q.AddOfferRevisionParams, error) {
	var rev q.AddOfferRevisionParams
	if !validID(v.SupplierID) || !validID(v.SKUID) || !validID(v.SKURevisionID) || !text(v.SupplierSKUCode) ||
		!text(v.OrderUnit) || v.BaseUnitsPerOrderPack < 1 || !text(v.Source) ||
		(v.Status != "ACTIVE" && v.Status != "INACTIVE") || v.LeadDays == nil || *v.LeadDays < 0 ||
		v.MOQ < 1 || v.MOQ > maxPacks || v.TaxBPS == nil || *v.TaxBPS < 0 || *v.TaxBPS > 10000 {
		return rev, invalid
	}
	from, err := time.Parse(time.DateOnly, v.ValidFrom)
	if err != nil || from.Year() < 1 {
		return rev, invalid
	}
	to, err := time.Parse(time.DateOnly, v.ValidTo)
	if err != nil || to.Before(from) {
		return rev, invalid
	}
	price, err := parseVND(v.PriceVND)
	if err != nil {
		return rev, err
	}
	discount, err := parseVND(v.DiscountVND)
	if err != nil {
		return rev, err
	}
	rev = q.AddOfferRevisionParams{
		ID: uuid.NewString(), SkuID: v.SKUID, SkuRevisionID: v.SKURevisionID,
		OrderUnit: v.OrderUnit, BaseUnitsPerOrderPack: v.BaseUnitsPerOrderPack,
		PriceVndPerOrderPack: int64(price), TaxBps: *v.TaxBPS, DiscountVnd: int64(discount), Moq: v.MOQ,
		ValidFrom: pgtype.Date{Time: from, Valid: true}, ValidTo: pgtype.Date{Time: to, Valid: true},
		LeadDays: *v.LeadDays, Source: v.Source,
	}
	if v.AvailablePacks != nil {
		if *v.AvailablePacks < 0 || *v.AvailablePacks > maxPacks {
			return rev, invalid
		}
		rev.AvailableQtySnapshot = pgtype.Int4{Int32: *v.AvailablePacks, Valid: true}
	}
	var shipping *money.VndAmount
	if v.ShippingVND != nil {
		amount, err := parseVND(*v.ShippingVND)
		if err != nil {
			return rev, err
		}
		shipping = &amount
		rev.ShippingVnd = pgtype.Int8{Int64: int64(amount), Valid: true}
	}
	offer := Quote{Price: price, Shipping: shipping, Discount: discount, TaxBPS: int64(*v.TaxBPS), ValidFrom: v.ValidFrom, ValidTo: v.ValidTo}
	_, err = offer.evaluate(v.ValidFrom, int64(v.MOQ))
	return rev, err
}

func writeOffer(ctx context.Context, t *db.TenantTx, r command.Request) (string, error) {
	v := offerInput{Status: "ACTIVE", DiscountVND: "0"}
	if err := command.Decode(r.Body, &v); err != nil {
		return "", err
	}
	rev, err := v.revision()
	if err != nil {
		return "", err
	}
	sku, err := currentSKU(ctx, t, v.SupplierID, v.SKUID, v.SupplierSKUCode)
	if err != nil {
		return "", err
	}
	if sku.RevisionID != v.SKURevisionID {
		return "", command.Problem("STALE_SKU", 409)
	}
	if sku.OrderUnit != v.OrderUnit || sku.BaseUnitsPerOrderPack != v.BaseUnitsPerOrderPack {
		return "", command.Problem("PACK_MISMATCH", 422)
	}
	x := t.Queries()
	rev.TenantID, rev.CreatedBy = t.ID(), r.Actor
	if r.Operation == "createOffer" {
		rev.RevisionNo = 1
		rev.OfferID, err = x.AddOffer(ctx, q.AddOfferParams{
			TenantID: t.ID(), SupplierID: v.SupplierID, SkuID: v.SKUID, OfferKey: v.SupplierSKUCode,
			CurrentRevisionID: rev.ID, Status: v.Status, CreatedBy: r.Actor,
		})
	} else {
		state, e := x.OfferState(ctx, r.ID)
		if e != nil {
			return "", e
		}
		if state.Version != r.Version {
			return "", command.Stale(state.Version)
		}
		if state.SupplierID != v.SupplierID || state.SkuID != v.SKUID || state.OfferKey != v.SupplierSKUCode {
			return "", command.Problem("OFFER_IDENTITY_CONFLICT", 409)
		}
		rev.RevisionNo = state.Version + 1
		rev.OfferID, err = x.UpdateOffer(ctx, q.UpdateOfferParams{
			CurrentRevisionID: rev.ID, Status: v.Status, ID: r.ID, Version: r.Version,
		})
	}
	if err != nil {
		return "", err
	}
	return rev.OfferID, x.AddOfferRevision(ctx, rev)
}

func compareOffers(ctx context.Context, t *db.TenantTx, body json.RawMessage) (command.Result, error) {
	var input CompareInput
	if command.Decode(body, &input) != nil || !validID(input.SKUID) || !validID(input.WarehouseID) ||
		input.QtyPacks < 1 || input.QtyPacks > maxPacks || len(input.ExpectedRevisions) > maxOffers {
		return command.Result{}, invalid
	}
	for _, rev := range input.ExpectedRevisions {
		if !validID(rev.OfferID) || !validID(rev.RevisionID) {
			return command.Result{}, invalid
		}
	}
	x := t.Queries()
	date, err := x.OfferComparisonDate(ctx, q.OfferComparisonDateParams{SkuID: input.SKUID, WarehouseID: input.WarehouseID})
	if err != nil {
		return command.Result{}, err
	}
	rows, err := x.OfferComparison(ctx, q.OfferComparisonParams{SkuID: input.SKUID, WarehouseID: input.WarehouseID})
	if err != nil {
		return command.Result{}, err
	}
	quotes := make([]Quote, len(rows))
	for i, row := range rows {
		quotes[i] = Quote{
			OfferID: row.OfferID, RevisionID: row.RevisionID, SupplierID: row.SupplierID,
			Price: money.VndAmount(row.Price), Discount: money.VndAmount(row.DiscountVnd), TaxBPS: int64(row.TaxBps),
			MOQ: int64(row.Moq), LeadDays: row.LeadDays, ValidFrom: row.ValidFrom, ValidTo: row.ValidTo, Blocked: row.Blocked,
		}
		if row.ShippingVnd.Valid {
			shipping := money.VndAmount(row.ShippingVnd.Int64)
			quotes[i].Shipping = &shipping
		}
		if row.AvailableQtySnapshot.Valid {
			available := int64(row.AvailableQtySnapshot.Int32)
			quotes[i].AvailablePacks = &available
		}
	}
	result, err := Compare(input, date, quotes)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(input.SKUID, 1, result)
}
