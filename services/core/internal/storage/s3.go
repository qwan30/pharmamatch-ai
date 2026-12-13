package storage

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
)

var (
	ErrTooLarge     = errors.New("payload exceeds max bytes")
	ErrEmpty        = errors.New("empty payload")
	ErrNotFound     = errors.New("object not found")
	ErrUnconfigured = errors.New("object storage not configured")
)

type Config struct {
	Endpoint  string
	AccessKey string
	SecretKey string
	Bucket    string
	Region    string
}

type Client struct {
	cfg  Config
	http *http.Client
}

type PutResult struct {
	SizeBytes int64
	SHA256    string
	ETag      string
}

type ObjectMeta struct {
	SizeBytes   int64
	ContentType string
	ETag        string
}

func NewClient(cfg Config) *Client {
	cfg.Endpoint = strings.TrimRight(cfg.Endpoint, "/")
	if cfg.Bucket == "" {
		cfg.Bucket = "pharmamatch"
	}
	if cfg.Region == "" {
		cfg.Region = "us-east-1"
	}
	return &Client{
		cfg:  cfg,
		http: &http.Client{Timeout: 60 * time.Second},
	}
}

func (c *Client) Configured() bool {
	return c != nil && c.cfg.Endpoint != "" && c.cfg.AccessKey != "" && c.cfg.SecretKey != ""
}

func (c *Client) PutObject(ctx context.Context, key, contentType string, r io.Reader, maxBytes int64) (PutResult, error) {
	if !c.Configured() {
		return PutResult{}, ErrUnconfigured
	}
	if maxBytes <= 0 {
		return PutResult{}, ErrTooLarge
	}
	data, err := io.ReadAll(io.LimitReader(r, maxBytes+1))
	if err != nil {
		return PutResult{}, err
	}
	if len(data) == 0 {
		return PutResult{}, ErrEmpty
	}
	if int64(len(data)) > maxBytes {
		return PutResult{}, ErrTooLarge
	}
	sum := sha256.Sum256(data)
	digest := hex.EncodeToString(sum[:])
	if contentType == "" {
		contentType = "application/octet-stream"
	}
	req, err := c.signedRequest(ctx, http.MethodPut, key, bytes.NewReader(data), int64(len(data)), contentType, digest)
	if err != nil {
		return PutResult{}, err
	}
	res, err := c.http.Do(req)
	if err != nil {
		return PutResult{}, err
	}
	defer func() { _ = res.Body.Close() }()
	_, _ = io.Copy(io.Discard, io.LimitReader(res.Body, 4096))
	if res.StatusCode == http.StatusNotFound {
		if ensureErr := c.EnsureBucket(ctx); ensureErr == nil {
			req2, err2 := c.signedRequest(ctx, http.MethodPut, key, bytes.NewReader(data), int64(len(data)), contentType, digest)
			if err2 != nil {
				return PutResult{}, err2
			}
			res2, err2 := c.http.Do(req2)
			if err2 != nil {
				return PutResult{}, err2
			}
			defer func() { _ = res2.Body.Close() }()
			_, _ = io.Copy(io.Discard, io.LimitReader(res2.Body, 4096))
			if res2.StatusCode >= 200 && res2.StatusCode < 300 {
				return PutResult{SizeBytes: int64(len(data)), SHA256: digest, ETag: strings.Trim(res2.Header.Get("ETag"), `"`)}, nil
			}
			return PutResult{}, fmt.Errorf("storage put failed: status %d", res2.StatusCode)
		}
	}
	if res.StatusCode < 200 || res.StatusCode >= 300 {
		return PutResult{}, fmt.Errorf("storage put failed: status %d", res.StatusCode)
	}
	return PutResult{
		SizeBytes: int64(len(data)),
		SHA256:    digest,
		ETag:      strings.Trim(res.Header.Get("ETag"), `"`),
	}, nil
}

func (c *Client) EnsureBucket(ctx context.Context) error {
	if !c.Configured() {
		return ErrUnconfigured
	}
	emptyHash := sha256Hex(nil)
	req, err := c.signedRequest(ctx, http.MethodPut, "", nil, 0, "", emptyHash)
	if err != nil {
		return err
	}
	res, err := c.http.Do(req)
	if err != nil {
		return err
	}
	defer func() { _ = res.Body.Close() }()
	_, _ = io.Copy(io.Discard, io.LimitReader(res.Body, 4096))
	if res.StatusCode == http.StatusOK || res.StatusCode == http.StatusConflict {
		return nil
	}
	return fmt.Errorf("ensure bucket failed: status %d", res.StatusCode)
}

