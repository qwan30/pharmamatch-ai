package procurement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/money"
)

const (
	SimulationBanner = "SIMULATION - no real supplier contacted"
	FormulaVersionV1 = "vnd-v1"
)

var vndPattern = regexp.MustCompile(`^(0|[1-9][0-9]{0,18})$`)

type ProcurementReasonInput struct {
	Reason string `json:"reason"`
}

type PurchaseRequestLineInput struct {
	SkuID          string  `json:"skuId"`
	RequestedPacks int32   `json:"requestedPacks"`
	NeedByDate     *string `json:"needByDate"`
	Notes          *string `json:"notes"`
}

type CreatePurchaseRequestInput struct {
	WarehouseID      string                     `json:"warehouseId"`
	Title            string                     `json:"title"`
	NeedByDate       *string                    `json:"needByDate"`
	Notes            *string                    `json:"notes"`
	SourceDocumentID *string                    `json:"sourceDocumentId"`
	Lines            []PurchaseRequestLineInput `json:"lines"`
}

type PurchaseRequestLineView struct {
	ID                    string  `json:"id"`
	RequestID             string  `json:"requestId"`
	LineNo                int32   `json:"lineNo"`
	SkuID                 string  `json:"skuId"`
	SkuRevisionID         string  `json:"skuRevisionId"`
	SkuCode               string  `json:"skuCode"`
	SkuName               string  `json:"skuName"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	RequestedPacks        int32   `json:"requestedPacks"`
	AllocatedPacks        int32   `json:"allocatedPacks"`
	RemainingPacks        int32   `json:"remainingPacks"`
	NeedByDate            *string `json:"needByDate"`
	SourceDocumentID      *string `json:"sourceDocumentId"`
	SourceRowID           *string `json:"sourceRowId"`
	Notes                 *string `json:"notes"`
}

type PurchaseRequestView struct {
	ID                  string  `json:"id"`
	RequestNo           string  `json:"requestNo"`
	Version             int64   `json:"version"`
	WarehouseID         string  `json:"warehouseId"`
	WarehouseName       string  `json:"warehouseName"`
	Title               string  `json:"title"`
	Status              string  `json:"status"`
	NeedByDate          *string `json:"needByDate"`
	SourceDocumentID    *string `json:"sourceDocumentId"`
	Notes               *string `json:"notes"`
	LineCount           int64   `json:"lineCount"`
	TotalRequestedPacks int64   `json:"totalRequestedPacks"`
	TotalAllocatedPacks int64   `json:"totalAllocatedPacks"`
	CreatedBy           string  `json:"createdBy"`
	CreatedAt           string  `json:"createdAt"`
	UpdatedAt           string  `json:"updatedAt"`
}

type SourcingCandidateOfferView struct {
	TrackRecord           *SupplierTrackRecord `json:"trackRecord,omitempty"`
	SourceDocumentID      string               `json:"sourceDocumentId,omitempty"`
	SourceRowID           string               `json:"sourceRowId,omitempty"`
	ShippingUnknown       bool                 `json:"shippingUnknown,omitempty"`
	TaxUnknown            bool                 `json:"taxUnknown,omitempty"`
	OfferID               string               `json:"offerId"`
	OfferRevisionID       string               `json:"offerRevisionId"`
	SupplierID            string               `json:"supplierId"`
	SupplierCode          string               `json:"supplierCode"`
	SupplierName          string               `json:"supplierName"`
	SkuID                 string               `json:"skuId"`
	SkuRevisionID         string               `json:"skuRevisionId"`
	OrderUnit             string               `json:"orderUnit"`
	BaseUnitsPerOrderPack int64                `json:"baseUnitsPerOrderPack"`
	PriceVndPerOrderPack  string               `json:"priceVndPerOrderPack"`
	TaxBps                int32                `json:"taxBps"`
	DiscountVnd           string               `json:"discountVnd"`
	ShippingVnd           string               `json:"shippingVnd"`
	Moq                   int32                `json:"moq"`
	AvailableQtySnapshot  *int32               `json:"availableQtySnapshot"`
	LeadDays              int32                `json:"leadDays"`
	ValidFrom             string               `json:"validFrom"`
	ValidTo               string               `json:"validTo"`
	Eligible              bool                 `json:"eligible"`
	IneligibilityReasons  []string             `json:"ineligibilityReasons"`
	AvailabilityUnknown   bool                 `json:"availabilityUnknown"`
}

type SourcingAllocationItemView struct {
	DiscountVnd          string `json:"discountVnd,omitempty"`
	ShippingVnd          string `json:"shippingVnd,omitempty"`
	LandedTotalVnd       string `json:"landedTotalVnd,omitempty"`
	RequestLineID        string `json:"requestLineId"`
	SkuID                string `json:"skuId"`
	OfferID              string `json:"offerId"`
	OfferRevisionID      string `json:"offerRevisionId"`
	SupplierID           string `json:"supplierId"`
	SupplierName         string `json:"supplierName"`
	AllocatedPacks       int32  `json:"allocatedPacks"`
	PriceVndPerOrderPack string `json:"priceVndPerOrderPack"`
	TaxBps               int32  `json:"taxBps"`
	LineSubtotalVnd      string `json:"lineSubtotalVnd"`
	LineTaxVnd           string `json:"lineTaxVnd"`
	LineTotalVnd         string `json:"lineTotalVnd"`
	LeadDays             int32  `json:"leadDays"`
}

type SourcingPreviewLineView struct {
	OtherOpenRequests     int32                        `json:"otherOpenRequests,omitempty"`
	OpenOrderedPacks      string                       `json:"openOrderedPacks,omitempty"`
	ExpiringBaseUnits     string                       `json:"expiringBaseUnits,omitempty"`
	AvailableBaseUnits    string                       `json:"availableBaseUnits,omitempty"`
	BaseUnitsPerOrderPack int64                        `json:"baseUnitsPerOrderPack,omitempty"`
	OrderUnit             string                       `json:"orderUnit,omitempty"`
	RequestLineID         string                       `json:"requestLineId"`
	SkuID                 string                       `json:"skuId"`
	SkuCode               string                       `json:"skuCode"`
	SkuName               string                       `json:"skuName"`
	RequestedPacks        int32                        `json:"requestedPacks"`
	RemainingPacks        int32                        `json:"remainingPacks"`
	Candidates            []SourcingCandidateOfferView `json:"candidates"`
	ProposedAllocations   []SourcingAllocationItemView `json:"proposedAllocations"`
	UnallocatedPacks      int32                        `json:"unallocatedPacks"`
	Warnings              []string                     `json:"warnings"`
}

type SourcingPreviewAllocationOverride struct {
	RequestLineID   string `json:"requestLineId"`
	OfferID         string `json:"offerId"`
	OfferRevisionID string `json:"offerRevisionId"`
	AllocatedPacks  int32  `json:"allocatedPacks"`
}

type SourcingPreviewInput struct {
	BudgetVnd   *string                             `json:"budgetVnd,omitempty"`
	Strategy    string                              `json:"strategy"`
	AsOfDate    *string                             `json:"asOfDate"`
	Allocations []SourcingPreviewAllocationOverride `json:"allocations"`
}

type SourcingPlanPreviewView struct {
	FastestTotalVnd    string                    `json:"fastestTotalVnd,omitempty"`
	SavingsVnd         string                    `json:"savingsVnd,omitempty"`
	BudgetVnd          string                    `json:"budgetVnd,omitempty"`
	RemainingBudgetVnd string                    `json:"remainingBudgetVnd,omitempty"`
	RecommendationHash string                    `json:"recommendationHash,omitempty"`
	RequestVersion     int64                     `json:"requestVersion,omitempty"`
	RequestID          string                    `json:"requestId"`
	Strategy           string                    `json:"strategy"`
	AsOfDate           string                    `json:"asOfDate"`
	Lines              []SourcingPreviewLineView `json:"lines"`
	SubtotalVnd        string                    `json:"subtotalVnd"`
	DiscountVnd        string                    `json:"discountVnd"`
	NetTotalVnd        string                    `json:"netTotalVnd"`
	TaxVnd             string                    `json:"taxVnd"`
	ShippingVnd        string                    `json:"shippingVnd"`
	TotalVnd           string                    `json:"totalVnd"`
	SupplierCount      int64                     `json:"supplierCount"`
	Warnings           []string                  `json:"warnings"`
}

type CommitSourcingAllocationInput struct {
	RequestLineID   string `json:"requestLineId"`
	OfferID         string `json:"offerId"`
	OfferRevisionID string `json:"offerRevisionId"`
	AllocatedPacks  int32  `json:"allocatedPacks"`
}

type CommitSourcingPlanInput struct {
	BudgetVnd          *string                         `json:"budgetVnd,omitempty"`
	RecommendationHash *string                         `json:"recommendationHash,omitempty"`
	Strategy           string                          `json:"strategy"`
	Notes              *string                         `json:"notes"`
	Allocations        []CommitSourcingAllocationInput `json:"allocations"`
}

type SourcingPlanSummaryView struct {
	BudgetVnd          string `json:"budgetVnd,omitempty"`
	RecommendationHash string `json:"recommendationHash,omitempty"`
	ID                 string `json:"id"`
	RequestID          string `json:"requestId"`
	Strategy           string `json:"strategy"`
	Status             string `json:"status"`
	TotalVnd           string `json:"totalVnd"`
	AllocationCount    int32  `json:"allocationCount"`
	CreatedBy          string `json:"createdBy"`
	CreatedAt          string `json:"createdAt"`
}

type PurchaseOrderLineInput struct {
	SkuID               string  `json:"skuId"`
	OfferID             *string `json:"offerId"`
	OfferRevisionID     *string `json:"offerRevisionId"`
	SourceRequestLineID *string `json:"sourceRequestLineId"`
	QtyPacks            int32   `json:"qtyPacks"`
	UnitPriceVnd        string  `json:"unitPriceVnd"`
	TaxBps              int32   `json:"taxBps"`
	DiscountVnd         string  `json:"discountVnd"`
	Notes               *string `json:"notes"`
}

type CreatePurchaseOrderInput struct {
	SupplierID      string                   `json:"supplierId"`
	WarehouseID     string                   `json:"warehouseId"`
	SourceRequestID *string                  `json:"sourceRequestId"`
	ShippingVnd     string                   `json:"shippingVnd"`
	Notes           *string                  `json:"notes"`
	Lines           []PurchaseOrderLineInput `json:"lines"`
}

type UpdatePurchaseOrderInput struct {
	WarehouseID *string                  `json:"warehouseId"`
	ShippingVnd *string                  `json:"shippingVnd"`
	Notes       *string                  `json:"notes"`
	Lines       []PurchaseOrderLineInput `json:"lines"`
}

type PurchaseOrderLineView struct {
	ID                    string  `json:"id"`
	PurchaseOrderID       string  `json:"purchaseOrderId"`
	RevisionID            string  `json:"revisionId"`
	LineNo                int32   `json:"lineNo"`
	SkuID                 string  `json:"skuId"`
	SkuRevisionID         string  `json:"skuRevisionId"`
	SkuCode               string  `json:"skuCode"`
	SkuName               string  `json:"skuName"`
	OfferID               *string `json:"offerId"`
	OfferRevisionID       *string `json:"offerRevisionId"`
	SourceRequestLineID   *string `json:"sourceRequestLineId"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	QtyPacks              int32   `json:"qtyPacks"`
	BaseUnits             int64   `json:"baseUnits"`
	UnitPriceVnd          string  `json:"unitPriceVnd"`
	TaxBps                int32   `json:"taxBps"`
	DiscountVnd           string  `json:"discountVnd"`
	LineSubtotalVnd       string  `json:"lineSubtotalVnd"`
	LineNetVnd            string  `json:"lineNetVnd"`
	LineTaxVnd            string  `json:"lineTaxVnd"`
	LineTotalVnd          string  `json:"lineTotalVnd"`
	Notes                 *string `json:"notes"`
}

