package procurement

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type DocumentPRLine struct {
	SkuID          string
	SkuRevisionID  string
	OrderUnit      string
	BaseUnitsPack  int64
	RequestedPacks int32
	SourceRowID    string
}

// CreatePurchaseRequestFromDocument atomically creates (or returns existing idempotently) a PurchaseRequest
// for an applied PURCHASE_LIST document (AT-15 WP07 slice).
func CreatePurchaseRequestFromDocument(ctx context.Context, tx *db.TenantTx, actorID, docID, filename string, warehouseID *string, needByDate *string, lines []DocumentPRLine) (string, error) {
	if existing, err := tx.Queries().GetPurchaseRequestBySourceDocument(ctx, pgUUIDFromStr(docID)); err == nil {
		return existing.ID, nil
	} else if !errors.Is(err, pgx.ErrNoRows) {
		return "", err
	}

	whID := ""
	if warehouseID != nil && strings.TrimSpace(*warehouseID) != "" {
		if uuid.Validate(strings.TrimSpace(*warehouseID)) != nil {
			return "", command.Problem("INVALID", 422)
		}
		wh, werr := tx.Queries().GetWarehouseByID(ctx, strings.TrimSpace(*warehouseID))
		if werr != nil {
			return "", werr
		}
		if !wh.Active {
			return "", command.Problem("INVALID", 422)
		}
		whID = wh.ID
	} else {
		wh, werr := tx.Queries().GetFirstActiveWarehouse(ctx)
		if werr != nil {
			return "", command.Problem("WAREHOUSE_REQUIRED", 422)
		}
		whID = wh.ID
	}

	needBy, err := parseDatePtr(needByDate)
	if err != nil {
		return "", err
	}

	title := fmt.Sprintf("Purchase list: %s", strings.TrimSpace(filename))
	if utf8.RuneCountInString(title) > 200 {
		title = title[:200]
	}

	prID := uuid.NewString()
	_, err = tx.Queries().InsertPurchaseRequest(ctx, q.InsertPurchaseRequestParams{
		ID:               prID,
		TenantID:         tx.ID(),
		RequestNo:        shortRef("PR"),
		WarehouseID:      whID,
		Title:            title,
		Status:           "OPEN",
		NeedByDate:       needBy,
		SourceDocumentID: pgUUIDFromStr(docID),
		Notes:            pgtype.Text{String: "Applied from document " + docID, Valid: true},
		CreatedBy:        actorID,
	})
	if err != nil {
		return "", err
	}

	for idx, ln := range lines {
		qty := ln.RequestedPacks
		if qty < 1 {
			qty = 1
		}
		if _, lerr := tx.Queries().InsertPurchaseRequestLine(ctx, q.InsertPurchaseRequestLineParams{
			TenantID:              tx.ID(),
			RequestID:             prID,
			LineNo:                int32(idx + 1),
			SkuID:                 ln.SkuID,
			SkuRevisionID:         ln.SkuRevisionID,
			OrderUnit:             ln.OrderUnit,
			BaseUnitsPerOrderPack: ln.BaseUnitsPack,
			RequestedPacks:        qty,
			NeedByDate:            needBy,
			SourceDocumentID:      pgUUIDFromStr(docID),
			SourceRowID:           pgUUIDFromStr(ln.SourceRowID),
		}); lerr != nil {
			return "", lerr
		}
	}
	return prID, nil
}

