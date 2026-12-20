package jobs

import (
	q "pharmamatch/core/internal/platform/db/queries"
	"testing"
)

func TestTraceErrorClasses(t *testing.T) {
	for _, code := range []string{"INDEX_COUNT_MISMATCH", "EXTRACTION_FAILED", "SCAN_INFRA_FAILED", "INVALID_JOB_PAYLOAD", "TIMEOUT", "BUDGET_EXHAUSTED", "EXPORT_FAILED"} {
		if safe, class := traceError(code); safe != code || class == "OTHER" {
			t.Errorf("unclassified %s", code)
		}
	}
	if safe, _ := traceError("private text"); safe != "WORKER_ERROR" {
		t.Fatal("raw error leaked")
	}
}

func TestTraceIncludesRequestedOlderJob(t *testing.T) {
	rows := make([]q.TraceJobsRow, 51)
	rows[49].ID = "recent"
	rows[50].ID = "requested"
	if got := visibleTraceJobs(rows, ""); len(got) != 50 || got[49].ID != "recent" {
		t.Fatal("default trace lost a recent job")
	}
	if got := visibleTraceJobs(rows, "requested"); len(got) != 50 || got[49].ID != "requested" {
		t.Fatal("selected job lost at truncation boundary")
	}
}
