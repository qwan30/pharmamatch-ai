package main

import (
	"context"
	"fmt"
	"go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/propagation"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"pharmamatch/core/internal/auth"
	"pharmamatch/core/internal/copilot"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/cache"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/storage"
	"pharmamatch/core/internal/tenant"
	"strings"
	"syscall"
	"time"
)

func main() {
	if len(os.Args) == 2 && os.Args[1] == "health" {
		client := http.Client{Timeout: 2 * time.Second}
		res, err := client.Get("http://127.0.0.1:8181/health/live")
		if err != nil {
			os.Exit(1)
		}
		if err := res.Body.Close(); err != nil {
			os.Exit(1)
		}
		if res.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("core stopped", "reason", err)
		os.Exit(1)
	}
}
func run() error {
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()
	issuer := os.Getenv("PHARMAMATCH_OIDC_ISSUER")
	secret := os.Getenv("PM_WORKLOAD_KEY")
	key := os.Getenv("PM_CURSOR_KEY")
	if len(secret) < 32 || len(key) < 32 || key == secret || os.Getenv("DATABASE_URL") == "" || os.Getenv("CACHE_ADDRESS") == "" || (!strings.HasPrefix(issuer, "https://") && issuer != "http://127.0.0.1:8180/realms/pharmamatch") {
		return fmt.Errorf("invalid runtime configuration")
	}
	store, err := db.Open(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		return fmt.Errorf("invalid pool configuration")
	}
	defer store.Close()
	limits := cache.New(os.Getenv("CACHE_ADDRESS"))
	defer func() {
		if err := limits.Close(); err != nil {
			slog.Error("cache close failed")
		}
	}()
	provider := sdktrace.NewTracerProvider()
	defer func() {
		if err := provider.Shutdown(context.Background()); err != nil {
			slog.Error("trace shutdown failed")
		}
	}()
	otel.SetTracerProvider(provider)
	otel.SetTextMapPropagator(propagation.TraceContext{})
	s3Client := storage.NewClient(storage.Config{
		Endpoint:  envOr("MINIO_ENDPOINT", "http://minio:9000"),
		AccessKey: firstNonEmpty(os.Getenv("MINIO_ACCESS_KEY"), os.Getenv("MINIO_ROOT_USER")),
		SecretKey: firstNonEmpty(os.Getenv("MINIO_SECRET_KEY"), os.Getenv("MINIO_ROOT_PASSWORD")),
		Bucket:    envOr("MINIO_BUCKET", "pharmamatch"),
		Region:    envOr("MINIO_REGION", "us-east-1"),
	})
	capSecret := firstNonEmpty(os.Getenv("PM_CAPABILITY_KEY"), key)
	signer := storage.NewSigner([]byte(capSecret))
	publicOrigin := envOr("PHARMAMATCH_CORE_ORIGIN", "http://127.0.0.1:8181")
	hub := events.NewHub(limits.Client())
	api := handler{
		service: &tenant.Service{
			Store:        store,
			CursorKey:    []byte(key),
			Storage:      s3Client,
			Signer:       signer,
			PublicOrigin: publicOrigin,
			Hub:          hub,
			Copilot:      copilot.NewRunner(store, strings.TrimRight(envOr("COPILOT_AI_ORIGIN", "http://ai:8182"), "/"), []byte(secret), []byte(key)),
		},
		issuer: issuer,
		auth:   auth.New(issuer, secret),
		limits: limits,
	}
	server := &http.Server{Addr: ":8181", Handler: otelhttp.NewHandler(api.routes(), "core"), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 15 * time.Second, IdleTimeout: 60 * time.Second, MaxHeaderBytes: 32768}
	errs := make(chan error, 1)
	go func() { errs <- server.ListenAndServe() }()
	select {
	case err := <-errs:
		return err
	case <-ctx.Done():
		wait, stop := context.WithTimeout(context.Background(), 10*time.Second)
		defer stop()
		return server.Shutdown(wait)
	}
}

func envOr(name, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(name)); v != "" {
		return v
	}
	return fallback
}

func firstNonEmpty(values ...string) string {
	for _, v := range values {
		if s := strings.TrimSpace(v); s != "" {
			return s
		}
	}
	return ""
}
