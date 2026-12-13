package inventory

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strconv"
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

type StockBalanceView struct {
	WarehouseID          string  `json:"warehouseId"`
	WarehouseName        string  `json:"warehouseName"`
	SkuID                string  `json:"skuId"`
	SkuCode              string  `json:"skuCode"`
	SkuName              string  `json:"skuName"`
	BaseUnit             string  `json:"baseUnit"`
	PhysicalBaseUnits    int64   `json:"physicalBaseUnits"`
	AvailableBaseUnits   int64   `json:"availableBaseUnits"`
	QuarantinedBaseUnits int64   `json:"quarantinedBaseUnits"`
	ExpiredBaseUnits     int64   `json:"expiredBaseUnits"`
	DamagedBaseUnits     int64   `json:"damagedBaseUnits"`
	LotCount             int64   `json:"lotCount"`
	EarliestExpiryDate   *string `json:"earliestExpiryDate"`
}

type LotView struct {
	ID                 string  `json:"id"`
	Version            int64   `json:"version"`
	WarehouseID        string  `json:"warehouseId"`
	WarehouseName      string  `json:"warehouseName"`
	SkuID              string  `json:"skuId"`
	SkuCode            string  `json:"skuCode"`
	SkuName            string  `json:"skuName"`
	LotNumber          string  `json:"lotNumber"`
	ExpiryDate         string  `json:"expiryDate"`
	Disposition        string  `json:"disposition"`
	PhysicalBaseUnits  int64   `json:"physicalBaseUnits"`
	AvailableBaseUnits int64   `json:"availableBaseUnits"`
	IsExpired          bool    `json:"isExpired"`
	SourceReceiptID    *string `json:"sourceReceiptId"`
	CreatedAt          string  `json:"createdAt"`
	UpdatedAt          string  `json:"updatedAt"`
}

type StockMovementView struct {
	ID                    string  `json:"id"`
	WarehouseID           string  `json:"warehouseId"`
	LotID                 string  `json:"lotId"`
	SkuID                 string  `json:"skuId"`
	MovementType          string  `json:"movementType"`
	DeltaBaseUnits        int64   `json:"deltaBaseUnits"`
	BalanceAfterBaseUnits int64   `json:"balanceAfterBaseUnits"`
	SourceType            string  `json:"sourceType"`
	SourceID              string  `json:"sourceId"`
	Reason                *string `json:"reason"`
	ActorID               string  `json:"actorId"`
	CreatedAt             string  `json:"createdAt"`
}

type UpdateLotDispositionInput struct {
	Disposition string `json:"disposition"`
	Reason      string `json:"reason"`
}

type CreateAdjustmentInput struct {
	WarehouseID    string `json:"warehouseId"`
	LotID          string `json:"lotId"`
	AdjustmentType string `json:"adjustmentType"`
	DeltaBaseUnits int64  `json:"deltaBaseUnits"`
	Reason         string `json:"reason"`
}

type AdjustmentView struct {
	ID             string  `json:"id"`
	Version        int64   `json:"version"`
	WarehouseID    string  `json:"warehouseId"`
	LotID          string  `json:"lotId"`
	SkuID          string  `json:"skuId"`
	LotNumber      string  `json:"lotNumber"`
	AdjustmentType string  `json:"adjustmentType"`
	DeltaBaseUnits int64   `json:"deltaBaseUnits"`
	Status         string  `json:"status"`
	Reason         string  `json:"reason"`
	RequestedBy    string  `json:"requestedBy"`
	DecidedBy      *string `json:"decidedBy"`
	DecisionReason *string `json:"decisionReason"`
	DecidedAt      *string `json:"decidedAt"`
	CreatedAt      string  `json:"createdAt"`
	UpdatedAt      string  `json:"updatedAt"`
}

type CreateReturnInput struct {
	PurchaseOrderID string `json:"purchaseOrderId"`
	ReceiptID       string `json:"receiptId"`
	WarehouseID     string `json:"warehouseId"`
	LotID           string `json:"lotId"`
	ReturnBaseUnits int64  `json:"returnBaseUnits"`
	Reason          string `json:"reason"`
}

