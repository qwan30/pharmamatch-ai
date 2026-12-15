package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/google/uuid"
	"go.opentelemetry.io/otel/codes"
	"go.opentelemetry.io/otel/propagation"

	"pharmamatch/core/internal/auth"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/cache"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/telemetry"
	"pharmamatch/core/internal/reporting"
	"pharmamatch/core/internal/storage"
)

type exportTask struct{ tenantID, jobID string }

type dispatcher struct {
	exports         chan exportTask
	store           *db.Store
	hub             *events.Hub
	aiURL           string
	workloadSecret  []byte
	owner           string
	http            *http.Client
	graceSeconds    int32
	cooldownSeconds int32
	objects         *storage.Client
}

func main() {
	if len(os.Args) == 2 && os.Args[1] == "health" {
		client := http.Client{Timeout: 2 * time.Second}
		res, err := client.Get("http://127.0.0.1:8183/health/live")
		if err != nil {
			os.Exit(1)
		}
		_ = res.Body.Close()
		if res.StatusCode != http.StatusOK {
			os.Exit(1)
		}
		return
	}
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("dispatcher stopped", "reason", err)
		os.Exit(1)
	}
}

func run() error {
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()

	dsn := strings.TrimSpace(os.Getenv("DATABASE_URL"))
	secret := os.Getenv("PM_WORKLOAD_KEY")
	if dsn == "" || len(secret) < 32 {
		return fmt.Errorf("invalid dispatcher configuration")
	}
	shutdown, err := telemetry.Install(ctx, "core-dispatcher")
	if err != nil {
		return err
	}
	defer shutdown()
	aiURL := strings.TrimRight(envString("AI_INTERNAL_URL", "http://ai:8182"), "/")
	pollMs := envInt("DISPATCHER_POLL_MS", 1000)
	reconcileSec := envInt("DISPATCHER_RECONCILE_SEC", 30)
	graceSec := int32(envInt("DISPATCHER_REDRIVE_GRACE_SEC", 15))
	cooldownSec := int32(envInt("DISPATCHER_REDRIVE_COOLDOWN_SEC", 15))
	var catalogProjection *matching.CatalogProjectionClient
	if address := strings.TrimSpace(os.Getenv("QDRANT_URL")); address != "" {
		catalogProjection, err = matching.NewCatalogProjectionClient(address)
		if err != nil {
			return err
		}
	}

	store, err := db.Open(ctx, dsn)
	if err != nil {
		return fmt.Errorf("database open failed: %w", err)
	}
	defer store.Close()

	var limits *cache.Limits
	var hub *events.Hub
	if cacheAddr := strings.TrimSpace(os.Getenv("CACHE_ADDRESS")); cacheAddr != "" {
		limits, err = cache.New(cacheAddr)
		if err != nil {
			return err
		}
		defer func() { _ = limits.Close() }()
		hub = events.NewHub(limits.Client())
	} else {
		hub = events.NewHub(nil)
	}

	host, _ := os.Hostname()
	if host == "" {
		host = "dispatcher"
	}
	d := &dispatcher{
		store:           store,
		exports:         make(chan exportTask, 1),
		hub:             hub,
		aiURL:           aiURL,
		workloadSecret:  []byte(secret),
		owner:           host + "-" + uuid.NewString()[:8],
		http:            &http.Client{Timeout: 15 * time.Second},
		graceSeconds:    graceSec,
		cooldownSeconds: cooldownSec,
		objects: storage.NewClient(storage.Config{
			Endpoint:  envString("MINIO_ENDPOINT", "http://minio:9000"),
			AccessKey: os.Getenv("MINIO_ACCESS_KEY"), SecretKey: os.Getenv("MINIO_SECRET_KEY"),
			Bucket: envString("MINIO_BUCKET", "pharmamatch"),
		}),
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/health/live", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = io.WriteString(w, `{"status":"ok"}`)
	})
	mux.HandleFunc("/health/ready", func(w http.ResponseWriter, r *http.Request) {
		if !store.Ready(r.Context()) {
			w.WriteHeader(http.StatusServiceUnavailable)
			return
		}
		w.WriteHeader(http.StatusOK)
		_, _ = io.WriteString(w, `{"status":"ok"}`)
	})
	srv := &http.Server{Addr: ":8183", Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	go func() {
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			slog.Error("dispatcher health server failed", "err", err)
		}
	}()
	defer func() {
		wait, stop := context.WithTimeout(context.Background(), 5*time.Second)
		defer stop()
		_ = srv.Shutdown(wait)
	}()

	slog.Info("dispatcher started", "owner", d.owner, "ai_url", d.aiURL, "poll_ms", pollMs, "reconcile_sec", reconcileSec)

	pollTicker := time.NewTicker(time.Duration(pollMs) * time.Millisecond)
	defer pollTicker.Stop()
	reconcileTicker := time.NewTicker(time.Duration(reconcileSec) * time.Second)
	defer reconcileTicker.Stop()

	stopped := make(chan struct{})
	go func() {
		defer close(stopped)
		d.processExports(ctx)
	}()
	defer func() { cancel(); <-stopped }()
	if catalogProjection != nil {
		stopped := make(chan struct{})
		go func() {
			defer close(stopped)
			d.reconcileCatalogProjections(ctx, catalogProjection, time.Duration(reconcileSec)*time.Second)
		}()
		defer func() { cancel(); <-stopped }()
	}
	d.relayAll(ctx)
	d.reconcileAll(ctx)

	for {
		select {
		case <-ctx.Done():
			return nil
		case <-pollTicker.C:
			d.relayAll(ctx)
		case <-reconcileTicker.C:
			d.reconcileAll(ctx)
		}
	}
}

