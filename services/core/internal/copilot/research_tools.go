package copilot

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"slices"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/procurement"
)

const weeklyReadCap int32 = 50

var vnLocation = time.FixedZone("Asia/Ho_Chi_Minh", 7*60*60)

var researchTools = map[string]ToolSpec{
	"get_weekly_procurement_snapshot": {"", "procurement.read", "", "/purchase-requests/"},
	"optimize_weekly_procurement":     {"", "procurement.read", "", "/purchase-requests/"},
}

func weeklyAccess(perms []string) bool {
	return slices.Contains(perms, "procurement.read") && slices.Contains(perms, "catalog.read") && slices.Contains(perms, "inventory.read") && slices.Contains(perms, "document.read")
}

func researchToolNames(permissions []string) []string {
	base := make([]string, 0, len(researchTools))
	for name, spec := range researchTools {
		if slices.Contains(permissions, spec.Permission) {
			base = append(base, name)
		}
	}
	slices.Sort(base)
	return base
}

type weeklySnapshotArgs struct {
	WarehouseID  string  `json:"warehouseId"`
	WeekStartVN  string  `json:"weekStartVn"`
	BudgetCapVnd *int64  `json:"budgetCapVnd,omitempty"`
	AsOf         *string `json:"asOf,omitempty"`
}

func parseNeedByDate(value string) (*time.Time, error) {
	due, err := time.ParseInLocation("2006-01-02", value, vnLocation)
	if err != nil {
		return nil, err
	}
	return &due, nil
}

func parseWeeklyArgs(name string, raw json.RawMessage) (weeklySnapshotArgs, time.Time, int64, *command.Failure) {
	var args weeklySnapshotArgs
	invalid := command.Problem("INVALID", 422)
	if err := command.Decode(raw, &args); err != nil {
		return args, time.Time{}, 0, invalid
	}
	if len(args.WarehouseID) != 36 || uuid.Validate(args.WarehouseID) != nil {
		return args, time.Time{}, 0, invalid
	}
	if wk, err := time.Parse("2006-01-02", args.WeekStartVN); err != nil || wk.Weekday() != time.Monday {
		return args, time.Time{}, 0, invalid
	}
	asOf := time.Now().UTC()
	if args.AsOf != nil && *args.AsOf != "" {
		parsed, err := time.Parse(time.RFC3339, *args.AsOf)
		if err != nil {
			return args, time.Time{}, 0, invalid
		}
		asOf = parsed.UTC()
	}
	capVnd := procurement.MaxWeeklyBudgetVnd
	if args.BudgetCapVnd != nil {
		if name != "optimize_weekly_procurement" {
			return args, time.Time{}, 0, invalid
		}
		if *args.BudgetCapVnd < 1 || *args.BudgetCapVnd > procurement.MaxWeeklyBudgetVnd {
			return args, time.Time{}, 0, invalid
		}
		capVnd = *args.BudgetCapVnd
	}
	return args, asOf, capVnd, nil
}