type PurchaseOrderRevisionView struct {
	ID                string  `json:"id"`
	PurchaseOrderID   string  `json:"purchaseOrderId"`
	RevisionNo        int64   `json:"revisionNo"`
	SnapshotHash      string  `json:"snapshotHash"`
	FormulaVersion    string  `json:"formulaVersion"`
	Currency          string  `json:"currency"`
	SubtotalVnd       string  `json:"subtotalVnd"`
	DiscountVnd       string  `json:"discountVnd"`
	NetTotalVnd       string  `json:"netTotalVnd"`
	TaxVnd            string  `json:"taxVnd"`
	ShippingVnd       string  `json:"shippingVnd"`
	TotalVnd          string  `json:"totalVnd"`
	RequiredApprovals int32   `json:"requiredApprovals"`
	ApprovalPolicyID  *string `json:"approvalPolicyId"`
	CreatedBy         string  `json:"createdBy"`
	CreatedAt         string  `json:"createdAt"`
}

type PurchaseOrderApprovalStepView struct {
	ID              string  `json:"id"`
	PurchaseOrderID string  `json:"purchaseOrderId"`
	RevisionID      string  `json:"revisionId"`
	StepNo          int32   `json:"stepNo"`
	RequiredRole    string  `json:"requiredRole"`
	Status          string  `json:"status"`
	ApproverID      *string `json:"approverId"`
	ApproverName    *string `json:"approverName"`
	Reason          *string `json:"reason"`
	DecidedAt       *string `json:"decidedAt"`
}

