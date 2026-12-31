// Code generated from OpenAPI. DO NOT EDIT.
package internal

import (
	"context"
	"io"
	"net/http"
	"net/url"
	"strings"
)
import (
	"bytes"
	"encoding/json"
)

type Health struct {
	Status string `json:"status"`
}
type Meta struct {
	Request_id  string  `json:"request_id"`
	Version     int64   `json:"version"`
	Has_more    bool    `json:"has_more,omitempty"`
	Next_cursor *string `json:"next_cursor,omitempty"`
}
type Problem struct {
	Type            string `json:"type"`
	Title           string `json:"title"`
	Status          int64  `json:"status"`
	Code            string `json:"code"`
	Request_id      string `json:"request_id"`
	Current_version int64  `json:"current_version,omitempty"`
}
type JobClaimInput struct {
	WorkerId     string `json:"workerId"`
	Queue        string `json:"queue"`
	LeaseSeconds int64  `json:"leaseSeconds,omitempty"`
}
type JobClaimResult struct {
	Claimed     bool           `json:"claimed"`
	Reason      *string        `json:"reason"`
	JobId       string         `json:"jobId"`
	TenantId    *string        `json:"tenantId"`
	EntityType  *string        `json:"entityType"`
	EntityId    *string        `json:"entityId"`
	RunId       *string        `json:"runId"`
	Stage       *string        `json:"stage"`
	Queue       *string        `json:"queue"`
	Generation  int64          `json:"generation"`
	FenceToken  int64          `json:"fenceToken"`
	AttemptNo   int64          `json:"attemptNo"`
	LeaseUntil  *string        `json:"leaseUntil"`
	InputHash   *string        `json:"inputHash"`
	Traceparent *string        `json:"traceparent"`
	Payload     map[string]any `json:"payload"`
}
type JobHeartbeatInput struct {
	WorkerId     string `json:"workerId"`
	FenceToken   int64  `json:"fenceToken"`
	LeaseSeconds int64  `json:"leaseSeconds,omitempty"`
}
type JobLease struct {
	JobId      string `json:"jobId"`
	FenceToken int64  `json:"fenceToken"`
	LeaseOwner string `json:"leaseOwner"`
	LeaseUntil string `json:"leaseUntil"`
	State      string `json:"state"`
}
type JobArtifactRef struct {
	Kind      string `json:"kind"`
	ObjectKey string `json:"objectKey"`
	Sha256    string `json:"sha256"`
	SizeBytes int64  `json:"sizeBytes"`
}
type JobCompleteInput struct {
	WorkerId            string           `json:"workerId"`
	FenceToken          int64            `json:"fenceToken"`
	InputHash           string           `json:"inputHash"`
	OutputSchemaVersion int64            `json:"outputSchemaVersion"`
	ResultDigest        string           `json:"resultDigest"`
	Artifacts           []JobArtifactRef `json:"artifacts"`
	Result              map[string]any   `json:"result"`
}
type JobCompletion struct {
	JobId       string `json:"jobId"`
	State       string `json:"state"`
	FenceToken  int64  `json:"fenceToken"`
	AttemptNo   int64  `json:"attemptNo"`
	CompletedAt string `json:"completedAt"`
}
type JobFailInput struct {
	WorkerId          string             `json:"workerId"`
	FenceToken        int64              `json:"fenceToken"`
	ErrorCode         string             `json:"errorCode"`
	ErrorMessage      string             `json:"errorMessage"`
	Retryable         bool               `json:"retryable"`
	RetryAfterSeconds *int64             `json:"retryAfterSeconds,omitempty"`
	Observations      []StageObservation `json:"observations,omitempty"`
}
type JobFailureRecorded struct {
	JobId      string  `json:"jobId"`
	State      string  `json:"state"`
	FenceToken int64   `json:"fenceToken"`
	AttemptNo  int64   `json:"attemptNo"`
	DueAt      *string `json:"dueAt"`
}
type DocumentScanResultInput struct {
	JobId          string   `json:"jobId"`
	WorkerId       string   `json:"workerId"`
	FenceToken     int64    `json:"fenceToken"`
	InputHash      string   `json:"inputHash"`
	Verdict        string   `json:"verdict"`
	DetectedMime   string   `json:"detectedMime"`
	ServerSha256   string   `json:"serverSha256"`
	SizeBytes      int64    `json:"sizeBytes"`
	PageCount      *int64   `json:"pageCount"`
	ReasonCodes    []string `json:"reasonCodes"`
	ScannerVersion string   `json:"scannerVersion"`
	Retryable      bool     `json:"retryable"`
}
type DocumentScanRecorded struct {
	DocumentId     string `json:"documentId"`
	DocumentStatus string `json:"documentStatus"`
	JobId          string `json:"jobId"`
	JobState       string `json:"jobState"`
	ScanResultId   string `json:"scanResultId"`
	Verdict        string `json:"verdict"`
}
type EvidenceAnchor struct {
	EvidenceId     string  `json:"evidenceId"`
	ArtifactId     *string `json:"artifactId"`
	SourceType     string  `json:"sourceType"`
	PageNo         *int64  `json:"pageNo"`
	BboxMilli      []int64 `json:"bboxMilli"`
	SheetName      *string `json:"sheetName"`
	CellRef        *string `json:"cellRef"`
	SpanStart      *int64  `json:"spanStart"`
	SpanEnd        *int64  `json:"spanEnd"`
	RawText        string  `json:"rawText"`
	ArtifactSha256 string  `json:"artifactSha256"`
}
type ExtractionIssue struct {
	Code     string `json:"code"`
	Severity string `json:"severity"`
	Scope    string `json:"scope"`
	Message  string `json:"message"`
}
type ExtractedHeader struct {
	DocumentType  string   `json:"documentType"`
	SupplierName  *string  `json:"supplierName"`
	ReferenceNo   *string  `json:"referenceNo"`
	IssueDate     *string  `json:"issueDate"`
	ValidUntil    *string  `json:"validUntil"`
	Currency      *string  `json:"currency"`
	NetTotalVnd   *string  `json:"netTotalVnd"`
	TaxTotalVnd   *string  `json:"taxTotalVnd"`
	GrossTotalVnd *string  `json:"grossTotalVnd"`
	EvidenceIds   []string `json:"evidenceIds"`
	Provenance    string   `json:"provenance"`
	ConfidenceBps int64    `json:"confidenceBps"`
}
type ExtractedPage struct {
	PageNo         int64   `json:"pageNo"`
	Routing        string  `json:"routing"`
	WidthPx        *int64  `json:"widthPx"`
	HeightPx       *int64  `json:"heightPx"`
	RotationDeg    int64   `json:"rotationDeg"`
	ArtifactKey    *string `json:"artifactKey"`
	Checksum       *string `json:"checksum"`
	TextQualityBps int64   `json:"textQualityBps"`
	PreviewPath    *string `json:"previewPath"`
}
type ExtractedRow struct {
	Id                   *string  `json:"id"`
	RevisionNo           int64    `json:"revisionNo"`
	SourceRowKey         string   `json:"sourceRowKey"`
	Ordinal              int64    `json:"ordinal"`
	RawName              *string  `json:"rawName"`
	NormalizedName       *string  `json:"normalizedName"`
	SupplierSku          *string  `json:"supplierSku"`
	Barcode              *string  `json:"barcode"`
	Brand                *string  `json:"brand"`
	IngredientsRaw       []string `json:"ingredientsRaw"`
	StrengthRaw          []string `json:"strengthRaw"`
	DosageForm           *string  `json:"dosageForm"`
	Route                *string  `json:"route"`
	ReleaseType          *string  `json:"releaseType"`
	Manufacturer         *string  `json:"manufacturer"`
	PackRaw              *string  `json:"packRaw"`
	LotNumber            *string  `json:"lotNumber"`
	ExpiryDate           *string  `json:"expiryDate"`
	QtyPacks             *int64   `json:"qtyPacks"`
	OrderUnit            *string  `json:"orderUnit"`
	UnitPriceVnd         *string  `json:"unitPriceVnd"`
	PriceBasis           *string  `json:"priceBasis"`
	TaxBps               *int64   `json:"taxBps"`
	LineTotalVnd         *string  `json:"lineTotalVnd"`
	Notes                *string  `json:"notes"`
	Provenance           string   `json:"provenance"`
	ConfidenceBps        int64    `json:"confidenceBps"`
	EvidenceIds          []string `json:"evidenceIds"`
	Warnings             []string `json:"warnings"`
	Issues               []string `json:"issues"`
	PromptInjectionFlags []string `json:"promptInjectionFlags"`
}
type AiUsageEvent struct {
	Id                    string  `json:"id"`
	DocumentId            *string `json:"documentId"`
	JobId                 *string `json:"jobId"`
	RunId                 *string `json:"runId"`
	CallId                string  `json:"callId"`
	AttemptNo             int64   `json:"attemptNo"`
	AttemptCount          int64   `json:"attemptCount"`
	Stage                 string  `json:"stage"`
	Provider              string  `json:"provider"`
	Model                 string  `json:"model"`
	PromptVersion         string  `json:"promptVersion"`
	Status                string  `json:"status"`
	InputTokens           int64   `json:"inputTokens"`
	OutputTokens          int64   `json:"outputTokens"`
	CacheTokens           int64   `json:"cacheTokens"`
	LatencyMs             int64   `json:"latencyMs"`
	EstimatedCostMicroUsd int64   `json:"estimatedCostMicroUsd"`
	FallbackUsed          bool    `json:"fallbackUsed"`
	FallbackReason        *string `json:"fallbackReason"`
	RepairUsed            bool    `json:"repairUsed"`
	PolicyVersion         string  `json:"policyVersion"`
	ErrorCode             *string `json:"errorCode"`
	CreatedAt             string  `json:"createdAt"`
}
type DocumentExtractionResultInput struct {
	JobId                string             `json:"jobId"`
	RunId                string             `json:"runId"`
	WorkerId             string             `json:"workerId"`
	FenceToken           int64              `json:"fenceToken"`
	InputHash            string             `json:"inputHash"`
	ExtractionMethod     string             `json:"extractionMethod"`
	ExtractionStatus     string             `json:"extractionStatus"`
	ConfidenceBps        int64              `json:"confidenceBps"`
	ParserVersion        string             `json:"parserVersion"`
	ModelVersion         string             `json:"modelVersion"`
	PromptVersion        string             `json:"promptVersion"`
	Header               ExtractedHeader    `json:"header"`
	Pages                []ExtractedPage    `json:"pages"`
	Rows                 []ExtractedRow     `json:"rows"`
	EvidenceAnchors      []EvidenceAnchor   `json:"evidenceAnchors"`
	Warnings             []string           `json:"warnings"`
	PromptInjectionFlags []string           `json:"promptInjectionFlags"`
	Issues               []ExtractionIssue  `json:"issues"`
	Retryable            bool               `json:"retryable"`
	Observations         []StageObservation `json:"observations,omitempty"`
}
type DocumentExtractionRecorded struct {
	DocumentId     string `json:"documentId"`
	DocumentStatus string `json:"documentStatus"`
	RunId          string `json:"runId"`
	JobId          string `json:"jobId"`
	JobState       string `json:"jobState"`
	RowCount       int64  `json:"rowCount"`
	PageCount      int64  `json:"pageCount"`
}
type AiBudgetReserveInput struct {
	TenantId        string  `json:"tenantId"`
	JobId           *string `json:"jobId"`
	CallId          string  `json:"callId"`
	Provider        string  `json:"provider"`
	Model           string  `json:"model"`
	EstimatedTokens int64   `json:"estimatedTokens"`
	Day             *string `json:"day,omitempty"`
}
type AiBudgetReservation struct {
	Allowed         bool    `json:"allowed"`
	Reason          *string `json:"reason"`
	Day             string  `json:"day"`
	DailyTokenCap   int64   `json:"dailyTokenCap"`
	ReservedTokens  int64   `json:"reservedTokens"`
	RemainingTokens int64   `json:"remainingTokens"`
	ReservationId   *string `json:"reservationId"`
}
type AiUsageRecordInput struct {
	TenantId              string  `json:"tenantId"`
	DocumentId            *string `json:"documentId"`
	JobId                 *string `json:"jobId"`
	RunId                 *string `json:"runId"`
	CallId                string  `json:"callId"`
	AttemptNo             int64   `json:"attemptNo"`
	AttemptCount          int64   `json:"attemptCount"`
	Stage                 string  `json:"stage"`
	Provider              string  `json:"provider"`
	Model                 string  `json:"model"`
	PromptVersion         string  `json:"promptVersion"`
	Status                string  `json:"status"`
	InputTokens           int64   `json:"inputTokens"`
	OutputTokens          int64   `json:"outputTokens"`
	CacheTokens           int64   `json:"cacheTokens"`
	LatencyMs             int64   `json:"latencyMs"`
	EstimatedCostMicroUsd int64   `json:"estimatedCostMicroUsd"`
	FallbackUsed          bool    `json:"fallbackUsed"`
	FallbackReason        *string `json:"fallbackReason"`
	PolicyVersion         string  `json:"policyVersion"`
	RepairUsed            bool    `json:"repairUsed"`
	ErrorCode             *string `json:"errorCode"`
}
type DocumentArtifactUploaded struct {
	ArtifactId   string `json:"artifactId"`
	DocumentId   string `json:"documentId"`
	ObjectKey    string `json:"objectKey"`
	ArtifactName string `json:"artifactName"`
	Kind         string `json:"kind"`
	ContentType  string `json:"contentType"`
	SizeBytes    int64  `json:"sizeBytes"`
	Sha256       string `json:"sha256"`
}
type GateEvaluations struct {
	G01 string `json:"G01"`
	G02 string `json:"G02"`
	G03 string `json:"G03"`
	G04 string `json:"G04"`
	G05 string `json:"G05"`
	G06 string `json:"G06"`
	G07 string `json:"G07"`
	G08 string `json:"G08"`
	G09 string `json:"G09"`
	G10 string `json:"G10"`
	G11 string `json:"G11"`
}
type MatchCandidate struct {
	SkuId            string          `json:"skuId"`
	SkuRevisionId    string          `json:"skuRevisionId"`
	SkuCode          string          `json:"skuCode"`
	SkuRevisionNo    int64           `json:"skuRevisionNo"`
	Brand            string          `json:"brand"`
	ExactMatch       bool            `json:"exactMatch"`
	Bm25Rank         *int64          `json:"bm25Rank"`
	DenseRank        *int64          `json:"denseRank"`
	FuzzyRank        *int64          `json:"fuzzyRank"`
	RrfScoreBps      int64           `json:"rrfScoreBps"`
	RerankerScoreBps int64           `json:"rerankerScoreBps"`
	CalibratedPBps   *int64          `json:"calibratedPBps"`
	Gates            GateEvaluations `json:"gates"`
	EligibleForAuto  bool            `json:"eligibleForAuto"`
	RejectionReasons []string        `json:"rejectionReasons"`
}
type RowMatchResult struct {
	RowId                 string           `json:"rowId"`
	RowRevisionId         string           `json:"rowRevisionId"`
	SourceRowKey          string           `json:"sourceRowKey"`
	Decision              string           `json:"decision"`
	DecisionReason        string           `json:"decisionReason"`
	SelectedSkuId         *string          `json:"selectedSkuId"`
	SelectedSkuRevisionId *string          `json:"selectedSkuRevisionId"`
	CalibratedPBps        *int64           `json:"calibratedPBps"`
	UsedExactFastPath     bool             `json:"usedExactFastPath"`
	UsedSemanticRetrieval bool             `json:"usedSemanticRetrieval"`
	ReasonCodes           []string         `json:"reasonCodes"`
	Candidates            []MatchCandidate `json:"candidates"`
}
type MatchSummary struct {
	TotalRows             int64 `json:"totalRows"`
	AutoMatchedCount      int64 `json:"autoMatchedCount"`
	NeedsReviewCount      int64 `json:"needsReviewCount"`
	UnmatchedCount        int64 `json:"unmatchedCount"`
	RejectedConflictCount int64 `json:"rejectedConflictCount"`
	ManualMatchedCount    int64 `json:"manualMatchedCount"`
	ExcludedCount         int64 `json:"excludedCount"`
	RetrievalDegraded     bool  `json:"retrievalDegraded"`
}
type DocumentMatchResultInput struct {
	JobId             string             `json:"jobId"`
	RunId             string             `json:"runId"`
	WorkerId          string             `json:"workerId"`
	FenceToken        int64              `json:"fenceToken"`
	InputHash         string             `json:"inputHash"`
	PolicyVersion     string             `json:"policyVersion"`
	IndexGeneration   *string            `json:"indexGeneration"`
	RetrievalDegraded bool               `json:"retrievalDegraded"`
	ModelVersion      string             `json:"modelVersion"`
	Rows              []RowMatchResult   `json:"rows"`
	Observations      []StageObservation `json:"observations,omitempty"`
}
type DocumentMatchRecorded struct {
	DocumentId     string       `json:"documentId"`
	DocumentStatus string       `json:"documentStatus"`
	MatchRunId     string       `json:"matchRunId"`
	JobId          string       `json:"jobId"`
	JobState       string       `json:"jobState"`
	Summary        MatchSummary `json:"summary"`
}
type CatalogIndexComponent struct {
	IngredientCode    string   `json:"ingredientCode"`
	IngredientNames   []string `json:"ingredientNames,omitempty"`
	Amount            string   `json:"amount"`
	Unit              string   `json:"unit"`
	DenominatorAmount string   `json:"denominatorAmount"`
	DenominatorUnit   string   `json:"denominatorUnit"`
}
type MatchCandidateLookupInput struct {
	WorkerId   string   `json:"workerId"`
	FenceToken int64    `json:"fenceToken"`
	RowOffset  int64    `json:"rowOffset,omitempty"`
	SkuIds     []string `json:"skuIds,omitempty"`
}
type MatchCandidateLookupRow struct {
	RowId         string   `json:"rowId"`
	ExactSkuId    *string  `json:"exactSkuId"`
	ExactConflict bool     `json:"exactConflict"`
	FuzzySkuIds   []string `json:"fuzzySkuIds"`
}
type MatchCandidateLookup struct {
	ActiveGenerationId *string                   `json:"activeGenerationId"`
	CollectionName     *string                   `json:"collectionName"`
	Rows               []MatchCandidateLookupRow `json:"rows"`
	Items              []CatalogIndexSkuItem     `json:"items"`
}
type CatalogIndexSkuItem struct {
	SkuId                     string                  `json:"skuId"`
	SkuRevisionId             string                  `json:"skuRevisionId"`
	SkuRevisionNo             int64                   `json:"skuRevisionNo"`
	SkuCode                   string                  `json:"skuCode"`
	Brand                     string                  `json:"brand"`
	GenericName               string                  `json:"genericName"`
	DosageForm                string                  `json:"dosageForm"`
	Route                     string                  `json:"route"`
	ReleaseType               string                  `json:"releaseType"`
	ManufacturerCode          string                  `json:"manufacturerCode"`
	PackOrderUnit             string                  `json:"packOrderUnit"`
	PackBaseUnit              string                  `json:"packBaseUnit"`
	PackBaseUnitsPerOrderPack int64                   `json:"packBaseUnitsPerOrderPack"`
	Status                    string                  `json:"status"`
	IdentitySignature         string                  `json:"identitySignature"`
	Components                []CatalogIndexComponent `json:"components"`
	VerifiedIdentifiers       []string                `json:"verifiedIdentifiers"`
	VerifiedAliases           []string                `json:"verifiedAliases"`
}
type CatalogIndexSnapshot struct {
	TenantId         string                `json:"tenantId"`
	ActiveSkuCount   int64                 `json:"activeSkuCount"`
	ArchivedSkuCount int64                 `json:"archivedSkuCount"`
	Checksum         string                `json:"checksum"`
	WatermarkAt      string                `json:"watermarkAt"`
	Items            []CatalogIndexSkuItem `json:"items"`
}
type IndexGenerationPromoteInput struct {
	TenantId            string `json:"tenantId"`
	JobId               string `json:"jobId"`
	WorkerId            string `json:"workerId"`
	FenceToken          int64  `json:"fenceToken"`
	CollectionName      string `json:"collectionName"`
	ExpectedActiveCount int64  `json:"expectedActiveCount"`
	IndexedCount        int64  `json:"indexedCount"`
	Checksum            string `json:"checksum"`
	EmbeddingModel      string `json:"embeddingModel"`
	SparseModel         string `json:"sparseModel"`
	RerankerModel       string `json:"rerankerModel"`
}
type IndexGenerationPromoted struct {
	GenerationId      string  `json:"generationId"`
	Status            string  `json:"status"`
	ActiveGeneration  *string `json:"activeGeneration"`
	PreservedPrevious bool    `json:"preservedPrevious"`
	Reason            *string `json:"reason"`
}
type CopilotToolInput struct {
	Arguments map[string]any `json:"arguments"`
}
type CopilotToolSource struct {
	Label string `json:"label"`
	Href  string `json:"href"`
	AsOf  string `json:"asOf"`
}
type CopilotToolResult struct {
	AsOf       string              `json:"asOf"`
	Data       map[string]any      `json:"data"`
	SourceRefs []CopilotToolSource `json:"sourceRefs"`
	Warnings   []string            `json:"warnings"`
	Truncated  bool                `json:"truncated"`
}
type EvalResultInput struct {
	TenantId string `json:"tenantId"`
	RunId    string `json:"runId"`
	Manifest string `json:"manifest"`
}
type EvalReceipt struct {
	Id             string `json:"id"`
	Version        int64  `json:"version"`
	ManifestSha256 string `json:"manifestSha256"`
}
type AnalysisRequest struct {
	WarehouseId  *string `json:"warehouseId,omitempty"`
	WeekStartVn  *string `json:"weekStartVn,omitempty"`
	AsOf         *string `json:"asOf,omitempty"`
	BudgetCapVnd int64   `json:"budgetCapVnd"`
	RequestId    *string `json:"requestId,omitempty"`
}
type AnalysisScope struct {
	WarehouseId *string `json:"warehouseId,omitempty"`
	WeekStartVn *string `json:"weekStartVn,omitempty"`
	RequestId   *string `json:"requestId,omitempty"`
	AsOf        string  `json:"asOf"`
}
type EvidenceRef struct {
	Label      string `json:"label"`
	Href       string `json:"href"`
	AsOf       string `json:"asOf"`
	Revision   string `json:"revision,omitempty"`
	SourceType string `json:"sourceType,omitempty"`
}
type EligibleOffer struct {
	OfferId          string  `json:"offerId"`
	OfferRevisionId  string  `json:"offerRevisionId"`
	SupplierId       string  `json:"supplierId"`
	SkuId            string  `json:"skuId"`
	SkuRevisionId    string  `json:"skuRevisionId"`
	PriceVnd         string  `json:"priceVnd"`
	TaxBps           int64   `json:"taxBps"`
	DiscountVnd      string  `json:"discountVnd"`
	ShippingVnd      *string `json:"shippingVnd,omitempty"`
	Moq              int64   `json:"moq"`
	AvailablePacks   *int64  `json:"availablePacks,omitempty"`
	LeadDays         int64   `json:"leadDays"`
	ValidTo          string  `json:"validTo"`
	SourceDocumentId *string `json:"sourceDocumentId,omitempty"`
	Eligible         bool    `json:"eligible"`
}
type AnalysisFinding struct {
	Code      string `json:"code"`
	Severity  string `json:"severity"`
	Message   string `json:"message"`
	SourceRef string `json:"sourceRef,omitempty"`
}
type DecisionAllocation struct {
	RequestLineId   string `json:"requestLineId"`
	OfferId         string `json:"offerId"`
	OfferRevisionId string `json:"offerRevisionId"`
	SupplierId      string `json:"supplierId"`
	SkuId           string `json:"skuId"`
	SkuRevisionId   string `json:"skuRevisionId"`
	SkuCode         string `json:"skuCode,omitempty"`
	QtyPacks        int64  `json:"qtyPacks"`
	LineTotalVnd    string `json:"lineTotalVnd"`
}
type DecisionShortfall struct {
	RequestLineId  string `json:"requestLineId"`
	SkuId          string `json:"skuId"`
	RequestedPacks int64  `json:"requestedPacks"`
	AllocatedPacks int64  `json:"allocatedPacks"`
	ShortfallPacks int64  `json:"shortfallPacks"`
	Reason         string `json:"reason,omitempty"`
}
type ExcludedOfferSummary struct {
	OfferRevisionId string   `json:"offerRevisionId"`
	Reasons         []string `json:"reasons"`
}
type ExcludedLotSummary struct {
	LotId  string `json:"lotId"`
	Reason string `json:"reason"`
}
type DecisionPacket struct {
	Status               string                 `json:"status"`
	Certificate          string                 `json:"certificate"`
	Scope                AnalysisScope          `json:"scope"`
	AsOf                 string                 `json:"asOf"`
	BudgetCapVnd         int64                  `json:"budgetCapVnd"`
	TotalVnd             *string                `json:"totalVnd,omitempty"`
	RemainingBudgetVnd   *string                `json:"remainingBudgetVnd,omitempty"`
	ObjectiveNum         int64                  `json:"objectiveNum,omitempty"`
	ObjectiveDen         int64                  `json:"objectiveDen,omitempty"`
	IsMultiSupplier      bool                   `json:"isMultiSupplier"`
	DraftEligible        bool                   `json:"draftEligible"`
	Allocations          []DecisionAllocation   `json:"allocations"`
	Shortfalls           []DecisionShortfall    `json:"shortfalls,omitempty"`
	ExcludedOffers       []ExcludedOfferSummary `json:"excludedOffers,omitempty"`
	ExcludedLots         []ExcludedLotSummary   `json:"excludedLots,omitempty"`
	UnprocessedDocuments []string               `json:"unprocessedDocuments,omitempty"`
	Reasons              []string               `json:"reasons"`
	PermittedScope       []string               `json:"permittedScope"`
	NextSteps            []string               `json:"nextSteps"`
	EvidenceRefs         []EvidenceRef          `json:"evidenceRefs"`
	ReadCount            int64                  `json:"readCount"`
	PermittedCount       int64                  `json:"permittedCount"`
	Truncated            bool                   `json:"truncated"`
	InventoryRevision    *string                `json:"inventoryRevision,omitempty"`
	ScopeSnapshotHash    *string                `json:"scopeSnapshotHash,omitempty"`
}
type StageObservation struct {
	Stage      string `json:"stage"`
	Status     string `json:"status"`
	DurationMs int64  `json:"durationMs"`
	Calls      int64  `json:"calls"`
}
type Client struct {
	Base string
	HTTP *http.Client
}

