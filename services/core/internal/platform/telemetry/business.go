package telemetry

import (
	"context"
	"fmt"
	"strings"
	"sync/atomic"

	"pharmamatch/core/internal/platform/db/queries"
)

var deniedScopes atomic.Uint64

func RecordDeniedScope() { deniedScopes.Add(1) }

type providerSample struct {
	requests         map[string]int64
	tokens, microUSD int64
}
type durationSample struct {
	bins    map[string]int64
	seconds float64
}
type business struct {
	providers map[string]*providerSample
	durations map[string]*durationSample
	events    map[string]map[string]int64
}

func newBusiness() business {
	return business{providers: make(map[string]*providerSample), durations: make(map[string]*durationSample), events: map[string]map[string]int64{
		"order":    {"submitted": 0, "approved": 0, "dispatched": 0, "closed": 0},
		"invoice":  {"EXCEPTION": 0, "NEEDS_LINK": 0, "CORRECTION_REQUIRED": 0},
		"document": {}, "tool": {"denied": 0, "TOOL_SCOPE": 0, "ROLE_CHANGED": 0, "MEMBERSHIP_CHANGED": 0, "other": 0}, "reason": {},
	}}
}

func (m *business) collect(ctx context.Context, q *queries.Queries) error {
	providers, err := q.OperationsProviders(ctx)
	if err != nil {
		return err
	}
	for _, row := range providers {
		m.addProvider(row)
	}
	events, err := q.OperationsEvents(ctx)
	if err != nil {
		return err
	}
	for _, row := range events {
		m.addEvent(row)
	}
	durations, err := q.OperationsDurations(ctx)
	if err != nil {
		return err
	}
	for _, row := range durations {
		m.addDuration(row)
	}
	return nil
}

func (m *business) addProvider(row queries.OperationsProvidersRow) {
	data := m.providers[row.Source]
	if data == nil {
		data = &providerSample{requests: map[string]int64{"429": 0}}
		m.providers[row.Source] = data
	}
	data.requests[row.Outcome] += row.Calls
	data.tokens += row.Tokens
	data.microUSD += row.MicroUsd
}

func (m *business) addEvent(row queries.OperationsEventsRow) {
	m.events[row.Family][row.Category] += row.Samples
}

func (m *business) addDuration(row queries.OperationsDurationsRow) {
	data := m.durations[row.Stage]
	if data == nil {
		data = &durationSample{bins: make(map[string]int64)}
		m.durations[row.Stage] = data
	}
	data.bins[row.UpperBound] += row.Samples
	data.seconds += row.Seconds
}

func (m *business) render(out *strings.Builder) {
	for _, metric := range []struct{ key, name, label, kind, help string }{
		{"order", "procurement_transitions_total", "status", "counter", "Order transitions recorded in the outbox."},
		{"document", "documents_processed_total", "outcome", "counter", "Completed document extraction attempts."},
		{"invoice", "invoice_exceptions", "reason", "gauge", "Invoices currently requiring attention by workflow state."},
		{"tool", "copilot_tool_denials_total", "reason", "counter", "Denied Copilot tool runs and pre-execution authorization refusals."},
		{"reason", "match_decision_reasons_current", "reason", "gauge", "Current match rows by bounded reason category."},
	} {
		fmt.Fprintf(out, "# HELP %s %s\n# TYPE %s %s\n", metric.name, metric.help, metric.name, metric.kind)
		for label, n := range m.events[metric.key] {
			fmt.Fprintf(out, "%s{%s=%q} %d\n", metric.name, metric.label, label, n)
		}
	}
	out.WriteString(`# HELP provider_requests_total Recorded provider attempts excluding blocked budgets.
# TYPE provider_requests_total counter
# HELP provider_tokens_total Recorded input and output tokens.
# TYPE provider_tokens_total counter
# HELP provider_cost_usd_total Recorded estimated costs in USD.
# TYPE provider_cost_usd_total counter
# HELP job_stage_duration_seconds Completed job attempt duration.
# TYPE job_stage_duration_seconds histogram
# HELP approval_wait_seconds Time until a decision on an approval step.
# TYPE approval_wait_seconds histogram
`)
	for provider, data := range m.providers {
		for status, n := range data.requests {
			fmt.Fprintf(out, "provider_requests_total{provider=%q,status=%q} %d\n", provider, status, n)
		}
		fmt.Fprintf(out, "provider_tokens_total{provider=%q} %d\nprovider_cost_usd_total{provider=%q} %g\n", provider, data.tokens, provider, float64(data.microUSD)/1e6)
	}
	for stage, data := range m.durations {
		name := "job_stage_duration_seconds"
		labels := fmt.Sprintf("stage=%q,", stage)
		suffix := fmt.Sprintf("{stage=%q}", stage)
		if stage == "APPROVAL" {
			name = "approval_wait_seconds"
			labels = ""
			suffix = ""
		}
		var count int64
		for _, bound := range []string{"0.1", "0.5", "1", "2", "5", "10", "30", "60", "300", "3600", "86400", "+Inf"} {
			count += data.bins[bound]
			fmt.Fprintf(out, "%s_bucket{%sle=%q} %d\n", name, labels, bound, count)
		}
		fmt.Fprintf(out, "%s_count%s %d\n%s_sum%s %g\n", name, suffix, count, name, suffix, data.seconds)
	}
}
