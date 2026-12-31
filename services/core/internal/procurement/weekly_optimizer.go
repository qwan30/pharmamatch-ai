package procurement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math/big"
	"sort"
	"strconv"
	"time"

	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/money"
)

const MaxWeeklyBudgetVnd int64 = 500_000_000

var vnZone = time.FixedZone("Asia/Ho_Chi_Minh", 7*3600)

type WeeklyDemandLine struct {
	RequestID             string `json:"requestId"`
	RequestLineID         string `json:"requestLineId"`
	WarehouseID           string `json:"warehouseId"`
	SkuID                 string `json:"skuId"`
	SkuRevisionID         string `json:"skuRevisionId"`
	SkuCode               string `json:"skuCode"`
	OrderUnit             string `json:"orderUnit"`
	BaseUnitsPerOrderPack int64  `json:"baseUnitsPerOrderPack"`
	RequestedPacks        int32  `json:"requestedPacks"`
	AllocatedPacks        int32  `json:"allocatedPacks"`
	RemainingPacks        int32  `json:"remainingPacks"`
	MandatoryMinPacks     int32  `json:"mandatoryMinPacks"`
	PriorityWeight        int64  `json:"priorityWeight"`
	NeedByDate            string `json:"needByDate"`
	RequestStatus         string `json:"requestStatus"`
}

type WeeklyInventoryLot struct {
	LotID              string `json:"lotId"`
	WarehouseID        string `json:"warehouseId"`
	SkuID              string `json:"skuId"`
	Disposition        string `json:"disposition"`
	ExpiryDate         string `json:"expiryDate"`
	AvailableBaseUnits int64  `json:"availableBaseUnits"`
}

type WeeklyQuoteDoc struct {
	DocumentID string    `json:"documentId"`
	SupplierID string    `json:"supplierId"`
	IssueDate  string    `json:"issueDate"`
	RecordedAt time.Time `json:"recordedAt"`
	Processed  bool      `json:"processed"`
}

type WeeklyCandidateOffer struct {
	OfferID                string   `json:"offerId"`
	OfferRevisionID        string   `json:"offerRevisionId"`
	SupplierID             string   `json:"supplierId"`
	SkuID                  string   `json:"skuId"`
	SkuRevisionID          string   `json:"skuRevisionId"`
	WarehouseIDs           []string `json:"warehouseIds"`
	SourceDocumentID       string   `json:"sourceDocumentId"`
	CreatedViaCreateOffers bool     `json:"createdViaCreateOffers"`
	GatesPassed            bool     `json:"gatesPassed"`
	OfferStatus            string   `json:"offerStatus"`
	SupplierStatus         string   `json:"supplierStatus"`
	SkuStatus              string   `json:"skuStatus"`
	OrderUnit              string   `json:"orderUnit"`
	BaseUnitsPerOrderPack  int64    `json:"baseUnitsPerOrderPack"`
	PriceVndPerOrderPack   int64    `json:"priceVndPerOrderPack"`
	TaxBps                 int64    `json:"taxBps"`
	DiscountVnd            int64    `json:"discountVnd"`
	ShippingVnd            *int64   `json:"shippingVnd"`
	Moq                    int32    `json:"moq"`
	AvailableQtySnapshot   *int32   `json:"availableQtySnapshot"`
	LeadDays               int32    `json:"leadDays"`
	ValidFrom              string   `json:"validFrom"`
	ValidTo                string   `json:"validTo"`
	ShelfLifeOK            bool     `json:"shelfLifeOk"`
}

type WeeklyOptimizeRequest struct {
	ActorRole            string                 `json:"actorRole"`
	PermittedWarehouses  []string               `json:"permittedWarehouses"`
	PermittedDocumentIDs []string               `json:"permittedDocumentIds"`
	WarehouseID          string                 `json:"warehouseId"`
	WeekStartVN          string                 `json:"weekStartVn"`
	AsOfUTC              time.Time              `json:"asOfUtc"`
	BudgetCapVnd         int64                  `json:"budgetCapVnd"`
	DemandLines          []WeeklyDemandLine     `json:"demandLines"`
	InventoryLots        []WeeklyInventoryLot   `json:"inventoryLots"`
	QuoteDocs            []WeeklyQuoteDoc       `json:"quoteDocs"`
	Offers               []WeeklyCandidateOffer `json:"offers"`
	InventoryRevision    string                 `json:"inventoryRevision,omitempty"`
	ScopeSnapshotHash    string                 `json:"scopeSnapshotHash,omitempty"`
	ReadCount            int64                  `json:"readCount"`
	PermittedCount       int64                  `json:"permittedCount"`
	Truncated            bool                   `json:"truncated"`
}

type WeeklyScope struct {
	WarehouseID *string `json:"warehouseId,omitempty"`
	WeekStartVN *string `json:"weekStartVn,omitempty"`
	RequestID   *string `json:"requestId,omitempty"`
	AsOf        string  `json:"asOf"`
}

