package aiusage

import (
	"context"
	"errors"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type ReserveInput struct {
	TenantID        string  `json:"tenantId"`
	JobID           *string `json:"jobId"`
	CallID          string  `json:"callId"`
	Provider        string  `json:"provider"`
	Model           string  `json:"model"`
	EstimatedTokens int64   `json:"estimatedTokens"`
	Day             *string `json:"day"`
}

type ReservationView struct {
	Allowed         bool    `json:"allowed"`
	Reason          *string `json:"reason"`
	Day             string  `json:"day"`
	DailyTokenCap   int64   `json:"dailyTokenCap"`
	ReservedTokens  int64   `json:"reservedTokens"`
	RemainingTokens int64   `json:"remainingTokens"`
	ReservationID   *string `json:"reservationId"`
}

type RecordInput struct {
	TenantID              string  `json:"tenantId"`
	DocumentID            *string `json:"documentId"`
	JobID                 *string `json:"jobId"`
	RunID                 *string `json:"runId"`
	CallID                string  `json:"callId"`
	AttemptNo             int32   `json:"attemptNo"`
	AttemptCount          int32   `json:"attemptCount"`
	Stage                 string  `json:"stage"`
	Provider              string  `json:"provider"`
	Model                 string  `json:"model"`
	PromptVersion         string  `json:"promptVersion"`
	Status                string  `json:"status"`
	InputTokens           int64   `json:"inputTokens"`
	OutputTokens          int64   `json:"outputTokens"`
	CacheTokens           int64   `json:"cacheTokens"`
	LatencyMs             int32   `json:"latencyMs"`
	EstimatedCostMicroUsd int64   `json:"estimatedCostMicroUsd"`
	FallbackUsed          bool    `json:"fallbackUsed"`
	FallbackReason        *string `json:"fallbackReason"`
	RepairUsed            bool    `json:"repairUsed"`
	PolicyVersion         string  `json:"policyVersion"`
	ErrorCode             *string `json:"errorCode"`
}

type UsageEventView struct {
	ID                    string  `json:"id"`
	DocumentID            *string `json:"documentId"`
	JobID                 *string `json:"jobId"`
	RunID                 *string `json:"runId"`
	CallID                string  `json:"callId"`
	AttemptNo             int32   `json:"attemptNo"`
	AttemptCount          int32   `json:"attemptCount"`
	Stage                 string  `json:"stage"`
	Provider              string  `json:"provider"`
	Model                 string  `json:"model"`
	PromptVersion         string  `json:"promptVersion"`
	Status                string  `json:"status"`
	InputTokens           int64   `json:"inputTokens"`
	OutputTokens          int64   `json:"outputTokens"`
	CacheTokens           int64   `json:"cacheTokens"`
	LatencyMs             int32   `json:"latencyMs"`
	EstimatedCostMicroUsd int64   `json:"estimatedCostMicroUsd"`
	FallbackUsed          bool    `json:"fallbackUsed"`
	FallbackReason        *string `json:"fallbackReason"`
	RepairUsed            bool    `json:"repairUsed"`
	PolicyVersion         string  `json:"policyVersion"`
	ErrorCode             *string `json:"errorCode"`
	CreatedAt             string  `json:"createdAt"`
}

type UsageSummaryView struct {
	Day                   string           `json:"day"`
	DailyTokenCap         int64            `json:"dailyTokenCap"`
	UsedInputTokens       int64            `json:"usedInputTokens"`
	UsedOutputTokens      int64            `json:"usedOutputTokens"`
	ReservedTokens        int64            `json:"reservedTokens"`
	RemainingTokens       int64            `json:"remainingTokens"`
	TotalCalls            int64            `json:"totalCalls"`
	EstimatedCostMicroUsd int64            `json:"estimatedCostMicroUsd"`
	Events                []UsageEventView `json:"events"`
}

func EvaluateReservation(capTokens, reserved, estimated int64) (bool, int64, int64, *string) {
	if estimated <= 0 {
		reason := "INVALID_ESTIMATE"
		rem := max(int64(0), capTokens-reserved)
		return false, reserved, rem, &reason
	}
	if reserved+estimated > capTokens {
		reason := "DAILY_TOKEN_BUDGET_EXCEEDED"
		rem := max(int64(0), capTokens-reserved)
		return false, reserved, rem, &reason
	}
	next := reserved + estimated
	return true, next, max(int64(0), capTokens-next), nil
}

func ParseBudgetDay(raw string, now time.Time) (time.Time, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		u := now.UTC()
		return time.Date(u.Year(), u.Month(), u.Day(), 0, 0, 0, 0, time.UTC), nil
	}
	return time.Parse("2006-01-02", raw)
}

