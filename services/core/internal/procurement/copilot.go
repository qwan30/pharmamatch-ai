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
	WarehouseID       string             `json:"warehouseId"`
	SupplierID        string             `json:"supplierId"`
	Lines             []CopilotDraftLine `json:"lines"`
	RequestID         *string            `json:"requestId,omitempty"`
	WeekStartVN       *string            `json:"weekStartVn,omitempty"`
	BudgetCapVnd      *int64             `json:"budgetCapVnd,omitempty"`
	ScopeSnapshotHash *string            `json:"scopeSnapshotHash,omitempty"`
	InventoryRevision *string            `json:"inventoryRevision,omitempty"`
}

type CopilotPreviewLine struct {
	CopilotDraftLine
	SourceRequestLineID *string `json:"sourceRequestLineId,omitempty"`
	SkuCode             string  `json:"skuCode"`
	NetUnitPriceVnd     string  `json:"netUnitPriceVnd"`
	DiscountVnd         string  `json:"discountVnd"`
	LineTaxVnd          string  `json:"lineTaxVnd"`
	LineTotalVnd        string  `json:"lineTotalVnd"`
}

type CopilotPreview struct {
	SourceRequestID         string               `json:"sourceRequestId,omitempty"`
	SourceRequestVersion    int64                `json:"sourceRequestVersion,omitempty"`
	SupplierName            string               `json:"supplierName,omitempty"`
	WarehouseName           string               `json:"warehouseName,omitempty"`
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
	WeekStartVN             string               `json:"weekStartVn,omitempty"`
	BudgetCapVnd            string               `json:"budgetCapVnd,omitempty"`
	ScopeSnapshotHash       string               `json:"scopeSnapshotHash,omitempty"`
	InventoryRevision       string               `json:"inventoryRevision,omitempty"`
}

type copilotDraft struct {
	preview CopilotPreview
	input   []PurchaseOrderLineInput
	ship    int64
	hash    string
	totals  computedPOTotals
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
	var planID pgtype.UUID
	if in.RequestID != nil {
		allocations := make([]q.InsertSourcingAllocationParams, 0, len(draft.input))
		for _, line := range draft.totals.lines {
			allocations = append(allocations, q.InsertSourcingAllocationParams{
				RequestLineID: uuidVal(line.reqLineID), SkuID: line.skuID, OfferID: uuidVal(line.offerID),
				OfferRevisionID: uuidVal(line.offerRevID), SupplierID: in.SupplierID,
				AllocatedPacks: line.qtyPacks, UnitPriceVnd: line.unitPrice, TaxBps: line.taxBps, LineTotalVnd: line.tot,
			})
		}
		plan, err := saveAllocations(ctx, tx, q.InsertSourcingPlanParams{
			RequestID: *in.RequestID, Strategy: "MANUAL", TotalVnd: draft.totals.total, CreatedBy: actor,
		}, allocations)
		if err != nil {
			return "", err
		}
		planID = pgUUIDFromStr(plan.ID)
	}
	return insertDraftPO(ctx, tx, actor, in.SupplierID, in.WarehouseID, pgUUIDFromPtr(in.RequestID), planID, draft.ship, pgtype.Text{}, draft.input)
}

func linkedRequest(ctx context.Context, tx *db.TenantTx, in CopilotDraftInput) (q.LockPurchaseRequestRow, map[string]q.LockPurchaseRequestLinesOrderedRow, error) {
	var pr q.LockPurchaseRequestRow
	if in.RequestID == nil {
		return pr, nil, nil
	}
	if uuid.Validate(*in.RequestID) != nil {
		return pr, nil, command.Problem("INVALID", 422)
	}
	stale := command.Problem("PROPOSAL_STALE", 409)
	pr, err := tx.Queries().LockPurchaseRequest(ctx, *in.RequestID)
	if errors.Is(err, pgx.ErrNoRows) {
		return pr, nil, stale
	}
	if err != nil {
		return pr, nil, err
	}
	if pr.WarehouseID != in.WarehouseID || (pr.Status != "OPEN" && pr.Status != "PARTIALLY_ALLOCATED") {
		return pr, nil, stale
	}
	lines, err := tx.Queries().ListPurchaseRequestLines(ctx, pr.ID)
	if err != nil {
		return pr, nil, err
	}
	ids := make([]string, 0, len(in.Lines))
	for _, l := range lines {
		if l.RemainingPacks > 0 {
			ids = append(ids, l.ID)
		}
	}
	locked, err := tx.Queries().LockPurchaseRequestLinesOrdered(ctx, q.LockPurchaseRequestLinesOrderedParams{RequestID: pr.ID, LineIds: ids})
	if err != nil {
		return pr, nil, err
	}
	bySKU := make(map[string]q.LockPurchaseRequestLinesOrderedRow)
	for _, l := range locked {
		if _, ambiguous := bySKU[l.SkuID]; ambiguous {
			bySKU[l.SkuID] = q.LockPurchaseRequestLinesOrderedRow{}
		} else {
			bySKU[l.SkuID] = l
		}
	}
	return pr, bySKU, nil
}