type DispatchAttemptView struct {
	ID              string  `json:"id"`
	PurchaseOrderID string  `json:"purchaseOrderId"`
	RevisionID      string  `json:"revisionId"`
	SimulationKey   string  `json:"simulationKey"`
	Status          string  `json:"status"`
	ExternalRef     *string `json:"externalRef"`
	PayloadDigest   string  `json:"payloadDigest"`
	ErrorCode       *string `json:"errorCode"`
	Simulation      bool    `json:"simulation"`
	AttemptedBy     string  `json:"attemptedBy"`
	CreatedAt       string  `json:"createdAt"`
	UpdatedAt       string  `json:"updatedAt"`
}

type PurchaseOrderView struct {
	ID                 string  `json:"id"`
	PoNo               string  `json:"poNo"`
	Version            int64   `json:"version"`
	RevisionNo         int64   `json:"revisionNo"`
	CurrentRevisionID  string  `json:"currentRevisionId"`
	SnapshotHash       string  `json:"snapshotHash"`
	SupplierID         string  `json:"supplierId"`
	SupplierCode       string  `json:"supplierCode"`
	SupplierName       string  `json:"supplierName"`
	WarehouseID        string  `json:"warehouseId"`
	WarehouseName      string  `json:"warehouseName"`
	SourceRequestID    *string `json:"sourceRequestId"`
	Status             string  `json:"status"`
	Currency           string  `json:"currency"`
	SubtotalVnd        string  `json:"subtotalVnd"`
	DiscountVnd        string  `json:"discountVnd"`
	NetTotalVnd        string  `json:"netTotalVnd"`
	TaxVnd             string  `json:"taxVnd"`
	ShippingVnd        string  `json:"shippingVnd"`
	TotalVnd           string  `json:"totalVnd"`
	RequiredApprovals  int32   `json:"requiredApprovals"`
	CompletedApprovals int32   `json:"completedApprovals"`
	ExternalRef        *string `json:"externalRef"`
	SimulationBanner   string  `json:"simulationBanner"`
	CreatedBy          string  `json:"createdBy"`
	LastEditedBy       string  `json:"lastEditedBy"`
	SubmittedBy        *string `json:"submittedBy"`
	SubmittedAt        *string `json:"submittedAt"`
	ApprovedAt         *string `json:"approvedAt"`
	DispatchedAt       *string `json:"dispatchedAt"`
	Notes              *string `json:"notes"`
	CreatedAt          string  `json:"createdAt"`
	UpdatedAt          string  `json:"updatedAt"`
}

