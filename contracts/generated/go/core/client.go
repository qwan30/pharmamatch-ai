// Code generated from OpenAPI. DO NOT EDIT.
package core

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

type DashboardSummary struct {
	AsOf                           string `json:"asOf"`
	OpenPurchaseOrders             int64  `json:"openPurchaseOrders"`
	PostedReceipts                 int64  `json:"postedReceipts"`
	PurchaseOrdersAwaitingApproval int64  `json:"purchaseOrdersAwaitingApproval"`
	InvoiceExceptions              int64  `json:"invoiceExceptions"`
	ReviewBacklog                  int64  `json:"reviewBacklog"`
	DocumentsReceived              int64  `json:"documentsReceived"`
	NearExpiryLots                 int64  `json:"nearExpiryLots"`
}
type ProcurementReport struct {
	AsOf                      string `json:"asOf"`
	StartDate                 string `json:"startDate"`
	EndDate                   string `json:"endDate"`
	Orders                    int64  `json:"orders"`
	OpenOrders                int64  `json:"openOrders"`
	CommittedVnd              string `json:"committedVnd"`
	PostedReceipts            int64  `json:"postedReceipts"`
	ReceivedPacks             int64  `json:"receivedPacks"`
	AcceptedMerchandiseNetVnd string `json:"acceptedMerchandiseNetVnd"`
	AcceptedInvoices          int64  `json:"acceptedInvoices"`
	InvoicedVnd               string `json:"invoicedVnd"`
	Exceptions                int64  `json:"exceptions"`
}
type AIQualityReport struct {
	AsOf                  string `json:"asOf"`
	StartDate             string `json:"startDate"`
	EndDate               string `json:"endDate"`
	Documents             int64  `json:"documents"`
	CurrentMatchDecisions int64  `json:"currentMatchDecisions"`
	AutoMatched           int64  `json:"autoMatched"`
	HumanReview           int64  `json:"humanReview"`
	AiCalls               int64  `json:"aiCalls"`
	InputTokens           string `json:"inputTokens"`
	OutputTokens          string `json:"outputTokens"`
	EstimatedCostMicroUsd string `json:"estimatedCostMicroUsd"`
	P95ProviderLatencyMs  *int64 `json:"p95ProviderLatencyMs"`
	Mode                  string `json:"mode"`
}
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
type Empty struct {
}
type Selection struct {
	Id string `json:"id"`
}
type NewOrganization struct {
	Name string `json:"name"`
	Slug string `json:"slug"`
}
type Organization struct {
	Id      string `json:"id"`
	Version int64  `json:"version"`
	Name    string `json:"name"`
	Slug    string `json:"slug"`
}
type Grant struct {
	Slug        string   `json:"slug"`
	Version     int64    `json:"version"`
	Id          string   `json:"id"`
	Name        string   `json:"name"`
	Roles       []string `json:"roles"`
	Active      bool     `json:"active"`
	Permissions []string `json:"permissions"`
}
type Profile struct {
	Actor              map[string]any `json:"actor"`
	Memberships        []Grant        `json:"memberships"`
	ActiveOrganization *string        `json:"activeOrganization"`
	Permissions        []string       `json:"permissions"`
}
type SettingsInput struct {
	Name        string `json:"name"`
	Timezone    string `json:"timezone"`
	Language    string `json:"language"`
	TokenLimit  int64  `json:"tokenLimit"`
	Concurrency int64  `json:"concurrency"`
}
type Settings struct {
	Id          string `json:"id"`
	Version     int64  `json:"version"`
	Name        string `json:"name"`
	Timezone    string `json:"timezone"`
	Language    string `json:"language"`
	TokenLimit  int64  `json:"tokenLimit"`
	Concurrency int64  `json:"concurrency"`
	Currency    string `json:"currency"`
	Demo        bool   `json:"demo"`
}
type AddMember struct {
	Email string   `json:"email"`
	Roles []string `json:"roles"`
}
type EditMember struct {
	Roles  []string `json:"roles"`
	Active bool     `json:"active"`
}
type Member struct {
	Id      string   `json:"id"`
	Version int64    `json:"version"`
	UserId  string   `json:"userId"`
	Roles   []string `json:"roles"`
	Active  bool     `json:"active"`
	Name    string   `json:"name"`
}
type WarehouseInput struct {
	Code     string `json:"code"`
	Name     string `json:"name"`
	Location string `json:"location"`
	Active   bool   `json:"active"`
}
type Warehouse struct {
	Id       string `json:"id"`
	Version  int64  `json:"version"`
	Code     string `json:"code"`
	Name     string `json:"name"`
	Location string `json:"location"`
	Active   bool   `json:"active"`
}
type PolicyInput struct {
	Name      string `json:"name"`
	Threshold string `json:"threshold"`
	Approvers int64  `json:"approvers"`
}
type Policy struct {
	Id        string  `json:"id"`
	Version   int64   `json:"version"`
	Name      string  `json:"name"`
	Threshold string  `json:"threshold"`
	Approvers int64   `json:"approvers"`
	Active    bool    `json:"active"`
	EnabledAt *string `json:"enabledAt"`
}
type Audit struct {
	Id        string         `json:"id"`
	Version   int64          `json:"version"`
	ActorId   string         `json:"actorId"`
	Action    string         `json:"action"`
	Entity    string         `json:"entity"`
	EntityId  string         `json:"entityId"`
	Reason    string         `json:"reason"`
	RequestId string         `json:"requestId"`
	TraceId   string         `json:"traceId"`
	CreatedAt string         `json:"createdAt"`
	Diff      map[string]any `json:"diff"`
}
type Component struct {
	IngredientCode    string `json:"ingredientCode"`
	Amount            string `json:"amount"`
	Unit              string `json:"unit"`
	DenominatorAmount string `json:"denominatorAmount"`
	DenominatorUnit   string `json:"denominatorUnit"`
}
type PackLevel struct {
	Unit  string `json:"unit"`
	Count int64  `json:"count"`
	Child string `json:"child"`
}
type Pack struct {
	OrderUnit             string      `json:"orderUnit"`
	BaseUnit              string      `json:"baseUnit"`
	BaseUnitsPerOrderPack int64       `json:"baseUnitsPerOrderPack"`
	Levels                []PackLevel `json:"levels"`
}
type Identifier struct {
	Kind     string `json:"kind"`
	Value    string `json:"value"`
	Verified bool   `json:"verified"`
}
type SKUInput struct {
	SkuCode          string       `json:"skuCode"`
	Brand            string       `json:"brand"`
	GenericName      string       `json:"genericName,omitempty"`
	FamilyCode       string       `json:"familyCode,omitempty"`
	ManufacturerCode string       `json:"manufacturerCode"`
	DosageForm       string       `json:"dosageForm"`
	Route            string       `json:"route"`
	ReleaseType      string       `json:"releaseType"`
	Provenance       string       `json:"provenance"`
	Status           string       `json:"status"`
	Components       []Component  `json:"components"`
	Pack             Pack         `json:"pack"`
	Identifiers      []Identifier `json:"identifiers"`
}
type SKU struct {
	Id                string       `json:"id"`
	Version           int64        `json:"version"`
	SkuCode           string       `json:"skuCode"`
	Brand             string       `json:"brand"`
	GenericName       string       `json:"genericName,omitempty"`
	FamilyCode        string       `json:"familyCode,omitempty"`
	ManufacturerCode  string       `json:"manufacturerCode"`
	DosageForm        string       `json:"dosageForm"`
	Route             string       `json:"route"`
	ReleaseType       string       `json:"releaseType"`
	Provenance        string       `json:"provenance"`
	Status            string       `json:"status"`
	Components        []Component  `json:"components"`
	Pack              Pack         `json:"pack"`
	Identifiers       []Identifier `json:"identifiers"`
	Revision          int64        `json:"revision"`
	RevisionId        string       `json:"revisionId"`
	IdentitySignature string       `json:"identitySignature"`
	Quality           []string     `json:"quality"`
}
type TaxonInput struct {
	Code    string   `json:"code"`
	Name    string   `json:"name"`
	Country string   `json:"country,omitempty"`
	Aliases []string `json:"aliases,omitempty"`
}
type Taxon struct {
	Id      string   `json:"id"`
	Version int64    `json:"version"`
	Code    string   `json:"code"`
	Name    string   `json:"name"`
	Country string   `json:"country,omitempty"`
	Aliases []string `json:"aliases,omitempty"`
}
type AliasInput struct {
	SkuId      string `json:"skuId"`
	RawAlias   string `json:"rawAlias"`
	SupplierId string `json:"supplierId,omitempty"`
}
type Alias struct {
	Id                string  `json:"id"`
	Version           int64   `json:"version"`
	SkuId             string  `json:"skuId"`
	RawAlias          string  `json:"rawAlias"`
	SupplierId        string  `json:"supplierId,omitempty"`
	Status            string  `json:"status"`
	ProposedBy        string  `json:"proposedBy"`
	VerifiedBy        *string `json:"verifiedBy"`
	IdentitySignature string  `json:"identitySignature"`
}
type ImportRow struct {
	RowNumber int64    `json:"rowNumber"`
	Code      string   `json:"code"`
	Status    string   `json:"status"`
	Issues    []string `json:"issues"`
	Outcome   string   `json:"outcome"`
	SkuId     string   `json:"skuId,omitempty"`
}
type ImportSummary struct {
	Valid     int64 `json:"valid"`
	Warning   int64 `json:"warning"`
	Invalid   int64 `json:"invalid"`
	Committed int64 `json:"committed"`
	Unchanged int64 `json:"unchanged"`
	Excluded  int64 `json:"excluded"`
	Conflict  int64 `json:"conflict"`
	Pending   int64 `json:"pending"`
}
type ImportInput struct {
	Filename       string `json:"filename"`
	MappingVersion string `json:"mappingVersion"`
	ContentBase64  string `json:"contentBase64"`
}
type ImportCommit struct {
	SelectedRows []int64 `json:"selectedRows"`
	ChunkSize    int64   `json:"chunkSize,omitempty"`
}
type CatalogImport struct {
	Id             string        `json:"id"`
	Version        int64         `json:"version"`
	Status         string        `json:"status"`
	Filename       string        `json:"filename"`
	Checksum       string        `json:"checksum"`
	MappingVersion string        `json:"mappingVersion"`
	Rows           []ImportRow   `json:"rows"`
	Summary        ImportSummary `json:"summary"`
}
type ExportInput struct {
	Status string `json:"status,omitempty"`
	Q      string `json:"q,omitempty"`
}
type CatalogExport struct {
	Id        string `json:"id"`
	Version   int64  `json:"version"`
	Status    string `json:"status"`
	ExpiresAt string `json:"expiresAt"`
	Csv       string `json:"csv,omitempty"`
}
type SupplierInput struct {
	Code         string   `json:"code"`
	Name         string   `json:"name"`
	Status       string   `json:"status"`
	Contact      string   `json:"contact,omitempty"`
	ExternalRef  string   `json:"externalRef,omitempty"`
	LeadDays     int64    `json:"leadDays"`
	WarehouseIds []string `json:"warehouseIds,omitempty"`
	Notes        string   `json:"notes,omitempty"`
}
type Supplier struct {
	Id           string   `json:"id"`
	Version      int64    `json:"version"`
	Code         string   `json:"code"`
	Name         string   `json:"name"`
	Status       string   `json:"status"`
	Contact      string   `json:"contact,omitempty"`
	ExternalRef  string   `json:"externalRef,omitempty"`
	LeadDays     int64    `json:"leadDays"`
	WarehouseIds []string `json:"warehouseIds,omitempty"`
	Notes        string   `json:"notes,omitempty"`
}
type MappingInput struct {
	SupplierSkuCode string `json:"supplierSkuCode"`
	SkuId           string `json:"skuId"`
	Source          string `json:"source"`
	SkuRevisionId   string `json:"skuRevisionId,omitempty"`
}
type Mapping struct {
	Id                string  `json:"id"`
	Version           int64   `json:"version"`
	SupplierSkuCode   string  `json:"supplierSkuCode"`
	SkuId             string  `json:"skuId"`
	Source            string  `json:"source"`
	SkuRevisionId     string  `json:"skuRevisionId,omitempty"`
	Status            string  `json:"status"`
	ProposedBy        string  `json:"proposedBy"`
	VerifiedBy        *string `json:"verifiedBy"`
	IdentitySignature string  `json:"identitySignature"`
	SupplierId        string  `json:"supplierId,omitempty"`
}
type VerifyMapping struct {
	Reason string `json:"reason"`
}
type OfferInput struct {
	SupplierId            string  `json:"supplierId"`
	SkuId                 string  `json:"skuId"`
	SkuRevisionId         string  `json:"skuRevisionId"`
	SupplierSkuCode       string  `json:"supplierSkuCode"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	PriceVnd              string  `json:"priceVnd"`
	TaxBps                int64   `json:"taxBps"`
	Moq                   int64   `json:"moq"`
	AvailablePacks        *int64  `json:"availablePacks,omitempty"`
	ValidFrom             string  `json:"validFrom"`
	ValidTo               string  `json:"validTo"`
	LeadDays              int64   `json:"leadDays"`
	Source                string  `json:"source"`
	ShippingVnd           *string `json:"shippingVnd,omitempty"`
	DiscountVnd           string  `json:"discountVnd,omitempty"`
	Status                string  `json:"status,omitempty"`
}
type Offer struct {
	Id                    string  `json:"id"`
	Version               int64   `json:"version"`
	SupplierId            string  `json:"supplierId"`
	SkuId                 string  `json:"skuId"`
	SkuRevisionId         string  `json:"skuRevisionId"`
	SupplierSkuCode       string  `json:"supplierSkuCode"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	PriceVnd              string  `json:"priceVnd"`
	TaxBps                int64   `json:"taxBps"`
	Moq                   int64   `json:"moq"`
	AvailablePacks        *int64  `json:"availablePacks"`
	ValidFrom             string  `json:"validFrom"`
	ValidTo               string  `json:"validTo"`
	LeadDays              int64   `json:"leadDays"`
	Source                string  `json:"source"`
	ShippingVnd           *string `json:"shippingVnd"`
	DiscountVnd           string  `json:"discountVnd"`
	Status                string  `json:"status"`
	RevisionId            string  `json:"revisionId"`
	Revision              int64   `json:"revision"`
	Currency              string  `json:"currency,omitempty"`
}
type ExpectedRevision struct {
	OfferId    string `json:"offerId"`
	RevisionId string `json:"revisionId"`
}
type Allocation struct {
	OfferId    string  `json:"offerId"`
	RevisionId string  `json:"revisionId"`
	QtyPacks   int64   `json:"qtyPacks"`
	TotalVnd   *string `json:"totalVnd"`
}
type ComparedOffer struct {
	OfferId              string  `json:"offerId"`
	RevisionId           string  `json:"revisionId"`
	SupplierId           string  `json:"supplierId"`
	PriceVnd             string  `json:"priceVnd"`
	NetVnd               *string `json:"netVnd"`
	TaxVnd               *string `json:"taxVnd"`
	ShippingVnd          *string `json:"shippingVnd"`
	TotalVnd             *string `json:"totalVnd"`
	LeadDays             int64   `json:"leadDays"`
	ValidTo              string  `json:"validTo"`
	AvailablePacks       *int64  `json:"availablePacks"`
	RequiresConfirmation bool    `json:"requiresConfirmation"`
	Eligible             bool    `json:"eligible"`
	Reason               string  `json:"reason"`
}
type CompareInput struct {
	SkuId             string             `json:"skuId"`
	QtyPacks          int64              `json:"qtyPacks"`
	WarehouseId       string             `json:"warehouseId"`
	ExpectedRevisions []ExpectedRevision `json:"expectedRevisions,omitempty"`
}
type Comparison struct {
	SkuId       string          `json:"skuId"`
	QtyPacks    int64           `json:"qtyPacks"`
	WarehouseId string          `json:"warehouseId"`
	AsOf        string          `json:"asOf"`
	Offers      []ComparedOffer `json:"offers"`
	Allocations []Allocation    `json:"allocations"`
	Feasible    bool            `json:"feasible"`
}
type DocumentUploadUrlInput struct {
	Filename     string  `json:"filename"`
	ContentType  string  `json:"contentType"`
	SizeBytes    int64   `json:"sizeBytes"`
	DeclaredType string  `json:"declaredType"`
	SupplierId   *string `json:"supplierId,omitempty"`
	ClientSha256 *string `json:"clientSha256,omitempty"`
}
type CapabilityUpload struct {
	Method           string         `json:"method"`
	Url              string         `json:"url"`
	Path             string         `json:"path"`
	Token            string         `json:"token"`
	ExpiresAt        string         `json:"expiresAt"`
	ExpiresInSeconds int64          `json:"expiresInSeconds"`
	MaxBytes         int64          `json:"maxBytes"`
	RequiredHeaders  map[string]any `json:"requiredHeaders"`
}
type CapabilityDownload struct {
	DocumentId       string `json:"documentId"`
	Method           string `json:"method"`
	Url              string `json:"url"`
	Path             string `json:"path"`
	Token            string `json:"token"`
	ContentType      string `json:"contentType"`
	Filename         string `json:"filename"`
	ExpiresAt        string `json:"expiresAt"`
	ExpiresInSeconds int64  `json:"expiresInSeconds"`
}
type Document struct {
	Id              string  `json:"id"`
	Version         int64   `json:"version"`
	Filename        string  `json:"filename"`
	DeclaredType    string  `json:"declaredType"`
	ContentType     string  `json:"contentType"`
	DetectedMime    *string `json:"detectedMime"`
	SizeBytes       int64   `json:"sizeBytes"`
	Sha256          *string `json:"sha256"`
	Status          string  `json:"status"`
	SupplierId      *string `json:"supplierId"`
	DuplicateOfId   *string `json:"duplicateOfId"`
	UploadedBy      string  `json:"uploadedBy"`
	PageCount       *int64  `json:"pageCount"`
	RejectionReason *string `json:"rejectionReason"`
	CreatedAt       string  `json:"createdAt"`
	UpdatedAt       string  `json:"updatedAt"`
}
type DocumentUploadInit struct {
	Document Document         `json:"document"`
	Upload   CapabilityUpload `json:"upload"`
}
type DocumentUploadReceipt struct {
	DocumentId  string `json:"documentId"`
	ObjectKey   string `json:"objectKey"`
	SizeBytes   int64  `json:"sizeBytes"`
	Sha256      string `json:"sha256"`
	ContentType string `json:"contentType"`
	UploadedAt  string `json:"uploadedAt"`
}
type DocumentFinalizeInput struct {
	Sha256         *string `json:"sha256,omitempty"`
	AllowDuplicate bool    `json:"allowDuplicate,omitempty"`
}
type DocumentPage struct {
	Id          string  `json:"id"`
	DocumentId  string  `json:"documentId"`
	PageNo      int64   `json:"pageNo"`
	WidthPx     *int64  `json:"widthPx"`
	HeightPx    *int64  `json:"heightPx"`
	Checksum    *string `json:"checksum"`
	ArtifactKey *string `json:"artifactKey"`
	CreatedAt   string  `json:"createdAt"`
}
type FileScanResult struct {
	Id             string   `json:"id"`
	DocumentId     string   `json:"documentId"`
	JobId          string   `json:"jobId"`
	Verdict        string   `json:"verdict"`
	DetectedMime   string   `json:"detectedMime"`
	ServerSha256   string   `json:"serverSha256"`
	SizeBytes      int64    `json:"sizeBytes"`
	PageCount      *int64   `json:"pageCount"`
	ReasonCodes    []string `json:"reasonCodes"`
	ScannerVersion string   `json:"scannerVersion"`
	CreatedAt      string   `json:"createdAt"`
}
type Job struct {
	Id               string  `json:"id"`
	Version          int64   `json:"version"`
	EntityType       string  `json:"entityType"`
	EntityId         string  `json:"entityId"`
	RunId            string  `json:"runId"`
	Stage            string  `json:"stage"`
	ChunkId          string  `json:"chunkId"`
	Queue            string  `json:"queue"`
	State            string  `json:"state"`
	Generation       int64   `json:"generation"`
	FenceToken       int64   `json:"fenceToken"`
	AttemptCount     int64   `json:"attemptCount"`
	MaxAttempts      int64   `json:"maxAttempts"`
	LeaseOwner       *string `json:"leaseOwner"`
	LeaseUntil       *string `json:"leaseUntil"`
	DueAt            string  `json:"dueAt"`
	LastDispatchedAt *string `json:"lastDispatchedAt"`
	InputHash        string  `json:"inputHash"`
	LastErrorCode    *string `json:"lastErrorCode"`
	LastErrorMessage *string `json:"lastErrorMessage"`
	TraceId          string  `json:"traceId"`
	RequestedBy      string  `json:"requestedBy"`
	CreatedAt        string  `json:"createdAt"`
	UpdatedAt        string  `json:"updatedAt"`
}
type JobAttempt struct {
	Id           string  `json:"id"`
	JobId        string  `json:"jobId"`
	AttemptNo    int64   `json:"attemptNo"`
	FenceToken   int64   `json:"fenceToken"`
	WorkerId     string  `json:"workerId"`
	Outcome      string  `json:"outcome"`
	ErrorCode    *string `json:"errorCode"`
	ErrorMessage *string `json:"errorMessage"`
	StartedAt    string  `json:"startedAt"`
	FinishedAt   *string `json:"finishedAt"`
}
type DocumentFinalizeResult struct {
	Document      Document `json:"document"`
	Job           Job      `json:"job"`
	DuplicateOfId *string  `json:"duplicateOfId"`
}
type DocumentDetail struct {
	Document    Document         `json:"document"`
	Pages       []DocumentPage   `json:"pages"`
	ScanResults []FileScanResult `json:"scanResults"`
	Jobs        []Job            `json:"jobs"`
}
type JobDetail struct {
	Job      Job          `json:"job"`
	Attempts []JobAttempt `json:"attempts"`
}
type JobActionInput struct {
	Reason string `json:"reason"`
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
	PolicyVersion         string  `json:"policyVersion"`
	RepairUsed            bool    `json:"repairUsed"`
	ErrorCode             *string `json:"errorCode"`
	CreatedAt             string  `json:"createdAt"`
}
type DocumentRun struct {
	Id               string  `json:"id"`
	DocumentId       string  `json:"documentId"`
	RunNo            int64   `json:"runNo"`
	Status           string  `json:"status"`
	ExtractionMethod string  `json:"extractionMethod"`
	ParserVersion    string  `json:"parserVersion"`
	ModelVersion     string  `json:"modelVersion"`
	PromptVersion    string  `json:"promptVersion"`
	IsCurrent        bool    `json:"isCurrent"`
	CreatedAt        string  `json:"createdAt"`
	CompletedAt      *string `json:"completedAt"`
}
type ExtractionSummary struct {
	ExtractionMethod     string            `json:"extractionMethod"`
	ExtractionStatus     string            `json:"extractionStatus"`
	ConfidenceBps        int64             `json:"confidenceBps"`
	PageCount            int64             `json:"pageCount"`
	RowCount             int64             `json:"rowCount"`
	BlockingIssueCount   int64             `json:"blockingIssueCount"`
	WarningCount         int64             `json:"warningCount"`
	Warnings             []string          `json:"warnings"`
	PromptInjectionFlags []string          `json:"promptInjectionFlags"`
	Issues               []ExtractionIssue `json:"issues"`
}
type DocumentExtracted struct {
	Document          Document          `json:"document"`
	Runs              []DocumentRun     `json:"runs"`
	Headers           []ExtractedHeader `json:"headers"`
	Pages             []ExtractedPage   `json:"pages"`
	ExtractedRows     []ExtractedRow    `json:"extractedRows"`
	EvidenceAnchors   []EvidenceAnchor  `json:"evidenceAnchors"`
	ExtractionSummary ExtractionSummary `json:"extractionSummary"`
}
type AiUsageSummary struct {
	Day                   string         `json:"day"`
	DailyTokenCap         int64          `json:"dailyTokenCap"`
	UsedInputTokens       int64          `json:"usedInputTokens"`
	UsedOutputTokens      int64          `json:"usedOutputTokens"`
	ReservedTokens        int64          `json:"reservedTokens"`
	RemainingTokens       int64          `json:"remainingTokens"`
	TotalCalls            int64          `json:"totalCalls"`
	EstimatedCostMicroUsd int64          `json:"estimatedCostMicroUsd"`
	Events                []AiUsageEvent `json:"events"`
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
type RematchInput struct {
	Reason string `json:"reason"`
}
type IndexRebuildInput struct {
	Reason string `json:"reason"`
}
type DocumentMatches struct {
	DocumentId            string           `json:"documentId"`
	RunId                 *string          `json:"runId"`
	PolicyVersion         string           `json:"policyVersion"`
	IndexGeneration       *string          `json:"indexGeneration"`
	CalibratedAutoEnabled bool             `json:"calibratedAutoEnabled"`
	Summary               MatchSummary     `json:"summary"`
	Rows                  []RowMatchResult `json:"rows"`
}
type CatalogIndexStatus struct {
	ActiveGenerationId *string `json:"activeGenerationId"`
	ActiveGeneration   *string `json:"activeGeneration"`
	CollectionName     *string `json:"collectionName"`
	Status             string  `json:"status"`
	IndexedSkuCount    int64   `json:"indexedSkuCount"`
	ActiveSkuCount     int64   `json:"activeSkuCount"`
	LagCount           int64   `json:"lagCount"`
	Stale              bool    `json:"stale"`
	LastPromotedAt     *string `json:"lastPromotedAt"`
	EmbeddingModel     string  `json:"embeddingModel"`
	SparseModel        string  `json:"sparseModel"`
	RerankerModel      string  `json:"rerankerModel"`
}
type ReviewTask struct {
	Id                    string   `json:"id"`
	Version               int64    `json:"version"`
	DocumentId            string   `json:"documentId"`
	DocumentFilename      string   `json:"documentFilename"`
	RowId                 string   `json:"rowId"`
	RowRevisionId         string   `json:"rowRevisionId"`
	SourceRowKey          string   `json:"sourceRowKey"`
	Status                string   `json:"status"`
	Priority              int64    `json:"priority"`
	ReasonCodes           []string `json:"reasonCodes"`
	ClaimedBy             *string  `json:"claimedBy"`
	ClaimedByName         *string  `json:"claimedByName"`
	LeaseUntil            *string  `json:"leaseUntil"`
	SelectedSkuId         *string  `json:"selectedSkuId"`
	SelectedSkuRevisionId *string  `json:"selectedSkuRevisionId"`
	ExclusionCode         *string  `json:"exclusionCode"`
	ResolutionReason      *string  `json:"resolutionReason"`
	ResolvedBy            *string  `json:"resolvedBy"`
	ResolvedAt            *string  `json:"resolvedAt"`
	CreatedAt             string   `json:"createdAt"`
	UpdatedAt             string   `json:"updatedAt"`
}
type ReviewAction struct {
	Id            string         `json:"id"`
	TaskId        string         `json:"taskId"`
	ActorId       string         `json:"actorId"`
	ActionType    string         `json:"actionType"`
	RowRevisionId *string        `json:"rowRevisionId"`
	SelectedSkuId *string        `json:"selectedSkuId"`
	Reason        string         `json:"reason"`
	Metadata      map[string]any `json:"metadata"`
	CreatedAt     string         `json:"createdAt"`
}
type ReviewTaskDetail struct {
	Task            ReviewTask       `json:"task"`
	Document        Document         `json:"document"`
	Row             ExtractedRow     `json:"row"`
	Revisions       []ExtractedRow   `json:"revisions"`
	EvidenceAnchors []EvidenceAnchor `json:"evidenceAnchors"`
	MatchCandidates []MatchCandidate `json:"matchCandidates"`
	Actions         []ReviewAction   `json:"actions"`
}
type ReviewClaimInput struct {
	LeaseMinutes int64 `json:"leaseMinutes,omitempty"`
}
type ReviewActionReasonInput struct {
	Reason string `json:"reason"`
}
type RowCorrectionInput struct {
	RawName        *string  `json:"rawName,omitempty"`
	NormalizedName *string  `json:"normalizedName,omitempty"`
	SupplierSku    *string  `json:"supplierSku,omitempty"`
	Barcode        *string  `json:"barcode,omitempty"`
	Brand          *string  `json:"brand,omitempty"`
	IngredientsRaw []string `json:"ingredientsRaw,omitempty"`
	StrengthRaw    []string `json:"strengthRaw,omitempty"`
	DosageForm     *string  `json:"dosageForm,omitempty"`
	Route          *string  `json:"route,omitempty"`
	ReleaseType    *string  `json:"releaseType,omitempty"`
	Manufacturer   *string  `json:"manufacturer,omitempty"`
	PackRaw        *string  `json:"packRaw,omitempty"`
	QtyPacks       *int64   `json:"qtyPacks,omitempty"`
	OrderUnit      *string  `json:"orderUnit,omitempty"`
	UnitPriceVnd   *string  `json:"unitPriceVnd,omitempty"`
	PriceBasis     *string  `json:"priceBasis,omitempty"`
	TaxBps         *int64   `json:"taxBps,omitempty"`
	EvidenceIds    []string `json:"evidenceIds,omitempty"`
	Reason         string   `json:"reason"`
	TriggerRematch bool     `json:"triggerRematch"`
}
type RowCorrectionResult struct {
	Task         ReviewTask   `json:"task"`
	Row          ExtractedRow `json:"row"`
	RematchJobId *string      `json:"rematchJobId"`
}
type ReviewDecisionInput struct {
	Decision      string  `json:"decision"`
	SkuId         *string `json:"skuId,omitempty"`
	ExclusionCode *string `json:"exclusionCode,omitempty"`
	Reason        string  `json:"reason"`
}
type ReviewDecisionResult struct {
	Task                  ReviewTask `json:"task"`
	DocumentStatus        string     `json:"documentStatus"`
	Decision              string     `json:"decision"`
	SelectedSkuId         *string    `json:"selectedSkuId"`
	SelectedSkuRevisionId *string    `json:"selectedSkuRevisionId"`
	FailedGates           []string   `json:"failedGates"`
}
type DocumentApplyInput struct {
	Reason        string  `json:"reason"`
	ValidFrom     *string `json:"validFrom,omitempty"`
	ValidTo       *string `json:"validTo,omitempty"`
	LeadDays      *int64  `json:"leadDays,omitempty"`
	ShippingVnd   *string `json:"shippingVnd,omitempty"`
	QuoteDate     *string `json:"quoteDate,omitempty"`
	WarehouseId   *string `json:"warehouseId,omitempty"`
	NeedByDate    *string `json:"needByDate,omitempty"`
	PoId          *string `json:"poId,omitempty"`
	InvoiceNo     *string `json:"invoiceNo,omitempty"`
	InvoiceDate   *string `json:"invoiceDate,omitempty"`
	MissingTaxBps int64   `json:"missingTaxBps,omitempty"`
}
type DocumentApplyResult struct {
	DocumentId               string   `json:"documentId"`
	DocumentStatus           string   `json:"documentStatus"`
	DeclaredType             string   `json:"declaredType"`
	AppliedRowCount          int64    `json:"appliedRowCount"`
	ExcludedRowCount         int64    `json:"excludedRowCount"`
	CreatedOfferIds          []string `json:"createdOfferIds"`
	UpdatedOfferIds          []string `json:"updatedOfferIds"`
	AlreadyApplied           bool     `json:"alreadyApplied"`
	CreatedPurchaseRequestId *string  `json:"createdPurchaseRequestId,omitempty"`
	CreatedInvoiceId         *string  `json:"createdInvoiceId,omitempty"`
}
type ProcurementReasonInput struct {
	Reason string `json:"reason"`
}
type PurchaseRequestLineInput struct {
	SkuId          string  `json:"skuId"`
	RequestedPacks int64   `json:"requestedPacks"`
	NeedByDate     *string `json:"needByDate,omitempty"`
	Notes          *string `json:"notes,omitempty"`
}
type CreatePurchaseRequestInput struct {
	WarehouseId      string                     `json:"warehouseId"`
	Title            string                     `json:"title"`
	NeedByDate       *string                    `json:"needByDate,omitempty"`
	Notes            *string                    `json:"notes,omitempty"`
	SourceDocumentId *string                    `json:"sourceDocumentId,omitempty"`
	Lines            []PurchaseRequestLineInput `json:"lines"`
}
type PurchaseRequestLine struct {
	Id                    string  `json:"id"`
	RequestId             string  `json:"requestId"`
	LineNo                int64   `json:"lineNo"`
	SkuId                 string  `json:"skuId"`
	SkuRevisionId         string  `json:"skuRevisionId"`
	SkuCode               string  `json:"skuCode"`
	SkuName               string  `json:"skuName"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	RequestedPacks        int64   `json:"requestedPacks"`
	AllocatedPacks        int64   `json:"allocatedPacks"`
	RemainingPacks        int64   `json:"remainingPacks"`
	NeedByDate            *string `json:"needByDate"`
	SourceDocumentId      *string `json:"sourceDocumentId"`
	SourceRowId           *string `json:"sourceRowId"`
	Notes                 *string `json:"notes"`
}
type PurchaseRequest struct {
	Id                  string  `json:"id"`
	RequestNo           string  `json:"requestNo"`
	Version             int64   `json:"version"`
	WarehouseId         string  `json:"warehouseId"`
	WarehouseName       string  `json:"warehouseName"`
	Title               string  `json:"title"`
	Status              string  `json:"status"`
	NeedByDate          *string `json:"needByDate"`
	SourceDocumentId    *string `json:"sourceDocumentId"`
	Notes               *string `json:"notes"`
	LineCount           int64   `json:"lineCount"`
	TotalRequestedPacks int64   `json:"totalRequestedPacks"`
	TotalAllocatedPacks int64   `json:"totalAllocatedPacks"`
	CreatedBy           string  `json:"createdBy"`
	CreatedAt           string  `json:"createdAt"`
	UpdatedAt           string  `json:"updatedAt"`
}
type SourcingCandidateOffer struct {
	OfferId               string              `json:"offerId"`
	OfferRevisionId       string              `json:"offerRevisionId"`
	SupplierId            string              `json:"supplierId"`
	SupplierCode          string              `json:"supplierCode"`
	SupplierName          string              `json:"supplierName"`
	SkuId                 string              `json:"skuId"`
	SkuRevisionId         string              `json:"skuRevisionId"`
	OrderUnit             string              `json:"orderUnit"`
	BaseUnitsPerOrderPack int64               `json:"baseUnitsPerOrderPack"`
	PriceVndPerOrderPack  string              `json:"priceVndPerOrderPack"`
	TaxBps                int64               `json:"taxBps"`
	DiscountVnd           string              `json:"discountVnd"`
	ShippingVnd           string              `json:"shippingVnd"`
	Moq                   int64               `json:"moq"`
	AvailableQtySnapshot  *int64              `json:"availableQtySnapshot"`
	LeadDays              int64               `json:"leadDays"`
	ValidFrom             string              `json:"validFrom"`
	ValidTo               string              `json:"validTo"`
	Eligible              bool                `json:"eligible"`
	IneligibilityReasons  []string            `json:"ineligibilityReasons"`
	AvailabilityUnknown   bool                `json:"availabilityUnknown"`
	SourceDocumentId      string              `json:"sourceDocumentId,omitempty"`
	SourceRowId           string              `json:"sourceRowId,omitempty"`
	ShippingUnknown       bool                `json:"shippingUnknown,omitempty"`
	TaxUnknown            bool                `json:"taxUnknown,omitempty"`
	TrackRecord           SupplierTrackRecord `json:"trackRecord,omitempty"`
}
type SourcingAllocationItem struct {
	RequestLineId        string `json:"requestLineId"`
	SkuId                string `json:"skuId"`
	OfferId              string `json:"offerId"`
	OfferRevisionId      string `json:"offerRevisionId"`
	SupplierId           string `json:"supplierId"`
	SupplierName         string `json:"supplierName"`
	AllocatedPacks       int64  `json:"allocatedPacks"`
	PriceVndPerOrderPack string `json:"priceVndPerOrderPack"`
	TaxBps               int64  `json:"taxBps"`
	LineSubtotalVnd      string `json:"lineSubtotalVnd"`
	LineTaxVnd           string `json:"lineTaxVnd"`
	LineTotalVnd         string `json:"lineTotalVnd"`
	LeadDays             int64  `json:"leadDays"`
	DiscountVnd          string `json:"discountVnd,omitempty"`
	ShippingVnd          string `json:"shippingVnd,omitempty"`
	LandedTotalVnd       string `json:"landedTotalVnd,omitempty"`
}
type SourcingPreviewLine struct {
	RequestLineId         string                   `json:"requestLineId"`
	SkuId                 string                   `json:"skuId"`
	SkuCode               string                   `json:"skuCode"`
	SkuName               string                   `json:"skuName"`
	RequestedPacks        int64                    `json:"requestedPacks"`
	RemainingPacks        int64                    `json:"remainingPacks"`
	Candidates            []SourcingCandidateOffer `json:"candidates"`
	ProposedAllocations   []SourcingAllocationItem `json:"proposedAllocations"`
	UnallocatedPacks      int64                    `json:"unallocatedPacks"`
	Warnings              []string                 `json:"warnings"`
	AvailableBaseUnits    string                   `json:"availableBaseUnits,omitempty"`
	BaseUnitsPerOrderPack int64                    `json:"baseUnitsPerOrderPack,omitempty"`
	OrderUnit             string                   `json:"orderUnit,omitempty"`
	OtherOpenRequests     int64                    `json:"otherOpenRequests,omitempty"`
	OpenOrderedPacks      string                   `json:"openOrderedPacks,omitempty"`
	ExpiringBaseUnits     string                   `json:"expiringBaseUnits,omitempty"`
}
type SourcingPreviewAllocationOverride struct {
	RequestLineId   string `json:"requestLineId"`
	OfferId         string `json:"offerId"`
	OfferRevisionId string `json:"offerRevisionId"`
	AllocatedPacks  int64  `json:"allocatedPacks"`
}
type SourcingPreviewInput struct {
	Strategy    string                              `json:"strategy"`
	AsOfDate    *string                             `json:"asOfDate,omitempty"`
	Allocations []SourcingPreviewAllocationOverride `json:"allocations,omitempty"`
	BudgetVnd   string                              `json:"budgetVnd,omitempty"`
}
type SourcingPlanPreview struct {
	RequestId          string                `json:"requestId"`
	Strategy           string                `json:"strategy"`
	AsOfDate           string                `json:"asOfDate"`
	Lines              []SourcingPreviewLine `json:"lines"`
	SubtotalVnd        string                `json:"subtotalVnd"`
	DiscountVnd        string                `json:"discountVnd"`
	NetTotalVnd        string                `json:"netTotalVnd"`
	TaxVnd             string                `json:"taxVnd"`
	ShippingVnd        string                `json:"shippingVnd"`
	TotalVnd           string                `json:"totalVnd"`
	SupplierCount      int64                 `json:"supplierCount"`
	Warnings           []string              `json:"warnings"`
	BudgetVnd          string                `json:"budgetVnd,omitempty"`
	RecommendationHash string                `json:"recommendationHash,omitempty"`
	RemainingBudgetVnd string                `json:"remainingBudgetVnd,omitempty"`
	RequestVersion     int64                 `json:"requestVersion,omitempty"`
	FastestTotalVnd    string                `json:"fastestTotalVnd,omitempty"`
	SavingsVnd         string                `json:"savingsVnd,omitempty"`
}
type CommitSourcingAllocationInput struct {
	RequestLineId   string `json:"requestLineId"`
	OfferId         string `json:"offerId"`
	OfferRevisionId string `json:"offerRevisionId"`
	AllocatedPacks  int64  `json:"allocatedPacks"`
}
type CommitSourcingPlanInput struct {
	Strategy           string                          `json:"strategy"`
	Notes              *string                         `json:"notes,omitempty"`
	Allocations        []CommitSourcingAllocationInput `json:"allocations"`
	BudgetVnd          string                          `json:"budgetVnd,omitempty"`
	RecommendationHash string                          `json:"recommendationHash,omitempty"`
}
type SourcingPlanSummary struct {
	Id                 string `json:"id"`
	RequestId          string `json:"requestId"`
	Strategy           string `json:"strategy"`
	Status             string `json:"status"`
	TotalVnd           string `json:"totalVnd"`
	AllocationCount    int64  `json:"allocationCount"`
	CreatedBy          string `json:"createdBy"`
	CreatedAt          string `json:"createdAt"`
	BudgetVnd          string `json:"budgetVnd,omitempty"`
	RecommendationHash string `json:"recommendationHash,omitempty"`
}
type PurchaseOrderLineInput struct {
	SkuId               string  `json:"skuId"`
	OfferId             *string `json:"offerId,omitempty"`
	OfferRevisionId     *string `json:"offerRevisionId,omitempty"`
	SourceRequestLineId *string `json:"sourceRequestLineId,omitempty"`
	QtyPacks            int64   `json:"qtyPacks"`
	UnitPriceVnd        string  `json:"unitPriceVnd"`
	TaxBps              int64   `json:"taxBps"`
	DiscountVnd         string  `json:"discountVnd,omitempty"`
	Notes               *string `json:"notes,omitempty"`
}
type CreatePurchaseOrderInput struct {
	SupplierId      string                   `json:"supplierId"`
	WarehouseId     string                   `json:"warehouseId"`
	SourceRequestId *string                  `json:"sourceRequestId,omitempty"`
	ShippingVnd     string                   `json:"shippingVnd,omitempty"`
	Notes           *string                  `json:"notes,omitempty"`
	Lines           []PurchaseOrderLineInput `json:"lines"`
}
type UpdatePurchaseOrderInput struct {
	WarehouseId *string                  `json:"warehouseId,omitempty"`
	ShippingVnd *string                  `json:"shippingVnd,omitempty"`
	Notes       *string                  `json:"notes,omitempty"`
	Lines       []PurchaseOrderLineInput `json:"lines,omitempty"`
}
type PurchaseOrderLine struct {
	Id                    string  `json:"id"`
	PurchaseOrderId       string  `json:"purchaseOrderId"`
	RevisionId            string  `json:"revisionId"`
	LineNo                int64   `json:"lineNo"`
	SkuId                 string  `json:"skuId"`
	SkuRevisionId         string  `json:"skuRevisionId"`
	SkuCode               string  `json:"skuCode"`
	SkuName               string  `json:"skuName"`
	OfferId               *string `json:"offerId"`
	OfferRevisionId       *string `json:"offerRevisionId"`
	SourceRequestLineId   *string `json:"sourceRequestLineId"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	QtyPacks              int64   `json:"qtyPacks"`
	BaseUnits             int64   `json:"baseUnits"`
	UnitPriceVnd          string  `json:"unitPriceVnd"`
	TaxBps                int64   `json:"taxBps"`
	DiscountVnd           string  `json:"discountVnd"`
	LineSubtotalVnd       string  `json:"lineSubtotalVnd"`
	LineNetVnd            string  `json:"lineNetVnd"`
	LineTaxVnd            string  `json:"lineTaxVnd"`
	LineTotalVnd          string  `json:"lineTotalVnd"`
	Notes                 *string `json:"notes"`
}
type PurchaseOrderRevision struct {
	Id                string  `json:"id"`
	PurchaseOrderId   string  `json:"purchaseOrderId"`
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
	RequiredApprovals int64   `json:"requiredApprovals"`
	ApprovalPolicyId  *string `json:"approvalPolicyId"`
	CreatedBy         string  `json:"createdBy"`
	CreatedAt         string  `json:"createdAt"`
}
type PurchaseOrderApprovalStep struct {
	Id              string  `json:"id"`
	PurchaseOrderId string  `json:"purchaseOrderId"`
	RevisionId      string  `json:"revisionId"`
	StepNo          int64   `json:"stepNo"`
	RequiredRole    string  `json:"requiredRole"`
	Status          string  `json:"status"`
	ApproverId      *string `json:"approverId"`
	ApproverName    *string `json:"approverName"`
	Reason          *string `json:"reason"`
	DecidedAt       *string `json:"decidedAt"`
}
type DispatchAttempt struct {
	Id              string  `json:"id"`
	PurchaseOrderId string  `json:"purchaseOrderId"`
	RevisionId      string  `json:"revisionId"`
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
type PurchaseOrder struct {
	Id                 string  `json:"id"`
	PoNo               string  `json:"poNo"`
	Version            int64   `json:"version"`
	RevisionNo         int64   `json:"revisionNo"`
	CurrentRevisionId  string  `json:"currentRevisionId"`
	SnapshotHash       string  `json:"snapshotHash"`
	SupplierId         string  `json:"supplierId"`
	SupplierCode       string  `json:"supplierCode"`
	SupplierName       string  `json:"supplierName"`
	WarehouseId        string  `json:"warehouseId"`
	WarehouseName      string  `json:"warehouseName"`
	SourceRequestId    *string `json:"sourceRequestId"`
	Status             string  `json:"status"`
	Currency           string  `json:"currency"`
	SubtotalVnd        string  `json:"subtotalVnd"`
	DiscountVnd        string  `json:"discountVnd"`
	NetTotalVnd        string  `json:"netTotalVnd"`
	TaxVnd             string  `json:"taxVnd"`
	ShippingVnd        string  `json:"shippingVnd"`
	TotalVnd           string  `json:"totalVnd"`
	RequiredApprovals  int64   `json:"requiredApprovals"`
	CompletedApprovals int64   `json:"completedApprovals"`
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
type PurchaseOrderDetail struct {
	PurchaseOrder    PurchaseOrder               `json:"purchaseOrder"`
	CurrentRevision  PurchaseOrderRevision       `json:"currentRevision"`
	Lines            []PurchaseOrderLine         `json:"lines"`
	ApprovalSteps    []PurchaseOrderApprovalStep `json:"approvalSteps"`
	DispatchAttempts []DispatchAttempt           `json:"dispatchAttempts"`
	SimulationBanner string                      `json:"simulationBanner"`
}
type PurchaseRequestDetail struct {
	PurchaseRequest PurchaseRequest       `json:"purchaseRequest"`
	Lines           []PurchaseRequestLine `json:"lines"`
	SourcingPlans   []SourcingPlanSummary `json:"sourcingPlans"`
	PurchaseOrders  []PurchaseOrder       `json:"purchaseOrders"`
}
type SourcingCommitResult struct {
	Plan             SourcingPlanSummary `json:"plan"`
	PurchaseRequest  PurchaseRequest     `json:"purchaseRequest"`
	PurchaseOrders   []PurchaseOrder     `json:"purchaseOrders"`
	AlreadyCommitted bool                `json:"alreadyCommitted"`
}
type SubmitPurchaseOrderInput struct {
	Notes *string `json:"notes,omitempty"`
}
type ApprovalDecisionInput struct {
	SnapshotHash string `json:"snapshotHash"`
	Reason       string `json:"reason"`
}
type DispatchPurchaseOrderInput struct {
	Reason          string `json:"reason"`
	SimulateTimeout bool   `json:"simulateTimeout,omitempty"`
}
type DispatchPurchaseOrderResult struct {
	PurchaseOrder    PurchaseOrder   `json:"purchaseOrder"`
	Attempt          DispatchAttempt `json:"attempt"`
	Reconciled       bool            `json:"reconciled"`
	SimulationBanner string          `json:"simulationBanner"`
}
type ApprovalQueueItem struct {
	StepId             string  `json:"stepId"`
	PurchaseOrderId    string  `json:"purchaseOrderId"`
	PoNo               string  `json:"poNo"`
	PoVersion          int64   `json:"poVersion"`
	RevisionId         string  `json:"revisionId"`
	RevisionNo         int64   `json:"revisionNo"`
	SnapshotHash       string  `json:"snapshotHash"`
	SupplierName       string  `json:"supplierName"`
	WarehouseName      string  `json:"warehouseName"`
	TotalVnd           string  `json:"totalVnd"`
	StepNo             int64   `json:"stepNo"`
	RequiredApprovals  int64   `json:"requiredApprovals"`
	CompletedApprovals int64   `json:"completedApprovals"`
	RequiredRole       string  `json:"requiredRole"`
	Status             string  `json:"status"`
	SubmittedBy        *string `json:"submittedBy"`
	SubmittedAt        *string `json:"submittedAt"`
	CanApprove         bool    `json:"canApprove"`
	BlockReason        *string `json:"blockReason"`
}
type GoodsReceiptLineInput struct {
	PoLineId       string  `json:"poLineId"`
	ReceivedPacks  int64   `json:"receivedPacks"`
	LotNumber      string  `json:"lotNumber"`
	ExpiryDate     string  `json:"expiryDate"`
	Disposition    string  `json:"disposition"`
	InspectionNote *string `json:"inspectionNote,omitempty"`
}
type CreateGoodsReceiptInput struct {
	PurchaseOrderId string                  `json:"purchaseOrderId"`
	WarehouseId     string                  `json:"warehouseId"`
	DeliveryNoteRef *string                 `json:"deliveryNoteRef,omitempty"`
	Notes           *string                 `json:"notes,omitempty"`
	Lines           []GoodsReceiptLineInput `json:"lines"`
}
type PostGoodsReceiptInput struct {
	Reason *string `json:"reason,omitempty"`
}
type GoodsReceiptLine struct {
	Id                    string  `json:"id"`
	ReceiptId             string  `json:"receiptId"`
	PoLineId              string  `json:"poLineId"`
	LineNo                int64   `json:"lineNo"`
	SkuId                 string  `json:"skuId"`
	SkuRevisionId         string  `json:"skuRevisionId"`
	SkuCode               string  `json:"skuCode"`
	SkuName               string  `json:"skuName"`
	OrderUnit             string  `json:"orderUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	ReceivedPacks         int64   `json:"receivedPacks"`
	BaseUnits             int64   `json:"baseUnits"`
	LotId                 *string `json:"lotId"`
	LotNumber             string  `json:"lotNumber"`
	ExpiryDate            string  `json:"expiryDate"`
	Disposition           string  `json:"disposition"`
	InspectionNote        *string `json:"inspectionNote"`
}
type GoodsReceipt struct {
	Id                   string  `json:"id"`
	ReceiptNo            string  `json:"receiptNo"`
	Version              int64   `json:"version"`
	PurchaseOrderId      string  `json:"purchaseOrderId"`
	PoNo                 string  `json:"poNo"`
	SupplierId           string  `json:"supplierId"`
	WarehouseId          string  `json:"warehouseId"`
	WarehouseName        string  `json:"warehouseName"`
	Status               string  `json:"status"`
	DeliveryNoteRef      *string `json:"deliveryNoteRef"`
	Notes                *string `json:"notes"`
	TotalReceivedPacks   int64   `json:"totalReceivedPacks"`
	AcceptedBaseUnits    int64   `json:"acceptedBaseUnits"`
	QuarantinedBaseUnits int64   `json:"quarantinedBaseUnits"`
	RejectedBaseUnits    int64   `json:"rejectedBaseUnits"`
	CreatedBy            string  `json:"createdBy"`
	PostedBy             *string `json:"postedBy"`
	PostedAt             *string `json:"postedAt"`
	CreatedAt            string  `json:"createdAt"`
	UpdatedAt            string  `json:"updatedAt"`
}
type GoodsReceiptDetail struct {
	Receipt  GoodsReceipt       `json:"receipt"`
	Lines    []GoodsReceiptLine `json:"lines"`
	PoStatus string             `json:"poStatus"`
}
type InventoryStockBalance struct {
	WarehouseId          string  `json:"warehouseId"`
	WarehouseName        string  `json:"warehouseName"`
	SkuId                string  `json:"skuId"`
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
type InventoryLot struct {
	Id                 string  `json:"id"`
	Version            int64   `json:"version"`
	WarehouseId        string  `json:"warehouseId"`
	WarehouseName      string  `json:"warehouseName"`
	SkuId              string  `json:"skuId"`
	SkuCode            string  `json:"skuCode"`
	SkuName            string  `json:"skuName"`
	LotNumber          string  `json:"lotNumber"`
	ExpiryDate         string  `json:"expiryDate"`
	Disposition        string  `json:"disposition"`
	PhysicalBaseUnits  int64   `json:"physicalBaseUnits"`
	AvailableBaseUnits int64   `json:"availableBaseUnits"`
	IsExpired          bool    `json:"isExpired"`
	SourceReceiptId    *string `json:"sourceReceiptId"`
	CreatedAt          string  `json:"createdAt"`
	UpdatedAt          string  `json:"updatedAt"`
}
type StockMovement struct {
	Id                    string  `json:"id"`
	WarehouseId           string  `json:"warehouseId"`
	LotId                 string  `json:"lotId"`
	SkuId                 string  `json:"skuId"`
	MovementType          string  `json:"movementType"`
	DeltaBaseUnits        int64   `json:"deltaBaseUnits"`
	BalanceAfterBaseUnits int64   `json:"balanceAfterBaseUnits"`
	SourceType            string  `json:"sourceType"`
	SourceId              string  `json:"sourceId"`
	Reason                *string `json:"reason"`
	ActorId               string  `json:"actorId"`
	CreatedAt             string  `json:"createdAt"`
}
type UpdateLotDispositionInput struct {
	Disposition string `json:"disposition"`
	Reason      string `json:"reason"`
}
type CreateInventoryAdjustmentInput struct {
	WarehouseId    string `json:"warehouseId"`
	LotId          string `json:"lotId"`
	AdjustmentType string `json:"adjustmentType"`
	DeltaBaseUnits int64  `json:"deltaBaseUnits"`
	Reason         string `json:"reason"`
}
type InventoryAdjustment struct {
	Id             string  `json:"id"`
	Version        int64   `json:"version"`
	WarehouseId    string  `json:"warehouseId"`
	LotId          string  `json:"lotId"`
	SkuId          string  `json:"skuId"`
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
type CreateInventoryReturnInput struct {
	PurchaseOrderId string `json:"purchaseOrderId"`
	ReceiptId       string `json:"receiptId"`
	WarehouseId     string `json:"warehouseId"`
	LotId           string `json:"lotId"`
	ReturnBaseUnits int64  `json:"returnBaseUnits"`
	Reason          string `json:"reason"`
}
type InventoryReturn struct {
	Id              string  `json:"id"`
	Version         int64   `json:"version"`
	ReturnNo        string  `json:"returnNo"`
	PurchaseOrderId string  `json:"purchaseOrderId"`
	ReceiptId       string  `json:"receiptId"`
	WarehouseId     string  `json:"warehouseId"`
	LotId           string  `json:"lotId"`
	SkuId           string  `json:"skuId"`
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
type SupplierInvoiceLineInput struct {
	SkuId        string  `json:"skuId"`
	PoLineId     *string `json:"poLineId,omitempty"`
	BilledPacks  int64   `json:"billedPacks"`
	UnitPriceVnd string  `json:"unitPriceVnd"`
	TaxBps       int64   `json:"taxBps"`
	DiscountVnd  string  `json:"discountVnd,omitempty"`
	Notes        *string `json:"notes,omitempty"`
}
type CreateSupplierInvoiceInput struct {
	SupplierId       string                     `json:"supplierId"`
	PurchaseOrderId  *string                    `json:"purchaseOrderId,omitempty"`
	SourceDocumentId *string                    `json:"sourceDocumentId,omitempty"`
	InvoiceNo        string                     `json:"invoiceNo"`
	InvoiceDate      string                     `json:"invoiceDate"`
	ShippingVnd      string                     `json:"shippingVnd,omitempty"`
	Notes            *string                    `json:"notes,omitempty"`
	Lines            []SupplierInvoiceLineInput `json:"lines"`
}
type SupplierInvoiceLine struct {
	Id              string  `json:"id"`
	InvoiceId       string  `json:"invoiceId"`
	LineNo          int64   `json:"lineNo"`
	SkuId           string  `json:"skuId"`
	SkuCode         string  `json:"skuCode"`
	SkuName         string  `json:"skuName"`
	PoLineId        *string `json:"poLineId"`
	BilledPacks     int64   `json:"billedPacks"`
	UnitPriceVnd    string  `json:"unitPriceVnd"`
	TaxBps          int64   `json:"taxBps"`
	DiscountVnd     string  `json:"discountVnd"`
	LineSubtotalVnd string  `json:"lineSubtotalVnd"`
	LineNetVnd      string  `json:"lineNetVnd"`
	LineTaxVnd      string  `json:"lineTaxVnd"`
	LineTotalVnd    string  `json:"lineTotalVnd"`
	Notes           *string `json:"notes"`
}
type InvoiceAllocation struct {
	Id             string `json:"id"`
	InvoiceLineId  string `json:"invoiceLineId"`
	PoLineId       string `json:"poLineId"`
	ReceiptLineId  string `json:"receiptLineId"`
	AllocatedPacks int64  `json:"allocatedPacks"`
}
type ReconciliationIssue struct {
	Id               string  `json:"id"`
	InvoiceId        string  `json:"invoiceId"`
	InvoiceLineId    *string `json:"invoiceLineId"`
	IssueCode        string  `json:"issueCode"`
	Severity         string  `json:"severity"`
	Waivable         bool    `json:"waivable"`
	Status           string  `json:"status"`
	ExpectedValue    *string `json:"expectedValue"`
	ActualValue      *string `json:"actualValue"`
	Detail           string  `json:"detail"`
	ResolvedBy       *string `json:"resolvedBy"`
	ResolutionReason *string `json:"resolutionReason"`
	ResolvedAt       *string `json:"resolvedAt"`
}
type SupplierInvoice struct {
	Id                  string  `json:"id"`
	Version             int64   `json:"version"`
	InvoiceNo           string  `json:"invoiceNo"`
	NormalizedInvoiceNo string  `json:"normalizedInvoiceNo"`
	SupplierId          string  `json:"supplierId"`
	SupplierName        string  `json:"supplierName"`
	PurchaseOrderId     *string `json:"purchaseOrderId"`
	SourceDocumentId    *string `json:"sourceDocumentId"`
	InvoiceDate         string  `json:"invoiceDate"`
	Status              string  `json:"status"`
	Currency            string  `json:"currency"`
	SubtotalVnd         string  `json:"subtotalVnd"`
	DiscountVnd         string  `json:"discountVnd"`
	NetTotalVnd         string  `json:"netTotalVnd"`
	TaxVnd              string  `json:"taxVnd"`
	ShippingVnd         string  `json:"shippingVnd"`
	TotalVnd            string  `json:"totalVnd"`
	BlockingIssueCount  int64   `json:"blockingIssueCount"`
	PaymentInitiated    bool    `json:"paymentInitiated"`
	CreatedBy           string  `json:"createdBy"`
	AcceptedBy          *string `json:"acceptedBy"`
	AcceptedAt          *string `json:"acceptedAt"`
	Notes               *string `json:"notes"`
	CreatedAt           string  `json:"createdAt"`
	UpdatedAt           string  `json:"updatedAt"`
}
type SupplierInvoiceDetail struct {
	Invoice     SupplierInvoice       `json:"invoice"`
	Lines       []SupplierInvoiceLine `json:"lines"`
	Allocations []InvoiceAllocation   `json:"allocations"`
	Issues      []ReconciliationIssue `json:"issues"`
}
type ReconcileInvoiceInput struct {
	PurchaseOrderId *string `json:"purchaseOrderId,omitempty"`
}
type ResolveInvoiceIssueInput struct {
	Action string `json:"action"`
	Reason string `json:"reason"`
}
type PurchaseOrderCloseResult struct {
	PurchaseOrder        PurchaseOrder `json:"purchaseOrder"`
	ReceivedPacks        int64         `json:"receivedPacks"`
	AcceptedInvoiceCount int64         `json:"acceptedInvoiceCount"`
	BlockingReasons      []string      `json:"blockingReasons"`
}
type CreateCopilotThreadInput struct {
	Title string `json:"title"`
}
type StartCopilotTurnInput struct {
	Message string `json:"message"`
	Locale  string `json:"locale"`
}
type CopilotConfirmationInput struct {
	Confirm string `json:"confirm"`
}
type CopilotThread struct {
	Id        string `json:"id"`
	Title     string `json:"title"`
	Version   int64  `json:"version"`
	CreatedAt string `json:"createdAt"`
	UpdatedAt string `json:"updatedAt"`
}
type CopilotSource struct {
	Label string `json:"label"`
	Href  string `json:"href"`
	AsOf  string `json:"asOf"`
}
type CopilotTurnEvent struct {
	Id             int64           `json:"id"`
	Type           string          `json:"type"`
	At             string          `json:"at"`
	Text           string          `json:"text,omitempty"`
	ToolName       string          `json:"toolName,omitempty"`
	Sources        []CopilotSource `json:"sources,omitempty"`
	ProposalId     string          `json:"proposalId,omitempty"`
	Result         map[string]any  `json:"result,omitempty"`
	DecisionPacket DecisionPacket  `json:"decisionPacket,omitempty"`
}
type CopilotTurn struct {
	Id        string             `json:"id"`
	ThreadId  string             `json:"threadId"`
	Message   string             `json:"message"`
	Locale    string             `json:"locale"`
	State     string             `json:"state"`
	Version   int64              `json:"version"`
	Events    []CopilotTurnEvent `json:"events"`
	CreatedAt string             `json:"createdAt"`
}
type CopilotThreadDetail struct {
	Thread CopilotThread `json:"thread"`
	Turns  []CopilotTurn `json:"turns"`
}
type CopilotDraftLine struct {
	SourceRequestLineId string `json:"sourceRequestLineId,omitempty"`
	SkuId               string `json:"skuId"`
	SkuRevisionId       string `json:"skuRevisionId"`
	OfferRevisionId     string `json:"offerRevisionId"`
	SkuCode             string `json:"skuCode"`
	QtyPacks            int64  `json:"qtyPacks"`
	NetUnitPriceVnd     string `json:"netUnitPriceVnd"`
	DiscountVnd         string `json:"discountVnd"`
	LineTaxVnd          string `json:"lineTaxVnd"`
	LineTotalVnd        string `json:"lineTotalVnd"`
}
type CopilotDraftPreview struct {
	SourceRequestId         string             `json:"sourceRequestId,omitempty"`
	SourceRequestVersion    int64              `json:"sourceRequestVersion,omitempty"`
	SupplierName            string             `json:"supplierName,omitempty"`
	WarehouseName           string             `json:"warehouseName,omitempty"`
	SupplierId              string             `json:"supplierId"`
	WarehouseId             string             `json:"warehouseId"`
	Lines                   []CopilotDraftLine `json:"lines"`
	SubtotalVnd             string             `json:"subtotalVnd"`
	TaxVnd                  string             `json:"taxVnd"`
	TotalVnd                string             `json:"totalVnd"`
	Currency                string             `json:"currency"`
	StatusAfterConfirmation string             `json:"statusAfterConfirmation"`
	DiscountVnd             string             `json:"discountVnd"`
	NetTotalVnd             string             `json:"netTotalVnd"`
	ShippingVnd             string             `json:"shippingVnd"`
	WeekStartVn             string             `json:"weekStartVn,omitempty"`
	BudgetCapVnd            string             `json:"budgetCapVnd,omitempty"`
	ScopeSnapshotHash       string             `json:"scopeSnapshotHash,omitempty"`
	InventoryRevision       string             `json:"inventoryRevision,omitempty"`
}
type CopilotProposal struct {
	Id                           string              `json:"id"`
	ThreadId                     string              `json:"threadId"`
	Version                      int64               `json:"version"`
	State                        string              `json:"state"`
	ActionType                   string              `json:"actionType"`
	ExpiresAt                    string              `json:"expiresAt"`
	Preview                      CopilotDraftPreview `json:"preview"`
	RequiresExplicitConfirmation string              `json:"requiresExplicitConfirmation"`
	PurchaseOrderId              string              `json:"purchaseOrderId,omitempty"`
}
type ReportExportInput struct {
	Format      string `json:"format"`
	StartDate   string `json:"startDate,omitempty"`
	EndDate     string `json:"endDate,omitempty"`
	WarehouseId string `json:"warehouseId,omitempty"`
	SupplierId  string `json:"supplierId,omitempty"`
	Status      string `json:"status,omitempty"`
}
type ReportExport struct {
	Id            string            `json:"id"`
	JobId         string            `json:"jobId"`
	Version       int64             `json:"version"`
	State         string            `json:"state"`
	Filters       ReportExportInput `json:"filters"`
	CreatedAt     string            `json:"createdAt"`
	ExpiresAt     string            `json:"expiresAt"`
	DownloadToken string            `json:"downloadToken,omitempty"`
}
type EvalRunInput struct {
	DatasetSha256  string `json:"datasetSha256"`
	ConfigSha256   string `json:"configSha256"`
	CommitSha      string `json:"commitSha"`
	ManifestSha256 string `json:"manifestSha256"`
}
type EvalRun struct {
	Id             string         `json:"id"`
	Version        int64          `json:"version"`
	State          string         `json:"state"`
	CreatedAt      string         `json:"createdAt"`
	DatasetSha256  string         `json:"datasetSha256"`
	ConfigSha256   string         `json:"configSha256"`
	CommitSha      string         `json:"commitSha"`
	ManifestSha256 string         `json:"manifestSha256"`
	RecordedAt     string         `json:"recordedAt,omitempty"`
	Manifest       map[string]any `json:"manifest,omitempty"`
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
	RequestId       string `json:"requestId,omitempty"`
	UsableBaseUnits string `json:"usableBaseUnits,omitempty"`
}
type DecisionShortfall struct {
	RequestLineId   string `json:"requestLineId"`
	SkuId           string `json:"skuId"`
	RequestedPacks  int64  `json:"requestedPacks"`
	AllocatedPacks  int64  `json:"allocatedPacks"`
	ShortfallPacks  int64  `json:"shortfallPacks"`
	Reason          string `json:"reason,omitempty"`
	RequestId       string `json:"requestId,omitempty"`
	UsableBaseUnits string `json:"usableBaseUnits,omitempty"`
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
type StartResearchCopilotTurnInput struct {
	Message         string          `json:"message"`
	Locale          string          `json:"locale"`
	Architecture    string          `json:"architecture"`
	MaxModelTurns   int64           `json:"maxModelTurns,omitempty"`
	AnalysisRequest AnalysisRequest `json:"analysisRequest,omitempty"`
	Goal            string          `json:"goal,omitempty"`
}
type TraceStage struct {
	Stage      string `json:"stage"`
	Status     string `json:"status"`
	DurationMs int64  `json:"durationMs"`
	Calls      int64  `json:"calls"`
}
type TraceAttempt struct {
	AttemptNo    int64        `json:"attemptNo"`
	Generation   *int64       `json:"generation"`
	Outcome      string       `json:"outcome"`
	StartedAt    string       `json:"startedAt"`
	FinishedAt   *string      `json:"finishedAt"`
	DurationMs   *int64       `json:"durationMs"`
	QueueWaitMs  *int64       `json:"queueWaitMs"`
	ErrorClass   *string      `json:"errorClass"`
	ErrorCode    *string      `json:"errorCode"`
	Observations []TraceStage `json:"observations"`
}
type TraceJob struct {
	Id                string         `json:"id"`
	Stage             string         `json:"stage"`
	State             string         `json:"state"`
	RunId             string         `json:"runId"`
	TraceId           *string        `json:"traceId"`
	Generation        int64          `json:"generation"`
	CreatedAt         string         `json:"createdAt"`
	Attempts          []TraceAttempt `json:"attempts"`
	AttemptsTruncated bool           `json:"attemptsTruncated"`
}
type TraceUsage struct {
	Calls                 int64  `json:"calls"`
	InputTokens           int64  `json:"inputTokens"`
	OutputTokens          int64  `json:"outputTokens"`
	CacheTokens           int64  `json:"cacheTokens"`
	CacheRateBps          *int64 `json:"cacheRateBps"`
	EstimatedCostMicroUsd int64  `json:"estimatedCostMicroUsd"`
	FallbackCalls         int64  `json:"fallbackCalls"`
	RepairCalls           int64  `json:"repairCalls"`
}
type TraceProviderCall struct {
	JobId                 *string `json:"jobId"`
	Provider              string  `json:"provider"`
	Model                 string  `json:"model"`
	Status                string  `json:"status"`
	LatencyMs             int64   `json:"latencyMs"`
	AttemptNo             int64   `json:"attemptNo"`
	FallbackUsed          bool    `json:"fallbackUsed"`
	RepairUsed            bool    `json:"repairUsed"`
	ErrorClass            *string `json:"errorClass"`
	InputTokens           int64   `json:"inputTokens"`
	OutputTokens          int64   `json:"outputTokens"`
	CacheTokens           int64   `json:"cacheTokens"`
	EstimatedCostMicroUsd int64   `json:"estimatedCostMicroUsd"`
}
type TraceRow struct {
	Ordinal        int64    `json:"ordinal"`
	ConfidenceBps  int64    `json:"confidenceBps"`
	EvidenceCount  int64    `json:"evidenceCount"`
	Decision       *string  `json:"decision"`
	Reasons        []string `json:"reasons"`
	CandidateCount int64    `json:"candidateCount"`
	TopScoreBps    *int64   `json:"topScoreBps"`
	FailedGates    []string `json:"failedGates"`
	Exact          bool     `json:"exact"`
}
type AiTrace struct {
	EntityType        string              `json:"entityType"`
	EntityId          string              `json:"entityId"`
	RequestIds        []string            `json:"requestIds"`
	RequestsTruncated bool                `json:"requestsTruncated"`
	Jobs              []TraceJob          `json:"jobs"`
	JobsTruncated     bool                `json:"jobsTruncated"`
	UsageVisible      bool                `json:"usageVisible"`
	Usage             TraceUsage          `json:"usage"`
	ProviderCalls     []TraceProviderCall `json:"providerCalls"`
	CallsTruncated    bool                `json:"callsTruncated"`
	DocumentStatus    *string             `json:"documentStatus"`
	DocumentType      *string             `json:"documentType"`
	PageCount         *int64              `json:"pageCount"`
	InputBytes        *int64              `json:"inputBytes"`
	CurrentRunId      *string             `json:"currentRunId"`
	ExtractionMethod  *string             `json:"extractionMethod"`
	ParserVersion     *string             `json:"parserVersion"`
	ModelVersion      *string             `json:"modelVersion"`
	ConfidenceBps     *int64              `json:"confidenceBps"`
	RetrievalDegraded *bool               `json:"retrievalDegraded"`
	RowCount          *int64              `json:"rowCount"`
	Rows              []TraceRow          `json:"rows"`
	RowsTruncated     bool                `json:"rowsTruncated"`
	DocumentReasons   []string            `json:"documentReasons"`
}
type QuotePricePoint struct {
	Day        string `json:"day"`
	PriceVnd   string `json:"priceVnd"`
	DocumentId string `json:"documentId"`
	RowId      string `json:"rowId"`
}
type SupplierTrackRecord struct {
	Receipts      int64             `json:"receipts"`
	CleanReceipts int64             `json:"cleanReceipts"`
	PriorPrices   []QuotePricePoint `json:"priorPrices"`
	PriceDeltaVnd string            `json:"priceDeltaVnd,omitempty"`
}
type ImpactObservation struct {
	CaseId             string `json:"caseId"`
	Arm                string `json:"arm"`
	Confirmed          bool   `json:"confirmed"`
	Valid              bool   `json:"valid"`
	ReviewSeconds      int64  `json:"reviewSeconds"`
	ProcurementSeconds int64  `json:"procurementSeconds"`
	CheckingSeconds    int64  `json:"checkingSeconds"`
	CorrectionSeconds  int64  `json:"correctionSeconds"`
	AiWaitSeconds      int64  `json:"aiWaitSeconds"`
	ElapsedSeconds     int64  `json:"elapsedSeconds"`
	Rows               int64  `json:"rows"`
	AutoMatched        int64  `json:"autoMatched"`
	Reviewed           int64  `json:"reviewed"`
	KnownDiscrepancies int64  `json:"knownDiscrepancies"`
	Detected           int64  `json:"detected"`
	FalsePositives     int64  `json:"falsePositives"`
	Rework             int64  `json:"rework"`
	HourlyVnd          int64  `json:"hourlyVnd"`
	AiVnd              int64  `json:"aiVnd"`
	ReadySeconds       int64  `json:"readySeconds,omitempty"`
	LeadSeconds        int64  `json:"leadSeconds,omitempty"`
}
type ImpactReceipt struct {
	Id string `json:"id"`
}
type ImpactArm struct {
	Arm                 string `json:"arm"`
	ReviewSeconds       int64  `json:"reviewSeconds"`
	ProcurementSeconds  int64  `json:"procurementSeconds"`
	CheckingSeconds     int64  `json:"checkingSeconds"`
	CorrectionSeconds   int64  `json:"correctionSeconds"`
	AiWaitSeconds       int64  `json:"aiWaitSeconds"`
	ElapsedSeconds      int64  `json:"elapsedSeconds"`
	Rows                int64  `json:"rows"`
	AutoMatched         int64  `json:"autoMatched"`
	Reviewed            int64  `json:"reviewed"`
	KnownDiscrepancies  int64  `json:"knownDiscrepancies"`
	Detected            int64  `json:"detected"`
	FalsePositives      int64  `json:"falsePositives"`
	Rework              int64  `json:"rework"`
	Attempts            int64  `json:"attempts"`
	Valid               int64  `json:"valid"`
	ReadySeconds        int64  `json:"readySeconds"`
	ReadyCount          int64  `json:"readyCount"`
	LeadSeconds         int64  `json:"leadSeconds"`
	LeadCount           int64  `json:"leadCount"`
	AiVnd               int64  `json:"aiVnd"`
	LaborVnd            int64  `json:"laborVnd"`
	ActiveSeconds       int64  `json:"activeSeconds"`
	ValidElapsedSeconds int64  `json:"validElapsedSeconds"`
	MinActiveSeconds    int64  `json:"minActiveSeconds"`
	MaxActiveSeconds    int64  `json:"maxActiveSeconds"`
	Missed              int64  `json:"missed"`
}
type ImpactReport struct {
	Documents         int64       `json:"documents"`
	ReadyDocuments    int64       `json:"readyDocuments"`
	DocumentSeconds   int64       `json:"documentSeconds"`
	Orders            int64       `json:"orders"`
	ReceivedOrders    int64       `json:"receivedOrders"`
	OrderSeconds      int64       `json:"orderSeconds"`
	Reviews           int64       `json:"reviews"`
	ResolvedReviews   int64       `json:"resolvedReviews"`
	ReviewSeconds     int64       `json:"reviewSeconds"`
	Rows              int64       `json:"rows"`
	AutoMatched       int64       `json:"autoMatched"`
	Reviewed          int64       `json:"reviewed"`
	Calls             int64       `json:"calls"`
	Cases             int64       `json:"cases"`
	Triplets          int64       `json:"triplets"`
	EstimatedMicroUsd string      `json:"estimatedMicroUsd"`
	AllArms           []ImpactArm `json:"allArms"`
	MatchedArms       []ImpactArm `json:"matchedArms"`
}
type PortalSubmission struct {
	ExternalId    string `json:"externalId"`
	SupplierCode  string `json:"supplierCode"`
	Filename      string `json:"filename"`
	DeclaredType  string `json:"declaredType"`
	ContentType   string `json:"contentType"`
	ContentBase64 string `json:"contentBase64"`
}
type PortalDelivery struct {
	Id           string `json:"id"`
	Version      int64  `json:"version"`
	SupplierId   string `json:"supplierId"`
	SupplierCode string `json:"supplierCode"`
	ClaimedCode  string `json:"claimedCode"`
	ExternalId   string `json:"externalId"`
	Filename     string `json:"filename"`
	Sha256       string `json:"sha256"`
	Status       string `json:"status"`
	Conflict     string `json:"conflict"`
	Reason       string `json:"reason"`
	CreatedAt    string `json:"createdAt"`
}
type PortalDecision struct {
	Decision string `json:"decision"`
	Reason   string `json:"reason"`
}
type PortalRecovery struct {
	Reason string `json:"reason"`
}
type PilotRequest struct {
	SimulateFailure bool   `json:"simulateFailure"`
	Reason          string `json:"reason"`
}
type PilotReceipt struct {
	Id              string `json:"id"`
	Version         int64  `json:"version"`
	EventId         string `json:"eventId"`
	Status          string `json:"status"`
	Attempts        int64  `json:"attempts"`
	TotalVnd        string `json:"totalVnd"`
	SupplierId      string `json:"supplierId"`
	ReceiptId       string `json:"receiptId"`
	InvoiceNo       string `json:"invoiceNo"`
	InvoiceDate     string `json:"invoiceDate"`
	PurchaseOrderId string `json:"purchaseOrderId"`
	NetVnd          string `json:"netVnd"`
	TaxVnd          string `json:"taxVnd"`
	ShippingVnd     string `json:"shippingVnd"`
	Currency        string `json:"currency"`
}
type Client struct {
	Base string
	HTTP *http.Client
}

func (c Client) ListDashboard(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/dashboard"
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
func (c Client) ListProcurementReport(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/reports/procurement"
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
func (c Client) ListAIQualityReport(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/reports/ai-quality"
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
func (c Client) GetProfile(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/me"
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
func (c Client) ListOrganizations(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/organizations"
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
func (c Client) CreateOrganization(ctx context.Context, body NewOrganization, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/organizations"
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
func (c Client) SelectOrganization(ctx context.Context, id string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/organizations/{id}/select"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) GetSettings(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/organization/settings"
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
func (c Client) EditSettings(ctx context.Context, body SettingsInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/organization/settings"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListMembers(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/members"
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
func (c Client) AddMember(ctx context.Context, body AddMember, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/members"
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
func (c Client) EditMember(ctx context.Context, id string, body EditMember, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/members/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListWarehouses(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/warehouses"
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
func (c Client) CreateWarehouse(ctx context.Context, body WarehouseInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/warehouses"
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
func (c Client) EditWarehouse(ctx context.Context, id string, body WarehouseInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/warehouses/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListPolicies(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/approval-policies"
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
func (c Client) CreatePolicy(ctx context.Context, body PolicyInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/approval-policies"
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
func (c Client) ActivatePolicy(ctx context.Context, id string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/approval-policies/{id}/activate"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) ListAudit(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/audit-events"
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
func (c Client) Corelive(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/health/live"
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
func (c Client) Coreready(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/health/ready"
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
func (c Client) ListSkus(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus"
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
func (c Client) CreateSku(ctx context.Context, body SKUInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus"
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
func (c Client) GetSku(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) EditSku(ctx context.Context, id string, body SKUInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListIngredients(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/ingredients"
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
func (c Client) CreateIngredient(ctx context.Context, body TaxonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/ingredients"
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
func (c Client) ListManufacturers(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/manufacturers"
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
func (c Client) CreateManufacturer(ctx context.Context, body TaxonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/manufacturers"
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
func (c Client) ListAliases(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/aliases"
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
func (c Client) CreateAlias(ctx context.Context, body AliasInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/aliases"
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
func (c Client) ListSuppliers(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers"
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
func (c Client) CreateSupplier(ctx context.Context, body SupplierInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers"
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
func (c Client) GetSupplier(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) EditSupplier(ctx context.Context, id string, body SupplierInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListOffers(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/offers"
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
func (c Client) CreateOffer(ctx context.Context, body OfferInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/offers"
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
func (c Client) GetOffer(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/offers/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) EditOffer(ctx context.Context, id string, body OfferInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/offers/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListMappings(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers/{id}/mappings"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) CreateMapping(ctx context.Context, id string, body MappingInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers/{id}/mappings"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) ListSearch(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/search"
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
func (c Client) ListRevisions(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus/{id}/revisions"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) GetRevision(ctx context.Context, id string, revision string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus/{id}/revisions/{revision}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	path = strings.Replace(path, "{revision}", url.PathEscape(revision), 1)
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
func (c Client) ArchiveSku(ctx context.Context, id string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/skus/{id}/archive"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) ApproveAlias(ctx context.Context, id string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/aliases/{id}/approve"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) RevokeAlias(ctx context.Context, id string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/aliases/{id}/revoke"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) CreateImport(ctx context.Context, body ImportInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/imports"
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
func (c Client) GetImport(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/imports/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) CreateExport(ctx context.Context, body ExportInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/exports"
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
func (c Client) GetExport(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/exports/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) FinalizeImport(ctx context.Context, id string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/imports/{id}/finalize"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) CommitImport(ctx context.Context, id string, body ImportCommit, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/imports/{id}/commit"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) VerifyMapping(ctx context.Context, id string, mappingId string, body VerifyMapping, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/suppliers/{id}/mappings/{mappingId}/verify"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
	path = strings.Replace(path, "{mappingId}", url.PathEscape(mappingId), 1)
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
func (c Client) CompareOffers(ctx context.Context, body CompareInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/offers/compare"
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
func (c Client) CreateDocumentUploadUrl(ctx context.Context, body DocumentUploadUrlInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/upload-url"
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
func (c Client) UploadDocumentContent(ctx context.Context, token string, body io.Reader, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/upload/{token}"
	path = strings.Replace(path, "{token}", url.PathEscape(token), 1)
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
func (c Client) FinalizeDocument(ctx context.Context, documentId string, body DocumentFinalizeInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/finalize"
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
func (c Client) ListDocuments(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents"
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
func (c Client) GetDocument(ctx context.Context, documentId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}"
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
func (c Client) GetDocumentPreviewUrl(ctx context.Context, documentId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/preview-url"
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
func (c Client) DownloadDocumentContent(ctx context.Context, token string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/download/{token}"
	path = strings.Replace(path, "{token}", url.PathEscape(token), 1)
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
func (c Client) CancelDocument(ctx context.Context, documentId string, body JobActionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/cancel"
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
func (c Client) RetryDocument(ctx context.Context, documentId string, body JobActionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/retry"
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
func (c Client) ListJobs(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/jobs"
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
func (c Client) GetJob(ctx context.Context, jobId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/jobs/{jobId}"
	path = strings.Replace(path, "{jobId}", url.PathEscape(jobId), 1)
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
func (c Client) RetryJob(ctx context.Context, jobId string, body JobActionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/jobs/{jobId}/retry"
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
func (c Client) CancelJob(ctx context.Context, jobId string, body JobActionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/jobs/{jobId}/cancel"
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
func (c Client) StreamEvents(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/events"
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
func (c Client) GetDocumentExtracted(ctx context.Context, documentId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/extracted"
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
func (c Client) GetDocumentPageImageUrl(ctx context.Context, documentId string, pageNo string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/pages/{pageNo}/image-url"
	path = strings.Replace(path, "{documentId}", url.PathEscape(documentId), 1)
	path = strings.Replace(path, "{pageNo}", url.PathEscape(pageNo), 1)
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
func (c Client) ListAiUsage(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/ai/usage"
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
func (c Client) GetDocumentMatches(ctx context.Context, documentId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/matches"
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
func (c Client) RematchDocument(ctx context.Context, documentId string, body RematchInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/rematch"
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
func (c Client) GetCatalogIndexStatus(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/index/status"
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
func (c Client) RebuildCatalogIndex(ctx context.Context, body IndexRebuildInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/catalog/index/rebuild"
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
func (c Client) ListReviewTasks(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/review/tasks"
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
func (c Client) GetReviewTask(ctx context.Context, taskId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/review/tasks/{taskId}"
	path = strings.Replace(path, "{taskId}", url.PathEscape(taskId), 1)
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
func (c Client) ClaimReviewTask(ctx context.Context, taskId string, body ReviewClaimInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/review/tasks/{taskId}/claim"
	path = strings.Replace(path, "{taskId}", url.PathEscape(taskId), 1)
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
func (c Client) ReleaseReviewTask(ctx context.Context, taskId string, body ReviewActionReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/review/tasks/{taskId}/release"
	path = strings.Replace(path, "{taskId}", url.PathEscape(taskId), 1)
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
func (c Client) CorrectReviewRow(ctx context.Context, taskId string, body RowCorrectionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/review/tasks/{taskId}/correct"
	path = strings.Replace(path, "{taskId}", url.PathEscape(taskId), 1)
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
func (c Client) DecideReviewTask(ctx context.Context, taskId string, body ReviewDecisionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/review/tasks/{taskId}/decide"
	path = strings.Replace(path, "{taskId}", url.PathEscape(taskId), 1)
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
func (c Client) ApplyDocument(ctx context.Context, documentId string, body DocumentApplyInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/documents/{documentId}/apply"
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
func (c Client) ListPurchaseRequests(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-requests"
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
func (c Client) CreatePurchaseRequest(ctx context.Context, body CreatePurchaseRequestInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-requests"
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
func (c Client) GetPurchaseRequest(ctx context.Context, requestId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-requests/{requestId}"
	path = strings.Replace(path, "{requestId}", url.PathEscape(requestId), 1)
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
func (c Client) PreviewSourcingPlan(ctx context.Context, requestId string, body SourcingPreviewInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-requests/{requestId}/sourcing/preview"
	path = strings.Replace(path, "{requestId}", url.PathEscape(requestId), 1)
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
func (c Client) CommitSourcingPlan(ctx context.Context, requestId string, body CommitSourcingPlanInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-requests/{requestId}/sourcing/commit"
	path = strings.Replace(path, "{requestId}", url.PathEscape(requestId), 1)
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
func (c Client) CancelPurchaseRequest(ctx context.Context, requestId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-requests/{requestId}/cancel"
	path = strings.Replace(path, "{requestId}", url.PathEscape(requestId), 1)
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
func (c Client) ListPurchaseOrders(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders"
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
func (c Client) CreatePurchaseOrder(ctx context.Context, body CreatePurchaseOrderInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders"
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
func (c Client) GetPurchaseOrder(ctx context.Context, poId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) UpdatePurchaseOrder(ctx context.Context, poId string, body UpdatePurchaseOrderInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "PATCH", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) ListPurchaseOrderRevisions(ctx context.Context, poId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/revisions"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) SubmitPurchaseOrder(ctx context.Context, poId string, body SubmitPurchaseOrderInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/submit"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) ApprovePurchaseOrder(ctx context.Context, poId string, body ApprovalDecisionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/approve"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) RejectPurchaseOrder(ctx context.Context, poId string, body ApprovalDecisionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/reject"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) RevisePurchaseOrder(ctx context.Context, poId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/revise"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) DispatchPurchaseOrder(ctx context.Context, poId string, body DispatchPurchaseOrderInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/dispatch"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) CancelPurchaseOrder(ctx context.Context, poId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/cancel"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) ListPendingApprovals(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/approvals"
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
func (c Client) ListGoodsReceipts(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/goods-receipts"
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
func (c Client) CreateGoodsReceipt(ctx context.Context, body CreateGoodsReceiptInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/goods-receipts"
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
func (c Client) GetGoodsReceipt(ctx context.Context, receiptId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/goods-receipts/{receiptId}"
	path = strings.Replace(path, "{receiptId}", url.PathEscape(receiptId), 1)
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
func (c Client) CancelGoodsReceipt(ctx context.Context, receiptId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/goods-receipts/{receiptId}/cancel"
	path = strings.Replace(path, "{receiptId}", url.PathEscape(receiptId), 1)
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
func (c Client) PostGoodsReceipt(ctx context.Context, receiptId string, body PostGoodsReceiptInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/goods-receipts/{receiptId}/post"
	path = strings.Replace(path, "{receiptId}", url.PathEscape(receiptId), 1)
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
func (c Client) ListInventoryStock(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/stock"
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
func (c Client) ListInventoryLots(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/lots"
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
func (c Client) ListStockMovements(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/movements"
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
func (c Client) UpdateLotDisposition(ctx context.Context, lotId string, body UpdateLotDispositionInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/lots/{lotId}/disposition"
	path = strings.Replace(path, "{lotId}", url.PathEscape(lotId), 1)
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
func (c Client) ListInventoryAdjustments(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/adjustments"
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
func (c Client) CreateInventoryAdjustment(ctx context.Context, body CreateInventoryAdjustmentInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/adjustments"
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
func (c Client) ApproveInventoryAdjustment(ctx context.Context, adjustmentId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/adjustments/{adjustmentId}/approve"
	path = strings.Replace(path, "{adjustmentId}", url.PathEscape(adjustmentId), 1)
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
func (c Client) RejectInventoryAdjustment(ctx context.Context, adjustmentId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/adjustments/{adjustmentId}/reject"
	path = strings.Replace(path, "{adjustmentId}", url.PathEscape(adjustmentId), 1)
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
func (c Client) ListInventoryReturns(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/returns"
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
func (c Client) CreateInventoryReturn(ctx context.Context, body CreateInventoryReturnInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/returns"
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
func (c Client) ApproveInventoryReturn(ctx context.Context, returnId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/returns/{returnId}/approve"
	path = strings.Replace(path, "{returnId}", url.PathEscape(returnId), 1)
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
func (c Client) RejectInventoryReturn(ctx context.Context, returnId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/inventory/returns/{returnId}/reject"
	path = strings.Replace(path, "{returnId}", url.PathEscape(returnId), 1)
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
func (c Client) ListSupplierInvoices(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices"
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
func (c Client) CreateSupplierInvoice(ctx context.Context, body CreateSupplierInvoiceInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices"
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
func (c Client) GetSupplierInvoice(ctx context.Context, invoiceId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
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
func (c Client) ReconcileSupplierInvoice(ctx context.Context, invoiceId string, body ReconcileInvoiceInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}/reconcile"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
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
func (c Client) ResolveInvoiceIssue(ctx context.Context, invoiceId string, issueId string, body ResolveInvoiceIssueInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}/issues/{issueId}/resolve"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
	path = strings.Replace(path, "{issueId}", url.PathEscape(issueId), 1)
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
func (c Client) AcceptSupplierInvoice(ctx context.Context, invoiceId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}/accept"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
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
func (c Client) RejectSupplierInvoice(ctx context.Context, invoiceId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}/reject"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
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
func (c Client) ClosePurchaseOrder(ctx context.Context, poId string, body ProcurementReasonInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/purchase-orders/{poId}/close"
	path = strings.Replace(path, "{poId}", url.PathEscape(poId), 1)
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
func (c Client) ListCopilotThreads(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads"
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
func (c Client) CreateCopilotThread(ctx context.Context, body CreateCopilotThreadInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads"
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
func (c Client) GetCopilotThread(ctx context.Context, threadId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads/{threadId}"
	path = strings.Replace(path, "{threadId}", url.PathEscape(threadId), 1)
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
func (c Client) DeleteCopilotThread(ctx context.Context, threadId string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads/{threadId}"
	path = strings.Replace(path, "{threadId}", url.PathEscape(threadId), 1)
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	var content io.Reader
	payload, err := json.Marshal(body)
	if err != nil {
		return nil, err
	}
	content = bytes.NewReader(payload)
	req, err := http.NewRequestWithContext(ctx, "DELETE", strings.TrimRight(c.Base, "/")+path, content)
	if err != nil {
		return nil, err
	}
	if headers != nil {
		req.Header = headers.Clone()
	}
	req.Header.Set("Content-Type", "application/json")
	return c.HTTP.Do(req)
}
func (c Client) StartCopilotTurn(ctx context.Context, threadId string, body StartCopilotTurnInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads/{threadId}/messages"
	path = strings.Replace(path, "{threadId}", url.PathEscape(threadId), 1)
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
func (c Client) StreamCopilotTurnEvents(ctx context.Context, threadId string, turnId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads/{threadId}/turns/{turnId}/events"
	path = strings.Replace(path, "{threadId}", url.PathEscape(threadId), 1)
	path = strings.Replace(path, "{turnId}", url.PathEscape(turnId), 1)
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
func (c Client) CancelCopilotTurn(ctx context.Context, threadId string, turnId string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads/{threadId}/turns/{turnId}/cancel"
	path = strings.Replace(path, "{threadId}", url.PathEscape(threadId), 1)
	path = strings.Replace(path, "{turnId}", url.PathEscape(turnId), 1)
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
func (c Client) GetCopilotProposal(ctx context.Context, proposalId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/proposals/{proposalId}"
	path = strings.Replace(path, "{proposalId}", url.PathEscape(proposalId), 1)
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
func (c Client) ConfirmCopilotProposal(ctx context.Context, proposalId string, body CopilotConfirmationInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/proposals/{proposalId}/confirm"
	path = strings.Replace(path, "{proposalId}", url.PathEscape(proposalId), 1)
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
func (c Client) CancelCopilotProposal(ctx context.Context, proposalId string, body Empty, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/proposals/{proposalId}/cancel"
	path = strings.Replace(path, "{proposalId}", url.PathEscape(proposalId), 1)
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
func (c Client) ListReportExports(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/exports"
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
func (c Client) CreateReportExport(ctx context.Context, body ReportExportInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/exports"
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
func (c Client) GetReportExport(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/exports/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) GetReportExportDownload(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/exports/{id}/download-url"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) DownloadReportExport(ctx context.Context, token string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/reports/download/{token}"
	path = strings.Replace(path, "{token}", url.PathEscape(token), 1)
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
func (c Client) ListEvalRuns(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/eval-runs"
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
func (c Client) CreateEvalRun(ctx context.Context, body EvalRunInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/eval-runs"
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
func (c Client) GetEvalRun(ctx context.Context, id string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/eval-runs/{id}"
	path = strings.Replace(path, "{id}", url.PathEscape(id), 1)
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
func (c Client) StartResearchCopilotTurn(ctx context.Context, threadId string, body StartResearchCopilotTurnInput, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/copilot/threads/{threadId}/research-messages"
	path = strings.Replace(path, "{threadId}", url.PathEscape(threadId), 1)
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
func (c Client) GetAiTrace(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/ai/trace"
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
func (c Client) ListImpactReport(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/reports/impact"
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
func (c Client) CreateImpactObservation(ctx context.Context, body ImpactObservation, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/reports/impact"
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
func (c Client) ListPortalDeliveries(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/portal-deliveries"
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
func (c Client) SubmitPortalDelivery(ctx context.Context, body PortalSubmission, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/portal-deliveries"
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
func (c Client) RetryPortalDelivery(ctx context.Context, documentId string, body PortalRecovery, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/portal-deliveries/{documentId}/retry"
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
func (c Client) ListDeliveryReviews(ctx context.Context, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/delivery-reviews"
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
func (c Client) DecideDeliveryReview(ctx context.Context, documentId string, body PortalDecision, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/delivery-reviews/{documentId}/decide"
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
func (c Client) GetInvoicePilot(ctx context.Context, invoiceId string, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}/pilot"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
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
func (c Client) RunInvoicePilot(ctx context.Context, invoiceId string, body PilotRequest, headers http.Header, query url.Values) (*http.Response, error) {
	path := "/api/v1/invoices/{invoiceId}/pilot"
	path = strings.Replace(path, "{invoiceId}", url.PathEscape(invoiceId), 1)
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
