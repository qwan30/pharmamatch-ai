package telemetry

import (
	"bytes"
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/trace"
	collector "go.opentelemetry.io/proto/otlp/collector/trace/v1"
	"google.golang.org/protobuf/proto"
)

func TestWirePrivacyAndAsyncLink(t *testing.T) {
	received := make(chan []byte, 2)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v1/traces" {
			t.Errorf("wrong OTLP path %s", r.URL.Path)
		}
		b, err := io.ReadAll(r.Body)
		if err != nil {
			t.Error(err)
		}
		received <- b
		w.Header().Set("Content-Type", "application/x-protobuf")
		w.WriteHeader(http.StatusOK)
	}))
	defer server.Close()
	ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
	defer cancel()
	provider, err := newProvider(ctx, "core-dispatcher", server.URL+"/v1/traces")
	if err != nil {
		t.Fatal(err)
	}
	remote := propagation.MapCarrier{"traceparent": "00-11111111111111111111111111111111-2222222222222222-01", "tracestate": "vendor=private-content"}
	parent := trace.SpanContextFromContext(ParentOnly{}.Extract(ctx, remote))
	if !parent.IsValid() || parent.TraceState().Len() != 0 {
		t.Fatal("invalid parent filtering")
	}
	_, span := startDispatch(ctx, provider.Tracer("test"), remote["traceparent"])
	span.SetAttributes(attribute.String("url.query", "private-content"))
	span.AddEvent("private-content")
	span.End()
	if err := provider.Shutdown(ctx); err != nil {
		t.Fatal(err)
	}
	select {
	case raw := <-received:
		if bytes.Contains(raw, []byte("private-content")) {
			t.Fatal("unsafe span payload")
		}
		payload := &collector.ExportTraceServiceRequest{}
		if err := proto.Unmarshal(raw, payload); err != nil {
			t.Fatal(err)
		}
		spans := payload.GetResourceSpans()[0].GetScopeSpans()[0].GetSpans()
		if len(spans) != 1 || spans[0].GetName() != "dispatch" || len(spans[0].GetParentSpanId()) != 0 || len(spans[0].GetLinks()) != 1 {
			t.Fatal("expected a linked root")
		}
		link := spans[0].GetLinks()[0]
		id, sid := parent.TraceID(), parent.SpanID()
		if !bytes.Equal(link.GetTraceId(), id[:]) || !bytes.Equal(link.GetSpanId(), sid[:]) || bytes.Equal(spans[0].GetTraceId(), id[:]) {
			t.Fatal("wrong async parent")
		}
	case <-ctx.Done():
		t.Fatal("collector received no trace")
	}
}
