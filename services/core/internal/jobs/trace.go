package jobs

import (
	"context"
	"encoding/json"
	"regexp"
	"slices"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

var traceRequestID = regexp.MustCompile(`^[A-Za-z0-9._-]{1,80}$`)
var traceHexID = regexp.MustCompile(`^[0-9a-f]{32}$`)
var traceGateReason = regexp.MustCompile(`^G(?:0[1-9]|1[01])_(?:CONFLICT|UNKNOWN)$`)

func Trace(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	kind, id, err := resolveTrace(ctx, tx, req.Filters.Get("kind"), req.Filters.Get("id"))
	if err != nil {
		return command.Result{}, err
	}
	view := AiTrace{
		DocumentReasons: []string{}, EntityType: kind, EntityId: id, RequestIds: []string{},
		Jobs: []TraceJob{}, ProviderCalls: []TraceProviderCall{}, Rows: []TraceRow{},
	}
	version := int64(1)
	if kind == "DOCUMENT" {
		version, err = traceDocument(ctx, tx, &view)
		if err != nil {
			return command.Result{}, err
		}
	}
	selected := uuid.Nil.String()
	if req.Filters.Get("kind") == "job" {
		selected = uuid.MustParse(req.Filters.Get("id")).String()
	}
	rows, err := tx.Queries().TraceJobs(ctx, q.TraceJobsParams{SelectedJob: selected, TenantID: tx.ID(), EntityID: id, EntityType: kind})
	if err != nil {
		return command.Result{}, err
	}
	if kind != "DOCUMENT" && len(rows) == 0 {
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
	view.JobsTruncated = len(rows) > 50
	for _, row := range visibleTraceJobs(rows, selected) {
		job, err := traceJob(row)
		if err != nil {
			return command.Result{}, err
		}
		version = max(version, row.Version)
		view.Jobs = append(view.Jobs, job)
	}
	requests, err := tx.Queries().TraceRequests(ctx, q.TraceRequestsParams{TenantID: tx.ID(), EntityID: id, EntityType: kind})
	if err != nil {
		return command.Result{}, err
	}
	view.RequestsTruncated = len(requests) > 20
	for _, r := range requests[:min(len(requests), 20)] {
		view.RequestIds = append(view.RequestIds, r.RequestID)
	}
	member, err := tx.Queries().CheckMember(ctx, req.Actor)
	if err != nil {
		return command.Result{}, err
	}
	view.UsageVisible = member.Status == "ACTIVE" && slices.Contains(db.Permissions(member.Roles), "audit.read")
	if view.UsageVisible {
		if err := loadTraceUsage(ctx, tx, &view); err != nil {
			return command.Result{}, err
		}
	}
	return command.Item(id, version, view)
}

// SQL includes the selected job in the 51 newest candidates, then sorts by time.
func visibleTraceJobs(rows []q.TraceJobsRow, selected string) []q.TraceJobsRow {
	if len(rows) <= 50 {
		return rows
	}
	if rows[50].ID == selected {
		rows[49] = rows[50]
	}
	return rows[:50]
}

func resolveTrace(ctx context.Context, tx *db.TenantTx, kind, id string) (string, string, error) {
	switch kind {
	case "document", "job":
		parsed, err := uuid.Parse(id)
		if len(id) != 36 || err != nil || parsed == uuid.Nil {
			return "", "", command.Problem("INVALID", 400)
		}
		canonical := parsed.String()
		if kind == "document" {
			return "DOCUMENT", canonical, nil
		}
		row, err := tx.Queries().ResolveTraceJob(ctx, canonical)
		return row.EntityType, row.EntityID, err
	case "request":
		if !traceRequestID.MatchString(id) {
			return "", "", command.Problem("INVALID", 400)
		}
		rows, err := tx.Queries().ResolveTraceRequest(ctx, q.ResolveTraceRequestParams{TenantID: tx.ID(), RequestID: id})
		if err != nil {
			return "", "", err
		}
		switch len(rows) {
		case 0:
			return "", "", command.Problem("NOT_FOUND", 404)
		case 1:
			return rows[0].EntityType, rows[0].EntityID, nil
		default:
			return "", "", command.Problem("AMBIGUOUS_REQUEST", 409)
		}
	default:
		return "", "", command.Problem("INVALID", 400)
	}
}

type traceAttemptRecord struct {
	AttemptNo  int64
	Outcome    string
	StartedAt  time.Time
	FinishedAt *time.Time
	ErrorCode  *string
	Usage      struct {
		Generation   *int64
		QueueWaitMs  *int64
		Observations []TraceStage
	}
}

func traceJob(row q.TraceJobsRow) (TraceJob, error) {
	job := TraceJob{
		Id: row.ID, RunId: row.RunID, Stage: row.Stage, State: row.State,
		Generation: int64(row.Generation), CreatedAt: row.CreatedAt.Time.UTC().Format(time.RFC3339Nano),
		Attempts: []TraceAttempt{},
	}
	if traceHexID.MatchString(row.TraceID) && row.TraceID != "00000000000000000000000000000000" {
		job.TraceId = &row.TraceID
	}
	var records []traceAttemptRecord
	if err := json.Unmarshal(row.Attempts, &records); err != nil {
		return job, err
	}
	job.AttemptsTruncated = len(records) > 20
	records = records[:min(len(records), 20)]
	slices.Reverse(records)
	for _, record := range records {
		attempt := TraceAttempt{
			AttemptNo: record.AttemptNo, Generation: record.Usage.Generation, Outcome: record.Outcome,
			StartedAt: record.StartedAt.UTC().Format(time.RFC3339Nano), QueueWaitMs: record.Usage.QueueWaitMs,
			Observations: []TraceStage{},
		}
		for _, observation := range record.Usage.Observations {
			if validTraceStage(observation) {
				attempt.Observations = append(attempt.Observations, observation)
			}
		}
		if record.FinishedAt != nil {
			end := record.FinishedAt.UTC().Format(time.RFC3339Nano)
			duration := max(int64(0), record.FinishedAt.Sub(record.StartedAt).Milliseconds())
			attempt.FinishedAt, attempt.DurationMs = &end, &duration
		}
		if record.ErrorCode != nil {
			code, class := traceError(*record.ErrorCode)
			attempt.ErrorCode, attempt.ErrorClass = &code, &class
		}
		job.Attempts = append(job.Attempts, attempt)
	}
	return job, nil
}

func validTraceStage(s TraceStage) bool {
	return slices.Contains([]string{"OCR", "EXTRACTION", "EMBEDDING", "RETRIEVAL", "RERANKING", "MATCHING"}, s.Stage) &&
		slices.Contains([]string{"SUCCEEDED", "FAILED", "DEGRADED", "SKIPPED"}, s.Status) &&
		s.Calls >= 0 && s.Calls <= 1000000 && s.DurationMs >= 0 && s.DurationMs <= 86400000
}

func traceDocument(ctx context.Context, tx *db.TenantTx, view *AiTrace) (int64, error) {
	doc, err := tx.Queries().TraceDocument(ctx, view.EntityId)
	if err != nil {
		return 0, err
	}
	view.DocumentReasons = traceReasons(doc.DocumentReasons)
	view.DocumentStatus, view.DocumentType, view.InputBytes = &doc.Status, &doc.DeclaredType, &doc.SizeBytes
	if doc.PageCount.Valid {
		view.PageCount = traceInt(doc.PageCount.Int32)
	}
	if !doc.RunID.Valid {
		return doc.Version, nil
	}
	runID := uuid.UUID(doc.RunID.Bytes).String()
	view.CurrentRunId = &runID
	view.ExtractionMethod = traceText(doc.ExtractionMethod)
	if doc.ParserVersion.Valid {
		parser := traceModel(doc.ParserVersion.String, "parser")
		view.ParserVersion = &parser
	}
	if doc.ModelVersion.Valid {
		model := traceModel(doc.ModelVersion.String, "model")
		view.ModelVersion = &model
	}
	if doc.ConfidenceBps.Valid {
		view.ConfidenceBps = traceInt(doc.ConfidenceBps.Int32)
	}
	if doc.RetrievalDegraded.Valid {
		view.RetrievalDegraded = &doc.RetrievalDegraded.Bool
	}
	count, err := tx.Queries().TraceRowCount(ctx, runID)
	if err != nil {
		return 0, err
	}
	view.RowCount = &count
	rows, err := tx.Queries().TraceRows(ctx, runID)
	if err != nil {
		return 0, err
	}
	view.RowsTruncated = len(rows) > 100
	for _, row := range rows[:min(len(rows), 100)] {
		item := TraceRow{
			Ordinal: int64(row.Ordinal), ConfidenceBps: int64(row.ConfidenceBps), EvidenceCount: int64(row.EvidenceCount),
			Decision: traceText(row.Decision), Exact: row.Exact, CandidateCount: int64(row.CandidateCount),
			Reasons: traceReasons(row.Reasons), FailedGates: []string{},
		}
		if row.CandidateCount > 0 {
			item.TopScoreBps = traceInt(row.TopScore)
			var gates map[string]string
			if err := json.Unmarshal(row.Gates, &gates); err != nil {
				return 0, err
			}
			for _, name := range []string{"G01", "G02", "G03", "G04", "G05", "G06", "G07", "G08", "G09", "G10", "G11"} {
				if state := gates[name]; state == "UNKNOWN" || state == "CONFLICT" {
					item.FailedGates = append(item.FailedGates, name+"_"+state)
				}
			}
		}
		view.Rows = append(view.Rows, item)
	}
	return doc.Version, nil
}

func traceInt(n int32) *int64 { v := int64(n); return &v }

func traceText(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	return &t.String
}
