package jobs

import (
	"context"
	"slices"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func loadTraceUsage(ctx context.Context, tx *db.TenantTx, view *AiTrace) error {
	args := q.TraceUsageParams{TenantID: tx.ID(), EntityType: view.EntityType, EntityID: view.EntityId}
	total, err := tx.Queries().TraceUsage(ctx, args)
	if err != nil {
		return err
	}
	view.Usage = TraceUsage{
		Calls: total.Calls, InputTokens: total.InputTokens, OutputTokens: total.OutputTokens,
		CacheTokens: total.CacheTokens, EstimatedCostMicroUsd: total.Cost,
		FallbackCalls: total.FallbackCalls, RepairCalls: total.RepairCalls,
	}
	if total.InputTokens > 0 {
		bps := int64(float64(total.CacheTokens) * 10000 / float64(total.InputTokens))
		view.Usage.CacheRateBps = &bps
	}
	calls, err := tx.Queries().TraceProviderCalls(ctx, q.TraceProviderCallsParams(args))
	if err != nil {
		return err
	}
	view.CallsTruncated = len(calls) > 50
	for _, call := range calls[:min(len(calls), 50)] {
		item := TraceProviderCall{
			Provider: traceModel(call.Provider, "provider"), Model: traceModel(call.Model, "model"),
			Status: call.Status, LatencyMs: int64(call.LatencyMs), AttemptNo: int64(call.AttemptNo),
			FallbackUsed: call.FallbackUsed, RepairUsed: call.RepairUsed,
			InputTokens: call.InputTokens, OutputTokens: call.OutputTokens, CacheTokens: call.CacheTokens,
			EstimatedCostMicroUsd: call.EstimatedCostMicroUsd,
		}
		if call.JobID.Valid {
			id := uuid.UUID(call.JobID.Bytes).String()
			item.JobId = &id
		}
		if call.ErrorCode.Valid {
			_, category := traceError(call.ErrorCode.String)
			item.ErrorClass = &category
		}
		view.ProviderCalls = append(view.ProviderCalls, item)
	}
	return nil
}

func traceModel(label, kind string) string {
	switch kind {
	case "parser":
		if slices.Contains([]string{"pm-parser-1.0.0", "pm-parser-1.1.0"}, label) {
			return label
		}
	case "provider":
		if slices.Contains([]string{"stub", "stub-primary", "stub-fallback", "deepseek", "gemini"}, label) {
			return label
		}
	case "model":
		if slices.Contains([]string{
			"stub-doc-extractor-v1", "stub-doc-extractor-fallback-v1", "stub-extract-v1",
			"stub-hybrid-bge-m3-reranker-v1", "deepseek-chat", "gemini-2.5-flash",
			"BAAI/bge-m3", "BAAI/bge-reranker-v2-m3", "BAAI/bge-m3+BAAI/bge-reranker-v2-m3",
		}, label) {
			return label
		}
	}
	return "REDACTED"
}

func traceError(code string) (string, string) {
	switch code {
	case "PROVIDER_429", "RATE_LIMITED":
		return code, "RATE_LIMIT"
	case "NETWORK_TIMEOUT", "PROVIDER_TIMEOUT", "TIMEOUT":
		return code, "TIMEOUT"
	case "MODEL_SCHEMA_INVALID", "INVALID_PAYLOAD", "INVALID_JOB_PAYLOAD", "INPUT_HASH_MISMATCH", "FILE_MIME_MISMATCH":
		return code, "VALIDATION"
	case "INDEX_COUNT_MISMATCH", "INDEX_CHECKSUM_MISMATCH", "MATCH_POLICY_MISMATCH", "EXTRACTION_FAILED":
		return code, "VALIDATION"
	case "FORBIDDEN":
		return code, "AUTHORIZATION"
	case "AI_BUDGET_EXHAUSTED", "BUDGET_BLOCKED", "BUDGET_EXHAUSTED":
		return code, "BUDGET"
	case "LEASE_EXPIRED", "STALE_FENCE":
		return code, "LEASE"
	case "CANCELLED":
		return code, "CANCELLED"
	case "INDEX_UNAVAILABLE", "PROVIDER_UNAVAILABLE", "STORAGE_UNAVAILABLE", "UNAVAILABLE", "EXPORT_FAILED", "EXTRACTION_INFRA_ERROR", "MATCH_INFRA_ERROR", "SCAN_INFRA_ERROR", "SCAN_INFRA_FAILED", "INDEX_REBUILD_ERROR":
		return code, "DEPENDENCY"
	default:
		return "WORKER_ERROR", "OTHER"
	}
}

func traceReasons(raw []string) []string {
	safe := []string{}
	for _, code := range raw {
		if len(safe) == 32 {
			break
		}
		if !traceGateReason.MatchString(code) && !slices.Contains([]string{
			"AMBIGUOUS_COLUMNS", "AMBIGUOUS_LOCALE", "CALIBRATED_AUTO", "CALIBRATED_AUTO_DISABLED", "COLUMN_COUNT_MISMATCH",
			"EVIDENCE_MISSING", "HARD_GATE_CONFLICT", "HUMAN_REVIEW_REQUIRED", "INDEX_UNAVAILABLE", "INSUFFICIENT_EVIDENCE",
			"INVALID_PRICE", "INVALID_QUANTITY", "LINE_TOTAL_MISMATCH", "MISSING_REQUIRED_FIELD", "NO_CANDIDATES",
			"NO_ROWS_EXTRACTED", "AI_BUDGET_EXHAUSTED", "OCR_LOW_QUALITY", "PROMPT_INJECTION_DETECTED", "UNRECOGNIZED_ISSUE", "UNKNOWN_PRICE_BASIS", "UNSUPPORTED_CURRENCY",
			"UNSUPPORTED_FORMULA", "UNSUPPORTED_TOTAL", "VERIFIED_IDENTIFIER", "ZERO_PRICE_UNVERIFIED",
		}, code) {
			code = "UNRECOGNIZED_ISSUE"
		}
		if !slices.Contains(safe, code) {
			safe = append(safe, code)
		}
	}
	return safe
}
