package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"mime"
	"net/http"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/documents"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/reporting"
	"pharmamatch/core/internal/tenant"
)

func (h handler) mountWP03Public(m chi.Router) {
	m.Put("/documents/upload/{token}", h.uploadDocumentContent)
	m.Get("/documents/download/{token}", h.downloadDocumentContent)
	m.Get("/events", h.streamEvents)
}

func (h handler) mountWP03Internal(m chi.Router) {
	m.Route("/internal/v1", func(r chi.Router) {
		r.Post("/eval-results", h.recordEvalResult)
		r.Post("/jobs/{jobId}/claim", h.internalJobClaim)
		r.Post("/jobs/{jobId}/heartbeat", h.internalJobHeartbeat)
		r.Post("/jobs/{jobId}/complete", h.internalJobComplete)
		r.Post("/jobs/{jobId}/fail", h.internalJobFail)
		r.Post("/documents/{documentId}/scan-result", h.internalDocumentScanResult)
		r.Get("/documents/{documentId}/quarantine-content", h.internalDocumentQuarantineContent)
		h.mountWP04Internal(r)
		h.mountWP05Internal(r)
	})
}

func writeEnvelope(w http.ResponseWriter, status int, data any, version int64) {
	if version < 1 {
		version = 1
	}
	body, err := json.Marshal(map[string]any{
		"data": data,
		"meta": map[string]any{
			"request_id": w.Header().Get("X-Request-Id"),
			"version":    version,
		},
	})
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("ETag", `"`+strconv.FormatInt(version, 10)+`"`)
	w.WriteHeader(status)
	_, _ = w.Write(body)
}

func (h handler) uploadDocumentContent(w http.ResponseWriter, r *http.Request) {
	rc := http.NewResponseController(w)
	_ = rc.SetReadDeadline(time.Now().Add(60 * time.Second))
	_ = rc.SetWriteDeadline(time.Now().Add(60 * time.Second))
	token := chi.URLParam(r, "token")
	if len(token) < 16 || len(token) > 2048 {
		fail(w, tenant.Problem("UNAUTHORIZED", 401))
		return
	}
	if ct := r.Header.Get("Content-Type"); ct != "" {
		media, _, err := mime.ParseMediaType(ct)
		if err != nil || media == "application/json" || strings.HasPrefix(media, "multipart/") {
			fail(w, tenant.Problem("MEDIA", 415))
			return
		}
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	receipt, version, bad := documents.UploadContent(ctx, h.service.Store, h.service.Storage, h.service.Signer, token, r.Body)
	if bad != nil {
		fail(w, bad)
		return
	}
	writeEnvelope(w, http.StatusOK, receipt, version)
}

func (h handler) downloadDocumentContent(w http.ResponseWriter, r *http.Request) {
	rc := http.NewResponseController(w)
	_ = rc.SetWriteDeadline(time.Now().Add(60 * time.Second))
	token := chi.URLParam(r, "token")
	if len(token) < 16 || len(token) > 2048 {
		fail(w, tenant.Problem("UNAUTHORIZED", 401))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	stream, contentType, filename, bad := documents.DownloadContent(ctx, h.service.Store, h.service.Storage, h.service.Signer, token)
	if bad != nil {
		fail(w, bad)
		return
	}
	defer func() { _ = stream.Close() }()
	if contentType == "" {
		contentType = "application/octet-stream"
	}
	w.Header().Set("Content-Type", contentType)
	w.Header().Set("Cache-Control", "private, no-store")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, sanitizeHeaderFilename(filename)))
	w.WriteHeader(http.StatusOK)
	_, _ = io.Copy(w, stream)
}

func (h handler) streamEvents(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()
	sub, err := h.auth.User(ctx, r.Header.Get("Authorization"))
	if err != nil {
		fail(w, tenant.Problem("UNAUTHORIZED", 401))
		return
	}
	user, err := h.service.Store.Identity(ctx, h.issuer, sub)
	if errors.Is(err, pgx.ErrNoRows) {
		fail(w, tenant.Problem("FORBIDDEN", 403))
		return
	}
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	tenantID := r.Header.Get("X-Organization-Id")
	if len(tenantID) != 36 || uuid.Validate(tenantID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	allowed := false
	err = h.service.Store.InTenant(ctx, user, tenantID, "internal.member", false,
		func(_ *db.TenantTx) error {
			allowed = true
			return nil
		},
		func(_ *db.TenantTx) error {
			return db.ErrDenied
		},
	)
	if err != nil || !allowed {
		fail(w, tenant.Problem("FORBIDDEN", 403))
		return
	}
	flusher, ok := w.(http.Flusher)
	if !ok {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	rc := http.NewResponseController(w)
	_ = rc.SetWriteDeadline(time.Time{})

	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "private, no-store")
	w.Header().Set("X-Accel-Buffering", "no")
	w.Header().Set("Connection", "keep-alive")
	w.WriteHeader(http.StatusOK)
	_, _ = io.WriteString(w, ": connected\n\n")
	flusher.Flush()

	ch, unsub := h.service.Hub.Subscribe(ctx, tenantID)
	defer unsub()
	ticker := time.NewTicker(20 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if _, err := io.WriteString(w, ": keepalive\n\n"); err != nil {
				return
			}
			flusher.Flush()
		case ev, open := <-ch:
			if !open {
				return
			}
			raw, err := json.Marshal(ev)
			if err != nil {
				continue
			}
			if _, err := fmt.Fprintf(w, "id: %s\nevent: %s\ndata: %s\n\n", ev.ID, ev.Type, raw); err != nil {
				return
			}
			flusher.Flush()
		}
	}
}

