package telemetry

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestHTTPMetricsOnlyUseStatus(t *testing.T) {
	m := &HTTPMetrics{}
	h := m.Measure(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		if _, ok := w.(http.Flusher); !ok {
			t.Error("SSE flushing unavailable")
		}
		w.WriteHeader(http.StatusForbidden)
	}))
	h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest("GET", "/secret?token=private", nil))
	var out strings.Builder
	m.render(&out)
	text := out.String()
	if !strings.Contains(text, `http_requests_total{status="403"} 1`) || !strings.Contains(text, `http_request_duration_seconds_bucket{le="+Inf"} 1`) || strings.Contains(text, "secret") || strings.Contains(text, "private") {
		t.Fatal(text)
	}
}
func TestBackupStatusRequiresRecentSuccess(t *testing.T) {
	now := time.Unix(200000, 0)
	file := filepath.Join(t.TempDir(), "backup")
	if backupOK(file, now) {
		t.Fatal("missing backup")
	}
	for data, want := range map[string]bool{"200001": false, "0": false, "bad": false, "113599": false, "113600": true, "199999": true} {
		if err := os.WriteFile(file, []byte(data), 0600); err != nil {
			t.Fatal(err)
		}
		if backupOK(file, now) != want {
			t.Error(data)
		}
	}
}
func TestMetricsScope(t *testing.T) {
	id := "11111111-1111-4111-8111-111111111111"
	for _, bad := range []string{"", "all", id + "," + id, id + ",", id + ",not-an-id"} {
		if _, err := metricsScope(bad); err == nil {
			t.Errorf("accepted %q", bad)
		}
	}
	if ids, err := metricsScope(id); err != nil || len(ids) != 1 || ids[0] != id {
		t.Fatal(ids, err)
	}
}

func TestFirstErrorBurst(t *testing.T) {
	m := &HTTPMetrics{}
	var out strings.Builder
	m.render(&out)
	if !strings.Contains(out.String(), `http_requests_total{status="503"} 0`) {
		t.Fatal("missing initial status")
	}
	h := m.Measure(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(503) }))
	for range 3 {
		h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest("GET", "/", nil))
	}
	out.Reset()
	m.render(&out)
	if !strings.Contains(out.String(), `http_requests_total{status="503"} 3`) {
		t.Fatal("missed error burst")
	}
}
