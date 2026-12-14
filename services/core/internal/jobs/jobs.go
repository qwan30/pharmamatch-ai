package jobs

import (
	"context"
	"crypto/rand"
	"encoding/binary"
	"encoding/json"
	"errors"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/storage"
)

const (
	StatePending    = "PENDING"
	StateRunning    = "RUNNING"
	StateRetryWait  = "RETRY_WAIT"
	StateSucceeded  = "SUCCEEDED"
	StateDeadLetter = "DEAD_LETTER"
	StateCancelled  = "CANCELLED"

	StageDocumentScan    = "DOCUMENT_SCAN"
	StageDocumentExtract = "DOCUMENT_EXTRACT"
	QueueScan            = "scan"
	QueueExtract         = "extract"

	DefaultLeaseSeconds = 90
	DefaultMaxAttempts  = 4
)

type JobView struct {
	ID               string  `json:"id"`
	Version          int64   `json:"version"`
	EntityType       string  `json:"entityType"`
	EntityID         string  `json:"entityId"`
	RunID            string  `json:"runId"`
	Stage            string  `json:"stage"`
	ChunkID          string  `json:"chunkId"`
	Queue            string  `json:"queue"`
	State            string  `json:"state"`
	Generation       int32   `json:"generation"`
	FenceToken       int64   `json:"fenceToken"`
	AttemptCount     int32   `json:"attemptCount"`
	MaxAttempts      int32   `json:"maxAttempts"`
	LeaseOwner       *string `json:"leaseOwner"`
	LeaseUntil       *string `json:"leaseUntil"`
	DueAt            string  `json:"dueAt"`
	LastDispatchedAt *string `json:"lastDispatchedAt"`
	InputHash        string  `json:"inputHash"`
	LastErrorCode    *string `json:"lastErrorCode"`
	LastErrorMessage *string `json:"lastErrorMessage"`
	TraceID          string  `json:"traceId"`
	RequestedBy      string  `json:"requestedBy"`
	CreatedAt        string  `json:"createdAt"`
	UpdatedAt        string  `json:"updatedAt"`
}

type AttemptView struct {
	ID           string  `json:"id"`
	JobID        string  `json:"jobId"`
	AttemptNo    int32   `json:"attemptNo"`
	FenceToken   int64   `json:"fenceToken"`
	WorkerID     string  `json:"workerId"`
	Outcome      string  `json:"outcome"`
	ErrorCode    *string `json:"errorCode"`
	ErrorMessage *string `json:"errorMessage"`
	StartedAt    string  `json:"startedAt"`
	FinishedAt   *string `json:"finishedAt"`
}

type DetailView struct {
	Job      JobView       `json:"job"`
	Attempts []AttemptView `json:"attempts"`
}

type ActionInput struct {
	Reason string `json:"reason"`
}

type ClaimInput struct {
	WorkerID     string `json:"workerId"`
	Queue        string `json:"queue"`
	LeaseSeconds int32  `json:"leaseSeconds"`
}

type ClaimResult struct {
	Claimed     bool           `json:"claimed"`
	Reason      *string        `json:"reason"`
	JobID       string         `json:"jobId"`
	TenantID    *string        `json:"tenantId"`
	EntityType  *string        `json:"entityType"`
	EntityID    *string        `json:"entityId"`
	RunID       *string        `json:"runId"`
	Stage       *string        `json:"stage"`
	Queue       *string        `json:"queue"`
	Generation  int32          `json:"generation"`
	FenceToken  int64          `json:"fenceToken"`
	AttemptNo   int32          `json:"attemptNo"`
	LeaseUntil  *string        `json:"leaseUntil"`
	InputHash   *string        `json:"inputHash"`
	Traceparent *string        `json:"traceparent"`
	Payload     map[string]any `json:"payload"`
}

type HeartbeatInput struct {
	WorkerID     string `json:"workerId"`
	FenceToken   int64  `json:"fenceToken"`
	LeaseSeconds int32  `json:"leaseSeconds"`
}

type LeaseView struct {
	JobID      string `json:"jobId"`
	FenceToken int64  `json:"fenceToken"`
	LeaseOwner string `json:"leaseOwner"`
	LeaseUntil string `json:"leaseUntil"`
	State      string `json:"state"`
}