type WeeklyAllocation struct {
	RequestID       string `json:"requestId"`
	UsableBaseUnits string `json:"usableBaseUnits"`
	RequestLineID   string `json:"requestLineId"`
	OfferID         string `json:"offerId"`
	OfferRevisionID string `json:"offerRevisionId"`
	SupplierID      string `json:"supplierId"`
	SkuID           string `json:"skuId"`
	SkuRevisionID   string `json:"skuRevisionId"`
	SkuCode         string `json:"skuCode,omitempty"`
	QtyPacks        int64  `json:"qtyPacks"`
	LineTotalVnd    string `json:"lineTotalVnd"`
}

type WeeklyShortfall struct {
	RequestID       string `json:"requestId"`
	UsableBaseUnits string `json:"usableBaseUnits"`
	RequestLineID   string `json:"requestLineId"`
	SkuID           string `json:"skuId"`
	RequestedPacks  int64  `json:"requestedPacks"`
	AllocatedPacks  int64  `json:"allocatedPacks"`
	ShortfallPacks  int64  `json:"shortfallPacks"`
	Reason          string `json:"reason,omitempty"`
}

type WeeklyExcludedOffer struct {
	OfferRevisionID string   `json:"offerRevisionId"`
	Reasons         []string `json:"reasons"`
}

type WeeklyExcludedLot struct {
	LotID  string `json:"lotId"`
	Reason string `json:"reason"`
}

type WeeklyEvidenceRef struct {
	Label      string `json:"label"`
	Href       string `json:"href"`
	AsOf       string `json:"asOf"`
	Revision   string `json:"revision,omitempty"`
	SourceType string `json:"sourceType,omitempty"`
}

type WeeklyDecisionPacket struct {
	Status               string                `json:"status"`
	Certificate          string                `json:"certificate"`
	Scope                WeeklyScope           `json:"scope"`
	AsOf                 string                `json:"asOf"`
	BudgetCapVnd         int64                 `json:"budgetCapVnd"`
	TotalVnd             *string               `json:"totalVnd,omitempty"`
	RemainingBudgetVnd   *string               `json:"remainingBudgetVnd,omitempty"`
	ObjectiveNum         int64                 `json:"objectiveNum,omitempty"`
	ObjectiveDen         int64                 `json:"objectiveDen,omitempty"`
	IsMultiSupplier      bool                  `json:"isMultiSupplier"`
	DraftEligible        bool                  `json:"draftEligible"`
	Allocations          []WeeklyAllocation    `json:"allocations"`
	Shortfalls           []WeeklyShortfall     `json:"shortfalls,omitempty"`
	ExcludedOffers       []WeeklyExcludedOffer `json:"excludedOffers,omitempty"`
	ExcludedLots         []WeeklyExcludedLot   `json:"excludedLots,omitempty"`
	UnprocessedDocuments []string              `json:"unprocessedDocuments,omitempty"`
	Reasons              []string              `json:"reasons"`
	PermittedScope       []string              `json:"permittedScope"`
	NextSteps            []string              `json:"nextSteps"`
	EvidenceRefs         []WeeklyEvidenceRef   `json:"evidenceRefs"`
	ReadCount            int64                 `json:"readCount"`
	PermittedCount       int64                 `json:"permittedCount"`
	Truncated            bool                  `json:"truncated"`
	InventoryRevision    *string               `json:"inventoryRevision,omitempty"`
	ScopeSnapshotHash    *string               `json:"scopeSnapshotHash,omitempty"`
}

func InventoryRevisionDigest(rows []q.GetWeeklyInventoryDigestRow) string {
	type item struct {
		LotID             string `json:"lotId"`
		SkuID             string `json:"skuId"`
		Disposition       string `json:"disposition"`
		ExpiryDate        string `json:"expiryDate"`
		LotVersion        int64  `json:"lotVersion"`
		BalanceVersion    int64  `json:"balanceVersion"`
		PhysicalBaseUnits int64  `json:"physicalBaseUnits"`
	}
	normalized := make([]item, 0, len(rows))
	for _, r := range rows {
		normalized = append(normalized, item{
			LotID:             r.LotID,
			SkuID:             r.SkuID,
			Disposition:       r.Disposition,
			ExpiryDate:        r.ExpiryDate,
			LotVersion:        r.LotVersion,
			BalanceVersion:    r.BalanceVersion,
			PhysicalBaseUnits: r.PhysicalBaseUnits,
		})
	}
	wire, _ := json.Marshal(normalized)
	sum := sha256.Sum256(wire)
	return hex.EncodeToString(sum[:])
}

func IsQuoteInWeekVN(issueDate string, recordedAt time.Time, weekStartVN string, asOfUTC time.Time) (bool, string) {
	if recordedAt.After(asOfUTC) {
		return false, "FUTURE_RECORD"
	}
	if issueDate == "" {
		return false, "MISSING_ISSUE_DATE"
	}
	issue, err := time.Parse("2006-01-02", issueDate)
	if err != nil {
		return false, "INVALID_ISSUE_DATE"
	}
	asOfVNDate := time.Date(
		asOfUTC.In(vnZone).Year(),
		asOfUTC.In(vnZone).Month(),
		asOfUTC.In(vnZone).Day(),
		0, 0, 0, 0, time.UTC,
	)
	if issue.After(asOfVNDate) {
		return false, "FUTURE_ISSUE_DATE"
	}
	weekStart, err := time.Parse("2006-01-02", weekStartVN)
	if err != nil || weekStart.Weekday() != time.Monday {
		return false, "INVALID_WEEK_START"
	}
	weekEnd := weekStart.AddDate(0, 0, 7)
	if issue.Before(weekStart) || !issue.Before(weekEnd) {
		return false, "OUTSIDE_WEEK"
	}
	return true, ""
}

