package main

import (
	"context"
	"errors"
	"net/http"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/tenant"
)

func (h handler) internalResolveMatchCandidates(w http.ResponseWriter, r *http.Request) {
	var in matching.MatchCandidateLookupInput
	if bad := h.decodeInternalPost(r, "documents.match", &in); bad != nil {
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
	var out matching.MatchCandidateLookup
	if err == nil {
		err = h.service.Store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
			out, err = matching.ResolveMatchCandidates(ctx, tx, jobID, in)
			return err
		})
	}
	var bad *tenant.Failure
	switch {
	case errors.As(err, &bad):
		fail(w, bad)
	case errors.Is(err, pgx.ErrNoRows):
		fail(w, tenant.Problem("NOT_FOUND", 404))
	case err != nil:
		fail(w, tenant.Problem("UNAVAILABLE", 503))
	default:
		writeEnvelope(w, http.StatusOK, out, 1)
	}
}
