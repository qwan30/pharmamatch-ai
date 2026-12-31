package procurement

import (
	"context"
	"sort"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/money"
)

func evaluateCandidateOffer(c q.ListCandidateOffersForSkusRow, line q.ListPurchaseRequestLinesRow, asOf time.Time, desiredPacks int32) SourcingCandidateOfferView {
	reasons := []string{}
	if c.OfferStatus != "ACTIVE" {
		reasons = append(reasons, "OFFER_INACTIVE")
	}
	if c.SupplierStatus != "ACTIVE" {
		reasons = append(reasons, "SUPPLIER_INACTIVE")
	}
	if c.SkuStatus != "ACTIVE" || c.SkuRevisionID != c.SkuCurrentRevisionID {
		reasons = append(reasons, "SKU_INACTIVE_OR_STALE")
	}
	if c.ValidFrom.Valid && asOf.Before(c.ValidFrom.Time.UTC().Truncate(24*time.Hour)) {
		reasons = append(reasons, "OFFER_NOT_YET_VALID")
	}
	if c.ValidTo.Valid && asOf.After(c.ValidTo.Time.UTC().Truncate(24*time.Hour)) {
		reasons = append(reasons, "OFFER_EXPIRED")
	}
	if c.OrderUnit != line.OrderUnit || c.BaseUnitsPerOrderPack != line.BaseUnitsPerOrderPack {
		reasons = append(reasons, "PACK_MISMATCH")
	}
	if desiredPacks > 0 && c.Moq > desiredPacks {
		reasons = append(reasons, "MOQ_EXCEEDS_DEMAND")
	}
	availUnknown := !c.AvailableQtySnapshot.Valid
	if c.AvailableQtySnapshot.Valid && c.AvailableQtySnapshot.Int32 == 0 {
		reasons = append(reasons, "OUT_OF_STOCK")
	}

	return SourcingCandidateOfferView{
		OfferID:               c.OfferID,
		OfferRevisionID:       c.OfferRevisionID,
		SupplierID:            c.SupplierID,
		SupplierCode:          c.SupplierCode,
		SupplierName:          c.SupplierName,
		SkuID:                 c.SkuID,
		SkuRevisionID:         c.SkuRevisionID,
		OrderUnit:             c.OrderUnit,
		BaseUnitsPerOrderPack: c.BaseUnitsPerOrderPack,
		PriceVndPerOrderPack:  vndStr(c.PriceVndPerOrderPack),
		TaxBps:                c.TaxBps,
		DiscountVnd:           vndStr(c.DiscountVnd),
		ShippingVnd:           vndStr(c.ShippingVnd),
		Moq:                   c.Moq,
		AvailableQtySnapshot:  int4Ptr(c.AvailableQtySnapshot),
		LeadDays:              c.LeadDays,
		ValidFrom:             dateStr(c.ValidFrom),
		ValidTo:               dateStr(c.ValidTo),
		Eligible:              len(reasons) == 0,
		IneligibilityReasons:  reasons,
		AvailabilityUnknown:   availUnknown,
	}
}

func sourcingDay(now time.Time) time.Time {
	year, month, day := now.In(vnZone).Date()
	return time.Date(year, month, day, 0, 0, 0, 0, time.UTC)
}

func previewSourcingPlan(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	in := SourcingPreviewInput{Strategy: "LOWEST_TOTAL_VND"}
	if len(req.Body) > 0 {
		if err := command.Decode(req.Body, &in); err != nil {
			return command.Result{}, err
		}
	}
	if in.Strategy == "" {
		in.Strategy = "LOWEST_TOTAL_VND"
	}
	switch in.Strategy {
	case "LOWEST_TOTAL_VND", "FASTEST_LEAD", "MANUAL", "LOWEST_LANDED_COST", "FASTEST_LEAD_TIME", "BALANCED":
	default:
		return command.Result{}, command.Problem("INVALID", 422)
	}
	asOf := time.Now().UTC().Truncate(24 * time.Hour)
	if in.AsOfDate != nil && strings.TrimSpace(*in.AsOfDate) != "" {
		parsed, err := time.Parse(time.DateOnly, strings.TrimSpace(*in.AsOfDate))
		if err != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		asOf = parsed
	}

	limit, err := decisionLimit(in.Strategy, in.BudgetVnd)
	if err != nil {
		return command.Result{}, err
	}
	if limit > 0 && (in.AsOfDate != nil || len(in.Allocations) > 0) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if limit > 0 {
		asOf = sourcingDay(time.Now())
	}
	p, err := sourceDecision(ctx, tx, req.ID, in, asOf, limit)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(p.RequestID, p.RequestVersion, p)
}

