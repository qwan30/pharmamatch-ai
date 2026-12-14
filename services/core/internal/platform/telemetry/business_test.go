package telemetry

import (
	"context"
	"os"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/db/queries"
	"strings"
	"testing"
	"time"
)

func TestAggregateSamples(t *testing.T) {
	m := newBusiness()
	for range 2 {
		m.addProvider(queries.OperationsProvidersRow{Source: "stub-primary", Outcome: "429", Calls: 2, Tokens: 5, MicroUsd: 300})
		m.addDuration(queries.OperationsDurationsRow{Stage: "DOCUMENT_SCAN", UpperBound: "0.5", Samples: 3, Seconds: 1})
		m.addDuration(queries.OperationsDurationsRow{Stage: "DOCUMENT_SCAN", UpperBound: "+Inf", Samples: 1, Seconds: 90000})
		m.addEvent(queries.OperationsEventsRow{Family: "invoice", Category: "EXCEPTION", Samples: 7})
	}
	var out strings.Builder
	m.render(&out)
	for _, line := range []string{
		`provider_requests_total{provider="stub-primary",status="429"} 4`,
		`provider_tokens_total{provider="stub-primary"} 10`,
		`provider_cost_usd_total{provider="stub-primary"} 0.0006`,
		`job_stage_duration_seconds_bucket{stage="DOCUMENT_SCAN",le="0.1"} 0`,
		`job_stage_duration_seconds_bucket{stage="DOCUMENT_SCAN",le="1"} 6`,
		`job_stage_duration_seconds_bucket{stage="DOCUMENT_SCAN",le="+Inf"} 8`,
		`job_stage_duration_seconds_count{stage="DOCUMENT_SCAN"} 8`,
		`invoice_exceptions{reason="EXCEPTION"} 14`,
		`copilot_tool_denials_total{reason="TOOL_SCOPE"} 0`,
	} {
		if !strings.Contains(out.String(), line+"\n") {
			t.Errorf("missing %s", line)
		}
	}
}

func TestMetricsReadOnlyTenantSnapshot(t *testing.T) {
	url := os.Getenv("INTEGRATION_URL")
	if url == "" {
		t.Skip("requires seeded stack")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Second)
	defer cancel()
	store, err := db.Open(ctx, url)
	if err != nil {
		t.Fatal("open failed")
	}
	defer store.Close()
	values := operations{business: newBusiness(), queues: map[string]queueSample{}, decisions: map[string]int64{}}
	ids := []string{"11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"}
	read := func(tx *db.TenantTx) error { return values.collect(ctx, tx) }
	for _, id := range ids {
		if err := store.InSystemTenant(ctx, id, read); err != nil {
			t.Fatal(err)
		}
	}
	text := values.render()
	for _, id := range ids {
		if strings.Contains(text, id) {
			t.Error("tenant label leaked")
		}
	}
	if !strings.Contains(text, "stock_reconciliation_mismatch 0\n") {
		t.Error("unreconciled stock")
	}
	if err := store.InSystemTenant(ctx, "00000000-0000-4000-8000-000000000000", read); err == nil {
		t.Error("missing tenant returned a healthy snapshot")
	}
}
