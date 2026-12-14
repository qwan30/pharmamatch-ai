package telemetry

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/felixge/httpsnoop"
	"github.com/google/uuid"
	"pharmamatch/core/internal/platform/db"
)

var buckets = [...]float64{.005, .01, .025, .05, .1, .15, .3, .5, 1, 2, 5, 10, 30}

type HTTPMetrics struct {
	mu            sync.Mutex
	status        [600]uint64
	receiptErrors [2]uint64
	counts        [len(buckets)]uint64
	total         uint64
	seconds       float64
}

func (m *HTTPMetrics) Measure(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		result := httpsnoop.CaptureMetrics(next, w, r)
		seconds := result.Duration.Seconds()
		m.mu.Lock()
		defer m.mu.Unlock()
		if result.Code >= 100 && result.Code < len(m.status) {
			m.status[result.Code]++
		}
		if result.Code >= 400 && (r.URL.Path == "/api/v1/goods-receipts" || strings.HasPrefix(r.URL.Path, "/api/v1/goods-receipts/")) {
			if result.Code >= 500 {
				m.receiptErrors[1]++
			} else {
				m.receiptErrors[0]++
			}
		}
		m.total++
		m.seconds += seconds
		for i, limit := range buckets {
			if seconds <= limit {
				m.counts[i]++
			}
		}
	})
}

func (m *HTTPMetrics) render(out *strings.Builder) {
	m.mu.Lock()
	defer m.mu.Unlock()
	out.WriteString("# HELP http_requests_total Completed Core HTTP requests by response status.\n# TYPE http_requests_total counter\n")
	for code, n := range m.status {
		if n > 0 || (code >= 500 && http.StatusText(code) != "") || code == http.StatusOK {
			fmt.Fprintf(out, "http_requests_total{status=\"%d\"} %d\n", code, n)
		}
	}
	fmt.Fprintf(out, "# HELP receipt_errors_total Receipt HTTP errors by status class.\n# TYPE receipt_errors_total counter\nreceipt_errors_total{reason=\"4xx\"} %d\nreceipt_errors_total{reason=\"5xx\"} %d\n", m.receiptErrors[0], m.receiptErrors[1])
	fmt.Fprintf(out, "# HELP cross_tenant_denials_total Authenticated requests outside granted organizations.\n# TYPE cross_tenant_denials_total counter\ncross_tenant_denials_total %d\n", deniedScopes.Load())
	fmt.Fprintf(out, "# HELP audit_failures_total User and system audit inserts that failed in this Core API process.\n# TYPE audit_failures_total counter\naudit_failures_total %d\n", db.AuditFailures())
	out.WriteString("# HELP http_request_duration_seconds Core HTTP handler duration in seconds.\n# TYPE http_request_duration_seconds histogram\n")
	for i, limit := range buckets {
		fmt.Fprintf(out, "http_request_duration_seconds_bucket{le=\"%g\"} %d\n", limit, m.counts[i])
	}
	fmt.Fprintf(out, "http_request_duration_seconds_bucket{le=\"+Inf\"} %d\nhttp_request_duration_seconds_count %d\nhttp_request_duration_seconds_sum %g\n", m.total, m.total, m.seconds)
}

func metricsScope(raw string) ([]string, error) {
	ids := strings.Split(raw, ",")
	seen := make(map[string]bool)
	for _, id := range ids {
		parsed, err := uuid.Parse(id)
		if err != nil || parsed.String() != id || parsed == uuid.Nil || seen[id] {
			return nil, errors.New("invalid metrics tenant scope")
		}
		seen[id] = true
	}
	return ids, nil
}

func backupOK(path string, now time.Time) bool {
	data, err := os.ReadFile(path)
	if err != nil {
		return false
	}
	ts, err := strconv.ParseInt(strings.TrimSpace(string(data)), 10, 64)
	return err == nil && ts > 0 && ts <= now.Unix() && ts >= now.Add(-24*time.Hour).Unix()
}

type queueSample struct {
	pending, dead, expired int64
	oldest                 float64
}
type operations struct {
	business           business
	queues             map[string]queueSample
	decisions          map[string]int64
	stock              int64
	budget, index, lag float64
}

func (o *operations) collect(ctx context.Context, tx *db.TenantTx) error {
	q := tx.Queries()
	gauges, err := q.OperationsGauges(ctx)
	if err != nil {
		return err
	}
	if gauges.OrganizationsSeen != 1 {
		return errors.New("invalid metrics scope")
	}
	o.stock += gauges.StockMismatch
	o.budget = max(o.budget, gauges.DailyRatio)
	o.index = max(o.index, gauges.IndexStale)
	o.lag = max(o.lag, gauges.OutboxLag)
	queues, err := q.OperationsQueues(ctx)
	if err != nil {
		return err
	}
	for _, row := range queues {
		sample := o.queues[row.Stage]
		sample.pending += row.Waiting
		sample.dead += row.DeadLetters
		sample.oldest = max(sample.oldest, row.OldestAge)
		o.queues[row.Stage] = sample
	}
	leases, err := q.OperationsExpiredLeases(ctx)
	if err != nil {
		return err
	}
	for _, row := range leases {
		sample := o.queues[row.Stage]
		sample.expired += row.Expired
		o.queues[row.Stage] = sample
	}
	decisions, err := q.OperationsDecisions(ctx)
	if err != nil {
		return err
	}
	for _, row := range decisions {
		o.decisions[row.Decision] += row.Decisions
	}
	return o.business.collect(ctx, q)
}

