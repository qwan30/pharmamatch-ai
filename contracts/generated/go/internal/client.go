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
	WorkerId          string `json:"workerId"`
	FenceToken        int64  `json:"fenceToken"`
	ErrorCode         string `json:"errorCode"`
	ErrorMessage      string `json:"errorMessage"`
	Retryable         bool   `json:"retryable"`
	RetryAfterSeconds *int64 `json:"retryAfterSeconds,omitempty"`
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