type PurchaseOrderDetailView struct {
	PurchaseOrder    PurchaseOrderView               `json:"purchaseOrder"`
	CurrentRevision  PurchaseOrderRevisionView       `json:"currentRevision"`
	Lines            []PurchaseOrderLineView         `json:"lines"`
	ApprovalSteps    []PurchaseOrderApprovalStepView `json:"approvalSteps"`
	DispatchAttempts []DispatchAttemptView           `json:"dispatchAttempts"`
	SimulationBanner string                          `json:"simulationBanner"`
}

type PurchaseRequestDetailView struct {
	PurchaseRequest PurchaseRequestView       `json:"purchaseRequest"`
	Lines           []PurchaseRequestLineView `json:"lines"`
	SourcingPlans   []SourcingPlanSummaryView `json:"sourcingPlans"`
	PurchaseOrders  []PurchaseOrderView       `json:"purchaseOrders"`
}

type SourcingCommitResultView struct {
	Plan             SourcingPlanSummaryView `json:"plan"`
	PurchaseRequest  PurchaseRequestView     `json:"purchaseRequest"`
	PurchaseOrders   []PurchaseOrderView     `json:"purchaseOrders"`
	AlreadyCommitted bool                    `json:"alreadyCommitted"`
}

type SubmitPurchaseOrderInput struct {
	Notes *string `json:"notes"`
}