func (o *operations) render() string {
	var out strings.Builder
	out.WriteString(`# HELP stock_reconciliation_mismatch Balances that differ from their movement totals.
# TYPE stock_reconciliation_mismatch gauge
# HELP daily_budget_ratio Highest fraction of a configured UTC token budget reserved or used.
# TYPE daily_budget_ratio gauge
# HELP index_stale_seconds Age of the oldest current catalog change after the active generation started.
# TYPE index_stale_seconds gauge
# HELP outbox_lag_seconds Time since the oldest unpublished event became due.
# TYPE outbox_lag_seconds gauge
# HELP jobs_pending Jobs waiting for dispatch or retry.
# TYPE jobs_pending gauge
# HELP job_oldest_age_seconds Age of the oldest due waiting job in each stage.
# TYPE job_oldest_age_seconds gauge
# HELP job_dead_letter_total Current unresolved dead letters in each stage.
# TYPE job_dead_letter_total gauge
# HELP job_lease_expired_total Recorded attempts that ended with an expired lease.
# TYPE job_lease_expired_total counter
# HELP match_decisions_current Current match dispositions including human reviews.
# TYPE match_decisions_current gauge
# HELP backup_last_success Latest local snapshot succeeded and is at most 24 hours old.
# TYPE backup_last_success gauge
`)
	fmt.Fprintf(&out, "stock_reconciliation_mismatch %d\ndaily_budget_ratio %g\nindex_stale_seconds %g\noutbox_lag_seconds %g\n", o.stock, o.budget, o.index, o.lag)
	for stage, s := range o.queues {
		fmt.Fprintf(&out, "jobs_pending{stage=%q} %d\njob_oldest_age_seconds{stage=%q} %g\njob_dead_letter_total{stage=%q} %d\njob_lease_expired_total{stage=%q} %d\n", stage, s.pending, stage, s.oldest, stage, s.dead, stage, s.expired)
	}
	for decision, n := range o.decisions {
		fmt.Fprintf(&out, "match_decisions_current{decision=%q} %d\n", decision, n)
	}
	o.business.render(&out)
	return out.String()
}

// Scrapes read a background snapshot. A failed tenant invalidates the whole sample.
func sampleOperations(ctx context.Context, store *db.Store, ids []string, current *atomic.Pointer[string]) {
	tick := time.NewTicker(15 * time.Second)
	defer tick.Stop()
	for {
		bounded, cancel := context.WithTimeout(ctx, 4*time.Second)
		values := operations{business: newBusiness(), queues: map[string]queueSample{"DOCUMENT_SCAN": {}}, decisions: make(map[string]int64)}
		var err error
		for _, id := range ids {
			err = store.InSystemTenant(bounded, id, func(tx *db.TenantTx) error { return values.collect(bounded, tx) })
			if err != nil {
				break
			}
		}
		cancel()
		if err != nil {
			current.Store(nil)
			if ctx.Err() == nil {
				slog.Warn("incomplete operations metrics")
			}
		} else {
			body := values.render()
			current.Store(&body)
		}
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		}
	}
}

func WithMetrics(ctx context.Context, store *db.Store, next http.Handler) http.Handler {
	raw := os.Getenv("PM_METRICS_TENANTS")
	if raw == "" {
		return next
	}
	ids, err := metricsScope(raw)
	if err != nil {
		slog.Error("invalid metrics scope, listener disabled")
		return next
	}
	var current atomic.Pointer[string]
	var requests HTTPMetrics
	mux := http.NewServeMux()
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, _ *http.Request) {
		data := current.Load()
		if data == nil {
			http.Error(w, "incomplete sample", http.StatusServiceUnavailable)
			return
		}
		var out strings.Builder
		requests.render(&out)
		out.WriteString(*data)
		if backupOK("/run/pm-metrics/backup", time.Now()) {
			out.WriteString("backup_last_success 1\n")
		} else {
			out.WriteString("backup_last_success 0\n")
		}
		w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
		_, _ = w.Write([]byte(out.String()))
	})
	server := &http.Server{Addr: ":9191", Handler: mux, ReadHeaderTimeout: 3 * time.Second, ReadTimeout: 5 * time.Second, WriteTimeout: 5 * time.Second, IdleTimeout: 15 * time.Second, MaxHeaderBytes: 8192}
	go sampleOperations(ctx, store, ids, &current)
	go func() {
		if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			slog.Error("private metrics listener failed")
		}
	}()
	go func() { <-ctx.Done(); _ = server.Close() }()
	return requests.Measure(next)
}