type ArtifactRef struct {
	Kind      string `json:"kind"`
	ObjectKey string `json:"objectKey"`
	SHA256    string `json:"sha256"`
	SizeBytes int64  `json:"sizeBytes"`
}

type CompleteInput struct {
	WorkerID            string         `json:"workerId"`
	FenceToken          int64          `json:"fenceToken"`
	InputHash           string         `json:"inputHash"`
	OutputSchemaVersion int32          `json:"outputSchemaVersion"`
	ResultDigest        string         `json:"resultDigest"`
	Artifacts           []ArtifactRef  `json:"artifacts"`
	Result              map[string]any `json:"result"`
}

type CompletionView struct {
	JobID       string `json:"jobId"`
	State       string `json:"state"`
	FenceToken  int64  `json:"fenceToken"`
	AttemptNo   int32  `json:"attemptNo"`
	CompletedAt string `json:"completedAt"`
}

type FailInput struct {
	WorkerID          string `json:"workerId"`
	FenceToken        int64  `json:"fenceToken"`
	ErrorCode         string `json:"errorCode"`
	ErrorMessage      string `json:"errorMessage"`
	Retryable         bool   `json:"retryable"`
	RetryAfterSeconds *int32 `json:"retryAfterSeconds"`
}

type FailureRecordedView struct {
	JobID      string  `json:"jobId"`
	State      string  `json:"state"`
	FenceToken int64   `json:"fenceToken"`
	AttemptNo  int32   `json:"attemptNo"`
	DueAt      *string `json:"dueAt"`
}

type ReconcileStats struct {
	ExpiredReclaimed int
	RetriesPromoted  int
	PendingRedriven  int
}

func ValidateActiveLease(state, leaseOwner, workerID string, fenceToken, wantFence int64, leaseValid bool) *command.Failure {
	if state != StateRunning || leaseOwner == "" || leaseOwner != workerID || fenceToken != wantFence || !leaseValid {
		return command.Problem("STALE_FENCE", 409)
	}
	return nil
}

