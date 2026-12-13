package main

import (
	"context"
	"errors"
	"log/slog"
	"mime"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/aiusage"
	"pharmamatch/core/internal/documents"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/tenant"
)

func (h handler) mountWP04Internal(r chi.Router) {
	r.Post("/documents/{documentId}/extraction-result", h.internalDocumentExtractionResult)
	r.Put("/documents/{documentId}/artifacts/{artifactName}", h.internalUploadDocumentArtifact)
	r.Post("/ai/budget/reserve", h.internalAiBudgetReserve)
	r.Post("/ai/usage", h.internalAiUsageRecord)
}

func (h handler) internalDocumentExtractionResult(w http.ResponseWriter, r *http.Request) {
	var in documents.ExtractionResultInput
	if bad := h.decodeInternalPost(r, "documents.extract", &in); bad != nil {
		fail(w, bad)
		return
	}
	docID := chi.URLParam(r, "documentId")
	if len(docID) != 36 || uuid.Validate(docID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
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
	var out documents.ExtractionRecordedView
	var version int64
	var emitted []events.Event
	var bad *tenant.Failure
	err = h.service.Store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		out, version, emitted, bad = documents.RecordExtractionResult(ctx, tx, docID, w.Header().Get("X-Request-Id"), r.Header.Get("traceparent"), in)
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
		slog.Error("record extraction result failed", "document_id", docID, "err", err)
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

func (h handler) internalUploadDocumentArtifact(w http.ResponseWriter, r *http.Request) {
	if !h.auth.WorkloadScope(r.Header.Get("Authorization"), "documents.extract") {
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
	docID := chi.URLParam(r, "documentId")
	artifactName := chi.URLParam(r, "artifactName")
	jobID := r.URL.Query().Get("jobId")
	workerID := strings.TrimSpace(r.URL.Query().Get("workerId"))
	kind := strings.TrimSpace(r.URL.Query().Get("kind"))
	fenceToken, err := strconv.ParseInt(r.URL.Query().Get("fenceToken"), 10, 64)
	if len(docID) != 36 || uuid.Validate(docID) != nil || len(jobID) != 36 || uuid.Validate(jobID) != nil || workerID == "" || len(workerID) > 160 || err != nil || fenceToken < 1 {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	rc := http.NewResponseController(w)
	_ = rc.SetReadDeadline(time.Now().Add(60 * time.Second))
	_ = rc.SetWriteDeadline(time.Now().Add(60 * time.Second))
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	out, version, bad := documents.UploadArtifact(ctx, h.service.Store, h.service.Storage, docID, jobID, workerID, artifactName, kind, fenceToken, r.Body)
	if bad != nil {
		fail(w, bad)
		return
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalAiBudgetReserve(w http.ResponseWriter, r *http.Request) {
	var in aiusage.ReserveInput
	if bad := h.decodeInternalPost(r, "ai.usage", &in); bad != nil {
		fail(w, bad)
		return
	}
	if len(in.TenantID) != 36 || uuid.Validate(in.TenantID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	var out aiusage.ReservationView
	var version int64
	var bad *tenant.Failure
	err := h.service.Store.InSystemTenant(ctx, in.TenantID, func(tx *db.TenantTx) error {
		out, version, bad = aiusage.Reserve(ctx, tx, in)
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
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	writeEnvelope(w, http.StatusOK, out, version)
}

func (h handler) internalAiUsageRecord(w http.ResponseWriter, r *http.Request) {
	var in aiusage.RecordInput
	if bad := h.decodeInternalPost(r, "ai.usage", &in); bad != nil {
		fail(w, bad)
		return
	}
	if len(in.TenantID) != 36 || uuid.Validate(in.TenantID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	var out aiusage.UsageEventView
	var version int64
	var bad *tenant.Failure
	err := h.service.Store.InSystemTenant(ctx, in.TenantID, func(tx *db.TenantTx) error {
		out, version, bad = aiusage.Record(ctx, tx, in)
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
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	writeEnvelope(w, http.StatusOK, out, version)
}