func (c *Client) HeadObject(ctx context.Context, key string) (ObjectMeta, error) {
	if !c.Configured() {
		return ObjectMeta{}, ErrUnconfigured
	}
	req, err := c.signedRequest(ctx, http.MethodHead, key, nil, 0, "", sha256Hex(nil))
	if err != nil {
		return ObjectMeta{}, err
	}
	res, err := c.http.Do(req)
	if err != nil {
		return ObjectMeta{}, err
	}
	defer func() { _ = res.Body.Close() }()
	if res.StatusCode == http.StatusNotFound {
		return ObjectMeta{}, ErrNotFound
	}
	if res.StatusCode < 200 || res.StatusCode >= 300 {
		return ObjectMeta{}, fmt.Errorf("storage head failed: status %d", res.StatusCode)
	}
	size, _ := strconv.ParseInt(res.Header.Get("Content-Length"), 10, 64)
	return ObjectMeta{
		SizeBytes:   size,
		ContentType: res.Header.Get("Content-Type"),
		ETag:        strings.Trim(res.Header.Get("ETag"), `"`),
	}, nil
}

func (c *Client) GetObject(ctx context.Context, key string) (io.ReadCloser, ObjectMeta, error) {
	if !c.Configured() {
		return nil, ObjectMeta{}, ErrUnconfigured
	}
	req, err := c.signedRequest(ctx, http.MethodGet, key, nil, 0, "", sha256Hex(nil))
	if err != nil {
		return nil, ObjectMeta{}, err
	}
	res, err := c.http.Do(req)
	if err != nil {
		return nil, ObjectMeta{}, err
	}
	if res.StatusCode == http.StatusNotFound {
		_ = res.Body.Close()
		return nil, ObjectMeta{}, ErrNotFound
	}
	if res.StatusCode < 200 || res.StatusCode >= 300 {
		_ = res.Body.Close()
		return nil, ObjectMeta{}, fmt.Errorf("storage get failed: status %d", res.StatusCode)
	}
	size, _ := strconv.ParseInt(res.Header.Get("Content-Length"), 10, 64)
	return res.Body, ObjectMeta{
		SizeBytes:   size,
		ContentType: res.Header.Get("Content-Type"),
		ETag:        strings.Trim(res.Header.Get("ETag"), `"`),
	}, nil
}

func (c *Client) DeleteObject(ctx context.Context, key string) error {
	if !c.Configured() {
		return ErrUnconfigured
	}
	req, err := c.signedRequest(ctx, http.MethodDelete, key, nil, 0, "", sha256Hex(nil))
	if err != nil {
		return err
	}
	res, err := c.http.Do(req)
	if err != nil {
		return err
	}
	defer func() { _ = res.Body.Close() }()
	_, _ = io.Copy(io.Discard, io.LimitReader(res.Body, 4096))
	if res.StatusCode == http.StatusNotFound || (res.StatusCode >= 200 && res.StatusCode < 300) {
		return nil
	}
	return fmt.Errorf("storage delete failed: status %d", res.StatusCode)
}

func (c *Client) signedRequest(ctx context.Context, method, key string, body io.Reader, contentLength int64, contentType, payloadHash string) (*http.Request, error) {
	escapedPath := "/" + url.PathEscape(c.cfg.Bucket)
	if key != "" {
		parts := strings.Split(key, "/")
		for i, p := range parts {
			parts[i] = url.PathEscape(p)
		}
		escapedPath += "/" + strings.Join(parts, "/")
	}
	rawURL := c.cfg.Endpoint + escapedPath
	req, err := http.NewRequestWithContext(ctx, method, rawURL, body)
	if err != nil {
		return nil, err
	}
	if contentLength > 0 {
		req.ContentLength = contentLength
	}
	if contentType != "" {
		req.Header.Set("Content-Type", contentType)
	}
	now := time.Now().UTC()
	amzDate := now.Format("20060102T150405Z")
	dateStamp := now.Format("20060102")
	host := req.URL.Host

	req.Header.Set("Host", host)
	req.Header.Set("X-Amz-Content-Sha256", payloadHash)
	req.Header.Set("X-Amz-Date", amzDate)

	canonicalHeaders := fmt.Sprintf("host:%s\nx-amz-content-sha256:%s\nx-amz-date:%s\n", host, payloadHash, amzDate)
	signedHeaders := "host;x-amz-content-sha256;x-amz-date"
	canonicalRequest := strings.Join([]string{
		method,
		escapedPath,
		"",
		canonicalHeaders,
		signedHeaders,
		payloadHash,
	}, "\n")

	credentialScope := fmt.Sprintf("%s/%s/s3/aws4_request", dateStamp, c.cfg.Region)
	stringToSign := strings.Join([]string{
		"AWS4-HMAC-SHA256",
		amzDate,
		credentialScope,
		sha256Hex([]byte(canonicalRequest)),
	}, "\n")

	kDate := hmacSHA256([]byte("AWS4"+c.cfg.SecretKey), dateStamp)
	kRegion := hmacSHA256(kDate, c.cfg.Region)
	kService := hmacSHA256(kRegion, "s3")
	kSigning := hmacSHA256(kService, "aws4_request")
	signature := hex.EncodeToString(hmacSHA256(kSigning, stringToSign))

	authHeader := fmt.Sprintf("AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s",
		c.cfg.AccessKey, credentialScope, signedHeaders, signature)
	req.Header.Set("Authorization", authHeader)
	return req, nil
}

func sha256Hex(b []byte) string {
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:])
}

func hmacSHA256(key []byte, msg string) []byte {
	h := hmac.New(sha256.New, key)
	h.Write([]byte(msg))
	return h.Sum(nil)
}
