package procurement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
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
	"pharmamatch/core/internal/platform/money"
)

type computedLine struct {
	skuID         string
	skuRevisionID string
	offerID       pgtype.UUID
	offerRevID    pgtype.UUID
	reqLineID     pgtype.UUID
	orderUnit     string
	baseUnitsPack int64
	qtyPacks      int32
	baseUnits     int64
	unitPrice     int64
	taxBps        int32
	discount      int64
	sub           int64
	net           int64
	tax           int64
	tot           int64
	notes         pgtype.Text
}

type computedPOTotals struct {
	subtotal int64
	discount int64
	net      int64
	tax      int64
	shipping int64
	total    int64
	lines    []computedLine
	snapHash string
}

func computePOLinesAndTotals(ctx context.Context, tx *db.TenantTx, poID, supplierID, warehouseID string, revNo int64, shipping int64, linesIn []PurchaseOrderLineInput) (computedPOTotals, error) {
	if len(linesIn) == 0 || shipping < 0 {
		return computedPOTotals{}, command.Problem("INVALID", 422)
	}
	var subAll, discAll, netAll, taxAll, totAll money.VndAmount
	compLines := make([]computedLine, 0, len(linesIn))
	snapLines := make([]canonicalSnapshotLine, 0, len(linesIn))

	for idx, ln := range linesIn {
		if uuid.Validate(ln.SkuID) != nil || ln.QtyPacks < 1 || ln.TaxBps < 0 || ln.TaxBps > 10000 {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		price, err := parseVND(ln.UnitPriceVnd)
		if err != nil {
			return computedPOTotals{}, err
		}
		discStr := ln.DiscountVnd
		if strings.TrimSpace(discStr) == "" {
			discStr = "0"
		}
		disc, err := parseVND(discStr)
		if err != nil {
			return computedPOTotals{}, err
		}
		sku, serr := tx.Queries().GetCurrentSkuForGateEval(ctx, ln.SkuID)
		if serr != nil {
			return computedPOTotals{}, serr
		}
		if sku.Status != "ACTIVE" {
			return computedPOTotals{}, command.Problem("SKU_INACTIVE", 409)
		}
		sub, net, tax, tot, merr := money.LineBreakdown(price, int64(ln.QtyPacks), int64(disc), int64(ln.TaxBps))
		if merr != nil {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		subAll, err = money.CheckedAdd(subAll, sub)
		if err != nil {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		discAll, err = money.CheckedAdd(discAll, disc)
		if err != nil {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		netAll, err = money.CheckedAdd(netAll, net)
		if err != nil {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		taxAll, err = money.CheckedAdd(taxAll, tax)
		if err != nil {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		totAll, err = money.CheckedAdd(totAll, tot)
		if err != nil {
			return computedPOTotals{}, command.Problem("INVALID", 422)
		}
		offerRevStr := ""
		if ln.OfferRevisionID != nil {
			offerRevStr = *ln.OfferRevisionID
		}
		compLines = append(compLines, computedLine{
			skuID:         sku.SkuID,
			skuRevisionID: sku.SkuRevisionID,
			offerID:       pgUUIDFromPtr(ln.OfferID),
			offerRevID:    pgUUIDFromPtr(ln.OfferRevisionID),
			reqLineID:     pgUUIDFromPtr(ln.SourceRequestLineID),
			orderUnit:     sku.OrderUnit,
			baseUnitsPack: sku.BaseUnitsPerOrderPack,
			qtyPacks:      ln.QtyPacks,
			baseUnits:     int64(ln.QtyPacks) * sku.BaseUnitsPerOrderPack,
			unitPrice:     int64(price),
			taxBps:        ln.TaxBps,
			discount:      int64(disc),
			sub:           int64(sub),
			net:           int64(net),
			tax:           int64(tax),
			tot:           int64(tot),
			notes:         toPGText(ln.Notes),
		})
		snapLines = append(snapLines, canonicalSnapshotLine{
			LineNo:          int32(idx + 1),
			SkuID:           sku.SkuID,
			SkuRevisionID:   sku.SkuRevisionID,
			OfferRevisionID: offerRevStr,
			QtyPacks:        ln.QtyPacks,
			UnitPriceVnd:    int64(price),
			DiscountVnd:     int64(disc),
			TaxBps:          ln.TaxBps,
			LineTotalVnd:    int64(tot),
		})
	}

	grandTotal, err := money.CheckedAdd(totAll, money.VndAmount(shipping))
	if err != nil {
		return computedPOTotals{}, command.Problem("INVALID", 422)
	}
	snapHash := computePOSnapshotHash(poID, supplierID, warehouseID, revNo, int64(subAll), int64(discAll), int64(netAll), int64(taxAll), shipping, int64(grandTotal), snapLines)
	return computedPOTotals{
		subtotal: int64(subAll),
		discount: int64(discAll),
		net:      int64(netAll),
		tax:      int64(taxAll),
		shipping: shipping,
		total:    int64(grandTotal),
		lines:    compLines,
		snapHash: snapHash,
	}, nil
}

func resolveRequiredApprovals(ctx context.Context, tx *db.TenantTx, totalVnd int64) (int32, pgtype.UUID, string, error) {
	pol, err := tx.Queries().GetActiveApprovalPolicy(ctx)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			req := int32(1)
			if totalVnd >= 20000000 {
				req = 2
			}
			return req, pgtype.UUID{}, "Approver", nil
		}
		return 1, pgtype.UUID{}, "Approver", err
	}
	req := int32(1)
	if totalVnd >= pol.ThresholdVnd && pol.Approvers > 1 {
		req = pol.Approvers
	}
	return req, pgUUIDFromStr(pol.ID), pol.RequiredRole, nil
}

func insertDraftPO(ctx context.Context, tx *db.TenantTx, actorID, supplierID, warehouseID string, sourceReqID, sourcePlanID pgtype.UUID, shippingVnd int64, notes pgtype.Text, linesIn []PurchaseOrderLineInput) (string, error) {
	poID := uuid.NewString()
	revID := uuid.NewString()
	comp, err := computePOLinesAndTotals(ctx, tx, poID, supplierID, warehouseID, 1, shippingVnd, linesIn)
	if err != nil {
		return "", err
	}
	reqApprovals, policyID, _, err := resolveRequiredApprovals(ctx, tx, comp.total)
	if err != nil {
		return "", err
	}
	if _, err := tx.Queries().InsertPurchaseOrder(ctx, q.InsertPurchaseOrderParams{
		ID:                poID,
		TenantID:          tx.ID(),
		PoNo:              shortRef("PO"),
		SupplierID:        supplierID,
		WarehouseID:       warehouseID,
		SourceRequestID:   sourceReqID,
		SourcePlanID:      sourcePlanID,
		CurrentRevisionID: revID,
		SnapshotHash:      comp.snapHash,
		SubtotalVnd:       comp.subtotal,
		DiscountVnd:       comp.discount,
		NetTotalVnd:       comp.net,
		TaxVnd:            comp.tax,
		ShippingVnd:       comp.shipping,
		TotalVnd:          comp.total,
		RequiredApprovals: reqApprovals,
		Notes:             notes,
		CreatedBy:         actorID,
		LastEditedBy:      actorID,
	}); err != nil {
		return "", err
	}
	if _, err := tx.Queries().InsertPORevision(ctx, q.InsertPORevisionParams{
		ID:                revID,
		TenantID:          tx.ID(),
		PurchaseOrderID:   poID,
		RevisionNo:        1,
		SnapshotHash:      comp.snapHash,
		SubtotalVnd:       comp.subtotal,
		DiscountVnd:       comp.discount,
		NetTotalVnd:       comp.net,
		TaxVnd:            comp.tax,
		ShippingVnd:       comp.shipping,
		TotalVnd:          comp.total,
		RequiredApprovals: reqApprovals,
		ApprovalPolicyID:  policyID,
		CreatedBy:         actorID,
	}); err != nil {
		return "", err
	}
	for idx, cl := range comp.lines {
		if err := tx.Queries().InsertPOLine(ctx, q.InsertPOLineParams{
			TenantID:              tx.ID(),
			PurchaseOrderID:       poID,
			RevisionID:            revID,
			LineNo:                int32(idx + 1),
			SkuID:                 cl.skuID,
			SkuRevisionID:         cl.skuRevisionID,
			OfferID:               cl.offerID,
			OfferRevisionID:       cl.offerRevID,
			SourceRequestLineID:   cl.reqLineID,
			OrderUnit:             cl.orderUnit,
			BaseUnitsPerOrderPack: cl.baseUnitsPack,
			QtyPacks:              cl.qtyPacks,
			BaseUnits:             cl.baseUnits,
			UnitPriceVnd:          cl.unitPrice,
			TaxBps:                cl.taxBps,
			DiscountVnd:           cl.discount,
			LineSubtotalVnd:       cl.sub,
			LineNetVnd:            cl.net,
			LineTaxVnd:            cl.tax,
			LineTotalVnd:          cl.tot,
			Notes:                 cl.notes,
		}); err != nil {
			return "", err
		}
	}
	return poID, nil
}

func checkBackingOffersValid(ctx context.Context, tx *db.TenantTx, revID string) error {
	lines, err := tx.Queries().ListPOLinesByRevision(ctx, revID)
	if err != nil {
		return err
	}
	today := time.Now().UTC().Truncate(24 * time.Hour)
	for _, l := range lines {
		if !l.OfferID.Valid || !l.OfferRevisionID.Valid {
			continue
		}
		off, oerr := tx.Queries().GetOfferRevisionForProcurement(ctx, q.GetOfferRevisionForProcurementParams{
			ID:   uuidVal(l.OfferID),
			ID_2: uuidVal(l.OfferRevisionID),
		})
		if oerr != nil {
			return command.Problem("OFFER_EXPIRED", 422)
		}
		if off.OfferStatus != "ACTIVE" || off.SupplierStatus != "ACTIVE" || off.OfferRevisionID != off.CurrentRevisionID {
			return command.Problem("OFFER_EXPIRED", 422)
		}
		if (off.ValidFrom.Valid && today.Before(off.ValidFrom.Time.UTC().Truncate(24*time.Hour))) ||
			(off.ValidTo.Valid && today.After(off.ValidTo.Time.UTC().Truncate(24*time.Hour))) {
			return command.Problem("OFFER_EXPIRED", 422)
		}
	}
	return nil
}

func listPurchaseOrders(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if statusFilter != "" {
		switch statusFilter {
		case "DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "DISPATCH_PENDING", "DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED", "CLOSED", "CANCELLED":
		default:
			return command.Result{}, command.Problem("INVALID", 422)
		}
	}
	supFilter := strings.TrimSpace(req.Filters.Get("supplierId"))
	whFilter := strings.TrimSpace(req.Filters.Get("warehouseId"))
	reqFilter := strings.TrimSpace(req.Filters.Get("requestId"))
	for _, id := range []string{supFilter, whFilter, reqFilter} {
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
	rows, err := tx.Queries().ListPurchaseOrders(ctx, q.ListPurchaseOrdersParams{
		StatusFilter:      statusFilter,
		SupplierIDFilter:  supFilter,
		WarehouseIDFilter: whFilter,
		RequestIDFilter:   reqFilter,
		QueryText:         strings.TrimSpace(req.Filters.Get("q")),
		AfterID:           after,
		PageSize:          limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(poViewFromListRow(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func createPurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CreatePurchaseOrderInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	if uuid.Validate(in.SupplierID) != nil || uuid.Validate(in.WarehouseID) != nil || len(in.Lines) == 0 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	for _, line := range in.Lines {
		if in.SourceRequestID != nil || line.SourceRequestLineID != nil {
			return command.Result{}, command.Problem("SOURCE_ALLOCATION_REQUIRED", 409)
		}
	}
	sup, err := tx.Queries().GetSupplierLeadDays(ctx, in.SupplierID)
	if err != nil {
		return command.Result{}, err
	}
	if sup.Status != "ACTIVE" {
		return command.Result{}, command.Problem("SUPPLIER_INACTIVE", 409)
	}
	wh, err := tx.Queries().GetWarehouseByID(ctx, in.WarehouseID)
	if err != nil {
		return command.Result{}, err
	}
	if !wh.Active {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	shipStr := in.ShippingVnd
	if strings.TrimSpace(shipStr) == "" {
		shipStr = "0"
	}
	shipVnd, err := parseVND(shipStr)
	if err != nil {
		return command.Result{}, err
	}
	poID, err := insertDraftPO(ctx, tx, req.Actor, sup.ID, wh.ID, pgtype.UUID{}, pgtype.UUID{}, int64(shipVnd), toPGText(in.Notes), in.Lines)
	if err != nil {
		return command.Result{}, err
	}
	return loadPurchaseOrderDetail(ctx, tx, poID)
}

func getPurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	return loadPurchaseOrderDetail(ctx, tx, req.ID)
}

func loadPurchaseOrderDetail(ctx context.Context, tx *db.TenantTx, poID string) (command.Result, error) {
	poRow, err := tx.Queries().GetPurchaseOrderByID(ctx, poID)
	if err != nil {
		return command.Result{}, err
	}
	revRow, err := tx.Queries().GetPORevisionByID(ctx, poRow.CurrentRevisionID)
	if err != nil {
		return command.Result{}, err
	}
	lineRows, err := tx.Queries().ListPOLinesByRevision(ctx, poRow.CurrentRevisionID)
	if err != nil {
		return command.Result{}, err
	}
	lines := make([]PurchaseOrderLineView, 0, len(lineRows))
	for _, l := range lineRows {
		lines = append(lines, poLineView(l))
	}
	stepRows, err := tx.Queries().ListPOApprovalStepsByRevision(ctx, poRow.CurrentRevisionID)
	if err != nil {
		return command.Result{}, err
	}
	steps := make([]PurchaseOrderApprovalStepView, 0, len(stepRows))
	for _, st := range stepRows {
		steps = append(steps, poStepView(st))
	}
	attRows, err := tx.Queries().ListDispatchAttemptsByPO(ctx, poRow.ID)
	if err != nil {
		return command.Result{}, err
	}
	attempts := make([]DispatchAttemptView, 0, len(attRows))
	for _, a := range attRows {
		attempts = append(attempts, dispatchAttemptView(a))
	}
	return command.Item(poRow.ID, poRow.Version, PurchaseOrderDetailView{
		PurchaseOrder:    poViewFromGetRow(poRow),
		CurrentRevision:  poRevisionView(revRow),
		Lines:            lines,
		ApprovalSteps:    steps,
		DispatchAttempts: attempts,
		SimulationBanner: SimulationBanner,
	})
}

func updatePurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in UpdatePurchaseOrderInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Version != req.Version {
		return command.Result{}, command.Stale(po.Version)
	}
	switch po.Status {
	case "DRAFT", "SUBMITTED", "APPROVED", "REJECTED":
	default:
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}

	whID := po.WarehouseID
	if in.WarehouseID != nil && strings.TrimSpace(*in.WarehouseID) != "" {
		if uuid.Validate(*in.WarehouseID) != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		wh, werr := tx.Queries().GetWarehouseByID(ctx, *in.WarehouseID)
		if werr != nil || !wh.Active {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		whID = wh.ID
	}
	shipVnd := po.ShippingVnd
	if in.ShippingVnd != nil {
		parsed, perr := parseVND(*in.ShippingVnd)
		if perr != nil {
			return command.Result{}, perr
		}
		shipVnd = int64(parsed)
	}
	notes := po.Notes
	if in.Notes != nil {
		notes = toPGText(in.Notes)
	}

	linesIn := in.Lines
	var curLines []q.ListPOLinesByRevisionRow
	if len(linesIn) == 0 || po.SourcePlanID.Valid {
		curLines, err = tx.Queries().ListPOLinesByRevision(ctx, po.CurrentRevisionID)
		if err != nil {
			return command.Result{}, err
		}
	}
	if len(linesIn) == 0 {
		linesIn = make([]PurchaseOrderLineInput, 0, len(curLines))
		for _, cl := range curLines {
			linesIn = append(linesIn, PurchaseOrderLineInput{
				SkuID:               cl.SkuID,
				OfferID:             uuidPtr(cl.OfferID),
				OfferRevisionID:     uuidPtr(cl.OfferRevisionID),
				SourceRequestLineID: uuidPtr(cl.SourceRequestLineID),
				QtyPacks:            cl.QtyPacks,
				UnitPriceVnd:        vndStr(cl.UnitPriceVnd),
				TaxBps:              cl.TaxBps,
				DiscountVnd:         vndStr(cl.DiscountVnd),
				Notes:               textPtr(cl.Notes),
			})
		}
	}

	nextRevNo := po.RevisionNo + 1
	newRevID := uuid.NewString()
	comp, err := computePOLinesAndTotals(ctx, tx, po.ID, po.SupplierID, whID, nextRevNo, shipVnd, linesIn)
	if err != nil {
		return command.Result{}, err
	}
	if !preservesAllocation(po, whID, curLines, comp.lines) {
		return command.Result{}, command.Problem("SOURCE_ALLOCATION_REQUIRED", 409)
	}
	reqApprovals, policyID, _, err := resolveRequiredApprovals(ctx, tx, comp.total)
	if err != nil {
		return command.Result{}, err
	}

	// Material edit invalidates all prior approvals (AT-19).
	if err := tx.Queries().InvalidatePOApprovalSteps(ctx, q.InvalidatePOApprovalStepsParams{
		Reason:          pgtype.Text{String: "PO materially edited", Valid: true},
		PurchaseOrderID: po.ID,
	}); err != nil {
		return command.Result{}, err
	}

	if _, err := tx.Queries().InsertPORevision(ctx, q.InsertPORevisionParams{
		ID:                newRevID,
		TenantID:          tx.ID(),
		PurchaseOrderID:   po.ID,
		RevisionNo:        nextRevNo,
		SnapshotHash:      comp.snapHash,
		SubtotalVnd:       comp.subtotal,
		DiscountVnd:       comp.discount,
		NetTotalVnd:       comp.net,
		TaxVnd:            comp.tax,
		ShippingVnd:       comp.shipping,
		TotalVnd:          comp.total,
		RequiredApprovals: reqApprovals,
		ApprovalPolicyID:  policyID,
		CreatedBy:         req.Actor,
	}); err != nil {
		return command.Result{}, err
	}
	for idx, cl := range comp.lines {
		if err := tx.Queries().InsertPOLine(ctx, q.InsertPOLineParams{
			TenantID:              tx.ID(),
			PurchaseOrderID:       po.ID,
			RevisionID:            newRevID,
			LineNo:                int32(idx + 1),
			SkuID:                 cl.skuID,
			SkuRevisionID:         cl.skuRevisionID,
			OfferID:               cl.offerID,
			OfferRevisionID:       cl.offerRevID,
			SourceRequestLineID:   cl.reqLineID,
			OrderUnit:             cl.orderUnit,
			BaseUnitsPerOrderPack: cl.baseUnitsPack,
			QtyPacks:              cl.qtyPacks,
			BaseUnits:             cl.baseUnits,
			UnitPriceVnd:          cl.unitPrice,
			TaxBps:                cl.taxBps,
			DiscountVnd:           cl.discount,
			LineSubtotalVnd:       cl.sub,
			LineNetVnd:            cl.net,
			LineTaxVnd:            cl.tax,
			LineTotalVnd:          cl.tot,
			Notes:                 cl.notes,
		}); err != nil {
			return command.Result{}, err
		}
	}
	if _, err := tx.Queries().UpdatePurchaseOrderHeader(ctx, q.UpdatePurchaseOrderHeaderParams{
		WarehouseID:       whID,
		CurrentRevisionID: newRevID,
		RevisionNo:        nextRevNo,
		SnapshotHash:      comp.snapHash,
		SubtotalVnd:       comp.subtotal,
		DiscountVnd:       comp.discount,
		NetTotalVnd:       comp.net,
		TaxVnd:            comp.tax,
		ShippingVnd:       comp.shipping,
		TotalVnd:          comp.total,
		RequiredApprovals: reqApprovals,
		Status:            "DRAFT",
		Notes:             notes,
		LastEditedBy:      req.Actor,
		SubmittedBy:       pgtype.UUID{},
		SubmittedAt:       pgtype.Timestamptz{},
		ID:                po.ID,
	}); err != nil {
		return command.Result{}, err
	}
	return loadPurchaseOrderDetail(ctx, tx, po.ID)
}

func listPurchaseOrderRevisions(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	if _, err := tx.Queries().GetPurchaseOrderByID(ctx, req.ID); err != nil {
		return command.Result{}, err
	}
	rows, err := tx.Queries().ListPORevisions(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(poRevisionView(q.GetPORevisionByIDRow(r)))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func submitPurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in SubmitPurchaseOrderInput
	if len(req.Body) > 0 {
		if err := command.Decode(req.Body, &in); err != nil {
			return command.Result{}, nil, err
		}
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if po.Version != req.Version {
		return command.Result{}, nil, command.Stale(po.Version)
	}
	if po.Status != "DRAFT" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	if err := checkBackingOffersValid(ctx, tx, po.CurrentRevisionID); err != nil {
		return command.Result{}, nil, err
	}
	reqApprovals, _, requiredRole, err := resolveRequiredApprovals(ctx, tx, po.TotalVnd)
	if err != nil {
		return command.Result{}, nil, err
	}

	notes := po.Notes
	if in.Notes != nil {
		notes = toPGText(in.Notes)
	}
	if err := tx.Queries().InvalidatePOApprovalSteps(ctx, q.InvalidatePOApprovalStepsParams{
		Reason:          pgtype.Text{String: "Superseded by new submission", Valid: true},
		PurchaseOrderID: po.ID,
	}); err != nil {
		return command.Result{}, nil, err
	}
	for step := int32(1); step <= reqApprovals; step++ {
		if err := tx.Queries().InsertPOApprovalStep(ctx, q.InsertPOApprovalStepParams{
			TenantID:        tx.ID(),
			PurchaseOrderID: po.ID,
			RevisionID:      po.CurrentRevisionID,
			StepNo:          step,
			RequiredRole:    requiredRole,
		}); err != nil {
			return command.Result{}, nil, err
		}
	}
	upd, err := tx.Queries().UpdatePurchaseOrderHeader(ctx, q.UpdatePurchaseOrderHeaderParams{
		WarehouseID:       po.WarehouseID,
		CurrentRevisionID: po.CurrentRevisionID,
		RevisionNo:        po.RevisionNo,
		SnapshotHash:      po.SnapshotHash,
		SubtotalVnd:       po.SubtotalVnd,
		DiscountVnd:       po.DiscountVnd,
		NetTotalVnd:       po.NetTotalVnd,
		TaxVnd:            po.TaxVnd,
		ShippingVnd:       po.ShippingVnd,
		TotalVnd:          po.TotalVnd,
		RequiredApprovals: reqApprovals,
		Status:            "SUBMITTED",
		Notes:             notes,
		LastEditedBy:      po.LastEditedBy,
		SubmittedBy:       pgUUIDFromStr(req.Actor),
		SubmittedAt:       pgtype.Timestamptz{Time: time.Now().UTC(), Valid: true},
		ID:                po.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "purchase_order.submitted.v1", "PURCHASE_ORDER", po.ID, upd.Version, nil, nil, tp, map[string]any{
		"purchase_order_id":  po.ID,
		"po_no":              po.PoNo,
		"revision_id":        po.CurrentRevisionID,
		"revision_no":        po.RevisionNo,
		"snapshot_hash":      po.SnapshotHash,
		"total_vnd":          vndStr(po.TotalVnd),
		"required_approvals": reqApprovals,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := loadPurchaseOrderDetail(ctx, tx, po.ID)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func approvePurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in ApprovalDecisionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	in.SnapshotHash = strings.TrimSpace(in.SnapshotHash)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 || in.SnapshotHash == "" {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if po.Version != req.Version {
		return command.Result{}, nil, command.Stale(po.Version)
	}
	if po.Status != "SUBMITTED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	if in.SnapshotHash != po.SnapshotHash {
		return command.Result{}, nil, command.Problem("APPROVAL_INVALIDATED", 409)
	}
	// Strict Separation of Duties (INV-13, AT-18).
	if req.Actor == po.CreatedBy || req.Actor == po.LastEditedBy || (po.SubmittedBy.Valid && req.Actor == uuidVal(po.SubmittedBy)) {
		return command.Result{}, nil, command.Problem("SELF_APPROVAL_DENIED", 403)
	}
	if err := checkBackingOffersValid(ctx, tx, po.CurrentRevisionID); err != nil {
		return command.Result{}, nil, err
	}

	steps, err := tx.Queries().LockPOApprovalStepsByRevision(ctx, po.CurrentRevisionID)
	if err != nil {
		return command.Result{}, nil, err
	}
	var nextStep *q.LockPOApprovalStepsByRevisionRow
	approvedCount := int32(0)
	for i := range steps {
		st := steps[i]
		if st.Status == "APPROVED" {
			approvedCount++
			if st.ApproverID.Valid && uuidVal(st.ApproverID) == req.Actor {
				return command.Result{}, nil, command.Problem("DUPLICATE_APPROVER", 409)
			}
		}
		if st.Status == "PENDING" && nextStep == nil {
			nextStep = &steps[i]
		}
	}
	if nextStep == nil {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}

	if err := tx.Queries().DecidePOApprovalStep(ctx, q.DecidePOApprovalStepParams{
		Status:     "APPROVED",
		ApproverID: pgUUIDFromStr(req.Actor),
		Reason:     pgtype.Text{String: in.Reason, Valid: true},
		ID:         nextStep.ID,
	}); err != nil {
		return command.Result{}, nil, err
	}

	approvedCount++
	nextPOStatus := "SUBMITTED"
	if approvedCount >= po.RequiredApprovals {
		nextPOStatus = "APPROVED"
	}
	upd, err := tx.Queries().UpdatePurchaseOrderApprovalState(ctx, q.UpdatePurchaseOrderApprovalStateParams{
		Status:             nextPOStatus,
		CompletedApprovals: approvedCount,
		ID:                 po.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "purchase_order.approved.v1", "PURCHASE_ORDER", po.ID, upd.Version, nil, nil, tp, map[string]any{
		"purchase_order_id": po.ID,
		"po_no":             po.PoNo,
		"revision_id":       po.CurrentRevisionID,
		"snapshot_hash":     po.SnapshotHash,
		"approver_id":       req.Actor,
		"step_no":           nextStep.StepNo,
		"po_status":         nextPOStatus,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := loadPurchaseOrderDetail(ctx, tx, po.ID)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func rejectPurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ApprovalDecisionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 || strings.TrimSpace(in.SnapshotHash) == "" {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Version != req.Version {
		return command.Result{}, command.Stale(po.Version)
	}
	if po.Status != "SUBMITTED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if strings.TrimSpace(in.SnapshotHash) != po.SnapshotHash {
		return command.Result{}, command.Problem("APPROVAL_INVALIDATED", 409)
	}
	steps, err := tx.Queries().LockPOApprovalStepsByRevision(ctx, po.CurrentRevisionID)
	if err != nil {
		return command.Result{}, err
	}
	for _, st := range steps {
		if st.Status == "PENDING" {
			if err := tx.Queries().DecidePOApprovalStep(ctx, q.DecidePOApprovalStepParams{
				Status:     "REJECTED",
				ApproverID: pgUUIDFromStr(req.Actor),
				Reason:     pgtype.Text{String: in.Reason, Valid: true},
				ID:         st.ID,
			}); err != nil {
				return command.Result{}, err
			}
			break
		}
	}
	if _, err := tx.Queries().UpdatePurchaseOrderApprovalState(ctx, q.UpdatePurchaseOrderApprovalStateParams{
		Status:             "REJECTED",
		CompletedApprovals: po.CompletedApprovals,
		ID:                 po.ID,
	}); err != nil {
		return command.Result{}, err
	}
	return loadPurchaseOrderDetail(ctx, tx, po.ID)
}

func revisePurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ProcurementReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Version != req.Version {
		return command.Result{}, command.Stale(po.Version)
	}
	switch po.Status {
	case "SUBMITTED", "APPROVED", "REJECTED":
	default:
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if err := tx.Queries().InvalidatePOApprovalSteps(ctx, q.InvalidatePOApprovalStepsParams{
		Reason:          pgtype.Text{String: in.Reason, Valid: true},
		PurchaseOrderID: po.ID,
	}); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().UpdatePurchaseOrderHeader(ctx, q.UpdatePurchaseOrderHeaderParams{
		WarehouseID:       po.WarehouseID,
		CurrentRevisionID: po.CurrentRevisionID,
		RevisionNo:        po.RevisionNo,
		SnapshotHash:      po.SnapshotHash,
		SubtotalVnd:       po.SubtotalVnd,
		DiscountVnd:       po.DiscountVnd,
		NetTotalVnd:       po.NetTotalVnd,
		TaxVnd:            po.TaxVnd,
		ShippingVnd:       po.ShippingVnd,
		TotalVnd:          po.TotalVnd,
		RequiredApprovals: po.RequiredApprovals,
		Status:            "DRAFT",
		Notes:             po.Notes,
		LastEditedBy:      req.Actor,
		SubmittedBy:       pgtype.UUID{},
		SubmittedAt:       pgtype.Timestamptz{},
		ID:                po.ID,
	}); err != nil {
		return command.Result{}, err
	}
	return loadPurchaseOrderDetail(ctx, tx, po.ID)
}

func dispatchPurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in DispatchPurchaseOrderInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if po.Version != req.Version {
		return command.Result{}, nil, command.Stale(po.Version)
	}
	if po.Status != "APPROVED" && po.Status != "DISPATCH_PENDING" && po.Status != "DISPATCHED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	// AT-19: Re-verify backing offer validity before dispatch.
	if po.Status != "DISPATCHED" {
		if oerr := checkBackingOffersValid(ctx, tx, po.CurrentRevisionID); oerr != nil {
			return command.Result{}, nil, command.Problem("APPROVAL_INVALIDATED", 409)
		}
	}

	simKey := "sim:" + po.ID + ":" + po.CurrentRevisionID
	simRef := SimulationSupplierAdapter{}.ExternalRef(simKey)
	digestBytes := sha256.Sum256([]byte(po.ID + ":" + po.CurrentRevisionID + ":" + po.SnapshotHash))
	payloadDigest := hex.EncodeToString(digestBytes[:])

	existing, ferr := tx.Queries().FindDispatchAttemptByKey(ctx, simKey)
	var attemptView DispatchAttemptView
	reconciled := false
	nextPOStatus := "DISPATCHED"

	switch {
	case errors.Is(ferr, pgx.ErrNoRows):
		attStatus := "DISPATCHED"
		var errCode pgtype.Text
		if in.SimulateTimeout {
			attStatus = "DISPATCH_PENDING"
			nextPOStatus = "DISPATCH_PENDING"
			errCode = pgtype.Text{String: "SIMULATED_TIMEOUT", Valid: true}
		}
		inserted, ierr := tx.Queries().InsertDispatchAttempt(ctx, q.InsertDispatchAttemptParams{
			ID:              uuid.NewString(),
			TenantID:        tx.ID(),
			PurchaseOrderID: po.ID,
			RevisionID:      po.CurrentRevisionID,
			SimulationKey:   simKey,
			Status:          attStatus,
			ExternalRef:     pgtype.Text{String: simRef, Valid: true},
			PayloadDigest:   payloadDigest,
			ErrorCode:       errCode,
			AttemptedBy:     req.Actor,
		})
		if ierr != nil {
			return command.Result{}, nil, ierr
		}
		attemptView = buildDispatchAttemptView(inserted.ID, inserted.PurchaseOrderID, inserted.RevisionID, inserted.SimulationKey, inserted.Status, inserted.ExternalRef, inserted.PayloadDigest, inserted.ErrorCode, inserted.Simulation, inserted.AttemptedBy, inserted.CreatedAt, inserted.UpdatedAt)
	case ferr == nil && existing.Status == "DISPATCH_PENDING":
		// AT-20: Reconcile uncertain timeout to ONE deterministic SIM-PO-* reference.
		reconciled = true
		updatedAtt, uerr := tx.Queries().UpdateDispatchAttempt(ctx, q.UpdateDispatchAttemptParams{
			Status:      "DISPATCHED",
			ExternalRef: pgtype.Text{String: simRef, Valid: true},
			ErrorCode:   pgtype.Text{},
			ID:          existing.ID,
		})
		if uerr != nil {
			return command.Result{}, nil, uerr
		}
		attemptView = buildDispatchAttemptView(updatedAtt.ID, updatedAtt.PurchaseOrderID, updatedAtt.RevisionID, updatedAtt.SimulationKey, updatedAtt.Status, updatedAtt.ExternalRef, updatedAtt.PayloadDigest, updatedAtt.ErrorCode, updatedAtt.Simulation, updatedAtt.AttemptedBy, updatedAtt.CreatedAt, updatedAtt.UpdatedAt)
	case ferr == nil:
		attemptView = buildDispatchAttemptView(existing.ID, existing.PurchaseOrderID, existing.RevisionID, existing.SimulationKey, existing.Status, existing.ExternalRef, existing.PayloadDigest, existing.ErrorCode, existing.Simulation, existing.AttemptedBy, existing.CreatedAt, existing.UpdatedAt)
		poViewRow, gerr := tx.Queries().GetPurchaseOrderByID(ctx, po.ID)
		if gerr != nil {
			return command.Result{}, nil, gerr
		}
		res, ierr := command.Item(poViewRow.ID, poViewRow.Version, DispatchPurchaseOrderResultView{
			PurchaseOrder:    poViewFromGetRow(poViewRow),
			Attempt:          attemptView,
			Reconciled:       true,
			SimulationBanner: SimulationBanner,
		})
		return res, nil, ierr
	default:
		return command.Result{}, nil, ferr
	}

	upd, err := tx.Queries().UpdatePurchaseOrderDispatchState(ctx, q.UpdatePurchaseOrderDispatchStateParams{
		Status:      nextPOStatus,
		ExternalRef: pgtype.Text{String: simRef, Valid: true},
		ID:          po.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "purchase_order.dispatched.v1", "PURCHASE_ORDER", po.ID, upd.Version, nil, nil, tp, map[string]any{
		"purchase_order_id": po.ID,
		"po_no":             po.PoNo,
		"revision_id":       po.CurrentRevisionID,
		"attempt_id":        attemptView.ID,
		"external_ref":      simRef,
		"dispatch_status":   nextPOStatus,
		"simulation":        true,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	poViewRow, err := tx.Queries().GetPurchaseOrderByID(ctx, po.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := command.Item(poViewRow.ID, poViewRow.Version, DispatchPurchaseOrderResultView{
		PurchaseOrder:    poViewFromGetRow(poViewRow),
		Attempt:          attemptView,
		Reconciled:       reconciled,
		SimulationBanner: SimulationBanner,
	})
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func preservesAllocation(po q.LockPurchaseOrderRow, warehouse string, saved []q.ListPOLinesByRevisionRow, lines []computedLine) bool {
	if po.SourcePlanID.Valid && (warehouse != po.WarehouseID || len(saved) != len(lines)) {
		return false
	}
	for i, line := range lines {
		if !po.SourcePlanID.Valid {
			if line.reqLineID.Valid {
				return false
			}
			continue
		}
		old := saved[i]
		if !line.reqLineID.Valid || old.SourceRequestLineID != line.reqLineID ||
			old.SkuID != line.skuID || old.SkuRevisionID != line.skuRevisionID ||
			old.OrderUnit != line.orderUnit || old.BaseUnitsPerOrderPack != line.baseUnitsPack ||
			old.OfferID != line.offerID || old.OfferRevisionID != line.offerRevID || old.QtyPacks != line.qtyPacks {
			return false
		}
	}
	return true
}

func cancelPurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ProcurementReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if po.Version != req.Version {
		return command.Result{}, command.Stale(po.Version)
	}
	switch po.Status {
	case "DRAFT", "SUBMITTED", "APPROVED", "REJECTED":
	default:
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if err := tx.Queries().InvalidatePOApprovalSteps(ctx, q.InvalidatePOApprovalStepsParams{
		Reason:          pgtype.Text{String: in.Reason, Valid: true},
		PurchaseOrderID: po.ID,
	}); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().UpdatePurchaseOrderApprovalState(ctx, q.UpdatePurchaseOrderApprovalStateParams{
		Status:             "CANCELLED",
		CompletedApprovals: po.CompletedApprovals,
		ID:                 po.ID,
	}); err != nil {
		return command.Result{}, err
	}
	if err := releaseAllocations(ctx, tx, po); err != nil {
		return command.Result{}, err
	}
	return loadPurchaseOrderDetail(ctx, tx, po.ID)
}

func closePurchaseOrder(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in ProcurementReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if po.Version != req.Version {
		return command.Result{}, nil, command.Stale(po.Version)
	}
	checks, err := tx.Queries().GetPOClosureChecks(ctx, po.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	blockers := []string{}
	if po.Status != "RECEIVED" {
		blockers = append(blockers, "PO_NOT_FULLY_RECEIVED")
	}
	if checks.DraftReceipts > 0 {
		blockers = append(blockers, "OPEN_RECEIPTS_PENDING")
	}
	if checks.PendingReturns > 0 {
		blockers = append(blockers, "PENDING_RETURNS")
	}
	if checks.OpenInvoices > 0 {
		blockers = append(blockers, "UNACCEPTED_INVOICES")
	}
	if checks.AcceptedInvoices == 0 {
		blockers = append(blockers, "NO_ACCEPTED_INVOICE")
	}
	if _, err := tx.Queries().LockPOReceiptLotsForRead(ctx, po.ID); err != nil {
		return command.Result{}, nil, err
	}
	receiptLines, err := tx.Queries().ListEligibleReceiptLinesForPO(ctx, q.ListEligibleReceiptLinesForPOParams{
		PurchaseOrderID:  po.ID,
		ExcludeInvoiceID: uuid.Nil.String(),
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	for _, line := range receiptLines {
		if line.Unresolved || int64(line.EligiblePacks) != line.AlreadyAllocatedPacks {
			blockers = append(blockers, "UNRECONCILED_RECEIPTS")
			break
		}
	}
	if len(blockers) > 0 {
		return command.Result{}, nil, command.Problem("PO_CLOSURE_BLOCKED", 422)
	}
	upd, err := tx.Queries().UpdatePurchaseOrderApprovalState(ctx, q.UpdatePurchaseOrderApprovalStateParams{
		Status:             "CLOSED",
		CompletedApprovals: po.CompletedApprovals,
		ID:                 po.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "purchase_order.closed.v1", "PURCHASE_ORDER", po.ID, upd.Version, nil, nil, tp, map[string]any{
		"purchase_order_id":      po.ID,
		"po_no":                  po.PoNo,
		"closed_by":              req.Actor,
		"received_packs":         checks.PostedReceivedPacks,
		"accepted_invoice_count": checks.AcceptedInvoices,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	poViewRow, err := tx.Queries().GetPurchaseOrderByID(ctx, po.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := command.Item(poViewRow.ID, poViewRow.Version, PurchaseOrderCloseResultView{
		PurchaseOrder:        poViewFromGetRow(poViewRow),
		ReceivedPacks:        checks.PostedReceivedPacks,
		AcceptedInvoiceCount: checks.AcceptedInvoices,
		BlockingReasons:      []string{},
	})
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func listPendingApprovals(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if statusFilter == "" {
		statusFilter = "PENDING"
	}
	switch statusFilter {
	case "PENDING", "APPROVED", "REJECTED", "INVALIDATED":
	default:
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
	rows, err := tx.Queries().ListPendingApprovalQueue(ctx, q.ListPendingApprovalQueueParams{
		ActorID:      req.Actor,
		StatusFilter: statusFilter,
		AfterID:      after,
		PageSize:     limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		canApprove := r.Status == "PENDING"
		var blockReason *string
		if req.Actor == r.CreatedBy || req.Actor == r.LastEditedBy || (r.SubmittedBy.Valid && req.Actor == uuidVal(r.SubmittedBy)) {
			canApprove = false
			br := "SELF_APPROVAL_DENIED"
			blockReason = &br
		} else if canApprove && r.AlreadyApproved {
			canApprove = false
			br := "DUPLICATE_APPROVER"
			blockReason = &br
		}
		item := ApprovalQueueItemView{
			StepID:             r.StepID,
			PurchaseOrderID:    r.PurchaseOrderID,
			PoNo:               r.PoNo,
			PoVersion:          r.PoVersion,
			RevisionID:         r.RevisionID,
			RevisionNo:         r.RevisionNo,
			SnapshotHash:       r.SnapshotHash,
			SupplierName:       r.SupplierName,
			WarehouseName:      r.WarehouseName,
			TotalVnd:           vndStr(r.TotalVnd),
			StepNo:             r.StepNo,
			RequiredApprovals:  r.RequiredApprovals,
			CompletedApprovals: r.CompletedApprovals,
			RequiredRole:       r.RequiredRole,
			Status:             r.Status,
			SubmittedBy:        uuidPtr(r.SubmittedBy),
			SubmittedAt:        tsPtr(r.SubmittedAt),
			CanApprove:         canApprove,
			BlockReason:        blockReason,
		}
		b, merr := json.Marshal(item)
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func poViewFromGetRow(r q.GetPurchaseOrderByIDRow) PurchaseOrderView {
	return buildPOView(r.ID, r.PoNo, r.Version, r.RevisionNo, r.CurrentRevisionID, r.SnapshotHash, r.SupplierID, r.SupplierCode, r.SupplierName, r.WarehouseID, r.WarehouseName, r.SourceRequestID, r.Status, r.Currency, r.SubtotalVnd, r.DiscountVnd, r.NetTotalVnd, r.TaxVnd, r.ShippingVnd, r.TotalVnd, r.RequiredApprovals, r.CompletedApprovals, r.ExternalRef, r.CreatedBy, r.LastEditedBy, r.SubmittedBy, r.SubmittedAt, r.ApprovedAt, r.DispatchedAt, r.Notes, r.CreatedAt, r.UpdatedAt)
}

func poViewFromListRow(r q.ListPurchaseOrdersRow) PurchaseOrderView {
	return buildPOView(r.ID, r.PoNo, r.Version, r.RevisionNo, r.CurrentRevisionID, r.SnapshotHash, r.SupplierID, r.SupplierCode, r.SupplierName, r.WarehouseID, r.WarehouseName, r.SourceRequestID, r.Status, r.Currency, r.SubtotalVnd, r.DiscountVnd, r.NetTotalVnd, r.TaxVnd, r.ShippingVnd, r.TotalVnd, r.RequiredApprovals, r.CompletedApprovals, r.ExternalRef, r.CreatedBy, r.LastEditedBy, r.SubmittedBy, r.SubmittedAt, r.ApprovedAt, r.DispatchedAt, r.Notes, r.CreatedAt, r.UpdatedAt)
}

func poViewFromRequestRow(r q.ListPurchaseOrdersByRequestRow) PurchaseOrderView {
	return buildPOView(r.ID, r.PoNo, r.Version, r.RevisionNo, r.CurrentRevisionID, r.SnapshotHash, r.SupplierID, r.SupplierCode, r.SupplierName, r.WarehouseID, r.WarehouseName, r.SourceRequestID, r.Status, r.Currency, r.SubtotalVnd, r.DiscountVnd, r.NetTotalVnd, r.TaxVnd, r.ShippingVnd, r.TotalVnd, r.RequiredApprovals, r.CompletedApprovals, r.ExternalRef, r.CreatedBy, r.LastEditedBy, r.SubmittedBy, r.SubmittedAt, r.ApprovedAt, r.DispatchedAt, r.Notes, r.CreatedAt, r.UpdatedAt)
}

func buildPOView(id, poNo string, version, revNo int64, curRevID, snapHash, supID, supCode, supName, whID, whName string, srcReqID pgtype.UUID, status, currency string, sub, disc, net, tax, ship, tot int64, reqApp, compApp int32, extRef pgtype.Text, createdBy, lastEditedBy string, subBy pgtype.UUID, subAt, appAt, dispAt pgtype.Timestamptz, notes pgtype.Text, createdAt, updatedAt pgtype.Timestamptz) PurchaseOrderView {
	return PurchaseOrderView{
		ID:                 id,
		PoNo:               poNo,
		Version:            version,
		RevisionNo:         revNo,
		CurrentRevisionID:  curRevID,
		SnapshotHash:       snapHash,
		SupplierID:         supID,
		SupplierCode:       supCode,
		SupplierName:       supName,
		WarehouseID:        whID,
		WarehouseName:      whName,
		SourceRequestID:    uuidPtr(srcReqID),
		Status:             status,
		Currency:           currency,
		SubtotalVnd:        vndStr(sub),
		DiscountVnd:        vndStr(disc),
		NetTotalVnd:        vndStr(net),
		TaxVnd:             vndStr(tax),
		ShippingVnd:        vndStr(ship),
		TotalVnd:           vndStr(tot),
		RequiredApprovals:  reqApp,
		CompletedApprovals: compApp,
		ExternalRef:        textPtr(extRef),
		SimulationBanner:   SimulationBanner,
		CreatedBy:          createdBy,
		LastEditedBy:       lastEditedBy,
		SubmittedBy:        uuidPtr(subBy),
		SubmittedAt:        tsPtr(subAt),
		ApprovedAt:         tsPtr(appAt),
		DispatchedAt:       tsPtr(dispAt),
		Notes:              textPtr(notes),
		CreatedAt:          tsStr(createdAt),
		UpdatedAt:          tsStr(updatedAt),
	}
}

func poRevisionView(r q.GetPORevisionByIDRow) PurchaseOrderRevisionView {
	return PurchaseOrderRevisionView{
		ID:                r.ID,
		PurchaseOrderID:   r.PurchaseOrderID,
		RevisionNo:        r.RevisionNo,
		SnapshotHash:      r.SnapshotHash,
		FormulaVersion:    r.FormulaVersion,
		Currency:          r.Currency,
		SubtotalVnd:       vndStr(r.SubtotalVnd),
		DiscountVnd:       vndStr(r.DiscountVnd),
		NetTotalVnd:       vndStr(r.NetTotalVnd),
		TaxVnd:            vndStr(r.TaxVnd),
		ShippingVnd:       vndStr(r.ShippingVnd),
		TotalVnd:          vndStr(r.TotalVnd),
		RequiredApprovals: r.RequiredApprovals,
		ApprovalPolicyID:  uuidPtr(r.ApprovalPolicyID),
		CreatedBy:         r.CreatedBy,
		CreatedAt:         tsStr(r.CreatedAt),
	}
}

func poLineView(l q.ListPOLinesByRevisionRow) PurchaseOrderLineView {
	return PurchaseOrderLineView{
		ID:                    l.ID,
		PurchaseOrderID:       l.PurchaseOrderID,
		RevisionID:            l.RevisionID,
		LineNo:                l.LineNo,
		SkuID:                 l.SkuID,
		SkuRevisionID:         l.SkuRevisionID,
		SkuCode:               l.SkuCode,
		SkuName:               l.SkuName,
		OfferID:               uuidPtr(l.OfferID),
		OfferRevisionID:       uuidPtr(l.OfferRevisionID),
		SourceRequestLineID:   uuidPtr(l.SourceRequestLineID),
		OrderUnit:             l.OrderUnit,
		BaseUnitsPerOrderPack: l.BaseUnitsPerOrderPack,
		QtyPacks:              l.QtyPacks,
		BaseUnits:             l.BaseUnits,
		UnitPriceVnd:          vndStr(l.UnitPriceVnd),
		TaxBps:                l.TaxBps,
		DiscountVnd:           vndStr(l.DiscountVnd),
		LineSubtotalVnd:       vndStr(l.LineSubtotalVnd),
		LineNetVnd:            vndStr(l.LineNetVnd),
		LineTaxVnd:            vndStr(l.LineTaxVnd),
		LineTotalVnd:          vndStr(l.LineTotalVnd),
		Notes:                 textPtr(l.Notes),
	}
}

func poStepView(s q.ListPOApprovalStepsByRevisionRow) PurchaseOrderApprovalStepView {
	return PurchaseOrderApprovalStepView{
		ID:              s.ID,
		PurchaseOrderID: s.PurchaseOrderID,
		RevisionID:      s.RevisionID,
		StepNo:          s.StepNo,
		RequiredRole:    s.RequiredRole,
		Status:          s.Status,
		ApproverID:      uuidPtr(s.ApproverID),
		ApproverName:    textPtr(s.ApproverName),
		Reason:          textPtr(s.Reason),
		DecidedAt:       tsPtr(s.DecidedAt),
	}
}

func dispatchAttemptView(a q.ListDispatchAttemptsByPORow) DispatchAttemptView {
	return buildDispatchAttemptView(a.ID, a.PurchaseOrderID, a.RevisionID, a.SimulationKey, a.Status, a.ExternalRef, a.PayloadDigest, a.ErrorCode, a.Simulation, a.AttemptedBy, a.CreatedAt, a.UpdatedAt)
}

func buildDispatchAttemptView(id, poID, revID, simKey, status string, extRef pgtype.Text, digest string, errCode pgtype.Text, sim bool, attemptedBy string, createdAt, updatedAt pgtype.Timestamptz) DispatchAttemptView {
	return DispatchAttemptView{
		ID:              id,
		PurchaseOrderID: poID,
		RevisionID:      revID,
		SimulationKey:   simKey,
		Status:          status,
		ExternalRef:     textPtr(extRef),
		PayloadDigest:   digest,
		ErrorCode:       textPtr(errCode),
		Simulation:      sim,
		AttemptedBy:     attemptedBy,
		CreatedAt:       tsStr(createdAt),
		UpdatedAt:       tsStr(updatedAt),
	}
}