type ApprovalDecisionInput struct {
	SnapshotHash string `json:"snapshotHash"`
	Reason       string `json:"reason"`
}

type DispatchPurchaseOrderInput struct {
	Reason          string `json:"reason"`
	SimulateTimeout bool   `json:"simulateTimeout"`
}

type DispatchPurchaseOrderResultView struct {
	PurchaseOrder    PurchaseOrderView   `json:"purchaseOrder"`
	Attempt          DispatchAttemptView `json:"attempt"`
	Reconciled       bool                `json:"reconciled"`
	SimulationBanner string              `json:"simulationBanner"`
}

type ApprovalQueueItemView struct {
	StepID             string  `json:"stepId"`
	PurchaseOrderID    string  `json:"purchaseOrderId"`
	PoNo               string  `json:"poNo"`
	PoVersion          int64   `json:"poVersion"`
	RevisionID         string  `json:"revisionId"`
	RevisionNo         int64   `json:"revisionNo"`
	SnapshotHash       string  `json:"snapshotHash"`
	SupplierName       string  `json:"supplierName"`
	WarehouseName      string  `json:"warehouseName"`
	TotalVnd           string  `json:"totalVnd"`
	StepNo             int32   `json:"stepNo"`
	RequiredApprovals  int32   `json:"requiredApprovals"`
	CompletedApprovals int32   `json:"completedApprovals"`
	RequiredRole       string  `json:"requiredRole"`
	Status             string  `json:"status"`
	SubmittedBy        *string `json:"submittedBy"`
	SubmittedAt        *string `json:"submittedAt"`
	CanApprove         bool    `json:"canApprove"`
	BlockReason        *string `json:"blockReason"`
}

type PurchaseOrderCloseResultView struct {
	PurchaseOrder        PurchaseOrderView `json:"purchaseOrder"`
	ReceivedPacks        int64             `json:"receivedPacks"`
	AcceptedInvoiceCount int64             `json:"acceptedInvoiceCount"`
	BlockingReasons      []string          `json:"blockingReasons"`
}

// SimulationSupplierAdapter is the sole supplier dispatch adapter; it never performs external network calls or payments.
type SimulationSupplierAdapter struct{}

