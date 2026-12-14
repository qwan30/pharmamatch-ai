package telemetry

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"
	"net/url"
	"os"
	"time"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/sdk/resource"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"go.opentelemetry.io/otel/trace"
)

type ParentOnly struct{ propagation.TraceContext }

func (p ParentOnly) Extract(ctx context.Context, headers propagation.TextMapCarrier) context.Context {
	return p.TraceContext.Extract(ctx, propagation.MapCarrier{"traceparent": headers.Get("traceparent")})
}

func newProvider(ctx context.Context, service, endpoint string) (*sdktrace.TracerProvider, error) {
	options := []sdktrace.TracerProviderOption{
		sdktrace.WithResource(resource.NewSchemaless(attribute.String("service.name", service))),
		sdktrace.WithRawSpanLimits(sdktrace.SpanLimits{LinkCountLimit: 1}),
	}
	if endpoint != "" {
		u, err := url.Parse(endpoint)
		if err != nil || u.Hostname() == "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" || u.Path != "/v1/traces" {
			return nil, fmt.Errorf("invalid OTLP trace endpoint")
		}
		localHTTP := u.Scheme == "http" && (u.Hostname() == "127.0.0.1" || u.Host == "otel-collector:4318")
		if u.Scheme != "https" && !localHTTP {
			return nil, fmt.Errorf("invalid OTLP trace endpoint")
		}
		client := &http.Client{Timeout: 2 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
		exporter, err := otlptracehttp.New(ctx, otlptracehttp.WithEndpointURL(endpoint),
			otlptracehttp.WithHTTPClient(client), otlptracehttp.WithRetry(otlptracehttp.RetryConfig{Enabled: false}))
		if err != nil {
			return nil, fmt.Errorf("initialize OTLP exporter: %w", err)
		}
		options = append(options, sdktrace.WithBatcher(exporter, sdktrace.WithMaxQueueSize(1024), sdktrace.WithBatchTimeout(time.Second)))
	}
	return sdktrace.NewTracerProvider(options...), nil
}

func Install(ctx context.Context, service string) (func(), error) {
	provider, err := newProvider(ctx, service, os.Getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"))
	if err != nil {
		return nil, err
	}
	otel.SetTracerProvider(provider)
	otel.SetTextMapPropagator(ParentOnly{})
	return func() {
		timeout, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		defer cancel()
		if err := provider.Shutdown(timeout); err != nil {
			slog.Error("trace shutdown failed")
		}
	}, nil
}

func Dispatch(ctx context.Context, parent string) (context.Context, trace.Span) {
	return startDispatch(ctx, otel.Tracer("pharmamatch"), parent)
}

func startDispatch(ctx context.Context, tracer trace.Tracer, parent string) (context.Context, trace.Span) {
	previous := ParentOnly{}.Extract(context.Background(), propagation.MapCarrier{"traceparent": parent})
	opts := []trace.SpanStartOption{trace.WithNewRoot(), trace.WithSpanKind(trace.SpanKindProducer)}
	if link := trace.SpanContextFromContext(previous); link.IsValid() {
		opts = append(opts, trace.WithLinks(trace.Link{SpanContext: link}))
	}
	return tracer.Start(ctx, "dispatch", opts...)
}