func listPurchaseRequests(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if statusFilter != "" {
		switch statusFilter {
		case "DRAFT", "OPEN", "PARTIALLY_ALLOCATED", "ALLOCATED", "CANCELLED", "CLOSED":
		default:
			return command.Result{}, command.Problem("INVALID", 422)
		}
	}
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	if whFilter != "" && uuid.Validate(whFilter) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	qText := strings.TrimSpace(req.Filters.Get("q"))
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListPurchaseRequests(ctx, q.ListPurchaseRequestsParams{
		StatusFilter:      statusFilter,
		WarehouseIDFilter: whFilter,
		QueryText:         qText,
		AfterID:           after,
		PageSize:          limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(prViewFromListRow(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func createPurchaseRequest(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CreatePurchaseRequestInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Title = strings.TrimSpace(in.Title)
	if uuid.Validate(in.WarehouseID) != nil || in.Title == "" || utf8.RuneCountInString(in.Title) > 200 || len(in.Lines) == 0 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if in.SourceDocumentID != nil && strings.TrimSpace(*in.SourceDocumentID) != "" && uuid.Validate(*in.SourceDocumentID) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	wh, err := tx.Queries().GetWarehouseByID(ctx, in.WarehouseID)
	if err != nil {
		return command.Result{}, err
	}
	if !wh.Active {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	needBy, err := parseDatePtr(in.NeedByDate)
	if err != nil {
		return command.Result{}, err
	}

	prID := uuid.NewString()
	if _, err := tx.Queries().InsertPurchaseRequest(ctx, q.InsertPurchaseRequestParams{
		ID:               prID,
		TenantID:         tx.ID(),
		RequestNo:        shortRef("PR"),
		WarehouseID:      wh.ID,
		Title:            in.Title,
		Status:           "OPEN",
		NeedByDate:       needBy,
		SourceDocumentID: pgUUIDFromPtr(in.SourceDocumentID),
		Notes:            toPGText(in.Notes),
		CreatedBy:        req.Actor,
	}); err != nil {
		return command.Result{}, err
	}

	for idx, ln := range in.Lines {
		if uuid.Validate(ln.SkuID) != nil || ln.RequestedPacks < 1 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		sku, serr := tx.Queries().GetCurrentSkuForGateEval(ctx, ln.SkuID)
		if serr != nil {
			return command.Result{}, serr
		}
		if sku.Status != "ACTIVE" {
			return command.Result{}, command.Problem("SKU_INACTIVE", 409)
		}
		lineNeedBy, derr := parseDatePtr(ln.NeedByDate)
		if derr != nil {
			return command.Result{}, derr
		}
		if !lineNeedBy.Valid {
			lineNeedBy = needBy
		}
		if _, lerr := tx.Queries().InsertPurchaseRequestLine(ctx, q.InsertPurchaseRequestLineParams{
			TenantID:              tx.ID(),
			RequestID:             prID,
			LineNo:                int32(idx + 1),
			SkuID:                 sku.SkuID,
			SkuRevisionID:         sku.SkuRevisionID,
			OrderUnit:             sku.OrderUnit,
			BaseUnitsPerOrderPack: sku.BaseUnitsPerOrderPack,
			RequestedPacks:        ln.RequestedPacks,
			NeedByDate:            lineNeedBy,
			SourceDocumentID:      pgUUIDFromPtr(in.SourceDocumentID),
			Notes:                 toPGText(ln.Notes),
		}); lerr != nil {
			return command.Result{}, lerr
		}
	}

	return loadPurchaseRequestDetail(ctx, tx, prID)
}

func getPurchaseRequest(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	return loadPurchaseRequestDetail(ctx, tx, req.ID)
}

func loadPurchaseRequestDetail(ctx context.Context, tx *db.TenantTx, prID string) (command.Result, error) {
	prRow, err := tx.Queries().GetPurchaseRequestByID(ctx, prID)
	if err != nil {
		return command.Result{}, err
	}
	lineRows, err := tx.Queries().ListPurchaseRequestLines(ctx, prID)
	if err != nil {
		return command.Result{}, err
	}
	lines := make([]PurchaseRequestLineView, 0, len(lineRows))
	for _, l := range lineRows {
		lines = append(lines, prLineView(l))
	}
	planRows, err := tx.Queries().ListSourcingPlansByRequest(ctx, prID)
	if err != nil {
		return command.Result{}, err
	}
	plans := make([]SourcingPlanSummaryView, 0, len(planRows))
	for _, p := range planRows {
		plans = append(plans, SourcingPlanSummaryView{
			BudgetVnd: p.BudgetVnd, RecommendationHash: p.RecommendationHash,
			ID:              p.ID,
			RequestID:       p.RequestID,
			Strategy:        p.Strategy,
			Status:          p.Status,
			TotalVnd:        vndStr(p.TotalVnd),
			AllocationCount: p.AllocationCount,
			CreatedBy:       p.CreatedBy,
			CreatedAt:       tsStr(p.CreatedAt),
		})
	}
	poRows, err := tx.Queries().ListPurchaseOrdersByRequest(ctx, pgUUIDFromStr(prID))
	if err != nil {
		return command.Result{}, err
	}
	pos := make([]PurchaseOrderView, 0, len(poRows))
	for _, po := range poRows {
		pos = append(pos, poViewFromRequestRow(po))
	}
	return command.Item(prRow.ID, prRow.Version, PurchaseRequestDetailView{
		PurchaseRequest: prViewFromGetRow(prRow),
		Lines:           lines,
		SourcingPlans:   plans,
		PurchaseOrders:  pos,
	})
}

func cancelPurchaseRequest(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ProcurementReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	pr, err := tx.Queries().LockPurchaseRequest(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if pr.Version != req.Version {
		return command.Result{}, command.Stale(pr.Version)
	}
	if pr.Status == "CANCELLED" || pr.Status == "CLOSED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if _, err := tx.Queries().UpdatePurchaseRequestStatus(ctx, q.UpdatePurchaseRequestStatusParams{
		Status: "CANCELLED",
		ID:     pr.ID,
	}); err != nil {
		return command.Result{}, err
	}
	updated, err := tx.Queries().GetPurchaseRequestByID(ctx, pr.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, prViewFromGetRow(updated))
}

func prViewFromGetRow(r q.GetPurchaseRequestByIDRow) PurchaseRequestView {
	return PurchaseRequestView{
		ID:                  r.ID,
		RequestNo:           r.RequestNo,
		Version:             r.Version,
		WarehouseID:         r.WarehouseID,
		WarehouseName:       r.WarehouseName,
		Title:               r.Title,
		Status:              r.Status,
		NeedByDate:          datePtr(r.NeedByDate),
		SourceDocumentID:    uuidPtr(r.SourceDocumentID),
		Notes:               textPtr(r.Notes),
		LineCount:           r.LineCount,
		TotalRequestedPacks: r.TotalRequestedPacks,
		TotalAllocatedPacks: r.TotalAllocatedPacks,
		CreatedBy:           r.CreatedBy,
		CreatedAt:           tsStr(r.CreatedAt),
		UpdatedAt:           tsStr(r.UpdatedAt),
	}
}

func prViewFromListRow(r q.ListPurchaseRequestsRow) PurchaseRequestView {
	return PurchaseRequestView{
		ID:                  r.ID,
		RequestNo:           r.RequestNo,
		Version:             r.Version,
		WarehouseID:         r.WarehouseID,
		WarehouseName:       r.WarehouseName,
		Title:               r.Title,
		Status:              r.Status,
		NeedByDate:          datePtr(r.NeedByDate),
		SourceDocumentID:    uuidPtr(r.SourceDocumentID),
		Notes:               textPtr(r.Notes),
		LineCount:           r.LineCount,
		TotalRequestedPacks: r.TotalRequestedPacks,
		TotalAllocatedPacks: r.TotalAllocatedPacks,
		CreatedBy:           r.CreatedBy,
		CreatedAt:           tsStr(r.CreatedAt),
		UpdatedAt:           tsStr(r.UpdatedAt),
	}
}

func prLineView(l q.ListPurchaseRequestLinesRow) PurchaseRequestLineView {
	return PurchaseRequestLineView{
		ID:                    l.ID,
		RequestID:             l.RequestID,
		LineNo:                l.LineNo,
		SkuID:                 l.SkuID,
		SkuRevisionID:         l.SkuRevisionID,
		SkuCode:               l.SkuCode,
		SkuName:               l.SkuName,
		OrderUnit:             l.OrderUnit,
		BaseUnitsPerOrderPack: l.BaseUnitsPerOrderPack,
		RequestedPacks:        l.RequestedPacks,
		AllocatedPacks:        l.AllocatedPacks,
		RemainingPacks:        l.RemainingPacks,
		NeedByDate:            datePtr(l.NeedByDate),
		SourceDocumentID:      uuidPtr(l.SourceDocumentID),
		SourceRowID:           uuidPtr(l.SourceRowID),
		Notes:                 textPtr(l.Notes),
	}
}