func RetryDelay(attemptCount int32, retryAfterSeconds *int32) time.Duration {
	if retryAfterSeconds != nil && *retryAfterSeconds > 0 {
		secs := *retryAfterSeconds
		if secs > 3600 {
			secs = 3600
		}
		return time.Duration(secs) * time.Second
	}
	var base time.Duration
	switch {
	case attemptCount <= 1:
		base = 5 * time.Second
	case attemptCount == 2:
		base = 30 * time.Second
	default:
		base = 120 * time.Second
	}
	var b [2]byte
	_, _ = rand.Read(b[:])
	jitterFrac := float64(binary.BigEndian.Uint16(b[:])%150) / 1000.0
	return base + time.Duration(float64(base)*jitterFrac)
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	switch req.Operation {
	case "listJobs":
		return listJobs(ctx, tx, req)
	case "getJob":
		return getJob(ctx, tx, req.ID)
	case "retryJob":
		return retryJob(ctx, tx, req)
	case "cancelJob":
		return cancelJob(ctx, tx, req)
	default:
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
}

func listJobs(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	stateFilter := strings.TrimSpace(req.Filters.Get("state"))
	stageFilter := strings.TrimSpace(req.Filters.Get("stage"))
	entityFilter := strings.TrimSpace(req.Filters.Get("entityId"))
	if stateFilter != "" && !validJobState(stateFilter) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if stageFilter != "" && !validJobStage(stageFilter) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if entityFilter != "" && uuid.Validate(entityFilter) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	rows, err := tx.Queries().ListJobs(ctx, q.ListJobsParams{
		AfterID:      req.After,
		StateFilter:  stateFilter,
		StageFilter:  stageFilter,
		EntityFilter: entityFilter,
		PageSize:     req.Limit + 1,
	})
	if err != nil {
		return command.Result{}, err
	}
	items := make([][]byte, 0, len(rows))
	for _, r := range rows {
		raw, err := json.Marshal(viewFromListRow(r))
		if err != nil {
			return command.Result{}, err
		}
		items = append(items, raw)
	}
	return command.List(items)
}

func getJob(ctx context.Context, tx *db.TenantTx, id string) (command.Result, error) {
	row, err := tx.Queries().GetJob(ctx, id)
	if err != nil {
		return command.Result{}, err
	}
	attempts, err := tx.Queries().ListJobAttempts(ctx, id)
	if err != nil {
		return command.Result{}, err
	}
	detail := DetailView{
		Job:      viewFromGetRow(row),
		Attempts: attemptsView(attempts),
	}
	return command.Item(row.ID, row.Version, detail)
}

func retryJob(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ActionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	if reason := strings.TrimSpace(in.Reason); reason == "" || len(reason) > 240 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	cur, err := tx.Queries().LockJobWithClock(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if cur.Version != req.Version {
		return command.Result{}, command.Stale(cur.Version)
	}
	if cur.State != StateDeadLetter {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	updated, err := tx.Queries().RetryJobRow(ctx, q.RetryJobRowParams{ID: req.ID, Version: req.Version})
	if err != nil {
		return command.Result{}, err
	}
	jobID := updated.ID
	queue := updated.Queue
	if _, err := outbox.Enqueue(ctx, tx, "job.dispatch.requested.v1", updated.EntityType, updated.EntityID, updated.Version, &jobID, &queue, updated.Traceparent, map[string]any{
		"job_id":     updated.ID,
		"stage":      updated.Stage,
		"queue":      updated.Queue,
		"generation": updated.Generation,
	}); err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, viewFromRetryRow(updated))
}

func cancelJob(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ActionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	reason := strings.TrimSpace(in.Reason)
	if reason == "" || len(reason) > 240 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	cur, err := tx.Queries().LockJobWithClock(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if cur.Version != req.Version {
		return command.Result{}, command.Stale(cur.Version)
	}
	if cur.State != StatePending && cur.State != StateRetryWait && cur.State != StateRunning {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	updated, err := tx.Queries().CancelJobRow(ctx, q.CancelJobRowParams{
		LastErrorMessage: pgtype.Text{String: reason, Valid: true},
		ID:               req.ID,
		Version:          req.Version,
	})
	if err != nil {
		return command.Result{}, err
	}
	if err := tx.Queries().CancelRunningAttemptsForEntity(ctx, q.CancelRunningAttemptsForEntityParams{
		ErrorMessage: pgtype.Text{String: reason, Valid: true},
		JobID:        updated.ID,
	}); err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, viewFromCancelRow(updated))
}

func Claim(ctx context.Context, tx *db.TenantTx, jobID string, in ClaimInput) (ClaimResult, int64, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	if in.WorkerID == "" || len(in.WorkerID) > 160 || !validQueue(in.Queue) {
		return ClaimResult{}, 0, command.Problem("INVALID", 422)
	}
	leaseSecs := in.LeaseSeconds
	if leaseSecs == 0 {
		leaseSecs = DefaultLeaseSeconds
	}
	if leaseSecs < 10 || leaseSecs > 300 {
		return ClaimResult{}, 0, command.Problem("INVALID", 422)
	}
	cur, err := tx.Queries().LockJobWithClock(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return ClaimResult{}, 0, command.Problem("NOT_FOUND", 404)
		}
		return ClaimResult{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if cur.Queue != in.Queue {
		return ClaimResult{}, cur.Version, command.Problem("QUEUE_MISMATCH", 409)
	}
	notClaimed := func(reason string) ClaimResult {
		r := reason
		return ClaimResult{
			Claimed:    false,
			Reason:     &r,
			JobID:      cur.ID,
			Generation: cur.Generation,
			FenceToken: cur.FenceToken,
			AttemptNo:  cur.AttemptCount,
			Payload:    map[string]any{},
		}
	}
	switch cur.State {
	case StatePending:
		if !cur.IsDue {
			return notClaimed("NOT_DUE"), cur.Version, nil
		}
		if cur.AttemptCount >= cur.MaxAttempts {
			return notClaimed("ATTEMPTS_EXHAUSTED"), cur.Version, nil
		}
	case StateRunning:
		if cur.LeaseValid {
			return notClaimed("ALREADY_LEASED"), cur.Version, nil
		}
		return notClaimed("LEASE_EXPIRED_PENDING_RECLAIM"), cur.Version, nil
	case StateRetryWait:
		return notClaimed("NOT_DUE"), cur.Version, nil
	default:
		return notClaimed("TERMINAL_STATE"), cur.Version, nil
	}

	claimed, err := tx.Queries().ClaimJobRow(ctx, q.ClaimJobRowParams{
		LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
		LeaseSeconds: leaseSecs,
		ID:           cur.ID,
	})
	if err != nil {
		return ClaimResult{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if _, err := tx.Queries().InsertJobAttempt(ctx, q.InsertJobAttemptParams{
		TenantID:   tx.ID(),
		JobID:      claimed.ID,
		AttemptNo:  claimed.AttemptCount,
		FenceToken: claimed.FenceToken,
		WorkerID:   in.WorkerID,
	}); err != nil {
		return ClaimResult{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if claimed.Stage == StageDocumentExtract {
		if doc, derr := tx.Queries().GetDocumentForUpdate(ctx, claimed.EntityID); derr == nil && doc.Status == "QUEUED" {
			_, _ = tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
				Status:         "PROCESSING",
				RetentionState: "ACTIVE",
				ID:             doc.ID,
			})
		}
	}
	payload := map[string]any{}
	_ = json.Unmarshal(claimed.Payload, &payload)
	tid := claimed.TenantID
	et := claimed.EntityType
	eid := claimed.EntityID
	rid := claimed.RunID
	st := claimed.Stage
	qu := claimed.Queue
	ih := claimed.InputHash
	tp := claimed.Traceparent
	lu := claimed.LeaseUntil.Time.UTC().Format(time.RFC3339)
	return ClaimResult{
		Claimed:     true,
		Reason:      nil,
		JobID:       claimed.ID,
		TenantID:    &tid,
		EntityType:  &et,
		EntityID:    &eid,
		RunID:       &rid,
		Stage:       &st,
		Queue:       &qu,
		Generation:  claimed.Generation,
		FenceToken:  claimed.FenceToken,
		AttemptNo:   claimed.AttemptCount,
		LeaseUntil:  &lu,
		InputHash:   &ih,
		Traceparent: &tp,
		Payload:     payload,
	}, claimed.Version, nil
}

func Heartbeat(ctx context.Context, tx *db.TenantTx, jobID string, in HeartbeatInput) (LeaseView, int64, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	if in.WorkerID == "" || len(in.WorkerID) > 160 || in.FenceToken < 1 {
		return LeaseView{}, 0, command.Problem("INVALID", 422)
	}
	leaseSecs := in.LeaseSeconds
	if leaseSecs == 0 {
		leaseSecs = DefaultLeaseSeconds
	}
	if leaseSecs < 10 || leaseSecs > 300 {
		return LeaseView{}, 0, command.Problem("INVALID", 422)
	}
	cur, err := tx.Queries().LockJobWithClock(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return LeaseView{}, 0, command.Problem("NOT_FOUND", 404)
		}
		return LeaseView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if fail := ValidateActiveLease(cur.State, textVal(cur.LeaseOwner), in.WorkerID, cur.FenceToken, in.FenceToken, cur.LeaseValid); fail != nil {
		return LeaseView{}, 0, fail
	}
	updated, err := tx.Queries().HeartbeatJobRow(ctx, q.HeartbeatJobRowParams{
		ID:           jobID,
		LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
		FenceToken:   in.FenceToken,
		LeaseSeconds: leaseSecs,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return LeaseView{}, 0, command.Problem("STALE_FENCE", 409)
		}
		return LeaseView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	return LeaseView{
		JobID:      updated.ID,
		FenceToken: updated.FenceToken,
		LeaseOwner: textVal(updated.LeaseOwner),
		LeaseUntil: updated.LeaseUntil.Time.UTC().Format(time.RFC3339),
		State:      updated.State,
	}, updated.Version, nil
}

func Complete(ctx context.Context, tx *db.TenantTx, jobID string, in CompleteInput, requestID string) (CompletionView, int64, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	if in.WorkerID == "" || len(in.WorkerID) > 160 || in.FenceToken < 1 || in.InputHash == "" || in.OutputSchemaVersion < 1 || len(in.ResultDigest) != 64 {
		return CompletionView{}, 0, command.Problem("INVALID", 422)
	}
	for _, a := range in.Artifacts {
		if err := storage.ValidateObjectKey(tx.ID(), a.ObjectKey); err != nil {
			return CompletionView{}, 0, command.Problem("INVALID_OBJECT_KEY", 422)
		}
	}
	cur, err := tx.Queries().LockJobWithClock(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return CompletionView{}, 0, command.Problem("NOT_FOUND", 404)
		}
		return CompletionView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if fail := ValidateActiveLease(cur.State, textVal(cur.LeaseOwner), in.WorkerID, cur.FenceToken, in.FenceToken, cur.LeaseValid); fail != nil {
		return CompletionView{}, 0, fail
	}
	if cur.InputHash != in.InputHash {
		return CompletionView{}, 0, command.Problem("INPUT_HASH_MISMATCH", 409)
	}
	resBytes, err := json.Marshal(in.Result)
	if err != nil {
		return CompletionView{}, 0, command.Problem("INVALID", 422)
	}
	updated, err := tx.Queries().CompleteJobRow(ctx, q.CompleteJobRowParams{
		ResultDigest: pgtype.Text{String: in.ResultDigest, Valid: true},
		Result:       resBytes,
		ID:           jobID,
		LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
		FenceToken:   in.FenceToken,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return CompletionView{}, 0, command.Problem("STALE_FENCE", 409)
		}
		return CompletionView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
		Outcome:    "SUCCEEDED",
		JobID:      jobID,
		FenceToken: in.FenceToken,
	}); err != nil {
		return CompletionView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	diff, _ := json.Marshal(map[string]any{"stage": cur.Stage, "fence_token": in.FenceToken, "result_digest": in.ResultDigest})
	if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
		TenantID:  tx.ID(),
		ActorID:   cur.RequestedBy,
		Action:    "completeJob",
		Entity:    "job",
		EntityID:  cur.ID,
		Version:   updated.Version,
		Reason:    "Worker completed fenced job",
		Diff:      diff,
		RequestID: requestID,
		TraceID:   cur.TraceID,
	}); err != nil {
		return CompletionView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	return CompletionView{
		JobID:       updated.ID,
		State:       updated.State,
		FenceToken:  updated.FenceToken,
		AttemptNo:   updated.AttemptCount,
		CompletedAt: updated.UpdatedAt.Time.UTC().Format(time.RFC3339),
	}, updated.Version, nil
}

func Fail(ctx context.Context, tx *db.TenantTx, jobID string, in FailInput, requestID string) (FailureRecordedView, int64, *events.Event, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	in.ErrorCode = strings.TrimSpace(in.ErrorCode)
	in.ErrorMessage = strings.TrimSpace(in.ErrorMessage)
	if in.WorkerID == "" || len(in.WorkerID) > 160 || in.FenceToken < 1 || in.ErrorCode == "" || len(in.ErrorCode) > 80 || in.ErrorMessage == "" || len(in.ErrorMessage) > 500 {
		return FailureRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	cur, err := tx.Queries().LockJobWithClock(ctx, jobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return FailureRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return FailureRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if fail := ValidateActiveLease(cur.State, textVal(cur.LeaseOwner), in.WorkerID, cur.FenceToken, in.FenceToken, cur.LeaseValid); fail != nil {
		return FailureRecordedView{}, 0, nil, fail
	}
	nextState := StateDeadLetter
	attemptOutcome := "PERMANENT_FAILURE"
	dueTime := cur.DbNow.Time.UTC()
	var duePtr *string
	if in.Retryable && cur.AttemptCount < cur.MaxAttempts {
		nextState = StateRetryWait
		attemptOutcome = "RETRYABLE_FAILURE"
		dueTime = dueTime.Add(RetryDelay(cur.AttemptCount, in.RetryAfterSeconds))
		formatted := dueTime.Format(time.RFC3339)
		duePtr = &formatted
	}
	updated, err := tx.Queries().FailJobRow(ctx, q.FailJobRowParams{
		State:            nextState,
		DueAt:            pgtype.Timestamptz{Time: dueTime, Valid: true},
		LastErrorCode:    pgtype.Text{String: in.ErrorCode, Valid: true},
		LastErrorMessage: pgtype.Text{String: in.ErrorMessage, Valid: true},
		ID:               jobID,
		LeaseOwner:       pgtype.Text{String: in.WorkerID, Valid: true},
		FenceToken:       in.FenceToken,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return FailureRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
		}
		return FailureRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
		Outcome:      attemptOutcome,
		ErrorCode:    pgtype.Text{String: in.ErrorCode, Valid: true},
		ErrorMessage: pgtype.Text{String: in.ErrorMessage, Valid: true},
		JobID:        jobID,
		FenceToken:   in.FenceToken,
	}); err != nil {
		return FailureRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	var sseEv *events.Event
	if nextState == StateDeadLetter {
		row, err := outbox.Enqueue(ctx, tx, "job.dead_lettered.v1", "JOB", cur.ID, updated.Version, nil, nil, cur.Traceparent, map[string]any{
			"job_id":        cur.ID,
			"stage":         cur.Stage,
			"attempt_count": updated.AttemptCount,
			"error_code":    in.ErrorCode,
		})
		if err != nil {
			return FailureRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		ev := outbox.ToSSEEvent(row)
		sseEv = &ev
	}
	diff, _ := json.Marshal(map[string]any{"state": nextState, "error_code": in.ErrorCode, "attempt_count": updated.AttemptCount})
	if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
		TenantID:  tx.ID(),
		ActorID:   cur.RequestedBy,
		Action:    "failJob",
		Entity:    "job",
		EntityID:  cur.ID,
		Version:   updated.Version,
		Reason:    in.ErrorCode,
		Diff:      diff,
		RequestID: requestID,
		TraceID:   cur.TraceID,
	}); err != nil {
		return FailureRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	return FailureRecordedView{
		JobID:      updated.ID,
		State:      updated.State,
		FenceToken: updated.FenceToken,
		AttemptNo:  updated.AttemptCount,
		DueAt:      duePtr,
	}, updated.Version, sseEv, nil
}

func ReconcileTenant(ctx context.Context, tx *db.TenantTx, graceSeconds, cooldownSeconds int32) (ReconcileStats, []events.Event, error) {
	var stats ReconcileStats
	var emitted []events.Event
	if err := tx.Queries().ResetStaleOutboxClaims(ctx); err != nil {
		return stats, nil, err
	}
	expired, err := tx.Queries().ListExpiredRunningJobs(ctx)
	if err != nil {
		return stats, nil, err
	}
	for _, j := range expired {
		if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
			Outcome:      "LEASE_EXPIRED",
			ErrorCode:    pgtype.Text{String: "LEASE_EXPIRED", Valid: true},
			ErrorMessage: pgtype.Text{String: "Worker lease expired before completion", Valid: true},
			JobID:        j.ID,
			FenceToken:   j.FenceToken,
		}); err != nil {
			return stats, nil, err
		}
		nextState := StateDeadLetter
		dueAt := time.Now().UTC()
		if j.AttemptCount < j.MaxAttempts {
			nextState = StateRetryWait
			dueAt = dueAt.Add(RetryDelay(j.AttemptCount, nil))
		}
		rec, err := tx.Queries().ReclaimExpiredJob(ctx, q.ReclaimExpiredJobParams{
			State: nextState,
			DueAt: pgtype.Timestamptz{Time: dueAt, Valid: true},
			ID:    j.ID,
		})
		if err != nil {
			if errors.Is(err, pgx.ErrNoRows) {
				continue
			}
			return stats, nil, err
		}
		stats.ExpiredReclaimed++
		if rec.State == StateDeadLetter {
			row, err := outbox.Enqueue(ctx, tx, "job.dead_lettered.v1", "JOB", rec.ID, rec.Version, nil, nil, rec.Traceparent, map[string]any{
				"job_id":        rec.ID,
				"stage":         rec.Stage,
				"attempt_count": rec.AttemptCount,
				"error_code":    "LEASE_EXPIRED",
			})
			if err != nil {
				return stats, nil, err
			}
			emitted = append(emitted, outbox.ToSSEEvent(row))
			if rec.EntityType == "DOCUMENT" {
				_, _ = tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
					Status:          "FAILED",
					RejectionReason: pgtype.Text{String: "LEASE_EXPIRED", Valid: true},
					RetentionState:  "ACTIVE",
					ID:              rec.EntityID,
				})
			}
		}
		diff, _ := json.Marshal(map[string]any{"state": rec.State, "fence_token": rec.FenceToken, "reason": "LEASE_EXPIRED"})
		if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
			TenantID:  tx.ID(),
			ActorID:   rec.RequestedBy,
			Action:    "reclaimExpiredJob",
			Entity:    "job",
			EntityID:  rec.ID,
			Version:   rec.Version,
			Reason:    "Expired lease reclaimed",
			Diff:      diff,
			RequestID: "dispatcher-reconciler",
			TraceID:   rec.TraceID,
		}); err != nil {
			return stats, nil, err
		}
	}

	promoted, err := tx.Queries().PromoteDueRetryJobs(ctx)
	if err != nil {
		return stats, nil, err
	}
	for _, p := range promoted {
		jid := p.ID
		qu := p.Queue
		row, err := outbox.Enqueue(ctx, tx, "job.dispatch.requested.v1", p.EntityType, p.EntityID, p.Version, &jid, &qu, p.Traceparent, map[string]any{
			"job_id":     p.ID,
			"stage":      p.Stage,
			"queue":      p.Queue,
			"generation": p.Generation,
		})
		if err != nil {
			return stats, nil, err
		}
		emitted = append(emitted, outbox.ToSSEEvent(row))
		stats.RetriesPromoted++
	}

	pending, err := tx.Queries().ListUnclaimedPendingJobsForRedrive(ctx, q.ListUnclaimedPendingJobsForRedriveParams{
		GraceSeconds:    graceSeconds,
		CooldownSeconds: cooldownSeconds,
	})
	if err != nil {
		return stats, nil, err
	}
	for _, p := range pending {
		jid := p.ID
		qu := p.Queue
		if _, err := outbox.Enqueue(ctx, tx, "job.dispatch.redrive.v1", p.EntityType, p.EntityID, p.Version, &jid, &qu, p.Traceparent, map[string]any{
			"job_id":     p.ID,
			"stage":      p.Stage,
			"queue":      p.Queue,
			"generation": p.Generation,
		}); err != nil {
			return stats, nil, err
		}
		if err := tx.Queries().MarkJobDispatched(ctx, p.ID); err != nil {
			return stats, nil, err
		}
		stats.PendingRedriven++
	}
	return stats, emitted, nil
}

func ViewFromInsertRow(r q.InsertJobRow) JobView {
	return buildJobView(r.ID, r.Version, r.EntityType, r.EntityID, r.RunID, r.Stage, r.ChunkID, r.Queue, r.State, r.Generation, r.FenceToken, r.AttemptCount, r.MaxAttempts, r.LeaseOwner, r.LeaseUntil, r.DueAt, r.LastDispatchedAt, r.InputHash, r.LastErrorCode, r.LastErrorMessage, r.TraceID, r.RequestedBy, r.CreatedAt, r.UpdatedAt)
}

func ViewFromEntityRow(r q.ListEntityJobsRow) JobView {
	return buildJobView(r.ID, r.Version, r.EntityType, r.EntityID, r.RunID, r.Stage, r.ChunkID, r.Queue, r.State, r.Generation, r.FenceToken, r.AttemptCount, r.MaxAttempts, r.LeaseOwner, r.LeaseUntil, r.DueAt, r.LastDispatchedAt, r.InputHash, r.LastErrorCode, r.LastErrorMessage, r.TraceID, r.RequestedBy, r.CreatedAt, r.UpdatedAt)
}

func viewFromListRow(r q.ListJobsRow) JobView {
	return buildJobView(r.ID, r.Version, r.EntityType, r.EntityID, r.RunID, r.Stage, r.ChunkID, r.Queue, r.State, r.Generation, r.FenceToken, r.AttemptCount, r.MaxAttempts, r.LeaseOwner, r.LeaseUntil, r.DueAt, r.LastDispatchedAt, r.InputHash, r.LastErrorCode, r.LastErrorMessage, r.TraceID, r.RequestedBy, r.CreatedAt, r.UpdatedAt)
}

func viewFromGetRow(r q.GetJobRow) JobView {
	return buildJobView(r.ID, r.Version, r.EntityType, r.EntityID, r.RunID, r.Stage, r.ChunkID, r.Queue, r.State, r.Generation, r.FenceToken, r.AttemptCount, r.MaxAttempts, r.LeaseOwner, r.LeaseUntil, r.DueAt, r.LastDispatchedAt, r.InputHash, r.LastErrorCode, r.LastErrorMessage, r.TraceID, r.RequestedBy, r.CreatedAt, r.UpdatedAt)
}

func viewFromRetryRow(r q.RetryJobRowRow) JobView {
	return buildJobView(r.ID, r.Version, r.EntityType, r.EntityID, r.RunID, r.Stage, r.ChunkID, r.Queue, r.State, r.Generation, r.FenceToken, r.AttemptCount, r.MaxAttempts, r.LeaseOwner, r.LeaseUntil, r.DueAt, r.LastDispatchedAt, r.InputHash, r.LastErrorCode, r.LastErrorMessage, r.TraceID, r.RequestedBy, r.CreatedAt, r.UpdatedAt)
}

func viewFromCancelRow(r q.CancelJobRowRow) JobView {
	return buildJobView(r.ID, r.Version, r.EntityType, r.EntityID, r.RunID, r.Stage, r.ChunkID, r.Queue, r.State, r.Generation, r.FenceToken, r.AttemptCount, r.MaxAttempts, r.LeaseOwner, r.LeaseUntil, r.DueAt, r.LastDispatchedAt, r.InputHash, r.LastErrorCode, r.LastErrorMessage, r.TraceID, r.RequestedBy, r.CreatedAt, r.UpdatedAt)
}

func buildJobView(id string, version int64, entityType, entityID, runID, stage, chunkID, queue, state string, generation int32, fenceToken int64, attemptCount, maxAttempts int32, leaseOwner pgtype.Text, leaseUntil, dueAt, lastDispatched pgtype.Timestamptz, inputHash string, lastErrCode, lastErrMsg pgtype.Text, traceID, requestedBy string, createdAt, updatedAt pgtype.Timestamptz) JobView {
	return JobView{
		ID:               id,
		Version:          version,
		EntityType:       entityType,
		EntityID:         entityID,
		RunID:            runID,
		Stage:            stage,
		ChunkID:          chunkID,
		Queue:            queue,
		State:            state,
		Generation:       generation,
		FenceToken:       fenceToken,
		AttemptCount:     attemptCount,
		MaxAttempts:      maxAttempts,
		LeaseOwner:       textPtr(leaseOwner),
		LeaseUntil:       tsPtr(leaseUntil),
		DueAt:            dueAt.Time.UTC().Format(time.RFC3339),
		LastDispatchedAt: tsPtr(lastDispatched),
		InputHash:        inputHash,
		LastErrorCode:    textPtr(lastErrCode),
		LastErrorMessage: textPtr(lastErrMsg),
		TraceID:          traceID,
		RequestedBy:      requestedBy,
		CreatedAt:        createdAt.Time.UTC().Format(time.RFC3339),
		UpdatedAt:        updatedAt.Time.UTC().Format(time.RFC3339),
	}
}

func attemptsView(rows []q.ListJobAttemptsRow) []AttemptView {
	out := make([]AttemptView, 0, len(rows))
	for _, r := range rows {
		out = append(out, AttemptView{
			ID:           r.ID,
			JobID:        r.JobID,
			AttemptNo:    r.AttemptNo,
			FenceToken:   r.FenceToken,
			WorkerID:     r.WorkerID,
			Outcome:      r.Outcome,
			ErrorCode:    textPtr(r.ErrorCode),
			ErrorMessage: textPtr(r.ErrorMessage),
			StartedAt:    r.StartedAt.Time.UTC().Format(time.RFC3339),
			FinishedAt:   tsPtr(r.FinishedAt),
		})
	}
	return out
}

func textVal(t pgtype.Text) string {
	if !t.Valid {
		return ""
	}
	return t.String
}

func textPtr(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	v := t.String
	return &v
}

func tsPtr(t pgtype.Timestamptz) *string {
	if !t.Valid {
		return nil
	}
	v := t.Time.UTC().Format(time.RFC3339)
	return &v
}

func validJobState(s string) bool {
	switch s {
	case StatePending, StateRunning, StateRetryWait, StateSucceeded, StateDeadLetter, StateCancelled:
		return true
	default:
		return false
	}
}

func validJobStage(s string) bool {
	switch s {
	case "DOCUMENT_SCAN", "DOCUMENT_EXTRACT", "MATCH_ROWS", "CATALOG_INDEX_REBUILD",
		"DOCUMENT_PARSE_CHUNK", "DOCUMENT_EXTRACT_CHUNK", "DOCUMENT_MATCH_CHUNK", "DOCUMENT_FINALIZE",
		"CATALOG_IMPORT", "INDEX_BATCH", "INDEX_PROMOTE", "REPORT_EXPORT", "EVAL_SHARD":
		return true
	default:
		return false
	}
}

func validQueue(s string) bool {
	switch s {
	case "scan", "ocr", "extract", "match", "index", "general", "eval":
		return true
	default:
		return false
	}
}
