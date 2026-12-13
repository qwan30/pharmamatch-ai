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
