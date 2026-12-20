package jobs

import (
	"encoding/json"

	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
)

type StageObservation struct {
	Stage      string `json:"stage"`
	Status     string `json:"status"`
	DurationMs int32  `json:"durationMs"`
	Calls      int32  `json:"calls"`
}

func (o *StageObservation) UnmarshalJSON(data []byte) error {
	var v struct {
		Stage      string `json:"stage"`
		Status     string `json:"status"`
		DurationMs *int32 `json:"durationMs"`
		Calls      *int32 `json:"calls"`
	}
	if command.Decode(data, &v) != nil || v.DurationMs == nil || v.Calls == nil {
		return command.Problem("INVALID", 422)
	}
	*o = StageObservation{Stage: v.Stage, Status: v.Status, DurationMs: *v.DurationMs, Calls: *v.Calls}
	return nil
}

func (o StageObservation) valid(jobStage string) bool {
	switch o.Stage {
	case "OCR", "EXTRACTION":
		if jobStage != StageDocumentExtract {
			return false
		}
	case "EMBEDDING", "RETRIEVAL", "RERANKING", "MATCHING":
		if jobStage != "MATCH_ROWS" {
			return false
		}
	default:
		return false
	}
	switch o.Status {
	case "SKIPPED":
		return o.Calls == 0 && o.DurationMs == 0
	case "SUCCEEDED", "FAILED", "DEGRADED":
		return o.Calls > 0 && o.Calls <= 1000000 && o.DurationMs >= 0 && o.DurationMs <= 86400000
	}
	return false
}

func ObservationMetrics(stage string, observations []StageObservation) ([]byte, *command.Failure) {
	if len(observations) == 0 {
		return nil, nil
	}
	seen := make(map[string]bool)
	for _, o := range observations {
		if seen[o.Stage] || !o.valid(stage) {
			return nil, command.Problem("INVALID", 422)
		}
		seen[o.Stage] = true
	}
	data, err := json.Marshal(map[string][]StageObservation{"observations": observations})
	if err != nil {
		return nil, command.Problem("INVALID", 422)
	}
	return data, nil
}

func ErrorCode(code string) string {
	switch code {
	case "", "CANCELLED", "LEASE_EXPIRED", "INVALID_JOB_PAYLOAD", "SCAN_INFRA_ERROR", "SCAN_INFRA_FAILED",
		"EXTRACTION_FAILED", "EXTRACTION_INFRA_ERROR", "INDEX_REBUILD_ERROR", "INDEX_COUNT_MISMATCH", "INDEX_CHECKSUM_MISMATCH",
		"MATCH_INFRA_ERROR", "MATCH_POLICY_MISMATCH", "MODEL_SCHEMA_INVALID", "PROVIDER_429", "TIMEOUT", "BUDGET_EXHAUSTED",
		"EXPORT_FAILED", "INPUT_HASH_MISMATCH", "STALE_FENCE", "FORBIDDEN", "UNAVAILABLE":
		return code
	}
	return "WORKER_ERROR"
}

func publicError(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	code := ErrorCode(t.String)
	return &code
}
