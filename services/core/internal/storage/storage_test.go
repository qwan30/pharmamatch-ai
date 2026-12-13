package storage

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestCapabilityTokenRoundTripAndTamperRejection(t *testing.T) {
	signer := NewSigner([]byte("0123456789abcdef0123456789abcdef"))
	now := time.Date(2026, 12, 13, 12, 0, 0, 0, time.UTC)
	claim := Capability{
		Op:          OpUpload,
		TenantID:    "11111111-1111-4111-8111-111111111111",
		DocumentID:  "22222222-2222-4222-8222-222222222222",
		ObjectKey:   "tenants/11111111-1111-4111-8111-111111111111/quarantine/22222222-2222-4222-8222-222222222222/orig",
		ContentType: "application/pdf",
		MaxBytes:    1024,
		ExpiresAt:   now.Add(5 * time.Minute),
	}
	tok, err := signer.Sign(claim)
	if err != nil {
		t.Fatalf("sign failed: %v", err)
	}
	got, err := signer.Verify(tok, OpUpload, now.Add(time.Minute))
	if err != nil {
		t.Fatalf("verify failed: %v", err)
	}
	if got.TenantID != claim.TenantID || got.DocumentID != claim.DocumentID || got.ObjectKey != claim.ObjectKey || got.MaxBytes != claim.MaxBytes {
		t.Fatalf("claim mismatch: got %+v want %+v", got, claim)
	}
	if _, err := signer.Verify(tok, OpDownload, now.Add(time.Minute)); err == nil {
		t.Fatalf("expected wrong op to fail")
	}
	if _, err := signer.Verify(tok, OpUpload, now.Add(6*time.Minute)); err == nil {
		t.Fatalf("expected expired token to fail")
	}
	tampered := tok[:len(tok)-2] + "aa"
	if tampered == tok {
		tampered = tok[:len(tok)-2] + "bb"
	}
	if _, err := signer.Verify(tampered, OpUpload, now.Add(time.Minute)); err == nil {
		t.Fatalf("expected tampered token to fail")
	}
	badPath := claim
	badPath.ObjectKey = "tenants/../escape"
	if _, err := signer.Sign(badPath); err == nil {
		t.Fatalf("expected path traversal object key to fail")
	}
}

func TestS3ClientPutHeadGetAndLimit(t *testing.T) {
	var mu sync.Mutex
	objects := map[string][]byte{}
	authSeen := ""
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		authSeen = r.Header.Get("Authorization")
		switch r.Method {
		case http.MethodPut:
			body, err := io.ReadAll(r.Body)
			if err != nil {
				w.WriteHeader(http.StatusInternalServerError)
				return
			}
			objects[r.URL.Path] = body
			w.Header().Set("ETag", `"abc"`)
			w.WriteHeader(http.StatusOK)
		case http.MethodHead:
			b, ok := objects[r.URL.Path]
			if !ok {
				w.WriteHeader(http.StatusNotFound)
				return
			}
			w.Header().Set("Content-Length", "11")
			w.Header().Set("Content-Type", "application/octet-stream")
			w.WriteHeader(http.StatusOK)
			_ = b
		case http.MethodGet:
			b, ok := objects[r.URL.Path]
			if !ok {
				w.WriteHeader(http.StatusNotFound)
				return
			}
			w.Header().Set("Content-Type", "application/octet-stream")
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write(b)
		default:
			w.WriteHeader(http.StatusMethodNotAllowed)
		}
	}))
	defer srv.Close()

	client := NewClient(Config{
		Endpoint:  srv.URL,
		AccessKey: "pm-local",
		SecretKey: "secret-key",
		Bucket:    "pharmamatch",
		Region:    "us-east-1",
	})
	payload := []byte("hello-minio")
	wantSum := sha256.Sum256(payload)
	key := "tenants/11111111-1111-4111-8111-111111111111/quarantine/doc1/orig"
	res, err := client.PutObject(context.Background(), key, "application/pdf", bytes.NewReader(payload), int64(len(payload)))
	if err != nil {
		t.Fatalf("PutObject failed: %v", err)
	}
	if res.SizeBytes != int64(len(payload)) || res.SHA256 != hex.EncodeToString(wantSum[:]) {
		t.Fatalf("unexpected put result: %+v", res)
	}
	if !strings.HasPrefix(authSeen, "AWS4-HMAC-SHA256 Credential=pm-local/") {
		t.Fatalf("expected SigV4 auth header, got %q", authSeen)
	}
	if _, err := client.PutObject(context.Background(), key, "application/pdf", bytes.NewReader(payload), 5); !errors.Is(err, ErrTooLarge) {
		t.Fatalf("expected ErrTooLarge, got %v", err)
	}
	meta, err := client.HeadObject(context.Background(), key)
	if err != nil || meta.SizeBytes != int64(len(payload)) {
		t.Fatalf("HeadObject failed: %+v err=%v", meta, err)
	}
	rc, _, err := client.GetObject(context.Background(), key)
	if err != nil {
		t.Fatalf("GetObject failed: %v", err)
	}
	defer func() { _ = rc.Close() }()
	got, err := io.ReadAll(rc)
	if err != nil || !bytes.Equal(got, payload) {
		t.Fatalf("GetObject mismatch: %q err=%v", string(got), err)
	}
}