func executeResearchTool(ctx context.Context, tx *db.TenantTx, name, actor string, arguments json.RawMessage, scope *ResearchAnalysisRequest) (ToolReply, error) {
	args, asOfUTC, capVnd, bad := parseWeeklyArgs(name, arguments)
	if bad != nil {
		return ToolReply{}, bad
	}
	request := ""
	if scope == nil || scope.WarehouseID == nil || scope.WeekStartVN == nil || args.WarehouseID != *scope.WarehouseID || args.WeekStartVN != *scope.WeekStartVN || args.AsOf != nil || name == "optimize_weekly_procurement" && capVnd != scope.BudgetCapVnd {
		return ToolReply{}, command.Problem("FORBIDDEN", 403)
	}
	if scope.RequestID != nil {
		request = *scope.RequestID
	}
	capVnd = scope.BudgetCapVnd
	reply := ToolReply{AsOf: asOfUTC, SourceRefs: []Source{}, Warnings: []string{}}
	member, err := tx.Queries().CheckMember(ctx, actor)
	if err != nil {
		return reply, err
	}
	perms := db.Permissions(member.Roles)
	hasAll := member.Status == "ACTIVE" && weeklyAccess(perms)

	if !hasAll {
		wh := args.WarehouseID
		wk := args.WeekStartVN
		pkt := procurement.WeeklyDecisionPacket{
			Status:         "FORBIDDEN",
			Certificate:    "CERTIFIED",
			Scope:          procurement.WeeklyScope{WarehouseID: &wh, WeekStartVN: &wk, AsOf: asOfUTC.Format(time.RFC3339)},
			AsOf:           asOfUTC.Format(time.RFC3339),
			BudgetCapVnd:   capVnd,
			Allocations:    []procurement.WeeklyAllocation{},
			Reasons:        []string{"MISSING_READ_PERMISSION"},
			PermittedScope: []string{},
			NextSteps:      []string{"Request procurement, catalog, inventory, and document read access."},
			EvidenceRefs:   []procurement.WeeklyEvidenceRef{},
			ReadCount:      0,
			PermittedCount: 0,
			Truncated:      false,
		}
		if name == "optimize_weekly_procurement" {
			reply.Data = map[string]any{"packet": pkt}
		} else {
			reply.Data = map[string]any{"forbidden": true, "readCount": 0, "permittedCount": 0, "reasons": pkt.Reasons}
		}
		reply.Warnings = append(reply.Warnings, "SCOPE_FORBIDDEN")
		return reply, nil
	}

	wh, err := tx.Queries().GetWarehouseByID(ctx, args.WarehouseID)
	if errors.Is(err, pgx.ErrNoRows) || (err == nil && !wh.Active) {
		whID := args.WarehouseID
		wk := args.WeekStartVN
		pkt := procurement.WeeklyDecisionPacket{
			Status:         "FORBIDDEN",
			Certificate:    "CERTIFIED",
			Scope:          procurement.WeeklyScope{WarehouseID: &whID, WeekStartVN: &wk, AsOf: asOfUTC.Format(time.RFC3339)},
			AsOf:           asOfUTC.Format(time.RFC3339),
			BudgetCapVnd:   capVnd,
			Allocations:    []procurement.WeeklyAllocation{},
			Reasons:        []string{"WAREHOUSE_FORBIDDEN"},
			PermittedScope: []string{},
			NextSteps:      []string{"Select an active authorized warehouse."},
			EvidenceRefs:   []procurement.WeeklyEvidenceRef{},
			ReadCount:      0,
			PermittedCount: 0,
			Truncated:      false,
		}
		if name == "optimize_weekly_procurement" {
			reply.Data = map[string]any{"packet": pkt}
		} else {
			reply.Data = map[string]any{"forbidden": true, "readCount": 0, "permittedCount": 0, "reasons": pkt.Reasons}
		}
		reply.Warnings = append(reply.Warnings, "WAREHOUSE_FORBIDDEN")
		return reply, nil
	}
	if err != nil {
		return reply, err
	}

	prRows, err := tx.Queries().ListWeeklyOpenPurchaseRequestLines(ctx, q.ListWeeklyOpenPurchaseRequestLinesParams{
		WarehouseID: args.WarehouseID, ScopeRequest: request, PageLimit: weeklyReadCap + 1,
	})
	if err != nil {
		return reply, err
	}
	truncated := len(prRows) > int(weeklyReadCap)
	if len(prRows) > int(weeklyReadCap) {
		prRows = prRows[:weeklyReadCap]
	}

	invRows, err := tx.Queries().GetWeeklyInventoryDigest(ctx, args.WarehouseID)
	if err != nil {
		return reply, err
	}
	invDigest := procurement.InventoryRevisionDigest(invRows)

	skuSeen := make(map[string]bool)
	reqNos := make(map[string]string)
	skuIDs := make([]string, 0, len(prRows))
	demandLines := make([]procurement.WeeklyDemandLine, 0, len(prRows))
	for _, r := range prRows {
		if !skuSeen[r.SkuID] {
			skuSeen[r.SkuID] = true
			skuIDs = append(skuIDs, r.SkuID)
		}
		reqNos[r.RequestID] = r.RequestNo
		demandLines = append(demandLines, procurement.WeeklyDemandLine{
			RequestID: r.RequestID, RequestLineID: r.RequestLineID, WarehouseID: r.WarehouseID,
			SkuID: r.SkuID, SkuRevisionID: r.SkuRevisionID, SkuCode: r.SkuCode,
			OrderUnit: r.OrderUnit, BaseUnitsPerOrderPack: r.BaseUnitsPerOrderPack,
			RequestedPacks: r.RequestedPacks, AllocatedPacks: r.AllocatedPacks,
			RemainingPacks: r.RemainingPacks, MandatoryMinPacks: 0, PriorityWeight: 100,
			NeedByDate: r.EffectiveNeedByDate, RequestStatus: r.RequestStatus,
		})
	}

	docRows, err := tx.Queries().ListWeeklyQuoteDocuments(ctx, q.ListWeeklyQuoteDocumentsParams{
		SkuIds: skuIDs, AsOf: pgtype.Timestamptz{Time: asOfUTC, Valid: true}, PageLimit: weeklyReadCap + 1,
	})
	if err != nil {
		return reply, err
	}
	if len(docRows) > int(weeklyReadCap) {
		truncated = true
		docRows = docRows[:weeklyReadCap]
	}

	var offerRows []q.ListWeeklyActiveOffersRow
	if len(skuIDs) > 0 {
		offerRows, err = tx.Queries().ListWeeklyActiveOffers(ctx, q.ListWeeklyActiveOffersParams{
			WarehouseID: args.WarehouseID, SkuIds: skuIDs, PageLimit: weeklyReadCap + 1,
		})
		if err != nil {
			return reply, err
		}
		if len(offerRows) > int(weeklyReadCap) {
			truncated = true
			offerRows = offerRows[:weeklyReadCap]
		}
	}

	quoteDocs := make([]procurement.WeeklyQuoteDoc, 0, len(docRows))
	permittedDocIDs := make([]string, 0, len(docRows))
	for _, d := range docRows {
		supID := ""
		if d.SupplierID.Valid {
			supID = d.SupplierID.String()
		}
		processed := d.Status == "APPLIED"
		quoteDocs = append(quoteDocs, procurement.WeeklyQuoteDoc{
			DocumentID: d.DocumentID,
			SupplierID: supID,
			IssueDate:  strings.TrimSpace(d.IssueDate),
			RecordedAt: d.RecordedAt.Time.UTC(),
			Processed:  processed,
		})
		permittedDocIDs = append(permittedDocIDs, d.DocumentID)
	}

	invLots := make([]procurement.WeeklyInventoryLot, 0, len(invRows))
	for _, l := range invRows {
		invLots = append(invLots, procurement.WeeklyInventoryLot{
			LotID: l.LotID, WarehouseID: args.WarehouseID, SkuID: l.SkuID,
			Disposition: l.Disposition, ExpiryDate: l.ExpiryDate, AvailableBaseUnits: l.PhysicalBaseUnits,
		})
	}
	availableBySKU, nearExpiryBySKU := procurement.InventoryPriorityFacts(invLots, args.WarehouseID, asOfUTC)
	priorityInputs := make([]procurement.PurchasePriorityInput, 0, len(demandLines))
	for _, d := range demandLines {
		priorityInputs = append(priorityInputs, procurement.PurchasePriorityInput{
			Demand: d, AvailableBaseUnits: availableBySKU[d.SkuID],
			BaseUnitsPerPack: int64(d.BaseUnitsPerOrderPack), NearExpiry: nearExpiryBySKU[d.SkuID],
		})
	}
	priorities := procurement.RankPurchasePriority(priorityInputs)
	reminderInputs := make([]procurement.WorkflowReminderInput, 0, len(demandLines))
	for _, d := range demandLines {
		dueAt, _ := parseNeedByDate(d.NeedByDate)
		reminderInputs = append(reminderInputs, procurement.WorkflowReminderInput{
			ID: d.RequestLineID, Kind: "purchase_request", Status: d.RequestStatus,
			DueAt: dueAt, UpdatedAt: asOfUTC,
		})
	}
	reminders := procurement.BuildWorkflowReminders(asOfUTC, reminderInputs)

	offers := make([]procurement.WeeklyCandidateOffer, 0, len(offerRows))
	for _, o := range offerRows {
		var shipPtr *int64
		if o.ShippingVnd.Valid {
			v := o.ShippingVnd.Int64
			shipPtr = &v
		}
		var availPtr *int32
		if o.AvailableQtySnapshot.Valid {
			v := o.AvailableQtySnapshot.Int32
			availPtr = &v
		}
		srcDoc := ""
		if o.SourceDocumentID.Valid {
			srcDoc = o.SourceDocumentID.String()
		}
		whList := []string{}
		if o.WarehouseEligible {
			whList = []string{args.WarehouseID}
		}
		offers = append(offers, procurement.WeeklyCandidateOffer{
			OfferID: o.OfferID, OfferRevisionID: o.OfferRevisionID, SupplierID: o.SupplierID,
			SkuID: o.SkuID, SkuRevisionID: o.SkuRevisionID, WarehouseIDs: whList,
			SourceDocumentID: srcDoc, CreatedViaCreateOffers: o.SourceDocumentID.Valid && o.SourceRowID.Valid,
			GatesPassed: o.GatesPassed, OfferStatus: o.OfferStatus,
			SupplierStatus: o.SupplierStatus, SkuStatus: o.SkuStatus, OrderUnit: o.OrderUnit,
			BaseUnitsPerOrderPack: o.BaseUnitsPerOrderPack, PriceVndPerOrderPack: o.PriceVndPerOrderPack,
			TaxBps: int64(o.TaxBps), DiscountVnd: o.DiscountVnd, ShippingVnd: shipPtr,
			Moq: o.Moq, AvailableQtySnapshot: availPtr, LeadDays: o.LeadDays,
			ValidFrom: o.ValidFrom, ValidTo: o.ValidTo, ShelfLifeOK: true,
		})
	}

	snapPayload, _ := json.Marshal(map[string]any{
		"warehouseId":       args.WarehouseID,
		"weekStartVn":       args.WeekStartVN,
		"vnDay":             asOfUTC.Add(7 * time.Hour).Format(time.DateOnly),
		"budgetCapVnd":      capVnd,
		"inventoryRevision": invDigest,
		"requests":          prRows, "documents": docRows, "offers": offerRows,
	})
	snapSum := sha256.Sum256(snapPayload)
	snapHash := hex.EncodeToString(snapSum[:])

	readCount := int64(len(demandLines) + len(quoteDocs) + len(offers))
	reply.Truncated = truncated
	if truncated {
		reply.Warnings = append(reply.Warnings, "BOUNDED_READ_TRUNCATED")
	}

	optReq := procurement.WeeklyOptimizeRequest{
		ActorRole:            "Buyer",
		PermittedWarehouses:  []string{args.WarehouseID},
		PermittedDocumentIDs: permittedDocIDs,
		WarehouseID:          args.WarehouseID,
		WeekStartVN:          args.WeekStartVN,
		AsOfUTC:              asOfUTC,
		BudgetCapVnd:         capVnd,
		DemandLines:          demandLines,
		InventoryLots:        invLots,
		QuoteDocs:            quoteDocs,
		Offers:               offers,
		InventoryRevision:    invDigest,
		ScopeSnapshotHash:    snapHash,
		ReadCount:            readCount,
		PermittedCount:       readCount,
		Truncated:            truncated,
	}

	seenHref := make(map[string]bool)
	addSource := func(label, href string) {
		if !seenHref[href] && len(reply.SourceRefs) < 20 {
			seenHref[href] = true
			reply.SourceRefs = append(reply.SourceRefs, Source{Label: label, Href: href, AsOf: asOfUTC})
		}
	}
	addSource("Warehouse "+wh.Name, "/warehouses/"+wh.ID)
	for _, d := range demandLines {
		addSource("PR "+reqNos[d.RequestID], "/purchase-requests/"+d.RequestID)
	}
	for _, doc := range quoteDocs {
		addSource("Quote "+doc.DocumentID[:8], "/documents/"+doc.DocumentID)
	}
	for _, o := range offers {
		addSource("Offer "+o.OfferRevisionID[:8], "/offers/"+o.OfferID)
	}

	if name == "get_weekly_procurement_snapshot" {
		reply.Data = map[string]any{
			"warehouseId":        args.WarehouseID,
			"warehouseName":      wh.Name,
			"weekStartVn":        args.WeekStartVN,
			"inventoryRevision":  invDigest,
			"scopeSnapshotHash":  snapHash,
			"readCount":          readCount,
			"permittedCount":     readCount,
			"truncated":          truncated,
			"demandLines":        demandLines,
			"quoteDocs":          quoteDocs,
			"offers":             offers,
			"purchasePriorities": priorities,
			"workflowReminders":  reminders,
		}
		return reply, nil
	}

	optCtx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	packet := procurement.OptimizeWeeklyProcurement(optCtx, optReq)
	reply.Data = map[string]any{
		"packet":             packet,
		"inventoryRevision":  invDigest,
		"scopeSnapshotHash":  snapHash,
		"purchasePriorities": priorities,
		"workflowReminders":  reminders,
	}
	return reply, nil
}
