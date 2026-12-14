package procurement

import (
	"context"
	"sort"
	"strings"
	"time"

	"github.com/google/uuid"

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

	pr, err := tx.Queries().GetPurchaseRequestByID(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	lines, err := tx.Queries().ListPurchaseRequestLines(ctx, pr.ID)
	if err != nil {
		return command.Result{}, err
	}
	skuIDs := make([]string, 0, len(lines))
	skuSet := map[string]struct{}{}
	for _, l := range lines {
		if _, ok := skuSet[l.SkuID]; !ok {
			skuSet[l.SkuID] = struct{}{}
			skuIDs = append(skuIDs, l.SkuID)
		}
	}
	offersBySKU := map[string][]q.ListCandidateOffersForSkusRow{}
	if len(skuIDs) > 0 {
		candRows, cerr := tx.Queries().ListCandidateOffersForSkus(ctx, skuIDs)
		if cerr != nil {
			return command.Result{}, cerr
		}
		for _, c := range candRows {
			offersBySKU[c.SkuID] = append(offersBySKU[c.SkuID], c)
		}
	}

	overridesByLine := map[string][]SourcingPreviewAllocationOverride{}
	for _, ov := range in.Allocations {
		overridesByLine[ov.RequestLineID] = append(overridesByLine[ov.RequestLineID], ov)
	}

	previewLines := make([]SourcingPreviewLineView, 0, len(lines))
	var subtotalAll, discountAll, netAll, taxAll, shippingAll, totalAll money.VndAmount
	suppliersUsed := map[string]struct{}{}
	planWarnings := []string{}

	for _, l := range lines {
		rawCands := offersBySKU[l.SkuID]
		cands := make([]SourcingCandidateOfferView, 0, len(rawCands))
		candMap := map[string]q.ListCandidateOffersForSkusRow{}
		for _, rc := range rawCands {
			cv := evaluateCandidateOffer(rc, l, asOf, l.RemainingPacks)
			cands = append(cands, cv)
			candMap[rc.OfferRevisionID] = rc
		}
		sort.SliceStable(cands, func(i, j int) bool {
			if cands[i].Eligible != cands[j].Eligible {
				return cands[i].Eligible
			}
			if (in.Strategy == "FASTEST_LEAD" || in.Strategy == "FASTEST_LEAD_TIME") && cands[i].LeadDays != cands[j].LeadDays {
				return cands[i].LeadDays < cands[j].LeadDays
			}
			pi, _ := parseVND(cands[i].PriceVndPerOrderPack)
			pj, _ := parseVND(cands[j].PriceVndPerOrderPack)
			if pi != pj {
				return pi < pj
			}
			if cands[i].LeadDays != cands[j].LeadDays {
				return cands[i].LeadDays < cands[j].LeadDays
			}
			return cands[i].OfferID < cands[j].OfferID
		})

		proposed := []SourcingAllocationItemView{}
		lineWarnings := []string{}
		rem := l.RemainingPacks

		if ovs, hasOv := overridesByLine[l.ID]; hasOv && len(ovs) > 0 {
			for _, ov := range ovs {
				rc, ok := candMap[ov.OfferRevisionID]
				if !ok || ov.AllocatedPacks <= 0 {
					lineWarnings = append(lineWarnings, "INVALID_OVERRIDE_OFFER")
					continue
				}
				alloc := ov.AllocatedPacks
				if alloc > rem {
					alloc = rem
				}
				if alloc <= 0 {
					continue
				}
				sub, net, tax, tot, merr := money.LineBreakdown(money.VndAmount(rc.PriceVndPerOrderPack), int64(alloc), 0, int64(rc.TaxBps))
				if merr != nil {
					return command.Result{}, command.Problem("INVALID", 422)
				}
				proposed = append(proposed, SourcingAllocationItemView{
					RequestLineID:        l.ID,
					SkuID:                l.SkuID,
					OfferID:              rc.OfferID,
					OfferRevisionID:      rc.OfferRevisionID,
					SupplierID:           rc.SupplierID,
					SupplierName:         rc.SupplierName,
					AllocatedPacks:       alloc,
					PriceVndPerOrderPack: vndStr(rc.PriceVndPerOrderPack),
					TaxBps:               rc.TaxBps,
					LineSubtotalVnd:      vndStr(int64(sub)),
					LineTaxVnd:           vndStr(int64(tax)),
					LineTotalVnd:         vndStr(int64(tot)),
					LeadDays:             rc.LeadDays,
				})
				rem -= alloc
				suppliersUsed[rc.SupplierID] = struct{}{}
				subtotalAll, _ = money.CheckedAdd(subtotalAll, sub)
				netAll, _ = money.CheckedAdd(netAll, net)
				taxAll, _ = money.CheckedAdd(taxAll, tax)
				totalAll, _ = money.CheckedAdd(totalAll, tot)
			}
		} else {
			for _, cv := range cands {
				if !cv.Eligible || rem <= 0 {
					continue
				}
				rc := candMap[cv.OfferRevisionID]
				alloc := rem
				if rc.AvailableQtySnapshot.Valid && rc.AvailableQtySnapshot.Int32 < alloc {
					alloc = rc.AvailableQtySnapshot.Int32
				}
				if alloc < rc.Moq {
					continue
				}
				if cv.AvailabilityUnknown {
					lineWarnings = append(lineWarnings, "AVAILABILITY_UNKNOWN")
				}
				sub, net, tax, tot, merr := money.LineBreakdown(money.VndAmount(rc.PriceVndPerOrderPack), int64(alloc), 0, int64(rc.TaxBps))
				if merr != nil {
					return command.Result{}, command.Problem("INVALID", 422)
				}
				proposed = append(proposed, SourcingAllocationItemView{
					RequestLineID:        l.ID,
					SkuID:                l.SkuID,
					OfferID:              rc.OfferID,
					OfferRevisionID:      rc.OfferRevisionID,
					SupplierID:           rc.SupplierID,
					SupplierName:         rc.SupplierName,
					AllocatedPacks:       alloc,
					PriceVndPerOrderPack: vndStr(rc.PriceVndPerOrderPack),
					TaxBps:               rc.TaxBps,
					LineSubtotalVnd:      vndStr(int64(sub)),
					LineTaxVnd:           vndStr(int64(tax)),
					LineTotalVnd:         vndStr(int64(tot)),
					LeadDays:             rc.LeadDays,
				})
				rem -= alloc
				suppliersUsed[rc.SupplierID] = struct{}{}
				subtotalAll, _ = money.CheckedAdd(subtotalAll, sub)
				netAll, _ = money.CheckedAdd(netAll, net)
				taxAll, _ = money.CheckedAdd(taxAll, tax)
				totalAll, _ = money.CheckedAdd(totalAll, tot)
			}
		}
		if rem > 0 {
			lineWarnings = append(lineWarnings, "PARTIAL_ALLOCATION")
			planWarnings = append(planWarnings, "UNALLOCATED_DEMAND")
		}
		previewLines = append(previewLines, SourcingPreviewLineView{
			RequestLineID:       l.ID,
			SkuID:               l.SkuID,
			SkuCode:             l.SkuCode,
			SkuName:             l.SkuName,
			RequestedPacks:      l.RequestedPacks,
			RemainingPacks:      l.RemainingPacks,
			Candidates:          cands,
			ProposedAllocations: proposed,
			UnallocatedPacks:    rem,
			Warnings:            lineWarnings,
		})
	}

	return command.Item(pr.ID, pr.Version, SourcingPlanPreviewView{
		RequestID:     pr.ID,
		Strategy:      in.Strategy,
		AsOfDate:      asOf.Format(time.DateOnly),
		Lines:         previewLines,
		SubtotalVnd:   vndStr(int64(subtotalAll)),
		DiscountVnd:   vndStr(int64(discountAll)),
		NetTotalVnd:   vndStr(int64(netAll)),
		TaxVnd:        vndStr(int64(taxAll)),
		ShippingVnd:   vndStr(int64(shippingAll)),
		TotalVnd:      vndStr(int64(totalAll)),
		SupplierCount: int64(len(suppliersUsed)),
		Warnings:      planWarnings,
	})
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
	if len(in.Allocations) == 0 {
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
	type resolvedAlloc struct {
		alloc   CommitSourcingAllocationInput
		line    q.LockPurchaseRequestLinesOrderedRow
		offer   q.GetOfferRevisionForProcurementRow
		sub     money.VndAmount
		net     money.VndAmount
		tax     money.VndAmount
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
		sub, net, tax, tot, merr := money.LineBreakdown(money.VndAmount(off.PriceVndPerOrderPack), int64(a.AllocatedPacks), 0, int64(off.TaxBps))
		if merr != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		planTotal, merr = money.CheckedAdd(planTotal, tot)
		if merr != nil {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		ra := resolvedAlloc{alloc: a, line: ll, offer: off, sub: sub, net: net, tax: tax, lineTot: tot}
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
	planRow, err := saveAllocations(ctx, tx, q.InsertSourcingPlanParams{
		RequestID: pr.ID, Strategy: in.Strategy, TotalVnd: int64(planTotal),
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
				DiscountVnd:         "0",
			})
		}
		poID, perr := insertDraftPO(ctx, tx, req.Actor, sid, pr.WarehouseID, pgUUIDFromStr(pr.ID), pgUUIDFromStr(planID), 0, toPGText(in.Notes), poLinesIn)
		if perr != nil {
			return command.Result{}, perr
		}
		poRow, gerr := tx.Queries().GetPurchaseOrderByID(ctx, poID)
		if gerr != nil {
			return command.Result{}, gerr
		}
		createdPOs = append(createdPOs, poViewFromGetRow(poRow))
	}

	updatedPR, err := tx.Queries().GetPurchaseRequestByID(ctx, pr.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updatedPR.ID, updatedPR.Version, SourcingCommitResultView{
		Plan: SourcingPlanSummaryView{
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
