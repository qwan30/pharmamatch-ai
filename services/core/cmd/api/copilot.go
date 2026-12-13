package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"mime"
	"net/http"
	"strconv"
	"time"

	"github.com/go-chi/chi/v5"
	"go.opentelemetry.io/otel/trace"

	"pharmamatch/core/internal/copilot"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/tenant"
)

func (h handler) copilotTool(w http.ResponseWriter, r *http.Request) {
	grant, err := copilot.VerifyGrant(h.service.CursorKey, r.Header.Get("Authorization"), time.Now())
	if err != nil {
		fail(w, tenant.Problem("UNAUTHORIZED", 401))
		return
	}
	key := r.Header.Get("Idempotency-Key")
	if !keyPattern.MatchString(key) {
		fail(w, tenant.Problem("IDEMPOTENCY_REQUIRED", 428))
		return
	}
	mediaType, _, _ := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if mediaType != "application/json" {
		fail(w, tenant.Problem("MEDIA", 415))
		return
	}
	wire, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 32*1024))
	if err != nil {
		fail(w, tenant.Problem("TOO_LARGE", 413))
		return
	}
	var input copilot.ToolRequest
	if err := command.Decode(wire, &input); err != nil {
		fail(w, tenant.Problem("INVALID", 422))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
	defer cancel()
	requestID := w.Header().Get("X-Request-Id")
	traceID := trace.SpanFromContext(ctx).SpanContext().TraceID().String()
	reply, bad := h.service.RunCopilotTool(ctx, grant, chi.URLParam(r, "toolName"), key, requestID, traceID, input)
	if bad != nil {
		fail(w, bad)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("ETag", `"1"`)
	if err := json.NewEncoder(w).Encode(tenant.NewResult(tenant.Request{RequestID: requestID}, reply, 1)); err != nil {
		slog.Warn("copilot tool response interrupted", "request_id", requestID)
	}
}

func (h handler) copilotEvents(w http.ResponseWriter, r *http.Request) {
	last := 0
	if raw := r.Header.Get("Last-Event-ID"); raw != "" {
		id, err := strconv.Atoi(raw)
		if err != nil || id < 0 || id > 40 {
			fail(w, tenant.Problem("INVALID", 422))
			return
		}
		last = id
	}
	ctx, cancel := context.WithTimeout(r.Context(), 12*time.Second)
	defer cancel()
	req := tenant.Request{Operation: "streamCopilotTurnEvents", RequestID: w.Header().Get("X-Request-Id")}
	result, bad := h.process(ctx, r, &req)
	if bad != nil {
		fail(w, bad)
		return
	}
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("X-Accel-Buffering", "no")
	stream := http.NewResponseController(w)
	ticker := time.NewTicker(500 * time.Millisecond)
	defer ticker.Stop()
	if _, err := io.WriteString(w, "retry: 1500\n\n"); err != nil || stream.Flush() != nil {
		return
	}
	for {
		next, done, err := writeCopilotEvents(w, result.Data, last)
		if err != nil || stream.Flush() != nil || done {
			return
		}
		last = next
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
		result, bad = h.service.Execute(ctx, req)
		if bad != nil {
			return
		}
	}
}

func writeCopilotEvents(writer io.Writer, result any, last int) (int, bool, error) {
	var turn copilot.Turn
	raw, err := json.Marshal(result)
	if err != nil {
		return last, false, err
	}
	if err := json.Unmarshal(raw, &turn); err != nil {
		return last, false, err
	}
	var events []json.RawMessage
	if err := json.Unmarshal(turn.Events, &events); err != nil {
		return last, false, err
	}
	for i, event := range events {
		id := i + 1
		if id <= last {
			continue
		}
		if _, err := fmt.Fprintf(writer, "id: %d\ndata: %s\n\n", id, event); err != nil {
			return last, false, err
		}
		last = id
	}
	return last, turn.State != "RUNNING", nil
}
