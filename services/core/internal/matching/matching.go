package matching

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

const (
	StageMatchRows = "MATCH_ROWS"
	QueueMatch     = "match"
)

type MatchCandidateView struct {
	SkuID            string          `json:"skuId"`
	SkuRevisionID    string          `json:"skuRevisionId"`
	SkuCode          string          `json:"skuCode"`
	SkuRevisionNo    int64           `json:"skuRevisionNo"`
	Brand            string          `json:"brand"`
	ExactMatch       bool            `json:"exactMatch"`
	Bm25Rank         *int32          `json:"bm25Rank"`
	DenseRank        *int32          `json:"denseRank"`
	FuzzyRank        *int32          `json:"fuzzyRank"`
	RrfScoreBps      int32           `json:"rrfScoreBps"`
	RerankerScoreBps int32           `json:"rerankerScoreBps"`
	CalibratedPBps   *int32          `json:"calibratedPBps"`
	Gates            GateEvaluations `json:"gates"`
	EligibleForAuto  bool            `json:"eligibleForAuto"`
	RejectionReasons []string        `json:"rejectionReasons"`
}

type RowMatchResultView struct {
	RowID                 string               `json:"rowId"`
	RowRevisionID         string               `json:"rowRevisionId"`
	SourceRowKey          string               `json:"sourceRowKey"`
	Decision              string               `json:"decision"`
	DecisionReason        string               `json:"decisionReason"`
	SelectedSkuID         *string              `json:"selectedSkuId"`
	SelectedSkuRevisionID *string              `json:"selectedSkuRevisionId"`
	CalibratedPBps        *int32               `json:"calibratedPBps"`
	UsedExactFastPath     bool                 `json:"usedExactFastPath"`
	UsedSemanticRetrieval bool                 `json:"usedSemanticRetrieval"`
	ReasonCodes           []string             `json:"reasonCodes"`
	Candidates            []MatchCandidateView `json:"candidates"`
}

type MatchSummaryView struct {
	TotalRows             int32 `json:"totalRows"`
	AutoMatchedCount      int32 `json:"autoMatchedCount"`
	NeedsReviewCount      int32 `json:"needsReviewCount"`
	UnmatchedCount        int32 `json:"unmatchedCount"`
	RejectedConflictCount int32 `json:"rejectedConflictCount"`
	ManualMatchedCount    int32 `json:"manualMatchedCount"`
	ExcludedCount         int32 `json:"excludedCount"`
	RetrievalDegraded     bool  `json:"retrievalDegraded"`
}

type DocumentMatchesView struct {
	DocumentID            string               `json:"documentId"`
	RunID                 *string              `json:"runId"`
	PolicyVersion         string               `json:"policyVersion"`
	IndexGeneration       *string              `json:"indexGeneration"`
	CalibratedAutoEnabled bool                 `json:"calibratedAutoEnabled"`
	Summary               MatchSummaryView     `json:"summary"`
	Rows                  []RowMatchResultView `json:"rows"`
}

type RematchInput struct {
	Reason string `json:"reason"`
}

type DocumentMatchResultInput struct {
	Observations      []jobs.StageObservation `json:"observations"`
	JobID             string                  `json:"jobId"`
	RunID             string                  `json:"runId"`
	WorkerID          string                  `json:"workerId"`
	FenceToken        int64                   `json:"fenceToken"`
	InputHash         string                  `json:"inputHash"`
	PolicyVersion     string                  `json:"policyVersion"`
	IndexGeneration   *string                 `json:"indexGeneration"`
	RetrievalDegraded bool                    `json:"retrievalDegraded"`
	ModelVersion      string                  `json:"modelVersion"`
	Rows              []RowMatchResultView    `json:"rows"`
}

type DocumentMatchRecordedView struct {
	DocumentID     string           `json:"documentId"`
	DocumentStatus string           `json:"documentStatus"`
	MatchRunID     string           `json:"matchRunId"`
	JobID          string           `json:"jobId"`
	JobState       string           `json:"jobState"`
	Summary        MatchSummaryView `json:"summary"`
}

func CalibratedAutoEnabled() bool {
	return strings.EqualFold(strings.TrimSpace(os.Getenv("CALIBRATED_AUTO_ENABLED")), "true")
}

