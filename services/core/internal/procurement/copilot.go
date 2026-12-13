package procurement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"strconv"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/money"
)

type CopilotDraftLine struct {
	SkuID           string `json:"skuId"`
	SkuRevisionID   string `json:"skuRevisionId"`
	OfferRevisionID string `json:"offerRevisionId"`
	QtyPacks        int32  `json:"qtyPacks"`
}

type CopilotDraftInput struct {
	WarehouseID string             `json:"warehouseId"`
	SupplierID  string             `json:"supplierId"`
	Lines       []CopilotDraftLine `json:"lines"`
	RequestID   *string            `json:"requestId,omitempty"`
}

type CopilotPreviewLine struct {
	CopilotDraftLine
	SkuCode         string `json:"skuCode"`
	NetUnitPriceVnd string `json:"netUnitPriceVnd"`
	DiscountVnd     string `json:"discountVnd"`
	LineTaxVnd      string `json:"lineTaxVnd"`
	LineTotalVnd    string `json:"lineTotalVnd"`
}

type CopilotPreview struct {
	SupplierID              string               `json:"supplierId"`
	WarehouseID             string               `json:"warehouseId"`
	Lines                   []CopilotPreviewLine `json:"lines"`
	SubtotalVnd             string               `json:"subtotalVnd"`
	DiscountVnd             string               `json:"discountVnd"`
	NetTotalVnd             string               `json:"netTotalVnd"`
	TaxVnd                  string               `json:"taxVnd"`
	ShippingVnd             string               `json:"shippingVnd"`
	TotalVnd                string               `json:"totalVnd"`
	Currency                string               `json:"currency"`
	StatusAfterConfirmation string               `json:"statusAfterConfirmation"`
}

type copilotDraft struct {
	preview CopilotPreview
	input   []PurchaseOrderLineInput
	ship    int64
	hash    string
}

func PrepareCopilotDraft(ctx context.Context, tx *db.TenantTx, in CopilotDraftInput) (CopilotPreview, string, error) {
	draft, err := computeCopilotDraft(ctx, tx, in)
	return draft.preview, draft.hash, err
}

func CreateConfirmedCopilotDraft(ctx context.Context, tx *db.TenantTx, actor string, in CopilotDraftInput, expectedHash string) (string, error) {
	draft, err := computeCopilotDraft(ctx, tx, in)
	if err != nil {
		return "", err
	}
	if draft.hash != expectedHash {
		return "", command.Problem("PROPOSAL_STALE", 409)
	}
	return insertDraftPO(ctx, tx, actor, in.SupplierID, in.WarehouseID, pgtype.UUID{}, pgtype.UUID{}, draft.ship, pgtype.Text{}, draft.input)
}

func computeCopilotDraft(ctx context.Context, tx *db.TenantTx, in CopilotDraftInput) (copilotDraft, error) {
	invalid := command.Problem("INVALID", 422)
	stale := command.Problem("PROPOSAL_STALE", 409)
	if uuid.Validate(in.WarehouseID) != nil || uuid.Validate(in.SupplierID) != nil || len(in.Lines) == 0 || len(in.Lines) > 20 {
		return copilotDraft{}, invalid
	}
	if in.RequestID != nil {
		return copilotDraft{}, command.Problem("SOURCE_ALLOCATION_REQUIRED", 422)
	}
	warehouse, err := tx.Queries().GetWarehouseByID(ctx, in.WarehouseID)
	if errors.Is(err, pgx.ErrNoRows) || err == nil && !warehouse.Active {
		return copilotDraft{}, stale
	}
	if err != nil {
		return copilotDraft{}, err
	}
	seen := make(map[string]bool)
	previews := make([]CopilotPreviewLine, 0, len(in.Lines))
	inputs := make([]PurchaseOrderLineInput, 0, len(in.Lines))
	var shipping money.VndAmount
	for _, line := range in.Lines {
		if uuid.Validate(line.SkuID) != nil || uuid.Validate(line.SkuRevisionID) != nil ||
			uuid.Validate(line.OfferRevisionID) != nil || line.QtyPacks <= 0 || line.QtyPacks > 100_000 || seen[line.OfferRevisionID] {
			return copilotDraft{}, invalid
		}
		seen[line.OfferRevisionID] = true
		offer, err := tx.Queries().GetCurrentCopilotOffer(ctx, q.GetCurrentCopilotOfferParams{
			RevisionID: line.OfferRevisionID, SupplierID: in.SupplierID, SkuID: line.SkuID, SkuRevisionID: line.SkuRevisionID,
		})
		if errors.Is(err, pgx.ErrNoRows) {
			return copilotDraft{}, stale
		}
		if err != nil {
			return copilotDraft{}, err
		}
		if !offer.AvailableQtySnapshot.Valid || !offer.ShippingVnd.Valid ||
			line.QtyPacks < offer.Moq || line.QtyPacks > offer.AvailableQtySnapshot.Int32 {
			return copilotDraft{}, stale
		}
		shipping, err = money.CheckedAdd(shipping, money.VndAmount(offer.ShippingVnd.Int64))
		if err != nil {
			return copilotDraft{}, invalid
		}
		_, _, tax, total, err := money.LineBreakdown(money.VndAmount(offer.PriceVndPerOrderPack), int64(line.QtyPacks), offer.DiscountVnd, int64(offer.TaxBps))
		if err != nil {
			return copilotDraft{}, invalid
		}
		price, discount := strconv.FormatInt(offer.PriceVndPerOrderPack, 10), strconv.FormatInt(offer.DiscountVnd, 10)
		inputs = append(inputs, PurchaseOrderLineInput{
			SkuID: line.SkuID, OfferID: &offer.OfferID, OfferRevisionID: &offer.RevisionID, QtyPacks: line.QtyPacks,
			UnitPriceVnd: price, TaxBps: offer.TaxBps, DiscountVnd: discount,
		})
		previews = append(previews, CopilotPreviewLine{
			CopilotDraftLine: line, SkuCode: offer.SkuCode, NetUnitPriceVnd: price, DiscountVnd: discount,
			LineTaxVnd: strconv.FormatInt(int64(tax), 10), LineTotalVnd: strconv.FormatInt(int64(total), 10),
		})
	}
	totals, err := computePOLinesAndTotals(ctx, tx, uuid.Nil.String(), in.SupplierID, in.WarehouseID, 1, int64(shipping), inputs)
	if err != nil {
		return copilotDraft{}, err
	}
	preview := CopilotPreview{
		SupplierID: in.SupplierID, WarehouseID: in.WarehouseID, Lines: previews,
		SubtotalVnd: strconv.FormatInt(totals.subtotal, 10), DiscountVnd: strconv.FormatInt(totals.discount, 10),
		NetTotalVnd: strconv.FormatInt(totals.net, 10), TaxVnd: strconv.FormatInt(totals.tax, 10),
		ShippingVnd: strconv.FormatInt(totals.shipping, 10), TotalVnd: strconv.FormatInt(totals.total, 10),
		Currency: "VND", StatusAfterConfirmation: "DRAFT",
	}
	wire, err := json.Marshal(preview)
	if err != nil {
		return copilotDraft{}, err
	}
	digest := sha256.Sum256(wire)
	return copilotDraft{preview: preview, input: inputs, ship: int64(shipping), hash: hex.EncodeToString(digest[:])}, nil
}
