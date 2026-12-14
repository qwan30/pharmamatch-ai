package main

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"strconv"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/tenant"
)

func (h handler) mountWP05Internal(r chi.Router) {
	r.Post("/documents/{documentId}/match-result", h.internalDocumentMatchResult)
	r.Post("/jobs/{jobId}/match-candidates", h.internalResolveMatchCandidates)
	r.Get("/catalog/index-snapshot", h.internalCatalogIndexSnapshot)
	r.Post("/catalog/index/generations/{generationId}/promote", h.internalPromoteCatalogIndexGeneration)
}

func (h handler) internalDocumentMatchResult(w http.ResponseWriter, r *http.Request) {
	var in matching.DocumentMatchResultInput
	if bad := h.decodeInternalPost(r, "documents.match", &in); bad != nil {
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
	var out matching.DocumentMatchRecordedView
	var version int64
	var emitted []events.Event
	var bad *tenant.Failure
	err = h.service.Store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		out, version, emitted, bad = matching.RecordMatchResult(ctx, tx, docID, w.Header().Get("X-Request-Id"), r.Header.Get("traceparent"), in)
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
		slog.Error("record match result failed", "document_id", docID, "err", err)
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

func (h handler) internalCatalogIndexSnapshot(w http.ResponseWriter, r *http.Request) {
	authHdr := r.Header.Get("Authorization")
	if !h.auth.WorkloadScope(authHdr, "catalog.index") && !h.auth.WorkloadScope(authHdr, "documents.match") {
		fail(w, tenant.Problem("UNAUTHORIZED", 401))
		return
	}
	tenantID := r.URL.Query().Get("tenantId")
	if len(tenantID) != 36 || uuid.Validate(tenantID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	limit := int32(100)
	if rawLimit := r.URL.Query().Get("limit"); rawLimit != "" {
		n, err := strconv.Atoi(rawLimit)
		if err != nil || n < 1 || n > 200 {
			fail(w, tenant.Problem("INVALID", 422))
			return
		}
		limit = int32(n)
	}
	afterID := r.URL.Query().Get("cursor")
	if afterID != "" && (len(afterID) != 36 || uuid.Validate(afterID) != nil) {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
	defer cancel()
	var out matching.CatalogIndexSnapshotView
	err := h.service.Store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		var e error
		out, e = matching.GetCatalogIndexSnapshot(ctx, tx, limit, afterID)
		return e
	})
	if err != nil {
		fail(w, tenant.Problem("UNAVAILABLE", 503))
		return
	}
	writeEnvelope(w, http.StatusOK, out, 1)
}

func (h handler) internalPromoteCatalogIndexGeneration(w http.ResponseWriter, r *http.Request) {
	var in matching.IndexGenerationPromoteInput
	if bad := h.decodeInternalPost(r, "catalog.index", &in); bad != nil {
		fail(w, bad)
		return
	}
	genID := chi.URLParam(r, "generationId")
	if len(genID) != 36 || uuid.Validate(genID) != nil || len(in.TenantID) != 36 || uuid.Validate(in.TenantID) != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 15*time.Second)
	defer cancel()
	var out matching.IndexGenerationPromotedView
	var version int64
	var emitted []events.Event
	var bad *tenant.Failure
	err := h.service.Store.InSystemTenant(ctx, in.TenantID, func(tx *db.TenantTx) error {
		out, version, emitted, bad = matching.PromoteCatalogIndexGeneration(ctx, tx, genID, w.Header().Get("X-Request-Id"), r.Header.Get("traceparent"), in)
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
		slog.Error("promote catalog index generation failed", "generation_id", genID, "err", err)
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
