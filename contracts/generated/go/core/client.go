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
