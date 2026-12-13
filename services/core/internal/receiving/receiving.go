package receiving

import (
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type GoodsReceiptLineInput struct {
	PoLineID       string  `json:"poLineId"`
	ReceivedPacks  int32   `json:"receivedPacks"`
	LotNumber      string  `json:"lotNumber"`
	ExpiryDate     string  `json:"expiryDate"`
	Disposition    string  `json:"disposition"`
	InspectionNote *string `json:"inspectionNote"`
}

type CreateGoodsReceiptInput struct {
	PurchaseOrderID string                  `json:"purchaseOrderId"`
	WarehouseID     string                  `json:"warehouseId"`
	DeliveryNoteRef *string                 `json:"deliveryNoteRef"`
	Notes           *string                 `json:"notes"`
	Lines           []GoodsReceiptLineInput `json:"lines"`
}

type PostGoodsReceiptInput struct {
	Reason *string `json:"reason"`
}

type GoodsReceiptLineView struct {
	ID                    string  `json:"id"`
	ReceiptID             string  `json:"receiptId"`
	PoLineID              string  `json:"poLineId"`
	LineNo                int32   `json:"lineNo"`
	SkuID                 string  `json:"skuId"`
	SkuRevisionID         string  `json:"skuRevisionId"`
	SkuCode               string  `json:"skuCode"`
	SkuName               string  `json:"skuName"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	ReceivedPacks         int32   `json:"receivedPacks"`
	BaseUnits             int64   `json:"baseUnits"`
	LotID                 *string `json:"lotId"`
	LotNumber             string  `json:"lotNumber"`
	ExpiryDate            string  `json:"expiryDate"`
	Disposition           string  `json:"disposition"`
	InspectionNote        *string `json:"inspectionNote"`
}

type GoodsReceiptView struct {
	ID                   string  `json:"id"`
	ReceiptNo            string  `json:"receiptNo"`
	Version              int64   `json:"version"`
	PurchaseOrderID      string  `json:"purchaseOrderId"`
	PoNo                 string  `json:"poNo"`
	SupplierID           string  `json:"supplierId"`
	WarehouseID          string  `json:"warehouseId"`
	WarehouseName        string  `json:"warehouseName"`
	Status               string  `json:"status"`
	DeliveryNoteRef      *string `json:"deliveryNoteRef"`
	Notes                *string `json:"notes"`
	TotalReceivedPacks   int32   `json:"totalReceivedPacks"`
	AcceptedBaseUnits    int64   `json:"acceptedBaseUnits"`
	QuarantinedBaseUnits int64   `json:"quarantinedBaseUnits"`
	RejectedBaseUnits    int64   `json:"rejectedBaseUnits"`
	CreatedBy            string  `json:"createdBy"`
	PostedBy             *string `json:"postedBy"`
	PostedAt             *string `json:"postedAt"`
	CreatedAt            string  `json:"createdAt"`
	UpdatedAt            string  `json:"updatedAt"`
}

type GoodsReceiptDetailView struct {
	Receipt  GoodsReceiptView       `json:"receipt"`
	Lines    []GoodsReceiptLineView `json:"lines"`
	PoStatus string                 `json:"poStatus"`
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "listGoodsReceipts":
		res, err := listGoodsReceipts(ctx, tx, req)
		return res, nil, err
	case "createGoodsReceipt":
		res, err := createGoodsReceipt(ctx, tx, req)
		return res, nil, err
	case "getGoodsReceipt":
		res, err := getGoodsReceipt(ctx, tx, req)
		return res, nil, err
	case "postGoodsReceipt":
		return postGoodsReceipt(ctx, tx, req, traceparent)
	case "cancelGoodsReceipt":
		res, err := cancelGoodsReceipt(ctx, tx, req)
		return res, nil, err
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func listGoodsReceipts(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	poFilter := strings.TrimSpace(req.Filters.Get("purchaseOrderId"))
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if (poFilter != "" && uuid.Validate(poFilter) != nil) || (whFilter != "" && uuid.Validate(whFilter) != nil) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if statusFilter != "" && statusFilter != "DRAFT" && statusFilter != "POSTED" && statusFilter != "CANCELLED" {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListGoodsReceipts(ctx, q.ListGoodsReceiptsParams{
		PoIDFilter:        poFilter,
		WarehouseIDFilter: whFilter,
		StatusFilter:      statusFilter,
		AfterID:           after,
		PageSize:          limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(receiptViewFromList(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func createGoodsReceipt(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CreateGoodsReceiptInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	if uuid.Validate(in.PurchaseOrderID) != nil || uuid.Validate(in.WarehouseID) != nil || len(in.Lines) == 0 || len(in.Lines) > 200 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, in.PurchaseOrderID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Status != "DISPATCHED" && po.Status != "PARTIALLY_RECEIVED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	wh, err := tx.Queries().GetWarehouseByID(ctx, in.WarehouseID)
	if err != nil || !wh.Active || wh.ID != po.WarehouseID {
		return command.Result{}, command.Problem("INVALID", 422)
	}

	poLines, err := tx.Queries().ListPOLinesByRevision(ctx, po.CurrentRevisionID)
	if err != nil {
		return command.Result{}, err
	}
	poLineByID := map[string]q.ListPOLinesByRevisionRow{}
	for _, pl := range poLines {
		poLineByID[pl.ID] = pl
	}

	receiptID := uuid.NewString()
	receiptNo := fmt.Sprintf("GR-%s", strings.ToUpper(strings.ReplaceAll(uuid.NewString(), "-", ""))[:10])
	if _, err := tx.Queries().InsertGoodsReceipt(ctx, q.InsertGoodsReceiptParams{
		ID:              receiptID,
		TenantID:        tx.ID(),
		ReceiptNo:       receiptNo,
		PurchaseOrderID: po.ID,
		SupplierID:      po.SupplierID,
		WarehouseID:     wh.ID,
		DeliveryNoteRef: toPGText(in.DeliveryNoteRef),
		Notes:           toPGText(in.Notes),
		CreatedBy:       req.Actor,
	}); err != nil {
		return command.Result{}, err
	}

	for idx, ln := range in.Lines {
		ln.LotNumber = strings.TrimSpace(ln.LotNumber)
		if uuid.Validate(ln.PoLineID) != nil || ln.ReceivedPacks < 1 || ln.ReceivedPacks > 1_000_000 || ln.LotNumber == "" || utf8.RuneCountInString(ln.LotNumber) > 80 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		if ln.Disposition != "ACCEPTED" && ln.Disposition != "QUARANTINE" && ln.Disposition != "REJECTED_AT_DOCK" {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		exp, derr := time.Parse(time.DateOnly, strings.TrimSpace(ln.ExpiryDate))
		if derr != nil || exp.Year() < 1970 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		pl, ok := poLineByID[ln.PoLineID]
		if !ok {
			return command.Result{}, command.Problem("NOT_FOUND", 404)
		}
		baseUnits := int64(ln.ReceivedPacks) * pl.BaseUnitsPerOrderPack
		if _, lerr := tx.Queries().InsertReceiptLine(ctx, q.InsertReceiptLineParams{
			TenantID:              tx.ID(),
			ReceiptID:             receiptID,
			PoLineID:              pl.ID,
			LineNo:                int32(idx + 1),
			SkuID:                 pl.SkuID,
			SkuRevisionID:         pl.SkuRevisionID,
			OrderUnit:             pl.OrderUnit,
			BaseUnitsPerOrderPack: pl.BaseUnitsPerOrderPack,
			ReceivedPacks:         ln.ReceivedPacks,
			BaseUnits:             baseUnits,
			LotNumber:             ln.LotNumber,
			ExpiryDate:            pgtype.Date{Time: exp, Valid: true},
			Disposition:           ln.Disposition,
			InspectionNote:        toPGText(ln.InspectionNote),
		}); lerr != nil {
			return command.Result{}, lerr
		}
	}

	return loadReceiptDetail(ctx, tx, receiptID)
}

func getGoodsReceipt(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	return loadReceiptDetail(ctx, tx, req.ID)
}

func cancelGoodsReceipt(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in struct {
		Reason string `json:"reason"`
	}
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	receipt, err := tx.Queries().LockGoodsReceipt(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if receipt.Version != req.Version {
		return command.Result{}, command.Stale(receipt.Version)
	}
	if receipt.Status != "DRAFT" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if err := tx.Queries().CancelGoodsReceipt(ctx, receipt.ID); err != nil {
		return command.Result{}, err
	}
	return loadReceiptDetail(ctx, tx, receipt.ID)
}

func postGoodsReceipt(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in PostGoodsReceiptInput
	if len(req.Body) > 0 {
		if err := command.Decode(req.Body, &in); err != nil {
			return command.Result{}, nil, err
		}
	}
	gr, err := tx.Queries().LockGoodsReceipt(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if gr.Version != req.Version {
		return command.Result{}, nil, command.Stale(gr.Version)
	}
	if gr.Status != "DRAFT" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}

	// The parent lock serializes posting against its immutable revision lines.
	po, err := tx.Queries().LockPurchaseOrder(ctx, gr.PurchaseOrderID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if po.Status != "DISPATCHED" && po.Status != "PARTIALLY_RECEIVED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	if gr.WarehouseID != po.WarehouseID {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	poLines, err := tx.Queries().ListPOLinesOrdered(ctx, po.CurrentRevisionID)
	if err != nil {
		return command.Result{}, nil, err
	}
	poLineByID := map[string]q.ListPOLinesOrderedRow{}
	poLineIDs := make([]string, 0, len(poLines))
	for _, pl := range poLines {
		poLineByID[pl.ID] = pl
		poLineIDs = append(poLineIDs, pl.ID)
	}

	postedRows, err := tx.Queries().SumPostedReceiptPacksByPOLines(ctx, poLineIDs)
	if err != nil {
		return command.Result{}, nil, err
	}
	postedByPOLine := map[string]int64{}
	for _, pr := range postedRows {
		postedByPOLine[pr.PoLineID] = pr.PostedPacks
	}

	rLines, err := tx.Queries().ListReceiptLinesByReceipt(ctx, gr.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if len(rLines) == 0 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}

	// Verify no over-receipt across all lines of this receipt (AT-22).
	addByPOLine := map[string]int64{}
	for _, rl := range rLines {
		if _, ok := poLineByID[rl.PoLineID]; !ok {
			return command.Result{}, nil, command.Problem("CONFLICT", 409)
		}
		if rl.Disposition != "REJECTED_AT_DOCK" {
			addByPOLine[rl.PoLineID] += int64(rl.ReceivedPacks)
		}
	}
	for plID, addQty := range addByPOLine {
		pl := poLineByID[plID]
		if postedByPOLine[plID]+addQty > int64(pl.QtyPacks) {
			return command.Result{}, nil, command.Problem("OVER_RECEIPT", 409)
		}
	}

	today := time.Now().UTC().Truncate(24 * time.Hour)
	var totalPacks int32
	var acceptedUnits, quarantinedUnits, rejectedUnits int64
	reasonText := toPGText(in.Reason)
	if !reasonText.Valid {
		reasonText = pgtype.Text{String: "Goods receipt posted " + gr.ReceiptNo, Valid: true}
	}

	slices.SortFunc(rLines, func(a, b q.ListReceiptLinesByReceiptRow) int {
		return cmp.Or(cmp.Compare(a.SkuID, b.SkuID), cmp.Compare(a.LotNumber, b.LotNumber), a.ExpiryDate.Time.Compare(b.ExpiryDate.Time))
	})
	for _, rl := range rLines {
		totalPacks += rl.ReceivedPacks
		if rl.Disposition == "REJECTED_AT_DOCK" {
			rejectedUnits += rl.BaseUnits
			continue
		}
		lotDisp := "AVAILABLE"
		moveType := "RECEIPT_ACCEPTED"
		if rl.Disposition == "QUARANTINE" {
			lotDisp = "QUARANTINE"
			moveType = "RECEIPT_QUARANTINE"
			quarantinedUnits += rl.BaseUnits
		} else {
			acceptedUnits += rl.BaseUnits
		}
		if rl.ExpiryDate.Valid && !rl.ExpiryDate.Time.UTC().Truncate(24*time.Hour).After(today) {
			lotDisp = "EXPIRED"
		}

		lot, lerr := tx.Queries().UpsertInventoryLot(ctx, q.UpsertInventoryLotParams{
			TenantID:        tx.ID(),
			WarehouseID:     gr.WarehouseID,
			SkuID:           rl.SkuID,
			LotNumber:       rl.LotNumber,
			ExpiryDate:      rl.ExpiryDate,
			Disposition:     lotDisp,
			SourceReceiptID: pgUUIDFromStr(gr.ID),
		})
		if lerr != nil {
			if errors.Is(lerr, pgx.ErrNoRows) {
				return command.Result{}, nil, command.Problem("CONFLICT", 409)
			}
			return command.Result{}, nil, lerr
		}
		if err := tx.Queries().SetReceiptLineLotID(ctx, q.SetReceiptLineLotIDParams{
			LotID: pgUUIDFromStr(lot.ID),
			ID:    rl.ID,
		}); err != nil {
			return command.Result{}, nil, err
		}
		bal, berr := tx.Queries().UpsertStockBalanceDelta(ctx, q.UpsertStockBalanceDeltaParams{
			TenantID:          tx.ID(),
			WarehouseID:       gr.WarehouseID,
			LotID:             lot.ID,
			SkuID:             rl.SkuID,
			PhysicalBaseUnits: rl.BaseUnits,
		})
		if berr != nil {
			return command.Result{}, nil, berr
		}
		if _, merr := tx.Queries().InsertStockMovement(ctx, q.InsertStockMovementParams{
			TenantID:              tx.ID(),
			WarehouseID:           gr.WarehouseID,
			LotID:                 lot.ID,
			SkuID:                 rl.SkuID,
			MovementType:          moveType,
			DeltaBaseUnits:        rl.BaseUnits,
			BalanceAfterBaseUnits: bal.PhysicalBaseUnits,
			SourceType:            "GOODS_RECEIPT",
			SourceID:              gr.ID,
			Reason:                reasonText,
			ActorID:               req.Actor,
		}); merr != nil {
			return command.Result{}, nil, merr
		}
	}

	updGR, err := tx.Queries().MarkGoodsReceiptPosted(ctx, q.MarkGoodsReceiptPostedParams{
		TotalReceivedPacks:   totalPacks,
		AcceptedBaseUnits:    acceptedUnits,
		QuarantinedBaseUnits: quarantinedUnits,
		RejectedBaseUnits:    rejectedUnits,
		PostedBy:             pgUUIDFromStr(req.Actor),
		ID:                   gr.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	allReceived := true
	for _, pl := range poLines {
		if postedByPOLine[pl.ID]+addByPOLine[pl.ID] < int64(pl.QtyPacks) {
			allReceived = false
			break
		}
	}
	nextPOStatus := "PARTIALLY_RECEIVED"
	if allReceived {
		nextPOStatus = "RECEIVED"
	} else if acceptedUnits == 0 && quarantinedUnits == 0 {
		nextPOStatus = po.Status
	}
	if err := tx.Queries().UpdatePurchaseOrderReceiptStatus(ctx, q.UpdatePurchaseOrderReceiptStatusParams{
		Status: nextPOStatus,
		ID:     po.ID,
	}); err != nil {
		return command.Result{}, nil, err
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "goods_receipt.posted.v1", "GOODS_RECEIPT", gr.ID, updGR.Version, nil, nil, tp, map[string]any{
		"receipt_id":             gr.ID,
		"receipt_no":             gr.ReceiptNo,
		"purchase_order_id":      po.ID,
		"warehouse_id":           gr.WarehouseID,
		"po_status":              nextPOStatus,
		"accepted_base_units":    acceptedUnits,
		"quarantined_base_units": quarantinedUnits,
		"rejected_base_units":    rejectedUnits,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := loadReceiptDetail(ctx, tx, gr.ID)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func loadReceiptDetail(ctx context.Context, tx *db.TenantTx, receiptID string) (command.Result, error) {
	gr, err := tx.Queries().GetGoodsReceiptByID(ctx, receiptID)
	if err != nil {
		return command.Result{}, err
	}
	lRows, err := tx.Queries().ListReceiptLinesByReceipt(ctx, receiptID)
	if err != nil {
		return command.Result{}, err
	}
	lines := make([]GoodsReceiptLineView, 0, len(lRows))
	for _, l := range lRows {
		lines = append(lines, GoodsReceiptLineView{
			ID:                    l.ID,
			ReceiptID:             l.ReceiptID,
			PoLineID:              l.PoLineID,
			LineNo:                l.LineNo,
			SkuID:                 l.SkuID,
			SkuRevisionID:         l.SkuRevisionID,
			SkuCode:               l.SkuCode,
			SkuName:               l.SkuName,
			OrderUnit:             l.OrderUnit,
			BaseUnitsPerOrderPack: l.BaseUnitsPerOrderPack,
			ReceivedPacks:         l.ReceivedPacks,
			BaseUnits:             l.BaseUnits,
			LotID:                 uuidPtr(l.LotID),
			LotNumber:             l.LotNumber,
			ExpiryDate:            dateStr(l.ExpiryDate),
			Disposition:           l.Disposition,
			InspectionNote:        textPtr(l.InspectionNote),
		})
	}
	return command.Item(gr.ID, gr.Version, GoodsReceiptDetailView{
		Receipt:  receiptViewFromGet(gr),
		Lines:    lines,
		PoStatus: gr.PoStatus,
	})
}

func receiptViewFromGet(r q.GetGoodsReceiptByIDRow) GoodsReceiptView {
	return buildReceiptView(r.ID, r.ReceiptNo, r.Version, r.PurchaseOrderID, r.PoNo, r.SupplierID, r.WarehouseID, r.WarehouseName, r.Status, r.DeliveryNoteRef, r.Notes, r.TotalReceivedPacks, r.AcceptedBaseUnits, r.QuarantinedBaseUnits, r.RejectedBaseUnits, r.CreatedBy, r.PostedBy, r.PostedAt, r.CreatedAt, r.UpdatedAt)
}

func receiptViewFromList(r q.ListGoodsReceiptsRow) GoodsReceiptView {
	return buildReceiptView(r.ID, r.ReceiptNo, r.Version, r.PurchaseOrderID, r.PoNo, r.SupplierID, r.WarehouseID, r.WarehouseName, r.Status, r.DeliveryNoteRef, r.Notes, r.TotalReceivedPacks, r.AcceptedBaseUnits, r.QuarantinedBaseUnits, r.RejectedBaseUnits, r.CreatedBy, r.PostedBy, r.PostedAt, r.CreatedAt, r.UpdatedAt)
}

func buildReceiptView(id, no string, ver int64, poID, poNo, supID, whID, whName, status string, dn, notes pgtype.Text, packs int32, acc, quar, rej int64, createdBy string, postedBy pgtype.UUID, postedAt, createdAt, updatedAt pgtype.Timestamptz) GoodsReceiptView {
	return GoodsReceiptView{
		ID:                   id,
		ReceiptNo:            no,
		Version:              ver,
		PurchaseOrderID:      poID,
		PoNo:                 poNo,
		SupplierID:           supID,
		WarehouseID:          whID,
		WarehouseName:        whName,
		Status:               status,
		DeliveryNoteRef:      textPtr(dn),
		Notes:                textPtr(notes),
		TotalReceivedPacks:   packs,
		AcceptedBaseUnits:    acc,
		QuarantinedBaseUnits: quar,
		RejectedBaseUnits:    rej,
		CreatedBy:            createdBy,
		PostedBy:             uuidPtr(postedBy),
		PostedAt:             tsPtr(postedAt),
		CreatedAt:            tsStr(createdAt),
		UpdatedAt:            tsStr(updatedAt),
	}
}

func toPGText(s *string) pgtype.Text {
	if s == nil || strings.TrimSpace(*s) == "" {
		return pgtype.Text{}
	}
	return pgtype.Text{String: strings.TrimSpace(*s), Valid: true}
}

func textPtr(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	s := t.String
	return &s
}

func uuidPtr(u pgtype.UUID) *string {
	if !u.Valid {
		return nil
	}
	s := uuid.UUID(u.Bytes).String()
	return &s
}

func pgUUIDFromStr(s string) pgtype.UUID {
	u, err := uuid.Parse(s)
	if err != nil {
		return pgtype.UUID{}
	}
	return pgtype.UUID{Bytes: u, Valid: true}
}

func dateStr(d pgtype.Date) string {
	if !d.Valid {
		return ""
	}
	return d.Time.UTC().Format(time.DateOnly)
}

func tsPtr(t pgtype.Timestamptz) *string {
	if !t.Valid {
		return nil
	}
	s := t.Time.UTC().Format(time.RFC3339)
	return &s
}

func tsStr(t pgtype.Timestamptz) string {
	if !t.Valid {
		return ""
	}
	return t.Time.UTC().Format(time.RFC3339)
}