func UsableLotBaseUnits(lots []WeeklyInventoryLot, warehouseID, skuID string, asOfUTC time.Time) (int64, []WeeklyExcludedLot) {
	asOfVN := time.Date(
		asOfUTC.In(vnZone).Year(),
		asOfUTC.In(vnZone).Month(),
		asOfUTC.In(vnZone).Day(),
		0, 0, 0, 0, time.UTC,
	)
	var usable int64
	excluded := []WeeklyExcludedLot{}
	for _, lot := range lots {
		if lot.WarehouseID != warehouseID || lot.SkuID != skuID {
			continue
		}
		if lot.Disposition != "AVAILABLE" || lot.AvailableBaseUnits < 0 {
			excluded = append(excluded, WeeklyExcludedLot{LotID: lot.LotID, Reason: "LOT_" + lot.Disposition})
			continue
		}
		exp, err := time.Parse("2006-01-02", lot.ExpiryDate)
		if err != nil || !exp.After(asOfVN) {
			excluded = append(excluded, WeeklyExcludedLot{LotID: lot.LotID, Reason: "LOT_EXPIRED_BY_AS_OF"})
			continue
		}
		usable += lot.AvailableBaseUnits
	}
	return usable, excluded
}

// InventoryPriorityFacts aggregates only usable inventory for priority signals.
// Near-expiry is reported only for lots that remain usable at the as-of date.
func InventoryPriorityFacts(lots []WeeklyInventoryLot, warehouseID string, asOfUTC time.Time) (map[string]int64, map[string]bool) {
	asOfVN := time.Date(
		asOfUTC.In(vnZone).Year(),
		asOfUTC.In(vnZone).Month(),
		asOfUTC.In(vnZone).Day(),
		0, 0, 0, 0, time.UTC,
	)
	available := make(map[string]int64)
	nearExpiry := make(map[string]bool)
	for _, lot := range lots {
		if lot.WarehouseID != warehouseID {
			continue
		}
		switch lot.Disposition {
		case "EXPIRED", "QUARANTINE", "QUARANTINED", "DAMAGED", "HELD":
			continue
		}
		expiry, err := time.Parse("2006-01-02", lot.ExpiryDate)
		if err != nil || !expiry.After(asOfVN) {
			continue
		}
		if lot.AvailableBaseUnits <= 0 {
			continue
		}
		available[lot.SkuID] += lot.AvailableBaseUnits
		if expiry.Before(asOfVN.AddDate(0, 0, 90)) {
			nearExpiry[lot.SkuID] = true
		}
	}
	return available, nearExpiry
}