func (h handler) decodeInternalPost(r *http.Request, scope string, dst any) *tenant.Failure {
	if !h.auth.WorkloadScope(r.Header.Get("Authorization"), scope) {
		return tenant.Problem("UNAUTHORIZED", 401)
	}
	if !keyPattern.MatchString(r.Header.Get("Idempotency-Key")) {
		return tenant.Problem("IDEMPOTENCY_REQUIRED", 428)
	}
	ct, _, _ := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if ct != "application/json" {
		return tenant.Problem("MEDIA", 415)
	}
	const maxInternalBody = 8 << 20
	buf, err := io.ReadAll(io.LimitReader(r.Body, maxInternalBody+1))
	if err != nil || len(buf) > maxInternalBody {
		return tenant.Problem("TOO_LARGE", 413)
	}
	if !utf8.Valid(buf) || !json.Valid(buf) {
		return tenant.Problem("MALFORMED", 400)
	}
	dec := json.NewDecoder(bytes.NewReader(buf))
	dec.DisallowUnknownFields()
	if err := dec.Decode(dst); err != nil {
		return tenant.Problem("INVALID", 422)
	}
	return nil
}

func (h handler) inWorkerJob(ctx context.Context, tenantID, jobID string, fn func(*db.TenantTx) error) error {
	return h.service.Store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		job, err := tx.Queries().GetJob(ctx, jobID)
		if err != nil {
			return err
		}
		if job.Stage == reporting.ExportStage {
			return tenant.Problem("FORBIDDEN", http.StatusForbidden)
		}
		return fn(tx)
	})
}