func (d *dispatcher) relayAll(ctx context.Context) {
	tenants, err := d.store.DueTenants(ctx)
	if err != nil {
		slog.Warn("due tenants query failed", "err", err)
		return
	}
	for _, tid := range tenants {
		d.relayTenant(ctx, tid)
	}
}

func (d *dispatcher) relayTenant(ctx context.Context, tenantID string) {
	var claimed []outbox.ClaimedEvent
	err := d.store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		var e error
		claimed, e = outbox.ClaimDue(ctx, tx, d.owner, 30, 25)
		return e
	})
	if err != nil {
		slog.Warn("claim outbox failed", "tenant_id", tenantID, "err", err)
		return
	}
	for _, ev := range claimed {
		if ev.JobID != "" && ev.Queue != "" {
			if err := d.dispatch(ctx, tenantID, ev); err != nil {
				slog.Warn("job dispatch failed", "event_id", ev.EventID, "job_id", ev.JobID, "err", err)
				backoff := min(int32(30), max(int32(2), ev.Row.PublishAttempts*2))
				_ = d.store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
					return outbox.ReleaseForRetry(ctx, tx, ev.Row.ID, d.owner, backoff)
				})
				continue
			}
		}
		if err := d.store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
			return outbox.MarkPublished(ctx, tx, ev.Row.ID, d.owner, ev.JobID)
		}); err != nil {
			slog.Warn("mark outbox published failed", "event_id", ev.EventID, "err", err)
			continue
		}
		d.hub.Publish(ctx, ev.SSE)
	}
}

func (d *dispatcher) dispatch(ctx context.Context, tenantID string, ev outbox.ClaimedEvent) (err error) {
	ctx, span := telemetry.Dispatch(ctx, ev.Traceparent)
	defer func() {
		if err != nil {
			span.SetStatus(codes.Error, "dispatch failed")
		}
		span.End()
	}()
	if ev.Stage == reporting.ExportStage {
		select {
		case d.exports <- exportTask{tenantID, ev.JobID}:
			return nil
		default:
			return fmt.Errorf("report worker busy")
		}
	}
	return d.dispatchToAI(ctx, tenantID, ev)
}