type ReturnView struct {
	ID              string  `json:"id"`
	Version         int64   `json:"version"`
	ReturnNo        string  `json:"returnNo"`
	PurchaseOrderID string  `json:"purchaseOrderId"`
	ReceiptID       string  `json:"receiptId"`
	WarehouseID     string  `json:"warehouseId"`
	LotID           string  `json:"lotId"`
	SkuID           string  `json:"skuId"`
	ReturnBaseUnits int64   `json:"returnBaseUnits"`
	Status          string  `json:"status"`
	Reason          string  `json:"reason"`
	RequestedBy     string  `json:"requestedBy"`
	DecidedBy       *string `json:"decidedBy"`
	DecisionReason  *string `json:"decisionReason"`
	DecidedAt       *string `json:"decidedAt"`
	CreatedAt       string  `json:"createdAt"`
	UpdatedAt       string  `json:"updatedAt"`
}

type ReasonInput struct {
	Reason string `json:"reason"`
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "listInventoryStock":
		res, err := listStock(ctx, tx, req)
		return res, nil, err
	case "listInventoryLots":
		res, err := listLots(ctx, tx, req)
		return res, nil, err
	case "listStockMovements":
		res, err := listMovements(ctx, tx, req)
		return res, nil, err
	case "updateLotDisposition":
		res, err := updateLotDisposition(ctx, tx, req)
		return res, nil, err
	case "listInventoryAdjustments":
		res, err := listAdjustments(ctx, tx, req)
		return res, nil, err
	case "createInventoryAdjustment":
		res, err := createAdjustment(ctx, tx, req)
		return res, nil, err
	case "approveInventoryAdjustment":
		return approveAdjustment(ctx, tx, req, traceparent)
	case "rejectInventoryAdjustment":
		res, err := rejectAdjustment(ctx, tx, req)
		return res, nil, err
	case "listInventoryReturns":
		res, err := listReturns(ctx, tx, req)
		return res, nil, err
	case "createInventoryReturn":
		res, err := createReturn(ctx, tx, req)
		return res, nil, err
	case "approveInventoryReturn":
		res, err := approveReturn(ctx, tx, req)
		return res, nil, err
	case "rejectInventoryReturn":
		res, err := rejectReturn(ctx, tx, req)
		return res, nil, err
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func listStock(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	skuFilter := strings.TrimSpace(req.Filters.Get("skuId"))
	if (whFilter != "" && uuid.Validate(whFilter) != nil) || (skuFilter != "" && uuid.Validate(skuFilter) != nil) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListInventoryStock(ctx, q.ListInventoryStockParams{
		WarehouseIDFilter: whFilter,
		SkuIDFilter:       skuFilter,
		QueryText:         strings.TrimSpace(req.Filters.Get("q")),
		PageSize:          limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(StockBalanceView{
			WarehouseID:          r.WarehouseID,
			WarehouseName:        r.WarehouseName,
			SkuID:                r.SkuID,
			SkuCode:              r.SkuCode,
			SkuName:              r.SkuName,
			BaseUnit:             r.BaseUnit,
			PhysicalBaseUnits:    r.PhysicalBaseUnits,
			AvailableBaseUnits:   r.AvailableBaseUnits,
			QuarantinedBaseUnits: r.QuarantinedBaseUnits,
			ExpiredBaseUnits:     r.ExpiredBaseUnits,
			DamagedBaseUnits:     r.DamagedBaseUnits,
			LotCount:             r.LotCount,
			EarliestExpiryDate:   datePtr(r.EarliestExpiryDate),
		})
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func listLots(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	skuFilter := strings.TrimSpace(req.Filters.Get("skuId"))
	dispFilter := strings.TrimSpace(req.Filters.Get("disposition"))
	if (whFilter != "" && uuid.Validate(whFilter) != nil) || (skuFilter != "" && uuid.Validate(skuFilter) != nil) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if dispFilter != "" && dispFilter != "AVAILABLE" && dispFilter != "QUARANTINE" && dispFilter != "DAMAGED" && dispFilter != "EXPIRED" {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	nearDays := int32(0)
	if raw := strings.TrimSpace(req.Filters.Get("nearExpiryDays")); raw != "" {
		n, perr := strconv.Atoi(raw)
		if perr != nil || n < 1 || n > 3650 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		nearDays = int32(n)
	}
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListInventoryLots(ctx, q.ListInventoryLotsParams{
		WarehouseIDFilter: whFilter,
		SkuIDFilter:       skuFilter,
		DispositionFilter: dispFilter,
		NearExpiryDays:    nearDays,
		AfterID:           after,
		PageSize:          limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(lotViewFromList(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func listMovements(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	skuFilter := strings.TrimSpace(req.Filters.Get("skuId"))
	lotFilter := strings.TrimSpace(req.Filters.Get("lotId"))
	for _, id := range []string{whFilter, skuFilter, lotFilter} {
		if id != "" && uuid.Validate(id) != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
	}
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListStockMovements(ctx, q.ListStockMovementsParams{
		WarehouseIDFilter: whFilter,
		SkuIDFilter:       skuFilter,
		LotIDFilter:       lotFilter,
		AfterID:           after,
		PageSize:          limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(StockMovementView{
			ID:                    r.ID,
			WarehouseID:           r.WarehouseID,
			LotID:                 r.LotID,
			SkuID:                 r.SkuID,
			MovementType:          r.MovementType,
			DeltaBaseUnits:        r.DeltaBaseUnits,
			BalanceAfterBaseUnits: r.BalanceAfterBaseUnits,
			SourceType:            r.SourceType,
			SourceID:              r.SourceID,
			Reason:                textPtr(r.Reason),
			ActorID:               r.ActorID,
			CreatedAt:             tsStr(r.CreatedAt),
		})
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func updateLotDisposition(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in UpdateLotDispositionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if in.Disposition != "AVAILABLE" && in.Disposition != "QUARANTINE" && in.Disposition != "DAMAGED" {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	lot, err := tx.Queries().LockInventoryLot(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if lot.Version != req.Version {
		return command.Result{}, command.Stale(lot.Version)
	}
	// AT-23: Expired lots can NEVER be released to AVAILABLE.
	if in.Disposition == "AVAILABLE" && (lot.IsExpired || lot.Disposition == "EXPIRED") {
		return command.Result{}, command.Problem("LOT_EXPIRED", 422)
	}
	bal, err := tx.Queries().LockStockBalanceByLot(ctx, q.LockStockBalanceByLotParams{
		WarehouseID: lot.WarehouseID,
		LotID:       lot.ID,
	})
	physUnits := int64(0)
	if err == nil {
		physUnits = bal.PhysicalBaseUnits
	} else if !errors.Is(err, pgx.ErrNoRows) {
		return command.Result{}, err
	}
	if _, err := tx.Queries().UpdateInventoryLotDisposition(ctx, q.UpdateInventoryLotDispositionParams{
		Disposition: in.Disposition,
		ID:          lot.ID,
	}); err != nil {
		return command.Result{}, err
	}
	moveType := "LOT_DISPOSITION_CHANGE"
	if lot.Disposition == "QUARANTINE" && in.Disposition == "AVAILABLE" {
		moveType = "QUARANTINE_RELEASE"
	}
	if _, err := tx.Queries().InsertStockMovement(ctx, q.InsertStockMovementParams{
		TenantID:              tx.ID(),
		WarehouseID:           lot.WarehouseID,
		LotID:                 lot.ID,
		SkuID:                 lot.SkuID,
		MovementType:          moveType,
		DeltaBaseUnits:        0,
		BalanceAfterBaseUnits: physUnits,
		SourceType:            "LOT_DISPOSITION",
		SourceID:              lot.ID,
		Reason:                pgtype.Text{String: in.Reason, Valid: true},
		ActorID:               req.Actor,
	}); err != nil {
		return command.Result{}, err
	}
	updated, err := tx.Queries().GetInventoryLotByID(ctx, lot.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, lotViewFromGet(updated))
}

func listAdjustments(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if whFilter != "" && uuid.Validate(whFilter) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if statusFilter != "" && statusFilter != "PENDING" && statusFilter != "APPROVED" && statusFilter != "REJECTED" {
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
	rows, err := tx.Queries().ListInventoryAdjustments(ctx, q.ListInventoryAdjustmentsParams{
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
		b, merr := json.Marshal(adjViewFromList(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func createAdjustment(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CreateAdjustmentInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if uuid.Validate(in.WarehouseID) != nil || uuid.Validate(in.LotID) != nil || in.DeltaBaseUnits == 0 || in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	switch in.AdjustmentType {
	case "COUNT_GAIN":
		if in.DeltaBaseUnits <= 0 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
	case "COUNT_LOSS", "DAMAGE":
		if in.DeltaBaseUnits >= 0 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
	case "CORRECTION":
	default:
		return command.Result{}, command.Problem("INVALID", 422)
	}
	lot, err := tx.Queries().LockInventoryLot(ctx, in.LotID)
	if err != nil {
		return command.Result{}, err
	}
	if lot.WarehouseID != in.WarehouseID {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	adjID := uuid.NewString()
	if _, err := tx.Queries().InsertInventoryAdjustment(ctx, q.InsertInventoryAdjustmentParams{
		ID:             adjID,
		TenantID:       tx.ID(),
		WarehouseID:    lot.WarehouseID,
		LotID:          lot.ID,
		SkuID:          lot.SkuID,
		AdjustmentType: in.AdjustmentType,
		DeltaBaseUnits: in.DeltaBaseUnits,
		Reason:         in.Reason,
		RequestedBy:    req.Actor,
	}); err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().GetInventoryAdjustmentByID(ctx, adjID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, adjViewFromGet(row))
}

func approveAdjustment(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in ReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	adj, err := tx.Queries().LockInventoryAdjustment(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if adj.Version != req.Version {
		return command.Result{}, nil, command.Stale(adj.Version)
	}
	if adj.Status != "PENDING" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	// AT-24: SoD — requester cannot approve own adjustment.
	if req.Actor == adj.RequestedBy {
		return command.Result{}, nil, command.Problem("SELF_APPROVAL_DENIED", 403)
	}
	bal, err := tx.Queries().LockStockBalanceByLot(ctx, q.LockStockBalanceByLotParams{
		WarehouseID: adj.WarehouseID,
		LotID:       adj.LotID,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return command.Result{}, nil, command.Problem("NEGATIVE_STOCK_BLOCKED", 409)
		}
		return command.Result{}, nil, err
	}
	nextBal := bal.PhysicalBaseUnits + adj.DeltaBaseUnits
	if nextBal < 0 {
		return command.Result{}, nil, command.Problem("NEGATIVE_STOCK_BLOCKED", 409)
	}
	if _, err := tx.Queries().UpdateStockBalancePhysical(ctx, q.UpdateStockBalancePhysicalParams{
		PhysicalBaseUnits: nextBal,
		ID:                bal.ID,
	}); err != nil {
		return command.Result{}, nil, err
	}
	moveType := "ADJUSTMENT_GAIN"
	if adj.DeltaBaseUnits < 0 {
		moveType = "ADJUSTMENT_LOSS"
	}
	if _, err := tx.Queries().InsertStockMovement(ctx, q.InsertStockMovementParams{
		TenantID:              tx.ID(),
		WarehouseID:           adj.WarehouseID,
		LotID:                 adj.LotID,
		SkuID:                 adj.SkuID,
		MovementType:          moveType,
		DeltaBaseUnits:        adj.DeltaBaseUnits,
		BalanceAfterBaseUnits: nextBal,
		SourceType:            "INVENTORY_ADJUSTMENT",
		SourceID:              adj.ID,
		Reason:                pgtype.Text{String: in.Reason, Valid: true},
		ActorID:               req.Actor,
	}); err != nil {
		return command.Result{}, nil, err
	}
	upd, err := tx.Queries().DecideInventoryAdjustment(ctx, q.DecideInventoryAdjustmentParams{
		Status:         "APPROVED",
		DecidedBy:      pgUUIDFromStr(req.Actor),
		DecisionReason: pgtype.Text{String: in.Reason, Valid: true},
		ID:             adj.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "inventory.adjustment_approved.v1", "INVENTORY_ADJUSTMENT", adj.ID, upd.Version, nil, nil, tp, map[string]any{
		"adjustment_id":    adj.ID,
		"warehouse_id":     adj.WarehouseID,
		"lot_id":           adj.LotID,
		"sku_id":           adj.SkuID,
		"adjustment_type":  adj.AdjustmentType,
		"delta_base_units": adj.DeltaBaseUnits,
		"approver_id":      req.Actor,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	row, err := tx.Queries().GetInventoryAdjustmentByID(ctx, adj.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := command.Item(row.ID, row.Version, adjViewFromGet(row))
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func rejectAdjustment(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	adj, err := tx.Queries().LockInventoryAdjustment(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if adj.Version != req.Version {
		return command.Result{}, command.Stale(adj.Version)
	}
	if adj.Status != "PENDING" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if _, err := tx.Queries().DecideInventoryAdjustment(ctx, q.DecideInventoryAdjustmentParams{
		Status:         "REJECTED",
		DecidedBy:      pgUUIDFromStr(req.Actor),
		DecisionReason: pgtype.Text{String: in.Reason, Valid: true},
		ID:             adj.ID,
	}); err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().GetInventoryAdjustmentByID(ctx, adj.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, adjViewFromGet(row))
}

func listReturns(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	poFilter := strings.TrimSpace(req.Filters.Get("purchaseOrderId"))
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if poFilter != "" && uuid.Validate(poFilter) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if statusFilter != "" && statusFilter != "PENDING" && statusFilter != "APPROVED" && statusFilter != "REJECTED" {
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
	rows, err := tx.Queries().ListInventoryReturns(ctx, q.ListInventoryReturnsParams{
		PoIDFilter:   poFilter,
		StatusFilter: statusFilter,
		AfterID:      after,
		PageSize:     limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(retViewFromList(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func createReturn(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CreateReturnInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if uuid.Validate(in.PurchaseOrderID) != nil || uuid.Validate(in.ReceiptID) != nil || uuid.Validate(in.WarehouseID) != nil || uuid.Validate(in.LotID) != nil || in.ReturnBaseUnits < 1 || in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, in.PurchaseOrderID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Status != "PARTIALLY_RECEIVED" && po.Status != "RECEIVED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	lot, err := tx.Queries().LockInventoryLot(ctx, in.LotID)
	if err != nil {
		return command.Result{}, err
	}
	if lot.WarehouseID != in.WarehouseID {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if err := checkReturnQuantity(ctx, tx, q.ReturnableReceiptLotParams{
		PurchaseOrderID: po.ID,
		ReceiptID:       in.ReceiptID,
		WarehouseID:     lot.WarehouseID,
		LotID:           lot.ID,
	}, in.ReturnBaseUnits); err != nil {
		return command.Result{}, err
	}
	retID := uuid.NewString()
	retNo := fmt.Sprintf("RET-%s", strings.ToUpper(strings.ReplaceAll(uuid.NewString(), "-", ""))[:10])
	if _, err := tx.Queries().InsertInventoryReturn(ctx, q.InsertInventoryReturnParams{
		ID:              retID,
		TenantID:        tx.ID(),
		ReturnNo:        retNo,
		PurchaseOrderID: in.PurchaseOrderID,
		ReceiptID:       in.ReceiptID,
		WarehouseID:     lot.WarehouseID,
		LotID:           lot.ID,
		SkuID:           lot.SkuID,
		ReturnBaseUnits: in.ReturnBaseUnits,
		Reason:          in.Reason,
		RequestedBy:     req.Actor,
	}); err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().GetInventoryReturnByID(ctx, retID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, retViewFromGet(row))
}

func checkReturnQuantity(ctx context.Context, tx *db.TenantTx, source q.ReturnableReceiptLotParams, quantity int64) error {
	remaining, err := tx.Queries().ReturnableReceiptLot(ctx, source)
	if errors.Is(err, pgx.ErrNoRows) {
		return command.Problem("INVALID", 422)
	}
	if err != nil {
		return err
	}
	if quantity > remaining {
		return command.Problem("NEGATIVE_STOCK_BLOCKED", 409)
	}
	return nil
}

func approveReturn(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	ret, err := tx.Queries().LockInventoryReturn(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if ret.Version != req.Version {
		return command.Result{}, command.Stale(ret.Version)
	}
	if ret.Status != "PENDING" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if req.Actor == ret.RequestedBy {
		return command.Result{}, command.Problem("SELF_APPROVAL_DENIED", 403)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, ret.PurchaseOrderID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Status != "PARTIALLY_RECEIVED" && po.Status != "RECEIVED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if err := checkReturnQuantity(ctx, tx, q.ReturnableReceiptLotParams{
		PurchaseOrderID: po.ID,
		ReceiptID:       ret.ReceiptID,
		WarehouseID:     ret.WarehouseID,
		LotID:           ret.LotID,
	}, ret.ReturnBaseUnits); err != nil {
		return command.Result{}, err
	}
	bal, err := tx.Queries().LockStockBalanceByLot(ctx, q.LockStockBalanceByLotParams{
		WarehouseID: ret.WarehouseID,
		LotID:       ret.LotID,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return command.Result{}, command.Problem("NEGATIVE_STOCK_BLOCKED", 409)
		}
		return command.Result{}, err
	}
	nextBal := bal.PhysicalBaseUnits - ret.ReturnBaseUnits
	if nextBal < 0 {
		return command.Result{}, command.Problem("NEGATIVE_STOCK_BLOCKED", 409)
	}
	if _, err := tx.Queries().UpdateStockBalancePhysical(ctx, q.UpdateStockBalancePhysicalParams{
		PhysicalBaseUnits: nextBal,
		ID:                bal.ID,
	}); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().InsertStockMovement(ctx, q.InsertStockMovementParams{
		TenantID:              tx.ID(),
		WarehouseID:           ret.WarehouseID,
		LotID:                 ret.LotID,
		SkuID:                 ret.SkuID,
		MovementType:          "RETURN_TO_SUPPLIER",
		DeltaBaseUnits:        -ret.ReturnBaseUnits,
		BalanceAfterBaseUnits: nextBal,
		SourceType:            "INVENTORY_RETURN",
		SourceID:              ret.ID,
		Reason:                pgtype.Text{String: in.Reason, Valid: true},
		ActorID:               req.Actor,
	}); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().DecideInventoryReturn(ctx, q.DecideInventoryReturnParams{
		Status:         "APPROVED",
		DecidedBy:      pgUUIDFromStr(req.Actor),
		DecisionReason: pgtype.Text{String: in.Reason, Valid: true},
		ID:             ret.ID,
	}); err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().GetInventoryReturnByID(ctx, ret.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, retViewFromGet(row))
}

func rejectReturn(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	ret, err := tx.Queries().LockInventoryReturn(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if ret.Version != req.Version {
		return command.Result{}, command.Stale(ret.Version)
	}
	if ret.Status != "PENDING" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if _, err := tx.Queries().DecideInventoryReturn(ctx, q.DecideInventoryReturnParams{
		Status:         "REJECTED",
		DecidedBy:      pgUUIDFromStr(req.Actor),
		DecisionReason: pgtype.Text{String: in.Reason, Valid: true},
		ID:             ret.ID,
	}); err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().GetInventoryReturnByID(ctx, ret.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, retViewFromGet(row))
}

func lotViewFromList(r q.ListInventoryLotsRow) LotView {
	return buildLotView(r.ID, r.Version, r.WarehouseID, r.WarehouseName, r.SkuID, r.SkuCode, r.SkuName, r.LotNumber, r.ExpiryDate, r.Disposition, r.PhysicalBaseUnits, r.AvailableBaseUnits, r.IsExpired, r.SourceReceiptID, r.CreatedAt, r.UpdatedAt)
}

func lotViewFromGet(r q.GetInventoryLotByIDRow) LotView {
	return buildLotView(r.ID, r.Version, r.WarehouseID, r.WarehouseName, r.SkuID, r.SkuCode, r.SkuName, r.LotNumber, r.ExpiryDate, r.Disposition, r.PhysicalBaseUnits, r.AvailableBaseUnits, r.IsExpired, r.SourceReceiptID, r.CreatedAt, r.UpdatedAt)
}

func buildLotView(id string, ver int64, whID, whName, skuID, skuCode, skuName, lotNo string, exp pgtype.Date, disp string, phys, avail int64, isExp bool, srcRec pgtype.UUID, createdAt, updatedAt pgtype.Timestamptz) LotView {
	return LotView{
		ID:                 id,
		Version:            ver,
		WarehouseID:        whID,
		WarehouseName:      whName,
		SkuID:              skuID,
		SkuCode:            skuCode,
		SkuName:            skuName,
		LotNumber:          lotNo,
		ExpiryDate:         dateStr(exp),
		Disposition:        disp,
		PhysicalBaseUnits:  phys,
		AvailableBaseUnits: avail,
		IsExpired:          isExp,
		SourceReceiptID:    uuidPtr(srcRec),
		CreatedAt:          tsStr(createdAt),
		UpdatedAt:          tsStr(updatedAt),
	}
}

func adjViewFromGet(r q.GetInventoryAdjustmentByIDRow) AdjustmentView {
	return AdjustmentView{
		ID: r.ID, Version: r.Version, WarehouseID: r.WarehouseID, LotID: r.LotID, SkuID: r.SkuID, LotNumber: r.LotNumber,
		AdjustmentType: r.AdjustmentType, DeltaBaseUnits: r.DeltaBaseUnits, Status: r.Status, Reason: r.Reason,
		RequestedBy: r.RequestedBy, DecidedBy: uuidPtr(r.DecidedBy), DecisionReason: textPtr(r.DecisionReason),
		DecidedAt: tsPtr(r.DecidedAt), CreatedAt: tsStr(r.CreatedAt), UpdatedAt: tsStr(r.UpdatedAt),
	}
}

func adjViewFromList(r q.ListInventoryAdjustmentsRow) AdjustmentView {
	return AdjustmentView{
		ID: r.ID, Version: r.Version, WarehouseID: r.WarehouseID, LotID: r.LotID, SkuID: r.SkuID, LotNumber: r.LotNumber,
		AdjustmentType: r.AdjustmentType, DeltaBaseUnits: r.DeltaBaseUnits, Status: r.Status, Reason: r.Reason,
		RequestedBy: r.RequestedBy, DecidedBy: uuidPtr(r.DecidedBy), DecisionReason: textPtr(r.DecisionReason),
		DecidedAt: tsPtr(r.DecidedAt), CreatedAt: tsStr(r.CreatedAt), UpdatedAt: tsStr(r.UpdatedAt),
	}
}

func retViewFromGet(r q.GetInventoryReturnByIDRow) ReturnView {
	return ReturnView{
		ID: r.ID, Version: r.Version, ReturnNo: r.ReturnNo, PurchaseOrderID: r.PurchaseOrderID, ReceiptID: r.ReceiptID,
		WarehouseID: r.WarehouseID, LotID: r.LotID, SkuID: r.SkuID, ReturnBaseUnits: r.ReturnBaseUnits,
		Status: r.Status, Reason: r.Reason, RequestedBy: r.RequestedBy, DecidedBy: uuidPtr(r.DecidedBy),
		DecisionReason: textPtr(r.DecisionReason), DecidedAt: tsPtr(r.DecidedAt), CreatedAt: tsStr(r.CreatedAt), UpdatedAt: tsStr(r.UpdatedAt),
	}
}

func retViewFromList(r q.ListInventoryReturnsRow) ReturnView {
	return ReturnView{
		ID: r.ID, Version: r.Version, ReturnNo: r.ReturnNo, PurchaseOrderID: r.PurchaseOrderID, ReceiptID: r.ReceiptID,
		WarehouseID: r.WarehouseID, LotID: r.LotID, SkuID: r.SkuID, ReturnBaseUnits: r.ReturnBaseUnits,
		Status: r.Status, Reason: r.Reason, RequestedBy: r.RequestedBy, DecidedBy: uuidPtr(r.DecidedBy),
		DecisionReason: textPtr(r.DecisionReason), DecidedAt: tsPtr(r.DecidedAt), CreatedAt: tsStr(r.CreatedAt), UpdatedAt: tsStr(r.UpdatedAt),
	}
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

func datePtr(d pgtype.Date) *string {
	if !d.Valid {
		return nil
	}
	s := d.Time.UTC().Format(time.DateOnly)
	return &s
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