func (h handler) internalJobClaim(w http.ResponseWriter, r *http.Request) {
	var in jobs.ClaimInput
	if bad := h.decodeInternalPost(r, "jobs.worker", &in); bad != nil {
		fail(w, bad)
		return
	}
	jobID := chi.URLParam(r, "jobId")
	if len(jobID) != 36 || uuid.Validate(jobID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	tenantID, err := h.service.Store.JobTenant(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			fail(w, tenant.Problem("NOT_FOUND", 404))
			return
		}
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	var out jobs.ClaimResult
	var version int64
	var bad *tenant.Failure
	err = h.inWorkerJob(ctx, tenantID, jobID, func(tx *db.TenantTx) error {
		out, version, bad = jobs.Claim(ctx, tx, jobID, in)
		if bad != nil {
			return bad
		}
		return nil
	})
	if errors.As(err, &bad) {
		fail(w, bad)
		return
	}
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalJobHeartbeat(w http.ResponseWriter, r *http.Request) {
	var in jobs.HeartbeatInput
	if bad := h.decodeInternalPost(r, "jobs.worker", &in); bad != nil {
		fail(w, bad)
		return
	}
	jobID := chi.URLParam(r, "jobId")
	if len(jobID) != 36 || uuid.Validate(jobID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	tenantID, err := h.service.Store.JobTenant(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			fail(w, tenant.Problem("NOT_FOUND", 404))
			return
		}
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	var out jobs.LeaseView
	var version int64
	var bad *tenant.Failure
	err = h.inWorkerJob(ctx, tenantID, jobID, func(tx *db.TenantTx) error {
		out, version, bad = jobs.Heartbeat(ctx, tx, jobID, in)
		if bad != nil {
			return bad
		}
		return nil
	})
	if errors.As(err, &bad) {
		fail(w, bad)
		return
	}
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalJobComplete(w http.ResponseWriter, r *http.Request) {
	var in jobs.CompleteInput
	if bad := h.decodeInternalPost(r, "jobs.worker", &in); bad != nil {
		fail(w, bad)
		return
	}
	jobID := chi.URLParam(r, "jobId")
	if len(jobID) != 36 || uuid.Validate(jobID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	tenantID, err := h.service.Store.JobTenant(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			fail(w, tenant.Problem("NOT_FOUND", 404))
			return
		}
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	var out jobs.CompletionView
	var version int64
	var bad *tenant.Failure
	err = h.inWorkerJob(ctx, tenantID, jobID, func(tx *db.TenantTx) error {
		out, version, bad = jobs.Complete(ctx, tx, jobID, in, w.Header().Get("X-Request-Id"))
		if bad != nil {
			return bad
		}
		return nil
	})
	if errors.As(err, &bad) {
		fail(w, bad)
		return
	}
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalJobFail(w http.ResponseWriter, r *http.Request) {
	var in jobs.FailInput
	if bad := h.decodeInternalPost(r, "jobs.worker", &in); bad != nil {
		fail(w, bad)
		return
	}
	jobID := chi.URLParam(r, "jobId")
	if len(jobID) != 36 || uuid.Validate(jobID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	tenantID, err := h.service.Store.JobTenant(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			fail(w, tenant.Problem("NOT_FOUND", 404))
			return
		}
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	var out jobs.FailureRecordedView
	var version int64
	var sseEv *events.Event
	var bad *tenant.Failure
	err = h.inWorkerJob(ctx, tenantID, jobID, func(tx *db.TenantTx) error {
		out, version, sseEv, bad = jobs.Fail(ctx, tx, jobID, in, w.Header().Get("X-Request-Id"))
		if bad != nil {
			return bad
		}
		return nil
	})
	if errors.As(err, &bad) {
		fail(w, bad)
		return
	}
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	if sseEv != nil && h.service.Hub != nil {
		h.service.Hub.Publish(ctx, *sseEv)
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalDocumentScanResult(w http.ResponseWriter, r *http.Request) {
	var in documents.ScanResultInput
	if bad := h.decodeInternalPost(r, "documents.scan", &in); bad != nil {
		fail(w, bad)
		return
	}
	docID := chi.URLParam(r, "documentId")
	if len(docID) != 36 || uuid.Validate(docID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 15*time.Second)
	defer cancel()
	tenantID, err := h.service.Store.DocumentTenant(ctx, docID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			fail(w, tenant.Problem("NOT_FOUND", 404))
			return
		}
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	var out documents.ScanRecordedView
	var version int64
	var emitted []events.Event
	var bad *tenant.Failure
	err = h.service.Store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		out, version, emitted, bad = documents.RecordScanResult(ctx, tx, docID, w.Header().Get("X-Request-Id"), r.Header.Get("traceparent"), in)
		if bad != nil {
			return bad
		}
		return nil
	})
	if bad != nil {
		fail(w, bad)
		return
	}
	if err != nil {
		slog.Error("record scan result failed", "document_id", docID, "err", err)
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	if h.service.Hub != nil {
		for _, ev := range emitted {
			h.service.Hub.Publish(ctx, ev)
		}
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalDocumentQuarantineContent(w http.ResponseWriter, r *http.Request) {
	authHdr := r.Header.Get("Authorization")
	if !h.auth.WorkloadScope(authHdr, "documents.scan") && !h.auth.WorkloadScope(authHdr, "documents.extract") {
		fail(w, tenant.Problem("UNAUTHORIZED", 401))
		return
	}
	docID := chi.URLParam(r, "documentId")
	jobID := r.URL.Query().Get("jobId")
	workerID := strings.TrimSpace(r.URL.Query().Get("workerId"))
	fenceToken, err := strconv.ParseInt(r.URL.Query().Get("fenceToken"), 10, 64)
	if len(docID) != 36 || uuid.Validate(docID) != nil || len(jobID) != 36 || uuid.Validate(jobID) != nil || workerID == "" || len(workerID) > 160 || err != nil || fenceToken < 1 {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	rc := http.NewResponseController(w)
	_ = rc.SetWriteDeadline(time.Now().Add(60 * time.Second))
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	stream, meta, bad := documents.OpenQuarantineContent(ctx, h.service.Store, h.service.Storage, docID, jobID, workerID, fenceToken)
	if bad != nil {
		fail(w, bad)
		return
	}
	defer func() { _ = stream.Close() }()
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Cache-Control", "private, no-store")
	w.Header().Set("X-Document-Sha256", meta.SHA256)
	w.Header().Set("X-Document-Filename", sanitizeHeaderFilename(meta.Filename))
	w.Header().Set("X-Document-Declared-Mime", meta.DeclaredMime)
	w.WriteHeader(http.StatusOK)
	_, _ = io.Copy(w, stream)
}

func sanitizeHeaderFilename(name string) string {
	cleaned := strings.Map(func(r rune) rune {
		if r < 32 || r == 127 || r == '"' || r == '\\' || r == '/' {
			return '_'
		}
		return r
	}, name)
	if cleaned == "" {
		return "document.bin"
	}
	return cleaned
}