func (c Client) Internalready(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/health/ready"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	req, err := http.NewRequestWithContext(ctx, "GET", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ClaimJob(ctx context.Context, jobId string, body JobClaimInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/jobs/{jobId}/claim"
	path = strings.Replace(path, "{jobId}", url.PathEscape(jobId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) HeartbeatJob(ctx context.Context, jobId string, body JobHeartbeatInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/jobs/{jobId}/heartbeat"
	path = strings.Replace(path, "{jobId}", url.PathEscape(jobId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) CompleteJob(ctx context.Context, jobId string, body JobCompleteInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/jobs/{jobId}/complete"
	path = strings.Replace(path, "{jobId}", url.PathEscape(jobId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) FailJob(ctx context.Context, jobId string, body JobFailInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/jobs/{jobId}/fail"
	path = strings.Replace(path, "{jobId}", url.PathEscape(jobId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) RecordDocumentScanResult(ctx context.Context, documentId string, body DocumentScanResultInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/documents/{documentId}/scan-result"
	path = strings.Replace(path, "{documentId}", url.PathEscape(documentId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) GetDocumentQuarantineContent(ctx context.Context, documentId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/documents/{documentId}/quarantine-content"
	path = strings.Replace(path, "{documentId}", url.PathEscape(documentId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	req, err := http.NewRequestWithContext(ctx, "GET", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) RecordDocumentExtractionResult(ctx context.Context, documentId string, body DocumentExtractionResultInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/documents/{documentId}/extraction-result"
	path = strings.Replace(path, "{documentId}", url.PathEscape(documentId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ReserveAiBudget(ctx context.Context, body AiBudgetReserveInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/ai/budget/reserve"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) RecordAiUsage(ctx context.Context, body AiUsageRecordInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/ai/usage"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) UploadDocumentArtifact(ctx context.Context, documentId string, artifactName string, body io.Reader, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/documents/{documentId}/artifacts/{artifactName}"
	path = strings.Replace(path, "{documentId}", url.PathEscape(documentId), 1)
	path = strings.Replace(path, "{artifactName}", url.PathEscape(artifactName), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	content = body
	req, err := http.NewRequestWithContext(ctx, "PUT", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	if req.Header.Get("Content-Type") == "" {
		req.Header.Set("Content-Type", "application/octet-stream")
	}
	return c.HTTP.Do(req)
}
func (c Client) RecordDocumentMatchResult(ctx context.Context, documentId string, body DocumentMatchResultInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/documents/{documentId}/match-result"
	path = strings.Replace(path, "{documentId}", url.PathEscape(documentId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) GetCatalogIndexSnapshot(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/catalog/index-snapshot"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	req, err := http.NewRequestWithContext(ctx, "GET", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ResolveMatchCandidates(ctx context.Context, jobId string, body MatchCandidateLookupInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/jobs/{jobId}/match-candidates"
	path = strings.Replace(path, "{jobId}", url.PathEscape(jobId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) PromoteCatalogIndexGeneration(ctx context.Context, generationId string, body IndexGenerationPromoteInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/catalog/index/generations/{generationId}/promote"
	path = strings.Replace(path, "{generationId}", url.PathEscape(generationId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) RunCopilotTool(ctx context.Context, toolName string, body CopilotToolInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/copilot/tools/{toolName}"
	path = strings.Replace(path, "{toolName}", url.PathEscape(toolName), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) RecordEvalResult(ctx context.Context, body EvalResultInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/eval-results"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
