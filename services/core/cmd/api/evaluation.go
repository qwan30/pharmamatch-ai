package main

import (
	"context"
	"errors"
	"net/http"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"go.opentelemetry.io/otel/trace"

	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/reporting"
	"pharmamatch/core/internal/tenant"
)

func (h handler) recordEvalResult(w http.ResponseWriter, r *http.Request) {
	var in reporting.EvalSubmission
	if bad := h.decodeInternalPost(r, "evaluation.record", &in); bad != nil {
		fail(w, bad)
		return
	}
	if len(in.TenantID) != 36 || uuid.Validate(in.TenantID) != nil || len(in.RunID) != 36 || uuid.Validate(in.RunID) != nil || len(in.Manifest) > 524288 {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	var digest string
	err := h.service.Store.InSystemTenant(ctx, in.TenantID, func(tx *db.TenantTx) error {
		var err error
		digest, err = reporting.RecordEvaluation(ctx, tx, in, w.Header().Get("X-Request-Id"), trace.SpanContextFromContext(ctx).TraceID().String())
		return err
	})
	var bad *tenant.Failure
	switch {
	case errors.As(err, &bad):
		fail(w, bad)
	case errors.Is(err, pgx.ErrNoRows):
		fail(w, tenant.Problem("NOT_FOUND", 404))
	case err != nil:
		fail(w, tenant.Problem("UNAVAILABLE", 503))
	default:
		writeEnvelope(w, 200, map[string]any{"id": in.RunID, "version": 2, "manifestSha256": digest}, 2)
	}
}