func commitSourcingPlan(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CommitSourcingPlanInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	if in.Strategy == "" {
		in.Strategy = "MANUAL"
	}
	switch in.Strategy {
	case "LOWEST_TOTAL_VND", "FASTEST_LEAD", "MANUAL", "LOWEST_LANDED_COST", "FASTEST_LEAD_TIME", "BALANCED":
	default:
		return command.Result{}, command.Problem("INVALID", 422)
	}
	limit, err := decisionLimit(in.Strategy, in.BudgetVnd)
	if err != nil {
		return command.Result{}, err
	}
	if (limit > 0) != (in.RecommendationHash != nil) || len(in.Allocations) > 200 || len(in.Allocations) == 0 {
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

	lineIDSet := map[string]struct{}{}
	for _, a := range in.Allocations {
		if uuid.Validate(a.RequestLineID) != nil || uuid.Validate(a.OfferID) != nil || uuid.Validate(a.OfferRevisionID) != nil || a.AllocatedPacks < 1 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		lineIDSet[a.RequestLineID] = struct{}{}
	}
	lineIDs := make([]string, 0, len(lineIDSet))
	for id := range lineIDSet {
		lineIDs = append(lineIDs, id)
	}
	sort.Strings(lineIDs)

	// Lock all referenced purchase_request_lines in ascending UUID order (AT-17).
	lockedLines, err := tx.Queries().LockPurchaseRequestLinesOrdered(ctx, q.LockPurchaseRequestLinesOrderedParams{
		RequestID: pr.ID,
		LineIds:   lineIDs,
	})
	if err != nil {
		return command.Result{}, err
	}
	if len(lockedLines) != len(lineIDs) {
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
	lineByID := map[string]q.LockPurchaseRequestLinesOrderedRow{}
	addByLine := map[string]int32{}
	for _, ll := range lockedLines {
		lineByID[ll.ID] = ll
	}
	for _, a := range in.Allocations {
		ll := lineByID[a.RequestLineID]
		if a.AllocatedPacks > ll.RequestedPacks-ll.AllocatedPacks-addByLine[a.RequestLineID] {
			return command.Result{}, command.Problem("ALLOCATION_EXCEEDED", 409)
		}
		addByLine[a.RequestLineID] += a.AllocatedPacks
	}

	today := time.Now().UTC().Truncate(24 * time.Hour)
	var expectedTotal string
	if limit > 0 {
		today = sourcingDay(time.Now())
		expectedTotal, err = verifyDecision(ctx, tx, pr.ID, in, today, limit)
		if err != nil {
			return command.Result{}, err
		}
	}
	freight := map[string]amount{}
	used := map[string]bool{}
	type resolvedAlloc struct {
		alloc   CommitSourcingAllocationInput
		line    q.LockPurchaseRequestLinesOrderedRow
		offer   q.GetOfferRevisionForProcurementRow
		lineTot money.VndAmount
	}
	resolved := make([]resolvedAlloc, 0, len(in.Allocations))
	var planTotal money.VndAmount
	bySupplier := map[string][]resolvedAlloc{}

	for _, a := range in.Allocations {
		ll := lineByID[a.RequestLineID]
		off, oerr := tx.Queries().GetOfferRevisionForProcurement(ctx, q.GetOfferRevisionForProcurementParams{
			ID:   a.OfferID,
			ID_2: a.OfferRevisionID,
		})
		if oerr != nil {
			return command.Result{}, oerr
		}
		if off.SkuID != ll.SkuID {
			return command.Result{}, command.Problem("SKU_MISMATCH", 409)
		}
		if off.OfferStatus != "ACTIVE" || off.SupplierStatus != "ACTIVE" || off.SkuStatus != "ACTIVE" {
			return command.Result{}, command.Problem("OFFER_INACTIVE", 409)
		}
		if (off.ValidFrom.Valid && today.Before(off.ValidFrom.Time.UTC().Truncate(24*time.Hour))) ||
			(off.ValidTo.Valid && today.After(off.ValidTo.Time.UTC().Truncate(24*time.Hour))) {
			return command.Result{}, command.Problem("OFFER_EXPIRED", 422)
		}
		if a.AllocatedPacks < off.Moq {
			return command.Result{}, command.Problem("MOQ_NOT_MET", 422)
		}
		if off.OrderUnit != ll.OrderUnit || off.BaseUnitsPerOrderPack != ll.BaseUnitsPerOrderPack {
			return command.Result{}, command.Problem("PACK_MISMATCH", 422)
		}
		if off.CurrentRevisionID != a.OfferRevisionID || off.SkuRevisionID != ll.SkuRevisionID || off.SkuCurrentRevisionID != off.SkuRevisionID {
			return command.Result{}, command.Problem("OFFER_STALE", 409)
		}
		if used[a.OfferRevisionID] {
			return command.Result{}, command.Problem("ALLOCATION_EXCEEDED", 409)
		}
		used[a.OfferRevisionID] = true
		if off.AvailableQtySnapshot.Valid && a.AllocatedPacks > off.AvailableQtySnapshot.Int32 {
			return command.Result{}, command.Problem("ALLOCATION_EXCEEDED", 409)
		}
		priced, merr := priceTerms(off.PriceVndPerOrderPack, off.DiscountVnd, off.ShippingVnd, off.TaxBps, a.AllocatedPacks)
		if merr != nil {
			return command.Result{}, merr
		}
		freight[off.SupplierID], merr = money.CheckedAdd(freight[off.SupplierID], priced.freight)
		if merr != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		planTotal, merr = money.CheckedAdd(planTotal, priced.landed)
		if merr != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		ra := resolvedAlloc{alloc: a, line: ll, offer: off, lineTot: priced.total}
		resolved = append(resolved, ra)
		bySupplier[off.SupplierID] = append(bySupplier[off.SupplierID], ra)
	}

	allocations := make([]q.InsertSourcingAllocationParams, 0, len(resolved))
	for _, ra := range resolved {
		allocations = append(allocations, q.InsertSourcingAllocationParams{
			RequestLineID:   ra.line.ID,
			SkuID:           ra.line.SkuID,
			OfferID:         ra.offer.OfferID,
			OfferRevisionID: ra.offer.OfferRevisionID,
			SupplierID:      ra.offer.SupplierID,
			AllocatedPacks:  ra.alloc.AllocatedPacks,
			UnitPriceVnd:    ra.offer.PriceVndPerOrderPack,
			TaxBps:          ra.offer.TaxBps,
			LineTotalVnd:    int64(ra.lineTot),
		})
	}
	if limit > 0 && (int64(planTotal) > limit || expectedTotal != vndStr(int64(planTotal))) {
		return command.Result{}, command.Problem("RECOMMENDATION_STALE", 409)
	}
	planRow, err := saveAllocations(ctx, tx, q.InsertSourcingPlanParams{
		BudgetVnd: pgtype.Int8{Int64: limit, Valid: limit > 0}, RecommendationHash: toPGText(in.RecommendationHash), RequestID: pr.ID, Strategy: in.Strategy, TotalVnd: int64(planTotal),
		Notes: toPGText(in.Notes), CreatedBy: req.Actor,
	}, allocations)
	if err != nil {
		return command.Result{}, err
	}
	planID := planRow.ID

	supplierIDs := make([]string, 0, len(bySupplier))
	for sid := range bySupplier {
		supplierIDs = append(supplierIDs, sid)
	}
	sort.Strings(supplierIDs)

	var draftTotal amount
	createdPOs := make([]PurchaseOrderView, 0, len(supplierIDs))
	for _, sid := range supplierIDs {
		group := bySupplier[sid]
		poLinesIn := make([]PurchaseOrderLineInput, 0, len(group))
		for _, ra := range group {
			oid := ra.offer.OfferID
			orid := ra.offer.OfferRevisionID
			rlid := ra.line.ID
			poLinesIn = append(poLinesIn, PurchaseOrderLineInput{
				SkuID:               ra.line.SkuID,
				OfferID:             &oid,
				OfferRevisionID:     &orid,
				SourceRequestLineID: &rlid,
				QtyPacks:            ra.alloc.AllocatedPacks,
				UnitPriceVnd:        vndStr(ra.offer.PriceVndPerOrderPack),
				TaxBps:              ra.offer.TaxBps,
				DiscountVnd:         vndStr(ra.offer.DiscountVnd),
			})
		}
		poID, perr := insertDraftPO(ctx, tx, req.Actor, sid, pr.WarehouseID, pgUUIDFromStr(pr.ID), pgUUIDFromStr(planID), int64(freight[sid]), toPGText(in.Notes), poLinesIn)
		if perr != nil {
			return command.Result{}, perr
		}
		poRow, gerr := tx.Queries().GetPurchaseOrderByID(ctx, poID)
		if gerr != nil {
			return command.Result{}, gerr
		}
		draftTotal, err = money.CheckedAdd(draftTotal, amount(poRow.TotalVnd))
		if err != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		createdPOs = append(createdPOs, poViewFromGetRow(poRow))
	}

	if draftTotal != planTotal {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	var budget, hash string
	if limit > 0 {
		budget, hash = vndStr(limit), *in.RecommendationHash
	}
	updatedPR, err := tx.Queries().GetPurchaseRequestByID(ctx, pr.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updatedPR.ID, updatedPR.Version, SourcingCommitResultView{
		Plan: SourcingPlanSummaryView{
			BudgetVnd: budget, RecommendationHash: hash,
			ID:              planRow.ID,
			RequestID:       planRow.RequestID,
			Strategy:        planRow.Strategy,
			Status:          planRow.Status,
			TotalVnd:        vndStr(planRow.TotalVnd),
			AllocationCount: planRow.AllocationCount,
			CreatedBy:       planRow.CreatedBy,
			CreatedAt:       tsStr(planRow.CreatedAt),
		},
		PurchaseRequest:  prViewFromGetRow(updatedPR),
		PurchaseOrders:   createdPOs,
		AlreadyCommitted: false,
	})
}

// Both callers hold the request and its affected line locks until the PO is written.
func saveAllocations(ctx context.Context, tx *db.TenantTx, plan q.InsertSourcingPlanParams, allocations []q.InsertSourcingAllocationParams) (q.InsertSourcingPlanRow, error) {
	plan.ID, plan.TenantID, plan.AllocationCount = uuid.NewString(), tx.ID(), int32(len(allocations))
	saved, err := tx.Queries().InsertSourcingPlan(ctx, plan)
	if err != nil {
		return saved, err
	}
	for _, a := range allocations {
		a.TenantID, a.PlanID = tx.ID(), saved.ID
		if err := tx.Queries().InsertSourcingAllocation(ctx, a); err != nil {
			return saved, err
		}
		if err := tx.Queries().AddPurchaseRequestLineAllocation(ctx, q.AddPurchaseRequestLineAllocationParams{ID: a.RequestLineID, AllocatedPacks: a.AllocatedPacks}); err != nil {
			return saved, err
		}
	}
	return saved, refreshAllocationStatus(ctx, tx, plan.RequestID)
}

func refreshAllocationStatus(ctx context.Context, tx *db.TenantTx, requestID string) error {
	lines, err := tx.Queries().ListPurchaseRequestLines(ctx, requestID)
	if err != nil {
		return err
	}
	all, anyAllocated := len(lines) > 0, false
	for _, l := range lines {
		all = all && l.AllocatedPacks == l.RequestedPacks
		anyAllocated = anyAllocated || l.AllocatedPacks > 0
	}
	next := "OPEN"
	if all {
		next = "ALLOCATED"
	} else if anyAllocated {
		next = "PARTIALLY_ALLOCATED"
	}
	_, err = tx.Queries().UpdatePurchaseRequestStatus(ctx, q.UpdatePurchaseRequestStatusParams{ID: requestID, Status: next})
	return err
}

func releaseAllocations(ctx context.Context, tx *db.TenantTx, po q.LockPurchaseOrderRow) error {
	if !po.SourcePlanID.Valid {
		return nil
	}
	pr, err := tx.Queries().LockPurchaseRequest(ctx, uuidVal(po.SourceRequestID))
	if err != nil {
		return err
	}
	plan := uuidVal(po.SourcePlanID)
	affected, err := tx.Queries().ReleaseSupplierPlanAllocations(ctx, q.ReleaseSupplierPlanAllocationsParams{
		RequestID: pr.ID, PlanID: plan, SupplierID: po.SupplierID,
	})
	if err != nil {
		return err
	}
	if affected == 0 {
		return command.Problem("INVALID_STATE", 409)
	}
	if err := tx.Queries().CancelEmptySourcingPlan(ctx, plan); err != nil {
		return err
	}
	if pr.Status == "CANCELLED" || pr.Status == "CLOSED" {
		_, err = tx.Queries().UpdatePurchaseRequestStatus(ctx, q.UpdatePurchaseRequestStatusParams{ID: pr.ID, Status: pr.Status})
		return err
	}
	return refreshAllocationStatus(ctx, tx, pr.ID)
}
