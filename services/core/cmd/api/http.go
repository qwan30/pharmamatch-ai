package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/trace"
	"io"
	"log/slog"
	"mime"
	"net/http"
	"pharmamatch/core/internal/auth"
	"pharmamatch/core/internal/platform/cache"
	"pharmamatch/core/internal/tenant"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

type handler struct {
	service *tenant.Service
	issuer  string
	auth    *auth.Auth
	limits  *cache.Limits
}

var requestID = regexp.MustCompile("^[A-Za-z0-9._-]{1,80}$")
var keyPattern = regexp.MustCompile("^[A-Za-z0-9._:-]{1,128}$")
var precondition = regexp.MustCompile(`^"[1-9][0-9]{0,18}"$`)

func (h handler) routes() http.Handler {
	m := chi.NewRouter()
	m.Use(func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			id := r.Header.Get("X-Request-Id")
			if !requestID.MatchString(id) {
				id = uuid.NewString()
			}
			w.Header().Set("Cache-Control", "private, no-store")
			w.Header().Set("X-Request-Id", id)
			w.Header().Set("X-Content-Type-Options", "nosniff")
			otel.GetTextMapPropagator().Inject(r.Context(), propagation.HeaderCarrier(w.Header()))
			if current := w.Header().Get("traceparent"); current != "" {
				r.Header.Set("traceparent", current)
			}
			next.ServeHTTP(w, r)
		})
	})
	m.NotFound(func(w http.ResponseWriter, r *http.Request) { fail(w, tenant.Problem("NOT_FOUND", 404)) })
	m.MethodNotAllowed(func(w http.ResponseWriter, r *http.Request) { fail(w, tenant.Problem("METHOD", 405)) })
	for _, root := range []string{"", "/api/v1"} {
		m.Get(root+"/health/live", h.endpoint("live"))
		m.Get(root+"/health/ready", h.endpoint("ready"))
	}
	m.Get("/internal/v1/health/ready", h.endpoint("internal"))
	h.mountWP03Internal(m)
	m.Post("/internal/v1/copilot/tools/{toolName}", h.copilotTool)
	m.Route("/api/v1", func(m chi.Router) {
		for _, route := range tenant.MasterRoutes {
			if route.Operation == "streamCopilotTurnEvents" {
				m.Get(route.Path, h.copilotEvents)
				continue
			}
			m.MethodFunc(route.Method, route.Path, h.endpoint(route.Operation))
		}
		h.mountWP03Public(m)
		m.Get("/reports/download/{token}", h.downloadReportContent)
		m.Get("/me", h.endpoint("getProfile"))
		m.Get("/organizations", h.endpoint("listOrganizations"))
		m.Post("/organizations/{id}/select", h.endpoint("selectOrganization"))
		m.Post("/organizations", h.endpoint("createOrganization"))
		m.Get("/organization/settings", h.endpoint("getSettings"))
		m.Patch("/organization/settings", h.endpoint("editSettings"))
		m.Get("/members", h.endpoint("listMembers"))
		m.Post("/members", h.endpoint("addMember"))
		m.Patch("/members/{id}", h.endpoint("editMember"))
		m.Get("/warehouses", h.endpoint("listWarehouses"))
		m.Post("/warehouses", h.endpoint("createWarehouse"))
		m.Patch("/warehouses/{id}", h.endpoint("editWarehouse"))
		m.Get("/approval-policies", h.endpoint("listPolicies"))
		m.Post("/approval-policies", h.endpoint("createPolicy"))
		m.Post("/approval-policies/{id}/activate", h.endpoint("activatePolicy"))
		m.Get("/audit-events", h.endpoint("listAudit"))
	})
	return m
}
func fail(w http.ResponseWriter, f *tenant.Failure) {
	if f.Status == 429 {
		w.Header().Set("Retry-After", "1")
	}
	w.Header().Set("Content-Type", "application/problem+json")
	problem := map[string]any{"status": f.Status, "type": "urn:pharmamatch:error:" + strings.ToLower(strings.ReplaceAll(f.Code, "_", "-")), "title": http.StatusText(f.Status), "code": f.Code, "request_id": w.Header().Get("X-Request-Id")}
	if f.Current > 0 {
		problem["current_version"] = f.Current
	}
	w.WriteHeader(f.Status)
	if err := json.NewEncoder(w).Encode(problem); err != nil {
		slog.Warn("problem response interrupted")
	}
}
func (h handler) endpoint(op string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		timeout := 8 * time.Second
		switch op {
		case "finalizeImport", "commitImport":
			timeout = 55 * time.Second
		case "finalizeDocument":
			timeout = 30 * time.Second
		}
		ctx, cancel := context.WithTimeout(r.Context(), timeout)
		defer cancel()
		span := trace.SpanFromContext(ctx)
		span.SetName(op)
		req := tenant.Request{Operation: op, RequestID: w.Header().Get("X-Request-Id"), TraceID: span.SpanContext().TraceID().String(), Traceparent: r.Header.Get("traceparent"), Limit: 25}
		start := time.Now()
		result, bad := h.process(ctx, r, &req)
		status := result.Status
		if bad != nil {
			status = bad.Status
		}
		slog.Info("request", "operation", op, "request_id", req.RequestID, "trace_id", req.TraceID, "status", status, "elapsed_ms", time.Since(start).Milliseconds())
		if bad != nil {
			fail(w, bad)
			return
		}
		data := result.Replay
		if data == nil {
			var err error
			data, err = json.Marshal(result)
			if err != nil {
				fail(w, tenant.Problem("UNAVAILABLE", 503))
				return
			}
		}
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("ETag", `"`+strconv.FormatInt(result.Meta.Version, 10)+`"`)
		w.Header().Set("X-Request-Id", result.Meta.RequestID)
		w.WriteHeader(status)
		if _, e := w.Write(data); e != nil {
			slog.Warn("response interrupted", "operation", op)
		}
	}
}
func (h handler) process(ctx context.Context, r *http.Request, req *tenant.Request) (tenant.Result, *tenant.Failure) {
	var empty tenant.Result
	token := r.Header.Get("Authorization")
	op := req.Operation
	if op == "ready" || op == "live" || op == "internal" {
		if op == "internal" && !h.auth.Workload(token) {
			return empty, tenant.Problem("UNAUTHORIZED", 401)
		}
		if op != "live" && (!h.service.Store.Ready(ctx) || !h.limits.Ready(ctx)) {
			return empty, tenant.Problem("UNAVAILABLE", 503)
		}
		return tenant.NewResult(*req, map[string]string{"status": "ok"}, 1), nil
	}
	sub, e := h.auth.User(ctx, token)
	if e != nil {
		return empty, tenant.Problem("UNAUTHORIZED", 401)
	}
	allowed, e := h.limits.Allow(ctx, sub)
	if e != nil {
		return empty, tenant.Problem("UNAVAILABLE", 503)
	}
	if !allowed {
		return empty, tenant.Problem("RATE_LIMIT", 429)
	}
	req.User, e = h.service.Store.Identity(ctx, h.issuer, sub)
	if errors.Is(e, pgx.ErrNoRows) {
		return empty, tenant.Problem("FORBIDDEN", 403)
	}
	if e != nil {
		return empty, tenant.Problem("UNAVAILABLE", 503)
	}
	req.Tenant = r.Header.Get("X-Organization-Id")
	req.ID = chi.URLParam(r, "id")
	invalid := tenant.Problem("INVALID", 422)
	route, _ := tenant.Master(op)
	req.MappingID = chi.URLParam(r, "mappingId")
	if v := chi.URLParam(r, "revision"); v != "" {
		req.Revision, e = strconv.ParseInt(v, 10, 64)
		if e != nil || req.Revision < 1 {
			return empty, invalid
		}
	}
	req.Filters = make(map[string][]string)
	filterNames := route.Filters
	if op == "listAudit" {
		filterNames = "q action"
	}
	for _, id := range []string{req.Tenant, req.ID, req.MappingID} {
		if id != "" && (len(id) != 36 || uuid.Validate(id) != nil) {
			return empty, invalid
		}
	}
	for key, values := range r.URL.Query() {
		if len(values) != 1 || (!strings.HasPrefix(op, "list") && (op != "getAiTrace" || key != "kind" && key != "id")) {
			return empty, invalid
		}
		switch key {
		case "limit":
			limit, err := strconv.Atoi(values[0])
			if err != nil || limit < 1 || limit > 100 {
				return empty, invalid
			}
			req.Limit = int32(limit)
		case "cursor":
			req.Cursor = values[0]
			if len(req.Cursor) > 512 {
				return empty, invalid
			}
		default:
			if key == "" || strings.ContainsAny(key, " \t\r\n") || !strings.Contains(" "+filterNames+" ", " "+key+" ") || utf8.RuneCountInString(values[0]) > 160 || !utf8.ValidString(values[0]) || strings.ContainsRune(values[0], 0) {
				return empty, invalid
			}
			if strings.HasSuffix(key, "Id") && uuid.Validate(values[0]) != nil {
				return empty, invalid
			}
			req.Filters[key] = values
		}
	}
	if op == "listSearch" && strings.TrimSpace(req.Filters.Get("q")) == "" {
		return empty, invalid
	}
	if r.Method != "GET" {
		req.Key = r.Header.Get("Idempotency-Key")
		if !keyPattern.MatchString(req.Key) {
			return empty, tenant.Problem("IDEMPOTENCY_REQUIRED", 428)
		}
		if r.Method == "PATCH" || op == "activatePolicy" || route.Conditional {
			version := r.Header.Get("If-Match")
			if version == "" {
				return empty, tenant.Problem("PRECONDITION", 428)
			}
			if !precondition.MatchString(version) {
				return empty, invalid
			}
			req.Version, e = strconv.ParseInt(version[1:len(version)-1], 10, 64)
			if e != nil {
				return empty, invalid
			}
		}
		content, _, _ := mime.ParseMediaType(r.Header.Get("Content-Type"))
		if content != "application/json" {
			return empty, tenant.Problem("MEDIA", 415)
		}
		size := 65536
		if op == "createImport" || op == "submitPortalDelivery" {
			size = 3 << 20
		}
		buf, err := io.ReadAll(io.LimitReader(r.Body, int64(size)+1))
		if err != nil || len(buf) > size {
			return empty, tenant.Problem("TOO_LARGE", 413)
		}
		if !utf8.Valid(buf) || !json.Valid(buf) {
			return empty, tenant.Problem("MALFORMED", 400)
		}
		dec := json.NewDecoder(bytes.NewReader(buf))
		dec.UseNumber()
		start, err := dec.Token()
		if err != nil || start != json.Delim('{') {
			return empty, invalid
		}
		obj := map[string]any{}
		for dec.More() {
			field, err := dec.Token()
			name, ok := field.(string)
			if err != nil || !ok {
				return empty, invalid
			}
			if _, exists := obj[name]; exists {
				return empty, invalid
			}
			var v any
			if dec.Decode(&v) != nil {
				return empty, invalid
			}
			obj[name] = v
		}
		req.Body, err = json.Marshal(obj)
		if err != nil {
			return empty, invalid
		}
	}
	return h.service.Execute(ctx, *req)
}