func computeCopilotDraft(ctx context.Context, tx *db.TenantTx, in CopilotDraftInput) (copilotDraft, error) {
	invalid := command.Problem("INVALID", 422)
	stale := command.Problem("PROPOSAL_STALE", 409)
	if uuid.Validate(in.WarehouseID) != nil || uuid.Validate(in.SupplierID) != nil || len(in.Lines) == 0 || len(in.Lines) > 20 {
		return copilotDraft{}, invalid
	}
	if in.BudgetCapVnd != nil && (*in.BudgetCapVnd < 1 || *in.BudgetCapVnd > MaxWeeklyBudgetVnd) {
		return copilotDraft{}, invalid
	}
	if in.ScopeSnapshotHash != nil && len(*in.ScopeSnapshotHash) != 64 {
		return copilotDraft{}, invalid
	}
	if in.InventoryRevision != nil && len(*in.InventoryRevision) != 64 {
		return copilotDraft{}, invalid
	}
	var liveInventoryRevision string
	if in.WeekStartVN != nil || in.BudgetCapVnd != nil || in.ScopeSnapshotHash != nil || in.InventoryRevision != nil {
		digestRows, derr := tx.Queries().GetWeeklyInventoryDigest(ctx, in.WarehouseID)
		if derr != nil {
			return copilotDraft{}, derr
		}
		liveInventoryRevision = InventoryRevisionDigest(digestRows)
		if in.InventoryRevision != nil && liveInventoryRevision != *in.InventoryRevision {
			return copilotDraft{}, stale
		}
	}
	pr, bySKU, err := linkedRequest(ctx, tx, in)
	if err != nil {
		return copilotDraft{}, err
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
	var supplierName string
	for _, line := range in.Lines {
		if uuid.Validate(line.SkuID) != nil || uuid.Validate(line.SkuRevisionID) != nil ||
			uuid.Validate(line.OfferRevisionID) != nil || line.QtyPacks <= 0 || line.QtyPacks > 100_000 || seen[line.OfferRevisionID] {
			return copilotDraft{}, invalid
		}
		seen[line.OfferRevisionID] = true
		var sourceLineID *string
		if in.RequestID != nil {
			source := bySKU[line.SkuID]
			if source.ID == "" || source.SkuRevisionID != line.SkuRevisionID || line.QtyPacks > source.RequestedPacks-source.AllocatedPacks {
				return copilotDraft{}, stale
			}
			sourceLineID = &source.ID
			delete(bySKU, line.SkuID)
		}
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
		supplierName = offer.SupplierName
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
			SourceRequestLineID: sourceLineID,
			SkuID:               line.SkuID, OfferID: &offer.OfferID, OfferRevisionID: &offer.RevisionID, QtyPacks: line.QtyPacks,
			UnitPriceVnd: price, TaxBps: offer.TaxBps, DiscountVnd: discount,
		})
		previews = append(previews, CopilotPreviewLine{
			SourceRequestLineID: sourceLineID,
			CopilotDraftLine:    line, SkuCode: offer.SkuCode, NetUnitPriceVnd: price, DiscountVnd: discount,
			LineTaxVnd: strconv.FormatInt(int64(tax), 10), LineTotalVnd: strconv.FormatInt(int64(total), 10),
		})
	}
	totals, err := computePOLinesAndTotals(ctx, tx, uuid.Nil.String(), in.SupplierID, in.WarehouseID, 1, int64(shipping), inputs)
	if err != nil {
		return copilotDraft{}, err
	}
	if in.BudgetCapVnd != nil && totals.total > *in.BudgetCapVnd {
		return copilotDraft{}, stale
	}
	preview := CopilotPreview{
		SourceRequestID: pr.ID, SourceRequestVersion: pr.Version,
		SupplierName: supplierName, WarehouseName: warehouse.Name,
		SupplierID: in.SupplierID, WarehouseID: in.WarehouseID, Lines: previews,
		SubtotalVnd: strconv.FormatInt(totals.subtotal, 10), DiscountVnd: strconv.FormatInt(totals.discount, 10),
		NetTotalVnd: strconv.FormatInt(totals.net, 10), TaxVnd: strconv.FormatInt(totals.tax, 10),
		ShippingVnd: strconv.FormatInt(totals.shipping, 10), TotalVnd: strconv.FormatInt(totals.total, 10),
		Currency: "VND", StatusAfterConfirmation: "DRAFT",
	}
	if in.WeekStartVN != nil {
		preview.WeekStartVN = *in.WeekStartVN
	}
	if in.BudgetCapVnd != nil {
		preview.BudgetCapVnd = strconv.FormatInt(*in.BudgetCapVnd, 10)
	}
	if in.ScopeSnapshotHash != nil {
		preview.ScopeSnapshotHash = *in.ScopeSnapshotHash
	}
	if liveInventoryRevision != "" {
		preview.InventoryRevision = liveInventoryRevision
	}
	wire, err := json.Marshal(preview)
	if err != nil {
		return copilotDraft{}, err
	}
	digest := sha256.Sum256(wire)
	return copilotDraft{preview: preview, input: inputs, totals: totals, ship: int64(shipping), hash: hex.EncodeToString(digest[:])}, nil
}
