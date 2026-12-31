package jobs

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/jackc/pgx/v5/pgtype"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestRedactJobLabels(t *testing.T) {
	sensitive := pgtype.Text{String: "PRIVATE", Valid: true}
	row := q.ListJobAttemptsRow{WorkerID: "PRIVATE", ErrorCode: sensitive, ErrorMessage: sensitive}
	job := viewFromGetRow(q.GetJobRow{LeaseOwner: sensitive, LastErrorCode: sensitive, LastErrorMessage: sensitive})
	b, err := json.Marshal(DetailView{Job: job, Attempts: attemptsView([]q.ListJobAttemptsRow{row})})
	if err != nil || strings.Contains(string(b), "PRIVATE") {
		t.Errorf("untrusted labels exposed: %v", err)
	}
}

func TestObservationMetrics(t *testing.T) {
	if m, bad := ObservationMetrics(StageDocumentExtract, nil); m != nil || bad != nil {
		t.Fatal("legacy callback rejected")
	}
	ok := StageObservation{Stage: "OCR", Status: "SUCCEEDED", Calls: 1, DurationMs: 33}
	metrics, bad := ObservationMetrics(StageDocumentExtract, []StageObservation{ok, {Stage: "EXTRACTION", Status: "DEGRADED", Calls: 1, DurationMs: 60}})
	if bad != nil || !json.Valid(metrics) || !strings.Contains(string(metrics), `"observations":[`) {
		t.Fatalf("missing observations %v", bad)
	}
	for _, stages := range [][]StageObservation{
		{ok, ok},
		{{Stage: "OCR", Status: "FAILED", Calls: 1, DurationMs: -1}},
		{{Stage: "OCR", Status: "FAILED", Calls: 1, DurationMs: 86400001}},
		{{Stage: "OCR", Status: "SUCCEEDED", Calls: 1000001}},
		{{Stage: "OCR", Status: "SUCCEEDED", Calls: 0}},
		{{Stage: "OCR", Status: "SKIPPED", Calls: 1}},
		{{Stage: "OCR", Status: "SKIPPED", DurationMs: 1}},
		{{Stage: "RETRIEVAL", Status: "SUCCEEDED", Calls: 1}},
		{{Stage: "PRIVATE", Status: "FAILED", Calls: 1}},
		{{Stage: "OCR", Status: "PRIVATE", Calls: 1}},
	} {
		if _, bad := ObservationMetrics(StageDocumentExtract, stages); bad == nil {
			t.Errorf("accepted %+v", stages)
		}
	}
	for _, input := range []string{`{"stage":"OCR","status":"SKIPPED"}`, `{"stage":"OCR","status":"SKIPPED","calls":null,"durationMs":0}`, `{"stage":"OCR","status":"SKIPPED","calls":0,"durationMs":0,"payload":"private"}`} {
		var stage StageObservation
		if json.Unmarshal([]byte(input), &stage) == nil {
			t.Errorf("accepted %s", input)
		}
	}
}

func TestRetryRestoresEligibleDocumentStage(t *testing.T) {
	for stage, next := range map[string]string{StageDocumentScan: "QUARANTINED", StageDocumentExtract: "QUEUED", "MATCH_ROWS": "QUEUED_FOR_MATCH"} {
		if retryDocumentStatus(stage, "FAILED") != next {
			t.Errorf("failed to restore %s", stage)
		}
		for _, state := range []string{"APPLIED", "CANCELLED", "REJECTED", "UPLOADING"} {
			if retryDocumentStatus(stage, state) != "" {
				t.Errorf("revived %s at %s", state, stage)
			}
		}
	}
	if retryDocumentStatus(StageDocumentScan, "PROCESSING") != "" || retryDocumentStatus(StageDocumentExtract, "NEEDS_REVIEW") != "" {
		t.Fatal("superseded stage allowed")
	}
}
