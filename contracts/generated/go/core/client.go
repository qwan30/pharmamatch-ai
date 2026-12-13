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
type Client struct {
	Base string
	HTTP *http.Client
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
