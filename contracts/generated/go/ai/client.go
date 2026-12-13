// Code generated from OpenAPI. DO NOT EDIT.
package ai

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
type JobDispatchInput struct {
	EventId       string `json:"eventId"`
	JobId         string `json:"jobId"`
	TenantId      string `json:"tenantId"`
	Stage         string `json:"stage"`
	Queue         string `json:"queue"`
	Generation    int64  `json:"generation"`
	SchemaVersion int64  `json:"schemaVersion"`
	Traceparent   string `json:"traceparent"`
}
type JobDispatchAck struct {
	Accepted bool   `json:"accepted"`
	TaskId   string `json:"taskId"`
	JobId    string `json:"jobId"`
	Queue    string `json:"queue"`
}
type ScanRequest struct {
	DocumentId   string `json:"documentId"`
	JobId        string `json:"jobId"`
	WorkerId     string `json:"workerId"`
	FenceToken   int64  `json:"fenceToken"`
	Filename     string `json:"filename"`
	DeclaredMime string `json:"declaredMime"`
	MaxBytes     int64  `json:"maxBytes"`
}
type ScanReport struct {
	DocumentId     string   `json:"documentId"`
	Verdict        string   `json:"verdict"`
	DetectedMime   string   `json:"detectedMime"`
	ServerSha256   string   `json:"serverSha256"`
	SizeBytes      int64    `json:"sizeBytes"`
	PageCount      *int64   `json:"pageCount"`
	ReasonCodes    []string `json:"reasonCodes"`
	ScannerVersion string   `json:"scannerVersion"`
	Retryable      bool     `json:"retryable"`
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
	RepairUsed            bool    `json:"repairUsed"`
	ErrorCode             *string `json:"errorCode"`
	CreatedAt             string  `json:"createdAt"`
}
type ExtractRequest struct {
	DocumentId    string  `json:"documentId"`
	JobId         string  `json:"jobId"`
	RunId         string  `json:"runId"`
	TenantId      string  `json:"tenantId"`
	WorkerId      string  `json:"workerId"`
	FenceToken    int64   `json:"fenceToken"`
	Filename      string  `json:"filename"`
	DeclaredMime  string  `json:"declaredMime"`
	SimulateFault *string `json:"simulateFault,omitempty"`
}
type ExtractReport struct {
	DocumentId           string            `json:"documentId"`
	RunId                string            `json:"runId"`
	DocumentType         string            `json:"documentType"`
	ExtractionMethod     string            `json:"extractionMethod"`
	ExtractionStatus     string            `json:"extractionStatus"`
	ConfidenceBps        int64             `json:"confidenceBps"`
	PageCount            int64             `json:"pageCount"`
	RowCount             int64             `json:"rowCount"`
	Header               ExtractedHeader   `json:"header"`
	Pages                []ExtractedPage   `json:"pages"`
	Rows                 []ExtractedRow    `json:"rows"`
	EvidenceAnchors      []EvidenceAnchor  `json:"evidenceAnchors"`
	Warnings             []string          `json:"warnings"`
	PromptInjectionFlags []string          `json:"promptInjectionFlags"`
	Issues               []ExtractionIssue `json:"issues"`
	ParserVersion        string            `json:"parserVersion"`
	ModelVersion         string            `json:"modelVersion"`
	PromptVersion        string            `json:"promptVersion"`
	RepairAttempts       int64             `json:"repairAttempts"`
	FallbackUsed         bool              `json:"fallbackUsed"`
	BudgetExhausted      bool              `json:"budgetExhausted"`
	Retryable            bool              `json:"retryable"`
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
type MatchRequest struct {
	DocumentId            string `json:"documentId"`
	JobId                 string `json:"jobId"`
	RunId                 string `json:"runId"`
	TenantId              string `json:"tenantId"`
	WorkerId              string `json:"workerId"`
	FenceToken            int64  `json:"fenceToken"`
	PolicyVersion         string `json:"policyVersion"`
	CalibratedAutoEnabled bool   `json:"calibratedAutoEnabled"`
	SimulateQdrantOutage  bool   `json:"simulateQdrantOutage,omitempty"`
}
type MatchReport struct {
	DocumentId        string           `json:"documentId"`
	RunId             string           `json:"runId"`
	PolicyVersion     string           `json:"policyVersion"`
	IndexGeneration   *string          `json:"indexGeneration"`
	RetrievalDegraded bool             `json:"retrievalDegraded"`
	ModelVersion      string           `json:"modelVersion"`
	Summary           MatchSummary     `json:"summary"`
	Rows              []RowMatchResult `json:"rows"`
}
type AiIndexRebuildRequest struct {
	TenantId              string `json:"tenantId"`
	JobId                 string `json:"jobId"`
	GenerationId          string `json:"generationId"`
	WorkerId              string `json:"workerId"`
	FenceToken            int64  `json:"fenceToken"`
	SimulateInterrupt     bool   `json:"simulateInterrupt,omitempty"`
	SimulateCountMismatch bool   `json:"simulateCountMismatch,omitempty"`
}
type AiIndexRebuildReport struct {
	TenantId            string `json:"tenantId"`
	GenerationId        string `json:"generationId"`
	CollectionName      string `json:"collectionName"`
	Status              string `json:"status"`
	ExpectedActiveCount int64  `json:"expectedActiveCount"`
	IndexedCount        int64  `json:"indexedCount"`
	Checksum            string `json:"checksum"`
	PreservedPrevious   bool   `json:"preservedPrevious"`
}
type RunCopilotTurnInput struct {
	TurnId       string   `json:"turnId"`
	Message      string   `json:"message"`
	Locale       string   `json:"locale"`
	ToolGrant    string   `json:"toolGrant"`
	AllowedTools []string `json:"allowedTools"`
	Deadline     string   `json:"deadline"`
}
type CopilotPlanResult struct {
	Outcome string `json:"outcome"`
	Steps   int64  `json:"steps"`
}
type Client struct {
	Base string
	HTTP *http.Client
}

func (c Client) Ailive(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/health/live"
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
func (c Client) Aiready(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/health/ready"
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
func (c Client) DispatchAiJob(ctx context.Context, body JobDispatchInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/ai/v1/jobs/dispatch"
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
func (c Client) ScanDocument(ctx context.Context, body ScanRequest, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/ai/v1/scan"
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
func (c Client) ExtractDocument(ctx context.Context, body ExtractRequest, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/ai/v1/extract"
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
func (c Client) MatchDocumentRows(ctx context.Context, body MatchRequest, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/ai/v1/match"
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
func (c Client) RebuildAiCatalogIndex(ctx context.Context, body AiIndexRebuildRequest, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/ai/v1/index/rebuild"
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
func (c Client) RunCopilotTurn(ctx context.Context, body RunCopilotTurnInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/internal/v1/copilot/turn"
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