func (d *dispatcher) processExports(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case task := <-d.exports:
			if err := reporting.ProcessExport(ctx, d.store, d.objects, task.tenantID, task.jobID, d.owner); err != nil {
				slog.Warn("export execution failed", "job_id", task.jobID, "err", err)
			}
		}
	}
}

func (d *dispatcher) dispatchToAI(ctx context.Context, tenantID string, ev outbox.ClaimedEvent) error {
	tok, err := auth.SignWorkload(d.workloadSecret, "dispatcher", "pm-ai", "jobs.dispatch")
	if err != nil {
		return err
	}
	payload := map[string]any{
		"eventId":       ev.EventID,
		"jobId":         ev.JobID,
		"tenantId":      tenantID,
		"stage":         ev.Stage,
		"queue":         ev.Queue,
		"generation":    ev.Generation,
		"schemaVersion": ev.SchemaVersion,
		"traceparent":   ev.Traceparent,
	}
	raw, err := json.Marshal(payload)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, d.aiURL+"/ai/v1/jobs/dispatch", bytes.NewReader(raw))
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+tok)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Idempotency-Key", "dispatch:"+ev.EventID)
	req.Header.Set("X-Request-Id", ev.EventID)
	propagation.TraceContext{}.Inject(ctx, propagation.HeaderCarrier(req.Header))

	res, err := d.http.Do(req)
	if err != nil {
		return err
	}
	defer func() { _ = res.Body.Close() }()
	_, _ = io.Copy(io.Discard, io.LimitReader(res.Body, 4096))
	if res.StatusCode < 200 || res.StatusCode >= 300 {
		return fmt.Errorf("ai dispatch status %d", res.StatusCode)
	}
	return nil
}

func (d *dispatcher) reconcileAll(ctx context.Context) {
	tenants, err := d.store.DueTenants(ctx)
	if err != nil {
		slog.Warn("reconcile due tenants failed", "err", err)
		return
	}
	for _, tid := range tenants {
		var stats jobs.ReconcileStats
		var emitted []events.Event
		err := d.store.InSystemTenant(ctx, tid, func(tx *db.TenantTx) error {
			var e error
			stats, emitted, e = jobs.ReconcileTenant(ctx, tx, d.graceSeconds, d.cooldownSeconds)
			return e
		})
		if err != nil {
			slog.Warn("reconcile tenant failed", "tenant_id", tid, "err", err)
			continue
		}
		for _, ev := range emitted {
			d.hub.Publish(ctx, ev)
		}
		if stats.ExpiredReclaimed > 0 || stats.RetriesPromoted > 0 || stats.PendingRedriven > 0 {
			slog.Info("reconciled tenant", "tenant_id", tid, "expired", stats.ExpiredReclaimed, "promoted", stats.RetriesPromoted, "redriven", stats.PendingRedriven)
		}
	}
}

func (d *dispatcher) reconcileCatalogProjections(ctx context.Context, client *matching.CatalogProjectionClient, interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for ctx.Err() == nil {
		tenants, err := d.store.CatalogProjectionTenants(ctx)
		if err != nil {
			slog.Warn("catalog projection tenants query failed", "err", err)
		}
		for _, tenantID := range tenants {
			if ctx.Err() != nil {
				return
			}
			if err := client.Reconcile(ctx, d.store, tenantID); err != nil {
				slog.Warn("catalog projection reconciliation failed", "tenant_id", tenantID, "err", err)
			}
		}
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
	}
}

func envString(name, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(name)); v != "" {
		return v
	}
	return fallback
}

func envInt(name string, fallback int) int {
	if v := strings.TrimSpace(os.Getenv(name)); v != "" {
		if n, err := strconv.Atoi(v); err == nil && n > 0 {
			return n
		}
	}
	return fallback
}