func Reserve(ctx context.Context, tx *db.TenantTx, in ReserveInput) (ReservationView, int64, *command.Failure) {
	if uuid.Validate(in.TenantID) != nil || in.TenantID != tx.ID() || strings.TrimSpace(in.CallID) == "" || strings.TrimSpace(in.Provider) == "" || strings.TrimSpace(in.Model) == "" || in.EstimatedTokens < 1 {
		return ReservationView{}, 0, command.Problem("INVALID", 422)
	}
	rawDay := ""
	if in.Day != nil {
		rawDay = *in.Day
	}
	day, err := ParseBudgetDay(rawDay, time.Now().UTC())
	if err != nil {
		return ReservationView{}, 0, command.Problem("INVALID", 422)
	}
	limit, err := tx.Queries().GetOrgTokenLimit(ctx, tx.ID())
	if err != nil {
		return ReservationView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	pgDay := pgtype.Date{Time: day, Valid: true}
	if err := tx.Queries().EnsureDailyBudget(ctx, q.EnsureDailyBudgetParams{
		TenantID:      tx.ID(),
		BudgetDay:     pgDay,
		DailyTokenCap: int64(limit),
	}); err != nil {
		return ReservationView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	row, err := tx.Queries().LockDailyBudget(ctx, pgDay)
	if err != nil {
		return ReservationView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	allowed, nextReserved, remaining, reason := EvaluateReservation(row.DailyTokenCap, row.ReservedTokens, in.EstimatedTokens)
	dayStr := day.Format("2006-01-02")
	if !allowed {
		return ReservationView{
			Allowed:         false,
			Reason:          reason,
			Day:             dayStr,
			DailyTokenCap:   row.DailyTokenCap,
			ReservedTokens:  row.ReservedTokens,
			RemainingTokens: remaining,
			ReservationID:   nil,
		}, row.Version, nil
	}
	updated, err := tx.Queries().AddReservedTokens(ctx, q.AddReservedTokensParams{
		ReservedTokens: in.EstimatedTokens,
		ID:             row.ID,
	})
	if err != nil {
		return ReservationView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	resID := uuid.NewString()
	return ReservationView{
		Allowed:         true,
		Reason:          nil,
		Day:             dayStr,
		DailyTokenCap:   updated.DailyTokenCap,
		ReservedTokens:  nextReserved,
		RemainingTokens: remaining,
		ReservationID:   &resID,
	}, updated.Version, nil
}

func Record(ctx context.Context, tx *db.TenantTx, in RecordInput) (UsageEventView, int64, *command.Failure) {
	if uuid.Validate(in.TenantID) != nil || in.TenantID != tx.ID() || strings.TrimSpace(in.CallID) == "" || in.AttemptNo < 1 || in.AttemptCount < 1 || strings.TrimSpace(in.Provider) == "" || strings.TrimSpace(in.Model) == "" || strings.TrimSpace(in.PromptVersion) == "" || strings.TrimSpace(in.PolicyVersion) == "" {
		return UsageEventView{}, 0, command.Problem("INVALID", 422)
	}
	if in.InputTokens < 0 || in.OutputTokens < 0 || in.CacheTokens < 0 || in.LatencyMs < 0 || in.EstimatedCostMicroUsd < 0 {
		return UsageEventView{}, 0, command.Problem("INVALID", 422)
	}
	if !validUsageStatus(in.Status) || !validStage(in.Stage) {
		return UsageEventView{}, 0, command.Problem("INVALID", 422)
	}
	var errCode pgtype.Text
	if in.ErrorCode != nil && strings.TrimSpace(*in.ErrorCode) != "" {
		errCode = pgtype.Text{String: strings.TrimSpace(*in.ErrorCode), Valid: true}
	}
	var fallbackReason pgtype.Text
	if in.FallbackReason != nil && strings.TrimSpace(*in.FallbackReason) != "" {
		fallbackReason = pgtype.Text{String: strings.TrimSpace(*in.FallbackReason), Valid: true}
	}
	runUUID := toPGUUID(in.RunID)
	if runUUID.Valid && in.RunID != nil {
		exists, eerr := tx.Queries().DocumentRunExists(ctx, *in.RunID)
		if eerr != nil || !exists {
			runUUID = pgtype.UUID{}
		}
	}
	inserted, err := tx.Queries().InsertAiUsageEvent(ctx, q.InsertAiUsageEventParams{
		TenantID:              tx.ID(),
		DocumentID:            toPGUUID(in.DocumentID),
		JobID:                 toPGUUID(in.JobID),
		RunID:                 runUUID,
		CallID:                strings.TrimSpace(in.CallID),
		AttemptNo:             in.AttemptNo,
		AttemptCount:          in.AttemptCount,
		Stage:                 in.Stage,
		Provider:              strings.TrimSpace(in.Provider),
		Model:                 strings.TrimSpace(in.Model),
		PromptVersion:         strings.TrimSpace(in.PromptVersion),
		Status:                in.Status,
		InputTokens:           in.InputTokens,
		OutputTokens:          in.OutputTokens,
		CacheTokens:           in.CacheTokens,
		LatencyMs:             in.LatencyMs,
		EstimatedCostMicroUsd: in.EstimatedCostMicroUsd,
		FallbackUsed:          in.FallbackUsed,
		FallbackReason:        fallbackReason,
		RepairUsed:            in.RepairUsed,
		PolicyVersion:         strings.TrimSpace(in.PolicyVersion),
		ErrorCode:             errCode,
	})
	if errors.Is(err, pgx.ErrNoRows) {
		existing, gerr := tx.Queries().GetAiUsageEventByCall(ctx, q.GetAiUsageEventByCallParams{
			CallID:    strings.TrimSpace(in.CallID),
			AttemptNo: in.AttemptNo,
		})
		if gerr != nil {
			return UsageEventView{}, 0, command.Problem("UNAVAILABLE", 503)
		}
		return viewFromUsageEvent(existing), 1, nil
	}
	if err != nil {
		return UsageEventView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	day, _ := ParseBudgetDay("", time.Now().UTC())
	limit, lerr := tx.Queries().GetOrgTokenLimit(ctx, tx.ID())
	if lerr == nil {
		pgDay := pgtype.Date{Time: day, Valid: true}
		_ = tx.Queries().EnsureDailyBudget(ctx, q.EnsureDailyBudgetParams{
			TenantID:      tx.ID(),
			BudgetDay:     pgDay,
			DailyTokenCap: int64(limit),
		})
		_ = tx.Queries().AddUsedTokens(ctx, q.AddUsedTokensParams{
			UsedInputTokens:  in.InputTokens,
			UsedOutputTokens: in.OutputTokens,
			BudgetDay:        pgDay,
		})
	}
	return viewFromInsertUsage(inserted), 1, nil
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	if req.Operation != "listAiUsage" {
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
	dayFilter := strings.TrimSpace(req.Filters.Get("day"))
	stageFilter := strings.TrimSpace(req.Filters.Get("stage"))
	if stageFilter != "" && !validStage(stageFilter) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	day, err := ParseBudgetDay(dayFilter, time.Now().UTC())
	if err != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	dayStr := day.Format("2006-01-02")
	limit, err := tx.Queries().GetOrgTokenLimit(ctx, tx.ID())
	if err != nil {
		return command.Result{}, err
	}
	pgDay := pgtype.Date{Time: day, Valid: true}
	var reservedTokens int64
	capTokens := int64(limit)
	if budget, berr := tx.Queries().GetDailyBudget(ctx, pgDay); berr == nil {
		capTokens = budget.DailyTokenCap
		reservedTokens = budget.ReservedTokens
	}
	agg, err := tx.Queries().SummarizeAiUsageForDay(ctx, q.SummarizeAiUsageForDayParams{
		CreatedAt:   pgtype.Timestamptz{Time: day, Valid: true},
		StageFilter: stageFilter,
	})
	if err != nil {
		return command.Result{}, err
	}
	rows, err := tx.Queries().ListAiUsageEvents(ctx, q.ListAiUsageEventsParams{
		AfterID:     req.After,
		DayFilter:   dayStr,
		StageFilter: stageFilter,
		PageSize:    req.Limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	evs := make([]UsageEventView, 0, len(rows))
	for _, r := range rows {
		evs = append(evs, viewFromListUsage(r))
	}
	summary := UsageSummaryView{
		Day:                   dayStr,
		DailyTokenCap:         capTokens,
		UsedInputTokens:       agg.SumInputTokens,
		UsedOutputTokens:      agg.SumOutputTokens,
		ReservedTokens:        reservedTokens,
		RemainingTokens:       max(int64(0), capTokens-reservedTokens),
		TotalCalls:            agg.TotalCalls,
		EstimatedCostMicroUsd: agg.SumCostMicroUsd,
		Events:                evs,
	}
	return command.Item(tx.ID(), 1, summary)
}

func viewFromInsertUsage(r q.InsertAiUsageEventRow) UsageEventView {
	return UsageEventView{
		ID: r.ID, DocumentID: uuidPtr(r.DocumentID), JobID: uuidPtr(r.JobID), RunID: uuidPtr(r.RunID),
		CallID: r.CallID, AttemptNo: r.AttemptNo, AttemptCount: r.AttemptCount, Stage: r.Stage, Provider: r.Provider, Model: r.Model,
		PromptVersion: r.PromptVersion, Status: r.Status, InputTokens: r.InputTokens, OutputTokens: r.OutputTokens,
		CacheTokens: r.CacheTokens, LatencyMs: r.LatencyMs, EstimatedCostMicroUsd: r.EstimatedCostMicroUsd,
		FallbackUsed: r.FallbackUsed, FallbackReason: textPtr(r.FallbackReason), RepairUsed: r.RepairUsed, PolicyVersion: r.PolicyVersion, ErrorCode: textPtr(r.ErrorCode),
		CreatedAt: r.CreatedAt.Time.UTC().Format(time.RFC3339),
	}
}

func viewFromUsageEvent(r q.GetAiUsageEventByCallRow) UsageEventView {
	return UsageEventView{
		ID: r.ID, DocumentID: uuidPtr(r.DocumentID), JobID: uuidPtr(r.JobID), RunID: uuidPtr(r.RunID),
		CallID: r.CallID, AttemptNo: r.AttemptNo, AttemptCount: r.AttemptCount, Stage: r.Stage, Provider: r.Provider, Model: r.Model,
		PromptVersion: r.PromptVersion, Status: r.Status, InputTokens: r.InputTokens, OutputTokens: r.OutputTokens,
		CacheTokens: r.CacheTokens, LatencyMs: r.LatencyMs, EstimatedCostMicroUsd: r.EstimatedCostMicroUsd,
		FallbackUsed: r.FallbackUsed, FallbackReason: textPtr(r.FallbackReason), RepairUsed: r.RepairUsed, PolicyVersion: r.PolicyVersion, ErrorCode: textPtr(r.ErrorCode),
		CreatedAt: r.CreatedAt.Time.UTC().Format(time.RFC3339),
	}
}

func viewFromListUsage(r q.ListAiUsageEventsRow) UsageEventView {
	return UsageEventView{
		ID: r.ID, DocumentID: uuidPtr(r.DocumentID), JobID: uuidPtr(r.JobID), RunID: uuidPtr(r.RunID),
		CallID: r.CallID, AttemptNo: r.AttemptNo, AttemptCount: r.AttemptCount, Stage: r.Stage, Provider: r.Provider, Model: r.Model,
		PromptVersion: r.PromptVersion, Status: r.Status, InputTokens: r.InputTokens, OutputTokens: r.OutputTokens,
		CacheTokens: r.CacheTokens, LatencyMs: r.LatencyMs, EstimatedCostMicroUsd: r.EstimatedCostMicroUsd,
		FallbackUsed: r.FallbackUsed, FallbackReason: textPtr(r.FallbackReason), RepairUsed: r.RepairUsed, PolicyVersion: r.PolicyVersion, ErrorCode: textPtr(r.ErrorCode),
		CreatedAt: r.CreatedAt.Time.UTC().Format(time.RFC3339),
	}
}

func validUsageStatus(s string) bool {
	switch s {
	case "SUCCEEDED", "FAILED", "FALLBACK", "BUDGET_BLOCKED":
		return true
	default:
		return false
	}
}

func validStage(s string) bool {
	switch s {
	case "DOCUMENT_SCAN", "DOCUMENT_EXTRACT", "DOCUMENT_PARSE_CHUNK", "DOCUMENT_EXTRACT_CHUNK", "DOCUMENT_MATCH_CHUNK",
		"DOCUMENT_FINALIZE", "CATALOG_IMPORT", "INDEX_BATCH", "INDEX_PROMOTE", "REPORT_EXPORT", "EVAL_SHARD":
		return true
	default:
		return false
	}
}

func toPGUUID(s *string) pgtype.UUID {
	if s == nil || *s == "" {
		return pgtype.UUID{}
	}
	parsed, err := uuid.Parse(*s)
	if err != nil {
		return pgtype.UUID{}
	}
	return pgtype.UUID{Bytes: parsed, Valid: true}
}

func uuidPtr(u pgtype.UUID) *string {
	if !u.Valid {
		return nil
	}
	v := uuid.UUID(u.Bytes).String()
	return &v
}

func textPtr(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	v := t.String
	return &v
}
