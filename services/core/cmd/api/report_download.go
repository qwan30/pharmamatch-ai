package main

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"
	"strconv"
	"time"

	"github.com/go-chi/chi/v5"

	"pharmamatch/core/internal/reporting"
	"pharmamatch/core/internal/tenant"
)

func (h handler) downloadReportContent(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
	defer cancel()
	subject, err := h.auth.User(ctx, r.Header.Get("Authorization"))
	if err != nil {
		fail(w, tenant.Problem("UNAUTHORIZED", http.StatusUnauthorized))
		return
	}
	actor, err := h.service.Store.Identity(ctx, h.issuer, subject)
	if err != nil {
		fail(w, tenant.Problem("UNAUTHORIZED", http.StatusUnauthorized))
		return
	}
	_ = http.NewResponseController(w).SetWriteDeadline(time.Now().Add(30 * time.Second))
	content, contentType, filename, bad := reporting.DownloadExport(
		ctx, h.service.Store, h.service.Storage, h.service.Signer, actor,
		r.Header.Get("X-Organization-Id"), chi.URLParam(r, "token"),
	)
	if bad != nil {
		fail(w, bad)
		return
	}
	w.Header().Set("Content-Length", strconv.Itoa(len(content)))
	w.Header().Set("Content-Type", contentType)
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, filename))
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.WriteHeader(http.StatusOK)
	if n, err := w.Write(content); err != nil || n != len(content) {
		slog.Warn("report response interrupted", "request_id", w.Header().Get("X-Request-Id"), "bytes", n)
	}
}