func EnqueueMatchJob(ctx context.Context, tx *db.TenantTx, docID, docRunID string, docVersion int64, actorID, traceID, traceparent string, generation int32) (q.InsertJobRow, error) {
	tp := outbox.NormalizeTraceparent(traceparent)
	h := sha256.Sum256([]byte(fmt.Sprintf("match:v1:%s:%s:%s:%d", docID, docRunID, PolicyVersionV1, generation)))
	inputHash := hex.EncodeToString(h[:])
	extRows, err := tx.Queries().ListExtractedRowsByRun(ctx, docRunID)
	if err != nil {
		return q.InsertJobRow{}, err
	}
	if len(extRows) == 0 || extRows[0].DocumentID != docID {
		return q.InsertJobRow{}, command.Problem("INVALID_STATE", 409)
	}
	payloadRows := make([]map[string]any, 0, len(extRows))
	for _, er := range extRows {
		payloadRows = append(payloadRows, map[string]any{
			"rowId":                er.ID,
			"rowRevisionId":        er.RowRevisionID,
			"sourceRowKey":         er.SourceRowKey,
			"ordinal":              er.Ordinal,
			"rawName":              textPtr(er.RawName),
			"normalizedName":       textPtr(er.NormalizedName),
			"supplierSku":          textPtr(er.SupplierSku),
			"barcode":              textPtr(er.Barcode),
			"brand":                textPtr(er.Brand),
			"ingredientsRaw":       er.IngredientsRaw,
			"strengthRaw":          er.StrengthRaw,
			"dosageForm":           textPtr(er.DosageForm),
			"route":                textPtr(er.Route),
			"releaseType":          textPtr(er.ReleaseType),
			"manufacturer":         textPtr(er.Manufacturer),
			"packRaw":              textPtr(er.PackRaw),
			"orderUnit":            textPtr(er.OrderUnit),
			"evidenceIds":          er.EvidenceIds,
			"issues":               er.Issues,
			"promptInjectionFlags": er.PromptInjectionFlags,
		})
	}
	payload, _ := json.Marshal(map[string]any{
		"document_id":             docID,
		"run_id":                  docRunID,
		"policy_version":          PolicyVersionV1,
		"calibrated_auto_enabled": CalibratedAutoEnabled(),
		"generation":              generation,
		"rows":                    payloadRows,
	})
	jobRow, err := tx.Queries().InsertJob(ctx, q.InsertJobParams{
		TenantID:    tx.ID(),
		EntityType:  "DOCUMENT",
		EntityID:    docID,
		RunID:       docRunID,
		Stage:       StageMatchRows,
		ChunkID:     "0",
		Queue:       QueueMatch,
		Generation:  generation,
		MaxAttempts: jobs.DefaultMaxAttempts,
		DueAt:       pgtype.Timestamptz{Time: time.Now().UTC(), Valid: true},
		InputHash:   inputHash,
		Payload:     payload,
		TraceID:     traceID,
		Traceparent: tp,
		RequestedBy: actorID,
	})
	if err != nil {
		return q.InsertJobRow{}, err
	}
	jid := jobRow.ID
	qu := QueueMatch
	if _, err := outbox.Enqueue(ctx, tx, "job.dispatch.requested.v1", "DOCUMENT", docID, docVersion, &jid, &qu, tp, map[string]any{
		"document_id": docID,
		"run_id":      docRunID,
		"job_id":      jobRow.ID,
		"stage":       StageMatchRows,
		"queue":       QueueMatch,
		"generation":  generation,
	}); err != nil {
		return q.InsertJobRow{}, err
	}
	return jobRow, nil
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, traceID, traceparent string) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "getDocumentMatches":
		res, err := getDocumentMatches(ctx, tx, req.ID)
		return res, nil, err
	case "rematchDocument":
		res, err := rematchDocument(ctx, tx, req, traceID, traceparent)
		return res, nil, err
	case "getCatalogIndexStatus":
		res, err := getCatalogIndexStatus(ctx, tx)
		return res, nil, err
	case "rebuildCatalogIndex":
		res, err := rebuildCatalogIndex(ctx, tx, req, traceID, traceparent)
		return res, nil, err
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func getDocumentMatches(ctx context.Context, tx *db.TenantTx, docID string) (command.Result, error) {
	doc, err := tx.Queries().GetDocument(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	run, err := tx.Queries().GetCurrentMatchRun(ctx, docID)
	if errors.Is(err, pgx.ErrNoRows) {
		return command.Item(doc.ID, doc.Version, DocumentMatchesView{
			DocumentID:            doc.ID,
			RunID:                 nil,
			PolicyVersion:         PolicyVersionV1,
			IndexGeneration:       nil,
			CalibratedAutoEnabled: CalibratedAutoEnabled(),
			Summary:               MatchSummaryView{},
			Rows:                  []RowMatchResultView{},
		})
	}
	if err != nil {
		return command.Result{}, err
	}
	decRows, err := tx.Queries().ListMatchDecisionsByRun(ctx, run.ID)
	if err != nil {
		return command.Result{}, err
	}
	candRows, err := tx.Queries().ListMatchCandidatesByRun(ctx, run.ID)
	if err != nil {
		return command.Result{}, err
	}
	candsByRow := make(map[string][]MatchCandidateView)
	for _, c := range candRows {
		var gates GateEvaluations
		_ = json.Unmarshal(c.Gates, &gates)
		reasons := c.RejectionReasons
		if reasons == nil {
			reasons = []string{}
		}
		candsByRow[c.RowID] = append(candsByRow[c.RowID], MatchCandidateView{
			SkuID:            c.SkuID,
			SkuRevisionID:    c.SkuRevisionID,
			SkuCode:          c.SkuCode,
			SkuRevisionNo:    c.SkuRevisionNo,
			Brand:            c.Brand,
			ExactMatch:       c.ExactMatch,
			Bm25Rank:         int4Ptr(c.Bm25Rank),
			DenseRank:        int4Ptr(c.DenseRank),
			FuzzyRank:        int4Ptr(c.FuzzyRank),
			RrfScoreBps:      c.RrfScoreBps,
			RerankerScoreBps: c.RerankerScoreBps,
			CalibratedPBps:   int4Ptr(c.CalibratedPBps),
			Gates:            gates,
			EligibleForAuto:  c.EligibleForAuto,
			RejectionReasons: reasons,
		})
	}
	rows := make([]RowMatchResultView, 0, len(decRows))
	for _, d := range decRows {
		cands := candsByRow[d.RowID]
		if cands == nil {
			cands = []MatchCandidateView{}
		}
		reasons := d.ReasonCodes
		if reasons == nil {
			reasons = []string{}
		}
		rows = append(rows, RowMatchResultView{
			RowID:                 d.RowID,
			RowRevisionID:         d.RowRevisionID,
			SourceRowKey:          d.SourceRowKey,
			Decision:              d.Decision,
			DecisionReason:        d.DecisionReason,
			SelectedSkuID:         uuidPtr(d.SelectedSkuID),
			SelectedSkuRevisionID: uuidPtr(d.SelectedSkuRevisionID),
			CalibratedPBps:        int4Ptr(d.CalibratedPBps),
			UsedExactFastPath:     d.UsedExactFastPath,
			UsedSemanticRetrieval: d.UsedSemanticRetrieval,
			ReasonCodes:           reasons,
			Candidates:            cands,
		})
	}
	runID := run.DocumentRunID
	return command.Item(doc.ID, doc.Version, DocumentMatchesView{
		DocumentID:            doc.ID,
		RunID:                 &runID,
		PolicyVersion:         run.PolicyVersion,
		IndexGeneration:       textPtr(run.IndexGeneration),
		CalibratedAutoEnabled: run.CalibratedAutoEnabled,
		Summary: MatchSummaryView{
			TotalRows:             run.TotalRows,
			AutoMatchedCount:      run.AutoMatchedCount,
			NeedsReviewCount:      run.NeedsReviewCount,
			UnmatchedCount:        run.UnmatchedCount,
			RejectedConflictCount: run.RejectedConflictCount,
			ManualMatchedCount:    run.ManualMatchedCount,
			ExcludedCount:         run.ExcludedCount,
			RetrievalDegraded:     run.RetrievalDegraded,
		},
		Rows: rows,
	})
}

func rematchDocument(ctx context.Context, tx *db.TenantTx, req command.Request, traceID, traceparent string) (command.Result, error) {
	var in RematchInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	if reason := strings.TrimSpace(in.Reason); reason == "" || len(reason) > 240 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if doc.Version != req.Version {
		return command.Result{}, command.Stale(doc.Version)
	}
	if !matchableStatus(doc.Status) {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	maxGen, err := tx.Queries().MaxJobGenerationForEntityStage(ctx, q.MaxJobGenerationForEntityStageParams{
		EntityID: doc.ID,
		Stage:    StageMatchRows,
	})
	if err != nil {
		return command.Result{}, err
	}
	currentRunID, err := tx.Queries().CurrentMatchInputRun(ctx, q.CurrentMatchInputRunParams{DocumentID: doc.ID, Generation: maxGen})
	if errors.Is(err, pgx.ErrNoRows) {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if err != nil {
		return command.Result{}, err
	}
	jobRow, err := EnqueueMatchJob(ctx, tx, doc.ID, currentRunID, doc.Version, req.Actor, traceID, traceparent, maxGen+1)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(jobRow.ID, jobRow.Version, jobs.ViewFromInsertRow(jobRow))
}

func matchBatch(docID string, rows []q.ListExtractedRowsByRunRow, results []RowMatchResultView) []*q.ListExtractedRowsByRunRow {
	if len(rows) == 0 || len(rows) != len(results) {
		return nil
	}
	remaining := make(map[string]*q.ListExtractedRowsByRunRow, len(rows))
	for i := range rows {
		remaining[rows[i].ID] = &rows[i]
	}
	ordered := make([]*q.ListExtractedRowsByRunRow, len(results))
	for i, result := range results {
		row := remaining[result.RowID]
		if row == nil || row.DocumentID != docID || row.RowRevisionID != result.RowRevisionID || row.SourceRowKey != result.SourceRowKey {
			return nil
		}
		ordered[i] = row
		delete(remaining, result.RowID)
	}
	return ordered
}

func RecordMatchResult(ctx context.Context, tx *db.TenantTx, docID, requestID, traceparent string, in DocumentMatchResultInput) (DocumentMatchRecordedView, int64, []events.Event, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	if uuid.Validate(in.JobID) != nil || uuid.Validate(in.RunID) != nil || in.WorkerID == "" || in.FenceToken < 1 || in.InputHash == "" || strings.TrimSpace(in.ModelVersion) == "" {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if strings.TrimSpace(in.PolicyVersion) != PolicyVersionV1 {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
	}
	curJob, err := tx.Queries().LockJobWithClock(ctx, in.JobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return DocumentMatchRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if curJob.EntityID != docID || curJob.RunID != in.RunID || curJob.Stage != StageMatchRows {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("CONFLICT", 409)
	}
	if fail := jobs.ValidateActiveLease(curJob.State, textVal(curJob.LeaseOwner), in.WorkerID, curJob.FenceToken, in.FenceToken, curJob.LeaseValid); fail != nil {
		return DocumentMatchRecordedView{}, 0, nil, fail
	}
	metrics, bad := jobs.ObservationMetrics(curJob.Stage, in.Observations)
	if bad != nil {
		return DocumentMatchRecordedView{}, 0, nil, bad
	}
	if curJob.InputHash != in.InputHash {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("INPUT_HASH_MISMATCH", 409)
	}
	// Review corrections and decisions also lock the task before the document.
	tasks, err := tx.Queries().LockMatchReviewTasks(ctx, docID)
	if err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, docID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return DocumentMatchRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	currentRun, err := tx.Queries().CurrentMatchInputRun(ctx, q.CurrentMatchInputRunParams{DocumentID: docID, Generation: curJob.Generation})
	if errors.Is(err, pgx.ErrNoRows) {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("INVALID_STATE", 409)
	}
	if err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	currentRows, err := tx.Queries().ListExtractedRowsByRun(ctx, currentRun)
	if err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if !currentMatchInput(doc.Status, in.RunID, currentRun, curJob.Payload, currentRows) {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("INVALID_STATE", 409)
	}
	ordered := matchBatch(docID, currentRows, in.Rows)
	if ordered == nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
	}
	calibratedEnabled := CalibratedAutoEnabled()
	var summary MatchSummaryView
	summary.TotalRows = int32(len(in.Rows))
	summary.RetrievalDegraded = in.RetrievalDegraded
	prior := make(map[string]q.LockMatchReviewTasksRow, len(tasks))
	for _, t := range tasks {
		prior[t.RowID] = t
	}
	results := make([]RowMatchResultView, len(in.Rows))
	preserved := make([]bool, len(in.Rows))

	// Authoritative Go Core gate & policy validation before any write.
	for i, r := range in.Rows {
		if !validDecision(r.Decision) {
			return DocumentMatchRecordedView{}, 0, nil, command.Problem("INVALID", 422)
		}
		rowRev := ordered[i]
		var selectedCand *MatchCandidateView
		for i := range r.Candidates {
			c := r.Candidates[i]
			if uuid.Validate(c.SkuID) != nil || uuid.Validate(c.SkuRevisionID) != nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("INVALID", 422)
			}
			gSum := SummarizeGates(c.Gates)
			if c.EligibleForAuto && !gSum.AllPassed {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			if r.SelectedSkuID != nil && *r.SelectedSkuID == c.SkuID && r.SelectedSkuRevisionID != nil && *r.SelectedSkuRevisionID == c.SkuRevisionID {
				selectedCand = &r.Candidates[i]
			}
		}
		results[i], preserved[i] = preserveReview(r, prior[r.RowID])
		if results[i].Decision == "AUTO_MATCHED" {
			if r.SelectedSkuID == nil || r.SelectedSkuRevisionID == nil || uuid.Validate(*r.SelectedSkuID) != nil || uuid.Validate(*r.SelectedSkuRevisionID) != nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			skuRev, serr := tx.Queries().GetSkuRevisionForGateCheck(ctx, q.GetSkuRevisionForGateCheckParams{
				ID:   *r.SelectedSkuID,
				ID_2: *r.SelectedSkuRevisionID,
			})
			if serr != nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			if skuRev.Status != "ACTIVE" || !skuRev.RevisionActive || !skuRev.IsCurrentRevision {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			if len(rowRev.EvidenceIds) == 0 {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			if selectedCand == nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			gSum := SummarizeGates(selectedCand.Gates)
			if !gSum.AllPassed || !selectedCand.EligibleForAuto {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			sqlGateSum, _, sqlErr := VerifyRowAgainstSKUFromSQL(ctx, tx, SQLRowIdentity{
				SupplierID:           doc.SupplierID.String(),
				RawName:              textVal(rowRev.RawName),
				SupplierSku:          textVal(rowRev.SupplierSku),
				Barcode:              textVal(rowRev.Barcode),
				Brand:                textVal(rowRev.Brand),
				IngredientsRaw:       rowRev.IngredientsRaw,
				StrengthRaw:          rowRev.StrengthRaw,
				DosageForm:           textVal(rowRev.DosageForm),
				Route:                textVal(rowRev.Route),
				ReleaseType:          textVal(rowRev.ReleaseType),
				Manufacturer:         textVal(rowRev.Manufacturer),
				PackRaw:              textVal(rowRev.PackRaw),
				OrderUnit:            textVal(rowRev.OrderUnit),
				EvidenceIds:          rowRev.EvidenceIds,
				Issues:               rowRev.Issues,
				PromptInjectionFlags: rowRev.PromptInjectionFlags,
			}, *r.SelectedSkuID, *r.SelectedSkuRevisionID, false)
			if sqlErr != nil || !sqlGateSum.AllPassed {
				slog.Warn("match result rejected by SQL gate verification", "document_id", docID, "row_id", r.RowID, "sku_id", *r.SelectedSkuID, "err", sqlErr, "failed_gates", sqlGateSum.FailedGates, "gates", sqlGateSum.Gates)
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
			}
			if !calibratedEnabled {
				if !r.UsedExactFastPath || !selectedCand.ExactMatch || sqlGateSum.Gates.G01 != VerdictPass || r.CalibratedPBps != nil {
					return DocumentMatchRecordedView{}, 0, nil, command.Problem("MATCH_POLICY_MISMATCH", 422)
				}
			}
		}
		switch results[i].Decision {
		case "MANUAL_MATCHED":
			summary.ManualMatchedCount++
		case "EXCLUDED":
			summary.ExcludedCount++
		case "AUTO_MATCHED":
			summary.AutoMatchedCount++
		case "NEEDS_REVIEW":
			summary.NeedsReviewCount++
		case "UNMATCHED":
			summary.UnmatchedCount++
		case "REJECTED_CONFLICT":
			summary.RejectedConflictCount++
		}
	}

	if err := tx.Queries().ClearCurrentMatchRuns(ctx, docID); err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if err := tx.Queries().ClearCurrentMatchDecisionsForDocument(ctx, docID); err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	matchRunID := uuid.NewString()
	_, err = tx.Queries().InsertMatchRun(ctx, q.InsertMatchRunParams{
		ID:                    matchRunID,
		TenantID:              tx.ID(),
		DocumentID:            docID,
		DocumentRunID:         in.RunID,
		JobID:                 in.JobID,
		PolicyVersion:         PolicyVersionV1,
		IndexGeneration:       toPGText(in.IndexGeneration),
		ModelVersion:          strings.TrimSpace(in.ModelVersion),
		CalibratedAutoEnabled: calibratedEnabled,
		RetrievalDegraded:     in.RetrievalDegraded,
		TotalRows:             summary.TotalRows,
		AutoMatchedCount:      summary.AutoMatchedCount,
		NeedsReviewCount:      summary.NeedsReviewCount,
		UnmatchedCount:        summary.UnmatchedCount,
		RejectedConflictCount: summary.RejectedConflictCount,
		ManualMatchedCount:    summary.ManualMatchedCount,
		ExcludedCount:         summary.ExcludedCount,
	})
	if err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	for i, r := range results {
		for idx, c := range r.Candidates {
			gatesJSON, _ := json.Marshal(c.Gates)
			rej := c.RejectionReasons
			if rej == nil {
				rej = []string{}
			}
			if err := tx.Queries().InsertMatchCandidate(ctx, q.InsertMatchCandidateParams{
				TenantID:         tx.ID(),
				MatchRunID:       matchRunID,
				RowID:            r.RowID,
				RowRevisionID:    r.RowRevisionID,
				SkuID:            c.SkuID,
				SkuRevisionID:    c.SkuRevisionID,
				SkuCode:          c.SkuCode,
				SkuRevisionNo:    c.SkuRevisionNo,
				Brand:            c.Brand,
				ExactMatch:       c.ExactMatch,
				Bm25Rank:         toPGInt4(c.Bm25Rank),
				DenseRank:        toPGInt4(c.DenseRank),
				FuzzyRank:        toPGInt4(c.FuzzyRank),
				RrfScoreBps:      c.RrfScoreBps,
				RerankerScoreBps: c.RerankerScoreBps,
				CalibratedPBps:   toPGInt4(c.CalibratedPBps),
				Gates:            gatesJSON,
				EligibleForAuto:  c.EligibleForAuto,
				RejectionReasons: rej,
				RankOrdinal:      int32(idx + 1),
			}); err != nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
			}
		}
		reasons := r.ReasonCodes
		if reasons == nil {
			reasons = []string{}
		}
		if err := tx.Queries().InsertMatchDecision(ctx, q.InsertMatchDecisionParams{
			TenantID:              tx.ID(),
			MatchRunID:            matchRunID,
			RowID:                 r.RowID,
			RowRevisionID:         r.RowRevisionID,
			SourceRowKey:          r.SourceRowKey,
			Decision:              r.Decision,
			DecisionReason:        r.DecisionReason,
			SelectedSkuID:         toPGUUID(r.SelectedSkuID),
			SelectedSkuRevisionID: toPGUUID(r.SelectedSkuRevisionID),
			CalibratedPBps:        toPGInt4(r.CalibratedPBps),
			UsedExactFastPath:     r.UsedExactFastPath,
			UsedSemanticRetrieval: r.UsedSemanticRetrieval,
			ReasonCodes:           reasons,
			PolicyVersion:         PolicyVersionV1,
		}); err != nil {
			return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		if preserved[i] {
			continue
		}
		disp := "NEEDS_REVIEW"
		if r.Decision == "AUTO_MATCHED" {
			disp = "MATCHED"
		}
		if err := tx.Queries().UpdateExtractedRowDisposition(ctx, q.UpdateExtractedRowDispositionParams{
			Disposition: disp,
			ID:          r.RowID,
		}); err != nil {
			return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		switch r.Decision {
		case "AUTO_MATCHED":
			if err := tx.Queries().ResolveReviewTaskByRowAutoMatch(ctx, q.ResolveReviewTaskByRowAutoMatchParams{
				RowRevisionID:         r.RowRevisionID,
				SelectedSkuID:         toPGUUID(r.SelectedSkuID),
				SelectedSkuRevisionID: toPGUUID(r.SelectedSkuRevisionID),
				RowID:                 r.RowID,
			}); err != nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
			}
		case "NEEDS_REVIEW", "UNMATCHED", "REJECTED_CONFLICT":
			priority := int32(100)
			if r.Decision == "REJECTED_CONFLICT" {
				priority = 50
			}
			if _, err := tx.Queries().UpsertReviewTaskFromMatch(ctx, q.UpsertReviewTaskFromMatchParams{
				TenantID:      tx.ID(),
				DocumentID:    docID,
				RowID:         r.RowID,
				RowRevisionID: r.RowRevisionID,
				SourceRowKey:  r.SourceRowKey,
				Priority:      priority,
				ReasonCodes:   reasons,
			}); err != nil {
				return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
			}
		}
	}

	nextDocStatus := "NEEDS_REVIEW"
	if summary.TotalRows > 0 && summary.NeedsReviewCount == 0 && summary.UnmatchedCount == 0 && summary.RejectedConflictCount == 0 {
		nextDocStatus = "READY"
	}
	updatedDoc, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
		Status:          nextDocStatus,
		RejectionReason: pgtype.Text{},
		RetentionState:  "ACTIVE",
		ID:              doc.ID,
	})
	if err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	resJSON, _ := json.Marshal(map[string]any{"match_run_id": matchRunID, "summary": summary})
	resDigest := sha256.Sum256(resJSON)
	comp, err := tx.Queries().CompleteJobRow(ctx, q.CompleteJobRowParams{
		ResultDigest: pgtype.Text{String: hex.EncodeToString(resDigest[:]), Valid: true},
		Result:       resJSON,
		ID:           in.JobID,
		LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
		FenceToken:   in.FenceToken,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return DocumentMatchRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
		}
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
		Outcome:    "SUCCEEDED",
		Metrics:    metrics,
		JobID:      in.JobID,
		FenceToken: in.FenceToken,
	}); err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "document.match.completed.v1", "DOCUMENT_RUN", in.RunID, updatedDoc.Version, nil, nil, tp, map[string]any{
		"document_id":             docID,
		"match_run_id":            matchRunID,
		"job_id":                  in.JobID,
		"policy_version":          PolicyVersionV1,
		"auto_matched_count":      summary.AutoMatchedCount,
		"needs_review_count":      summary.NeedsReviewCount,
		"rejected_conflict_count": summary.RejectedConflictCount,
	})
	if err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	diff, _ := json.Marshal(map[string]any{"match_run_id": matchRunID, "status": nextDocStatus, "auto": summary.AutoMatchedCount, "review": summary.NeedsReviewCount, "conflict": summary.RejectedConflictCount})
	if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
		TenantID:  tx.ID(),
		ActorID:   curJob.RequestedBy,
		Action:    "recordDocumentMatchResult",
		Entity:    "document",
		EntityID:  docID,
		Version:   updatedDoc.Version,
		Reason:    "Product matching completed",
		Diff:      diff,
		RequestID: requestID,
		TraceID:   curJob.TraceID,
	}); err != nil {
		return DocumentMatchRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	return DocumentMatchRecordedView{
		DocumentID:     docID,
		DocumentStatus: updatedDoc.Status,
		MatchRunID:     matchRunID,
		JobID:          in.JobID,
		JobState:       comp.State,
		Summary:        summary,
	}, updatedDoc.Version, []events.Event{outbox.ToSSEEvent(obRow)}, nil
}

func validDecision(s string) bool {
	switch s {
	case "AUTO_MATCHED", "NEEDS_REVIEW", "UNMATCHED", "REJECTED_CONFLICT":
		return true
	default:
		return false
	}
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

func int4Ptr(v pgtype.Int4) *int32 {
	if !v.Valid {
		return nil
	}
	x := v.Int32
	return &x
}

func toPGText(s *string) pgtype.Text {
	if s == nil {
		return pgtype.Text{}
	}
	return pgtype.Text{String: *s, Valid: true}
}

func toPGInt4(v *int32) pgtype.Int4 {
	if v == nil {
		return pgtype.Int4{}
	}
	return pgtype.Int4{Int32: *v, Valid: true}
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