func (SimulationSupplierAdapter) ExternalRef(simulationKey string) string {
	sum := sha256.Sum256([]byte("sim-dispatch:" + simulationKey))
	return "SIM-PO-" + strings.ToUpper(hex.EncodeToString(sum[:6]))
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "listPurchaseRequests":
		res, err := listPurchaseRequests(ctx, tx, req)
		return res, nil, err
	case "createPurchaseRequest":
		res, err := createPurchaseRequest(ctx, tx, req)
		return res, nil, err
	case "getPurchaseRequest":
		res, err := getPurchaseRequest(ctx, tx, req)
		return res, nil, err
	case "previewSourcingPlan":
		res, err := previewSourcingPlan(ctx, tx, req)
		return res, nil, err
	case "commitSourcingPlan":
		res, err := commitSourcingPlan(ctx, tx, req)
		return res, nil, err
	case "cancelPurchaseRequest":
		res, err := cancelPurchaseRequest(ctx, tx, req)
		return res, nil, err
	case "listPurchaseOrders":
		res, err := listPurchaseOrders(ctx, tx, req)
		return res, nil, err
	case "createPurchaseOrder":
		res, err := createPurchaseOrder(ctx, tx, req)
		return res, nil, err
	case "getPurchaseOrder":
		res, err := getPurchaseOrder(ctx, tx, req)
		return res, nil, err
	case "updatePurchaseOrder":
		res, err := updatePurchaseOrder(ctx, tx, req)
		return res, nil, err
	case "listPurchaseOrderRevisions":
		res, err := listPurchaseOrderRevisions(ctx, tx, req)
		return res, nil, err
	case "submitPurchaseOrder":
		return submitPurchaseOrder(ctx, tx, req, traceparent)
	case "approvePurchaseOrder":
		return approvePurchaseOrder(ctx, tx, req, traceparent)
	case "rejectPurchaseOrder":
		res, err := rejectPurchaseOrder(ctx, tx, req)
		return res, nil, err
	case "revisePurchaseOrder":
		res, err := revisePurchaseOrder(ctx, tx, req)
		return res, nil, err
	case "dispatchPurchaseOrder":
		return dispatchPurchaseOrder(ctx, tx, req, traceparent)
	case "cancelPurchaseOrder":
		res, err := cancelPurchaseOrder(ctx, tx, req)
		return res, nil, err
	case "closePurchaseOrder":
		return closePurchaseOrder(ctx, tx, req, traceparent)
	case "listPendingApprovals":
		res, err := listPendingApprovals(ctx, tx, req)
		return res, nil, err
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func parseVND(s string) (money.VndAmount, error) {
	s = strings.TrimSpace(s)
	if !vndPattern.MatchString(s) {
		return 0, command.Problem("INVALID", 422)
	}
	n, err := strconv.ParseInt(s, 10, 64)
	if err != nil || n < 0 {
		return 0, command.Problem("INVALID", 422)
	}
	return money.VndAmount(n), nil
}

func vndStr(n int64) string {
	return strconv.FormatInt(n, 10)
}

func parseDatePtr(s *string) (pgtype.Date, error) {
	if s == nil || strings.TrimSpace(*s) == "" {
		return pgtype.Date{}, nil
	}
	t, err := time.Parse(time.DateOnly, strings.TrimSpace(*s))
	if err != nil || t.Year() < 1970 {
		return pgtype.Date{}, command.Problem("INVALID", 422)
	}
	return pgtype.Date{Time: t, Valid: true}, nil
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

func textPtr(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	s := t.String
	return &s
}

func toPGText(s *string) pgtype.Text {
	if s == nil || strings.TrimSpace(*s) == "" {
		return pgtype.Text{}
	}
	return pgtype.Text{String: strings.TrimSpace(*s), Valid: true}
}

func int4Ptr(v pgtype.Int4) *int32 {
	if !v.Valid {
		return nil
	}
	n := v.Int32
	return &n
}

func uuidPtr(u pgtype.UUID) *string {
	if !u.Valid {
		return nil
	}
	s := uuid.UUID(u.Bytes).String()
	return &s
}

func uuidVal(u pgtype.UUID) string {
	if !u.Valid {
		return ""
	}
	return uuid.UUID(u.Bytes).String()
}

func pgUUIDFromStr(s string) pgtype.UUID {
	u, err := uuid.Parse(s)
	if err != nil {
		return pgtype.UUID{}
	}
	return pgtype.UUID{Bytes: u, Valid: true}
}

func pgUUIDFromPtr(s *string) pgtype.UUID {
	if s == nil || *s == "" {
		return pgtype.UUID{}
	}
	return pgUUIDFromStr(*s)
}

func shortRef(prefix string) string {
	u := strings.ToUpper(strings.ReplaceAll(uuid.NewString(), "-", ""))
	return fmt.Sprintf("%s-%s", prefix, u[:10])
}

type canonicalSnapshotLine struct {
	LineNo          int32  `json:"lineNo"`
	SkuID           string `json:"skuId"`
	SkuRevisionID   string `json:"skuRevisionId"`
	OfferRevisionID string `json:"offerRevisionId"`
	QtyPacks        int32  `json:"qtyPacks"`
	UnitPriceVnd    int64  `json:"unitPriceVnd"`
	DiscountVnd     int64  `json:"discountVnd"`
	TaxBps          int32  `json:"taxBps"`
	LineTotalVnd    int64  `json:"lineTotalVnd"`
}

func computePOSnapshotHash(poID, supplierID, warehouseID string, revNo int64, subtotal, discount, net, tax, shipping, total int64, lines []canonicalSnapshotLine) string {
	payload, _ := json.Marshal(map[string]any{
		"formula":     FormulaVersionV1,
		"poId":        poID,
		"supplierId":  supplierID,
		"warehouseId": warehouseID,
		"revisionNo":  revNo,
		"subtotalVnd": subtotal,
		"discountVnd": discount,
		"netTotalVnd": net,
		"taxVnd":      tax,
		"shippingVnd": shipping,
		"totalVnd":    total,
		"lines":       lines,
	})
	sum := sha256.Sum256(payload)
	return hex.EncodeToString(sum[:])
}