func OptimizeWeeklyProcurement(ctx context.Context, req WeeklyOptimizeRequest) WeeklyDecisionPacket {
	asOfStr := req.AsOfUTC.UTC().Format(time.RFC3339)
	capVnd := req.BudgetCapVnd
	if capVnd <= 0 || capVnd > MaxWeeklyBudgetVnd {
		capVnd = MaxWeeklyBudgetVnd
	}
	scope := WeeklyScope{AsOf: asOfStr}
	if req.WarehouseID != "" {
		w := req.WarehouseID
		scope.WarehouseID = &w
	}
	if req.WeekStartVN != "" {
		wk := req.WeekStartVN
		scope.WeekStartVN = &wk
	}

	makeNonFeasible := func(status, cert string, reasons, next []string, excludedOffers []WeeklyExcludedOffer, excludedLots []WeeklyExcludedLot, unprocessed []string) WeeklyDecisionPacket {
		pkt := WeeklyDecisionPacket{
			Status:               status,
			Certificate:          cert,
			Scope:                scope,
			AsOf:                 asOfStr,
			BudgetCapVnd:         capVnd,
			IsMultiSupplier:      false,
			DraftEligible:        false,
			Allocations:          []WeeklyAllocation{},
			Shortfalls:           []WeeklyShortfall{},
			ExcludedOffers:       excludedOffers,
			ExcludedLots:         excludedLots,
			UnprocessedDocuments: unprocessed,
			Reasons:              reasons,
			PermittedScope:       nonNilStrings(req.PermittedWarehouses),
			NextSteps:            next,
			EvidenceRefs:         []WeeklyEvidenceRef{},
			ReadCount:            req.ReadCount,
			PermittedCount:       req.PermittedCount,
			Truncated:            req.Truncated,
		}
		if req.InventoryRevision != "" {
			inv := req.InventoryRevision
			pkt.InventoryRevision = &inv
		}
		if req.ScopeSnapshotHash != "" {
			sh := req.ScopeSnapshotHash
			pkt.ScopeSnapshotHash = &sh
		}
		return pkt
	}

	switch req.ActorRole {
	case "Buyer", "Approver", "WarehouseManager", "Admin":
	default:
		return makeNonFeasible("FORBIDDEN", "CERTIFIED", []string{"ROLE_FORBIDDEN"}, []string{"Use an authorized procurement role."}, nil, nil, nil)
	}

	if req.WarehouseID != "" && !containsString(req.PermittedWarehouses, req.WarehouseID) {
		return makeNonFeasible("FORBIDDEN", "CERTIFIED", []string{"WAREHOUSE_FORBIDDEN"}, []string{"Select an authorized warehouse."}, nil, nil, nil)
	}

	if req.WarehouseID == "" || req.WeekStartVN == "" {
		missing := []string{}
		if req.WarehouseID == "" {
			missing = append(missing, "warehouseId")
		}
		if req.WeekStartVN == "" {
			missing = append(missing, "weekStartVn")
		}
		return makeNonFeasible("CLARIFY", "CERTIFIED", missing, []string{"Provide warehouseId and Monday weekStartVn."}, nil, nil, nil)
	}

	if _, err := time.Parse("2006-01-02", req.WeekStartVN); err != nil {
		return makeNonFeasible("CLARIFY", "CERTIFIED", []string{"INVALID_WEEK_START"}, []string{"Provide a Monday YYYY-MM-DD weekStartVn."}, nil, nil, nil)
	}

	demandLines := make([]WeeklyDemandLine, 0, len(req.DemandLines))
	for _, line := range req.DemandLines {
		if line.WarehouseID == req.WarehouseID &&
			(line.RequestStatus == "OPEN" || line.RequestStatus == "PARTIALLY_ALLOCATED") &&
			line.RemainingPacks > 0 {
			demandLines = append(demandLines, line)
		}
	}
	if len(demandLines) == 0 {
		return makeNonFeasible("CLARIFY", "CERTIFIED", []string{"purchase_request"}, []string{"Create or open a purchase request before running sourcing optimization."}, nil, nil, nil)
	}

	asOfVN := time.Date(
		req.AsOfUTC.In(vnZone).Year(),
		req.AsOfUTC.In(vnZone).Month(),
		req.AsOfUTC.In(vnZone).Day(),
		0, 0, 0, 0, time.UTC,
	)

	docMap := make(map[string]WeeklyQuoteDoc, len(req.QuoteDocs))
	for _, d := range req.QuoteDocs {
		docMap[d.DocumentID] = d
	}
	permittedDocs := make(map[string]bool, len(req.PermittedDocumentIDs))
	for _, id := range req.PermittedDocumentIDs {
		permittedDocs[id] = true
	}

	validDocIDs := make(map[string]bool)
	unprocessed := []string{}
	sortedDocIDs := make([]string, 0, len(docMap))
	for id := range docMap {
		sortedDocIDs = append(sortedDocIDs, id)
	}
	sort.Strings(sortedDocIDs)
	for _, docID := range sortedDocIDs {
		if req.PermittedDocumentIDs != nil && !permittedDocs[docID] {
			continue
		}
		doc := docMap[docID]
		if doc.RecordedAt.After(req.AsOfUTC) {
			continue
		}
		if !doc.Processed {
			if doc.IssueDate == "" {
				unprocessed = append(unprocessed, docID)
				continue
			}
			ok, _ := IsQuoteInWeekVN(doc.IssueDate, doc.RecordedAt, req.WeekStartVN, req.AsOfUTC)
			if ok {
				unprocessed = append(unprocessed, docID)
			}
			continue
		}
		ok, _ := IsQuoteInWeekVN(doc.IssueDate, doc.RecordedAt, req.WeekStartVN, req.AsOfUTC)
		if ok {
			validDocIDs[docID] = true
		}
	}

	usable := make(map[string]string)
	excludedLots := []WeeklyExcludedLot{}
	for _, line := range demandLines {
		if _, ok := usable[line.SkuID]; ok {
			continue
		}
		units, lotsOut := UsableLotBaseUnits(req.InventoryLots, req.WarehouseID, line.SkuID, req.AsOfUTC)
		usable[line.SkuID] = strconv.FormatInt(units, 10)
		excludedLots = append(excludedLots, lotsOut...)
	}

	eligibleOffers := []WeeklyCandidateOffer{}
	excludedOffers := []WeeklyExcludedOffer{}
	missingData := []string{}
	missingSeen := make(map[string]bool)
	addMissing := func(item string) {
		if !missingSeen[item] {
			missingSeen[item] = true
			missingData = append(missingData, item)
		}
	}

	for _, offer := range req.Offers {
		reasons := []string{}
		docForbidden := false
		if offer.SourceDocumentID == "" {
			reasons = append(reasons, "MISSING_SOURCE_DOCUMENT")
		} else if req.PermittedDocumentIDs != nil && !permittedDocs[offer.SourceDocumentID] {
			reasons = append(reasons, "DOCUMENT_FORBIDDEN")
			docForbidden = true
		} else if !validDocIDs[offer.SourceDocumentID] {
			if d, exists := docMap[offer.SourceDocumentID]; exists && !d.Processed {
				reasons = append(reasons, "SOURCE_DOC_UNPROCESSED")
			} else {
				reasons = append(reasons, "OUTSIDE_WEEK_OR_FUTURE")
			}
		}
		if !docForbidden && !offer.CreatedViaCreateOffers {
			reasons = append(reasons, "UNAPPLIED_QUOTE_LINE")
		}
		if offer.PriceVndPerOrderPack <= 0 {
			reasons = append(reasons, "INVALID_PRICE")
		}
		if !offer.GatesPassed {
			reasons = append(reasons, "IDENTITY_GATE_FAILED")
		}
		if offer.OfferStatus != "ACTIVE" {
			reasons = append(reasons, "OFFER_INACTIVE")
		}
		if offer.SupplierStatus != "ACTIVE" {
			reasons = append(reasons, "SUPPLIER_INACTIVE")
		}
		if offer.SkuStatus != "ACTIVE" {
			reasons = append(reasons, "SKU_INACTIVE")
		}
		if !containsString(offer.WarehouseIDs, req.WarehouseID) {
			reasons = append(reasons, "WAREHOUSE_MISMATCH")
		}
		if !offer.ShelfLifeOK {
			reasons = append(reasons, "EXPIRY_INSUFFICIENT")
		}
		vf, errF := time.Parse("2006-01-02", offer.ValidFrom)
		vt, errT := time.Parse("2006-01-02", offer.ValidTo)
		if errF != nil || errT != nil || vf.After(asOfVN) || vt.Before(asOfVN) {
			reasons = append(reasons, "OFFER_OUTSIDE_VALIDITY")
		}
		matchedLine := false
		for _, line := range demandLines {
			if offerMatchesDemandLine(offer, line, asOfVN) {
				matchedLine = true
				break
			}
		}
		if !matchedLine {
			reasons = append(reasons, "NO_MATCHING_DEMAND_OR_LEAD_TIME")
		}
		if len(reasons) == 0 {
			if offer.ShippingVnd == nil || *offer.ShippingVnd < 0 {
				reasons = append(reasons, "MISSING_SHIPPING")
				addMissing("shipping_vnd:" + offer.OfferRevisionID)
			}
			if offer.AvailableQtySnapshot == nil || *offer.AvailableQtySnapshot < 0 {
				reasons = append(reasons, "MISSING_AVAILABILITY")
				addMissing("available_qty_snapshot:" + offer.OfferRevisionID)
			}
			if offer.Moq < 1 {
				reasons = append(reasons, "INVALID_MOQ")
			}
		}
		if len(reasons) > 0 {
			sort.Strings(reasons)
			excludedOffers = append(excludedOffers, WeeklyExcludedOffer{OfferRevisionID: offer.OfferRevisionID, Reasons: uniqueStrings(reasons)})
			continue
		}
		eligibleOffers = append(eligibleOffers, offer)
	}
	for _, docID := range unprocessed {
		addMissing("unprocessed_doc:" + docID)
	}
	sort.Strings(missingData)

	if req.Truncated || len(missingData) > 0 {
		reasons := append([]string{}, missingData...)
		if req.Truncated {
			reasons = append(reasons, "TRUNCATED_READ")
		}
		if len(reasons) == 0 {
			reasons = []string{"INCOMPLETE_WEEKLY_DATA"}
		}
		return makeNonFeasible("INCOMPLETE", "PENDING_DATA", reasons, []string{"Complete unprocessed documents or expand bounded scope before finalizing."}, excludedOffers, excludedLots, unprocessed)
	}

	type pair struct {
		lineIdx  int
		offerIdx int
		maxPacks int64
	}
	pairs := []pair{}
	revCount := make(map[string]int)
	for li, line := range demandLines {
		for oi, offer := range eligibleOffers {
			if !offerMatchesDemandLine(offer, line, asOfVN) {
				continue
			}
			maxQ := int64(line.RemainingPacks)
			if int64(*offer.AvailableQtySnapshot) < maxQ {
				maxQ = int64(*offer.AvailableQtySnapshot)
			}
			if maxQ >= 1 {
				pairs = append(pairs, pair{lineIdx: li, offerIdx: oi, maxPacks: maxQ})
				revCount[offer.OfferRevisionID]++
			}
		}
	}
	sort.Slice(pairs, func(i, j int) bool {
		if demandLines[pairs[i].lineIdx].RequestLineID != demandLines[pairs[j].lineIdx].RequestLineID {
			return demandLines[pairs[i].lineIdx].RequestLineID < demandLines[pairs[j].lineIdx].RequestLineID
		}
		return eligibleOffers[pairs[i].offerIdx].OfferRevisionID < eligibleOffers[pairs[j].offerIdx].OfferRevisionID
	})

	if len(pairs) == 0 {
		if len(missingData) > 0 {
			return makeNonFeasible("INCOMPLETE", "PENDING_DATA", missingData, []string{"Supply missing shipping charges, stock snapshots, or quote processing."}, excludedOffers, excludedLots, unprocessed)
		}
		return makeNonFeasible("INFEASIBLE", "INFEASIBLE", []string{"NO_ELIGIBLE_OFFERS"}, []string{"Update supplier offers or review purchase request constraints."}, excludedOffers, excludedLots, unprocessed)
	}

	suffixLineCap := make([][]int64, len(pairs)+1)
	for i := range suffixLineCap {
		suffixLineCap[i] = make([]int64, len(demandLines))
	}
	for i := len(pairs) - 1; i >= 0; i-- {
		copy(suffixLineCap[i], suffixLineCap[i+1])
		suffixLineCap[i][pairs[i].lineIdx] += pairs[i].maxPacks
	}

	lineWeights := make([]int64, len(demandLines))
	for i, l := range demandLines {
		w := l.PriorityWeight
		if w <= 0 {
			w = 100
		}
		lineWeights[i] = w
	}

	bestFound := false
	bestObj := new(big.Rat)
	var bestTotal int64
	bestQty := make([]int64, len(pairs))
	bestRevTotals := make(map[string]int64)
	curQty := make([]int64, len(pairs))
	lineAlloc := make([]int64, len(demandLines))
	revAlloc := make(map[string]int64)
	timedOut := false
	var nodes int64

	upperBound := func(idx int) *big.Rat {
		ub := new(big.Rat)
		for li, line := range demandLines {
			reach := lineAlloc[li] + suffixLineCap[idx][li]
			if int64(line.RemainingPacks) < reach {
				reach = int64(line.RemainingPacks)
			}
			if reach > 0 {
				ub.Add(ub, big.NewRat(lineWeights[li]*reach, int64(line.RemainingPacks)))
			}
		}
		return ub
	}

	minCostLowerBound := func() int64 {
		var cost int64
		for _, off := range eligibleOffers {
			qRev := revAlloc[off.OfferRevisionID]
			if qRev <= 0 {
				continue
			}
			effQty := qRev
			if int64(off.Moq) > effQty {
				effQty = int64(off.Moq)
			}
			_, _, _, tot, err := money.LineBreakdown(money.VndAmount(off.PriceVndPerOrderPack), effQty, off.DiscountVnd, off.TaxBps)
			if err == nil {
				cost += int64(tot)
			}
			if off.ShippingVnd != nil && *off.ShippingVnd > 0 {
				cost += *off.ShippingVnd
			}
		}
		return cost
	}

	var search func(idx int)
	search = func(idx int) {
		nodes++
		if nodes == 1 || (nodes&255 == 0) {
			if ctx.Err() != nil {
				timedOut = true
				return
			}
		}
		if timedOut {
			return
		}
		if idx == len(pairs) {
			var sumPacks int64
			for li, line := range demandLines {
				sumPacks += lineAlloc[li]
				if lineAlloc[li] > int64(line.RemainingPacks) || lineAlloc[li] < int64(line.MandatoryMinPacks) {
					return
				}
			}
			if sumPacks < 1 {
				return
			}
			var totalVnd int64
			revTotals := make(map[string]int64)
			for _, off := range eligibleOffers {
				qRev := revAlloc[off.OfferRevisionID]
				if qRev <= 0 {
					continue
				}
				if off.Moq < 1 || qRev < int64(off.Moq) {
					return
				}
				if off.AvailableQtySnapshot == nil || qRev > int64(*off.AvailableQtySnapshot) {
					return
				}
				if off.ShippingVnd == nil || *off.ShippingVnd < 0 {
					return
				}
				_, _, _, tot, err := money.LineBreakdown(money.VndAmount(off.PriceVndPerOrderPack), qRev, off.DiscountVnd, off.TaxBps)
				if err != nil {
					return
				}
				sumRev, err := money.CheckedAdd(tot, money.VndAmount(*off.ShippingVnd))
				if err != nil {
					return
				}
				nextTotal, err := money.CheckedAdd(money.VndAmount(totalVnd), sumRev)
				if err != nil {
					return
				}
				totalVnd = int64(nextTotal)
				revTotals[off.OfferRevisionID] = int64(sumRev)
			}
			if totalVnd > capVnd {
				return
			}
			obj := new(big.Rat)
			for li, line := range demandLines {
				if lineAlloc[li] > 0 {
					obj.Add(obj, big.NewRat(lineWeights[li]*lineAlloc[li], int64(line.RemainingPacks)))
				}
			}
			better := !bestFound
			if !better {
				cmp := obj.Cmp(bestObj)
				if cmp > 0 || (cmp == 0 && totalVnd < bestTotal) {
					better = true
				}
			}
			if better {
				bestFound = true
				bestObj.Set(obj)
				bestTotal = totalVnd
				copy(bestQty, curQty)
				bestRevTotals = revTotals
			}
			return
		}

		if bestFound && upperBound(idx).Cmp(bestObj) < 0 {
			return
		}
		if minCostLowerBound() > capVnd {
			return
		}
		for li, line := range demandLines {
			if lineAlloc[li]+suffixLineCap[idx][li] < int64(line.MandatoryMinPacks) {
				return
			}
		}

		p := pairs[idx]
		line := demandLines[p.lineIdx]
		off := eligibleOffers[p.offerIdx]
		availLeft := int64(*off.AvailableQtySnapshot) - revAlloc[off.OfferRevisionID]
		lineLeft := int64(line.RemainingPacks) - lineAlloc[p.lineIdx]
		maxQ := availLeft
		if lineLeft < maxQ {
			maxQ = lineLeft
		}
		if maxQ >= 1 {
			priceCap := maxQ
			if off.PriceVndPerOrderPack > 0 {
				afford := (capVnd+off.DiscountVnd)/off.PriceVndPerOrderPack + 1
				if afford < priceCap {
					priceCap = afford
				}
			}
			startQ := int64(off.Moq)
			if revAlloc[off.OfferRevisionID] > 0 || revCount[off.OfferRevisionID] > 1 {
				startQ = 1
			}
			if startQ < 1 {
				startQ = 1
			}
			for qVal := priceCap; qVal >= startQ; qVal-- {
				curQty[idx] = qVal
				lineAlloc[p.lineIdx] += qVal
				revAlloc[off.OfferRevisionID] += qVal
				search(idx + 1)
				revAlloc[off.OfferRevisionID] -= qVal
				lineAlloc[p.lineIdx] -= qVal
				curQty[idx] = 0
				if timedOut {
					return
				}
			}
		}
		search(idx + 1)
	}

	search(0)
	if !bestFound {
		if timedOut {
			return makeNonFeasible("INCOMPLETE", "TIMEOUT", append(missingData, "SOLVER_TIMEOUT"), []string{"Narrow scope or increase deadline and retry."}, excludedOffers, excludedLots, unprocessed)
		}
		if len(missingData) > 0 {
			return makeNonFeasible("INCOMPLETE", "PENDING_DATA", missingData, []string{"Provide missing shipping or availability fields."}, excludedOffers, excludedLots, unprocessed)
		}
		return makeNonFeasible("INFEASIBLE", "INFEASIBLE", []string{"BUDGET_OR_MOQ_INFEASIBLE"}, []string{"Adjust budget cap, MOQ, or mandatory minimums."}, excludedOffers, excludedLots, unprocessed)
	}

	cert := "OPTIMAL"
	if timedOut {
		cert = "TIMEOUT"
	}

	allocs := []WeeklyAllocation{}
	suppliers := make(map[string]bool)
	reqIDs := make(map[string]bool)
	skuCounts := make(map[string]int)
	allocByLine := make(map[string]int64)
	evRefs := []WeeklyEvidenceRef{}
	seenEv := make(map[string]bool)
	addRef := func(ref WeeklyEvidenceRef) {
		if !seenEv[ref.Href] {
			seenEv[ref.Href] = true
			evRefs = append(evRefs, ref)
		}
	}

	revRemainingCount := make(map[string]int, len(revCount))
	revAssignedVnd := make(map[string]int64, len(revCount))
	for idx, qty := range bestQty {
		if qty > 0 {
			revRemainingCount[eligibleOffers[pairs[idx].offerIdx].OfferRevisionID]++
		}
	}

	for idx, qty := range bestQty {
		if qty <= 0 {
			continue
		}
		p := pairs[idx]
		line := demandLines[p.lineIdx]
		off := eligibleOffers[p.offerIdx]
		var lineTot money.VndAmount
		if revCount[off.OfferRevisionID] == 1 {
			lineTot = money.VndAmount(bestRevTotals[off.OfferRevisionID])
		} else {
			remCount := revRemainingCount[off.OfferRevisionID]
			revRemainingCount[off.OfferRevisionID] = remCount - 1
			remainingTarget := bestRevTotals[off.OfferRevisionID] - revAssignedVnd[off.OfferRevisionID]
			if remCount <= 1 {
				lineTot = money.VndAmount(max(int64(0), remainingTarget))
			} else {
				_, _, _, partTot, _ := money.LineBreakdown(money.VndAmount(off.PriceVndPerOrderPack), qty, 0, off.TaxBps)
				if int64(partTot) > remainingTarget {
					partTot = money.VndAmount(max(int64(0), remainingTarget))
				}
				lineTot = partTot
			}
			revAssignedVnd[off.OfferRevisionID] += int64(lineTot)
		}
		allocs = append(allocs, WeeklyAllocation{RequestID: line.RequestID, UsableBaseUnits: usable[line.SkuID],
			RequestLineID:   line.RequestLineID,
			OfferID:         off.OfferID,
			OfferRevisionID: off.OfferRevisionID,
			SupplierID:      off.SupplierID,
			SkuID:           off.SkuID,
			SkuRevisionID:   off.SkuRevisionID,
			SkuCode:         line.SkuCode,
			QtyPacks:        qty,
			LineTotalVnd:    strconv.FormatInt(int64(lineTot), 10),
		})
		suppliers[off.SupplierID] = true
		reqIDs[line.RequestID] = true
		skuCounts[off.SkuID]++
		allocByLine[line.RequestLineID] += qty
		addRef(WeeklyEvidenceRef{Label: "Offer " + off.OfferRevisionID[:min(8, len(off.OfferRevisionID))], Href: "/offers/" + off.OfferID, AsOf: asOfStr, Revision: off.OfferRevisionID, SourceType: "OFFER"})
		addRef(WeeklyEvidenceRef{Label: "Request " + line.RequestID[:min(8, len(line.RequestID))], Href: "/purchase-requests/" + line.RequestID, AsOf: asOfStr, SourceType: "PURCHASE_REQUEST"})
		if off.SourceDocumentID != "" {
			addRef(WeeklyEvidenceRef{Label: "Quote " + off.SourceDocumentID[:min(8, len(off.SourceDocumentID))], Href: "/documents/" + off.SourceDocumentID, AsOf: asOfStr, SourceType: "DOCUMENT"})
		}
	}

	for _, line := range demandLines {
		reqIDs[line.RequestID] = true
	}
	if len(reqIDs) == 1 {
		for rid := range reqIDs {
			scope.RequestID = &rid
		}
	}

	shortfalls := []WeeklyShortfall{}
	for _, line := range demandLines {
		allocQ := allocByLine[line.RequestLineID]
		if allocQ < int64(line.RemainingPacks) {
			shortfalls = append(shortfalls, WeeklyShortfall{RequestID: line.RequestID, UsableBaseUnits: usable[line.SkuID],
				RequestLineID:  line.RequestLineID,
				SkuID:          line.SkuID,
				RequestedPacks: int64(line.RemainingPacks),
				AllocatedPacks: allocQ,
				ShortfallPacks: int64(line.RemainingPacks) - allocQ,
				Reason:         "BUDGET_OR_SUPPLY_LIMIT",
			})
		}
	}

	multiSupplier := len(suppliers) > 1
	singleSKUPerLine := true
	for _, c := range skuCounts {
		if c != 1 {
			singleSKUPerLine = false
			break
		}
	}
	draftEligible := !multiSupplier && !timedOut && len(reqIDs) == 1 && len(allocs) >= 1 && len(allocs) <= 20 && singleSKUPerLine
	for _, a := range allocs {
		if a.QtyPacks < 1 || a.QtyPacks > 100_000 {
			draftEligible = false
		}
	}

	totStr := strconv.FormatInt(bestTotal, 10)
	remStr := strconv.FormatInt(capVnd-bestTotal, 10)
	nextSteps := []string{"Preview and explicitly confirm single-supplier draft proposal."}
	if !draftEligible {
		nextSteps = []string{"Review and recalculate each request in Buyer."}
	}

	pkt := WeeklyDecisionPacket{
		Status:               "FEASIBLE",
		Certificate:          cert,
		Scope:                scope,
		AsOf:                 asOfStr,
		BudgetCapVnd:         capVnd,
		TotalVnd:             &totStr,
		RemainingBudgetVnd:   &remStr,
		ObjectiveNum:         bestObj.Num().Int64(),
		ObjectiveDen:         bestObj.Denom().Int64(),
		IsMultiSupplier:      multiSupplier,
		DraftEligible:        draftEligible,
		Allocations:          allocs,
		Shortfalls:           shortfalls,
		ExcludedOffers:       excludedOffers,
		ExcludedLots:         excludedLots,
		UnprocessedDocuments: unprocessed,
		Reasons:              []string{},
		PermittedScope:       nonNilStrings(req.PermittedWarehouses),
		NextSteps:            nextSteps,
		EvidenceRefs:         evRefs,
		ReadCount:            req.ReadCount,
		PermittedCount:       req.PermittedCount,
		Truncated:            req.Truncated,
	}
	if req.InventoryRevision != "" {
		inv := req.InventoryRevision
		pkt.InventoryRevision = &inv
	}
	if req.ScopeSnapshotHash != "" {
		sh := req.ScopeSnapshotHash
		pkt.ScopeSnapshotHash = &sh
	}
	return pkt
}

func offerMatchesDemandLine(offer WeeklyCandidateOffer, line WeeklyDemandLine, asOfVN time.Time) bool {
	if line.SkuID != offer.SkuID || line.SkuRevisionID != offer.SkuRevisionID ||
		line.OrderUnit != offer.OrderUnit || line.BaseUnitsPerOrderPack != offer.BaseUnitsPerOrderPack {
		return false
	}
	needBy, err := time.Parse("2006-01-02", line.NeedByDate)
	if err != nil {
		return false
	}
	eta := asOfVN.AddDate(0, 0, int(offer.LeadDays))
	return !eta.After(needBy)
}

func containsString(items []string, target string) bool {
	for _, it := range items {
		if it == target {
			return true
		}
	}
	return false
}

func nonNilStrings(items []string) []string {
	if items == nil {
		return []string{}
	}
	return items
}

func uniqueStrings(items []string) []string {
	if len(items) <= 1 {
		return items
	}
	out := make([]string, 0, len(items))
	prev := ""
	for i, s := range items {
		if i == 0 || s != prev {
			out = append(out, s)
			prev = s
		}
	}
	return out
}
