package review

import (
	"context"
	"encoding/json"
	"errors"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/documents"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

var vndStringPattern = regexp.MustCompile(`^(0|[1-9][0-9]{0,18})$`)

type ReviewTaskView struct {
	ID                    string   `json:"id"`
	Version               int64    `json:"version"`
	DocumentID            string   `json:"documentId"`
	DocumentFilename      string   `json:"documentFilename"`
	RowID                 string   `json:"rowId"`
	RowRevisionID         string   `json:"rowRevisionId"`
	SourceRowKey          string   `json:"sourceRowKey"`
	Status                string   `json:"status"`
	Priority              int32    `json:"priority"`
	ReasonCodes           []string `json:"reasonCodes"`
	ClaimedBy             *string  `json:"claimedBy"`
	ClaimedByName         *string  `json:"claimedByName"`
	LeaseUntil            *string  `json:"leaseUntil"`
	SelectedSkuID         *string  `json:"selectedSkuId"`
	SelectedSkuRevisionID *string  `json:"selectedSkuRevisionId"`
	ExclusionCode         *string  `json:"exclusionCode"`
	ResolutionReason      *string  `json:"resolutionReason"`
	ResolvedBy            *string  `json:"resolvedBy"`
	ResolvedAt            *string  `json:"resolvedAt"`
	CreatedAt             string   `json:"createdAt"`
	UpdatedAt             string   `json:"updatedAt"`
}

type ReviewActionView struct {
	ID            string         `json:"id"`
	TaskID        string         `json:"taskId"`
	ActorID       string         `json:"actorId"`
	ActionType    string         `json:"actionType"`
	RowRevisionID *string        `json:"rowRevisionId"`
	SelectedSkuID *string        `json:"selectedSkuId"`
	Reason        string         `json:"reason"`
	Metadata      map[string]any `json:"metadata"`
	CreatedAt     string         `json:"createdAt"`
}

type ReviewTaskDetailView struct {
	Task            ReviewTaskView                `json:"task"`
	Document        documents.DocumentView        `json:"document"`
	Row             documents.ExtractedRow        `json:"row"`
	Revisions       []documents.ExtractedRow      `json:"revisions"`
	EvidenceAnchors []documents.EvidenceAnchor    `json:"evidenceAnchors"`
	MatchCandidates []matching.MatchCandidateView `json:"matchCandidates"`
	Actions         []ReviewActionView            `json:"actions"`
}

type ReviewClaimInput struct {
	LeaseMinutes int32 `json:"leaseMinutes"`
}

type ReviewActionReasonInput struct {
	Reason string `json:"reason"`
}

type RowCorrectionInput struct {
	RawName        *string  `json:"rawName"`
	NormalizedName *string  `json:"normalizedName"`
	SupplierSku    *string  `json:"supplierSku"`
	Barcode        *string  `json:"barcode"`
	Brand          *string  `json:"brand"`
	IngredientsRaw []string `json:"ingredientsRaw"`
	StrengthRaw    []string `json:"strengthRaw"`
	DosageForm     *string  `json:"dosageForm"`
	Route          *string  `json:"route"`
	ReleaseType    *string  `json:"releaseType"`
	Manufacturer   *string  `json:"manufacturer"`
	PackRaw        *string  `json:"packRaw"`
	QtyPacks       *int32   `json:"qtyPacks"`
	OrderUnit      *string  `json:"orderUnit"`
	UnitPriceVnd   *string  `json:"unitPriceVnd"`
	PriceBasis     *string  `json:"priceBasis"`
	TaxBps         *int32   `json:"taxBps"`
	EvidenceIDs    []string `json:"evidenceIds"`
	Reason         string   `json:"reason"`
	TriggerRematch bool     `json:"triggerRematch"`
}

type RowCorrectionResultView struct {
	Task         ReviewTaskView         `json:"task"`
	Row          documents.ExtractedRow `json:"row"`
	RematchJobID *string                `json:"rematchJobId"`
}

type ReviewDecisionInput struct {
	Decision      string  `json:"decision"`
	SkuID         *string `json:"skuId"`
	ExclusionCode *string `json:"exclusionCode"`
	Reason        string  `json:"reason"`
}

type ReviewDecisionResultView struct {
	Task                  ReviewTaskView `json:"task"`
	DocumentStatus        string         `json:"documentStatus"`
	Decision              string         `json:"decision"`
	SelectedSkuID         *string        `json:"selectedSkuId"`
	SelectedSkuRevisionID *string        `json:"selectedSkuRevisionId"`
	FailedGates           []string       `json:"failedGates"`
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, traceID, traceparent string) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "listReviewTasks":
		res, err := listReviewTasks(ctx, tx, req)
		return res, nil, err
	case "getReviewTask":
		res, err := getReviewTask(ctx, tx, req)
		return res, nil, err
	case "claimReviewTask":
		res, err := claimReviewTask(ctx, tx, req)
		return res, nil, err
	case "releaseReviewTask":
		res, err := releaseReviewTask(ctx, tx, req)
		return res, nil, err
	case "correctReviewRow":
		res, err := correctReviewRow(ctx, tx, req, traceID, traceparent)
		return res, nil, err
	case "decideReviewTask":
		return decideReviewTask(ctx, tx, req, traceparent)
	case "applyDocument":
		return applyDocument(ctx, tx, req, traceparent)
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func listReviewTasks(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if statusFilter != "" {
		switch statusFilter {
		case "OPEN", "IN_PROGRESS", "RESOLVED_MATCH", "RESOLVED_EXCLUDED", "ESCALATED", "SUPERSEDED":
		default:
			return command.Result{}, command.Problem("INVALID", 422)
		}
	}
	docFilter := strings.TrimSpace(req.Filters.Get("documentId"))
	if docFilter != "" && uuid.Validate(docFilter) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	assignedFilter := ""
	switch strings.ToLower(strings.TrimSpace(req.Filters.Get("assignedToMe"))) {
	case "", "false":
	case "true":
		assignedFilter = req.Actor
	default:
		return command.Result{}, command.Problem("INVALID", 422)
	}
	qText := strings.TrimSpace(req.Filters.Get("q"))
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListReviewTasks(ctx, q.ListReviewTasksParams{
		StatusFilter:     statusFilter,
		DocumentIDFilter: docFilter,
		AssignedToUserID: assignedFilter,
		QueryText:        qText,
		AfterID:          after,
		PageSize:         limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(taskViewFromListRow(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func getReviewTask(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	tRow, err := tx.Queries().GetReviewTaskByID(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	doc, err := tx.Queries().GetDocument(ctx, tRow.DocumentID)
	if err != nil {
		return command.Result{}, err
	}
	curRow, err := tx.Queries().GetExtractedRowByID(ctx, tRow.RowID)
	if err != nil {
		return command.Result{}, err
	}
	revRows, err := tx.Queries().ListRowRevisionsByRowID(ctx, tRow.RowID)
	if err != nil {
		return command.Result{}, err
	}
	revisions := make([]documents.ExtractedRow, 0, len(revRows))
	for _, rr := range revRows {
		revisions = append(revisions, extractedRowFromRevisionRow(rr))
	}
	anchors := []documents.EvidenceAnchor{}
	runs, rerr := tx.Queries().ListDocumentRuns(ctx, tRow.DocumentID)
	if rerr == nil {
		for _, run := range runs {
			if run.ID == curRow.RunID {
				_ = json.Unmarshal(run.EvidenceAnchors, &anchors)
				break
			}
		}
	}
	if anchors == nil {
		anchors = []documents.EvidenceAnchor{}
	}
	cands, err := matching.MatchCandidatesForRow(ctx, tx, tRow.DocumentID, tRow.RowID)
	if err != nil {
		return command.Result{}, err
	}
	actRows, err := tx.Queries().ListReviewActionsByTask(ctx, tRow.ID)
	if err != nil {
		return command.Result{}, err
	}
	actions := make([]ReviewActionView, 0, len(actRows))
	for _, a := range actRows {
		actions = append(actions, actionViewFromRow(a))
	}
	detail := ReviewTaskDetailView{
		Task:            taskViewFromGetRow(tRow),
		Document:        documents.DocViewFromGet(doc),
		Row:             extractedRowFromGetRow(curRow),
		Revisions:       revisions,
		EvidenceAnchors: anchors,
		MatchCandidates: cands,
		Actions:         actions,
	}
	return command.Item(tRow.ID, tRow.Version, detail)
}

func claimReviewTask(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	in := ReviewClaimInput{LeaseMinutes: 15}
	if len(req.Body) > 0 {
		if err := command.Decode(req.Body, &in); err != nil {
			return command.Result{}, err
		}
	}
	if in.LeaseMinutes == 0 {
		in.LeaseMinutes = 15
	}
	if in.LeaseMinutes < 1 || in.LeaseMinutes > 120 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	task, err := tx.Queries().LockReviewTaskWithClock(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if task.Status == "RESOLVED_MATCH" || task.Status == "RESOLVED_EXCLUDED" || task.Status == "SUPERSEDED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if task.LeaseActive.Bool && task.ClaimedBy.Valid && uuidVal(task.ClaimedBy) != req.Actor {
		return command.Result{}, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}
	if task.Version != req.Version {
		return command.Result{}, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}
	actorUUID, err := parsePGUUID(req.Actor)
	if err != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if _, err := tx.Queries().ClaimReviewTask(ctx, q.ClaimReviewTaskParams{
		ClaimedBy: actorUUID,
		Column2:   in.LeaseMinutes,
		ID:        task.ID,
	}); err != nil {
		return command.Result{}, err
	}
	meta, _ := json.Marshal(map[string]any{"leaseMinutes": in.LeaseMinutes})
	if _, err := tx.Queries().InsertReviewAction(ctx, q.InsertReviewActionParams{
		TenantID:      tx.ID(),
		TaskID:        task.ID,
		ActorID:       req.Actor,
		ActionType:    "CLAIMED",
		RowRevisionID: pgUUIDFromStr(task.RowRevisionID),
		Reason:        "Claimed review task",
		Metadata:      meta,
	}); err != nil {
		return command.Result{}, err
	}
	updated, err := tx.Queries().GetReviewTaskByID(ctx, task.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, taskViewFromGetRow(updated))
}

func releaseReviewTask(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ReviewActionReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	task, err := tx.Queries().LockReviewTaskWithClock(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if task.Version != req.Version {
		return command.Result{}, command.Stale(task.Version)
	}
	if task.Status != "IN_PROGRESS" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if task.LeaseActive.Bool && task.ClaimedBy.Valid && uuidVal(task.ClaimedBy) != req.Actor {
		return command.Result{}, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}
	if _, err := tx.Queries().ReleaseReviewTask(ctx, task.ID); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().InsertReviewAction(ctx, q.InsertReviewActionParams{
		TenantID:      tx.ID(),
		TaskID:        task.ID,
		ActorID:       req.Actor,
		ActionType:    "RELEASED",
		RowRevisionID: pgUUIDFromStr(task.RowRevisionID),
		Reason:        in.Reason,
		Metadata:      []byte(`{}`),
	}); err != nil {
		return command.Result{}, err
	}
	updated, err := tx.Queries().GetReviewTaskByID(ctx, task.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, taskViewFromGetRow(updated))
}

func correctReviewRow(ctx context.Context, tx *db.TenantTx, req command.Request, traceID, traceparent string) (command.Result, error) {
	var in RowCorrectionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	task, err := tx.Queries().LockReviewTaskWithClock(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if task.Status == "RESOLVED_MATCH" || task.Status == "RESOLVED_EXCLUDED" || task.Status == "SUPERSEDED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if task.LeaseActive.Bool && task.ClaimedBy.Valid && uuidVal(task.ClaimedBy) != req.Actor {
		return command.Result{}, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}
	if task.Version != req.Version {
		return command.Result{}, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}
	curRow, err := tx.Queries().GetExtractedRowByID(ctx, task.RowID)
	if err != nil {
		return command.Result{}, err
	}

	rawName := mergeText(curRow.RawName, in.RawName)
	normName := mergeText(curRow.NormalizedName, in.NormalizedName)
	supSku := mergeText(curRow.SupplierSku, in.SupplierSku)
	barcode := mergeText(curRow.Barcode, in.Barcode)
	brand := mergeText(curRow.Brand, in.Brand)
	dosageForm := mergeText(curRow.DosageForm, in.DosageForm)
	route := mergeText(curRow.Route, in.Route)
	releaseType := mergeText(curRow.ReleaseType, in.ReleaseType)
	manufacturer := mergeText(curRow.Manufacturer, in.Manufacturer)
	packRaw := mergeText(curRow.PackRaw, in.PackRaw)
	orderUnit := mergeText(curRow.OrderUnit, in.OrderUnit)
	priceBasis := mergeText(curRow.PriceBasis, in.PriceBasis)

	ingredients := curRow.IngredientsRaw
	if in.IngredientsRaw != nil {
		ingredients = in.IngredientsRaw
	}
	strengths := curRow.StrengthRaw
	if in.StrengthRaw != nil {
		strengths = in.StrengthRaw
	}
	evidenceIDs := curRow.EvidenceIds
	if len(in.EvidenceIDs) > 0 {
		evidenceIDs = in.EvidenceIDs
	}

	qtyPacks := curRow.QtyPacks
	if in.QtyPacks != nil {
		if *in.QtyPacks < 1 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		qtyPacks = pgtype.Int4{Int32: *in.QtyPacks, Valid: true}
	}
	taxBps := curRow.TaxBps
	if in.TaxBps != nil {
		if *in.TaxBps < 0 || *in.TaxBps > 10000 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		taxBps = pgtype.Int4{Int32: *in.TaxBps, Valid: true}
	}
	unitPrice := curRow.UnitPriceVnd
	if in.UnitPriceVnd != nil {
		s := strings.TrimSpace(*in.UnitPriceVnd)
		if !vndStringPattern.MatchString(s) {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		n, perr := strconv.ParseInt(s, 10, 64)
		if perr != nil || n < 0 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		unitPrice = pgtype.Int8{Int64: n, Valid: true}
	}

	nextRevNo := curRow.CurrentRevisionNo + 1
	insertedRev, err := tx.Queries().InsertRowRevision(ctx, q.InsertRowRevisionParams{
		TenantID:             tx.ID(),
		RowID:                curRow.ID,
		RevisionNo:           nextRevNo,
		RawName:              rawName,
		NormalizedName:       normName,
		SupplierSku:          supSku,
		Barcode:              barcode,
		Brand:                brand,
		IngredientsRaw:       nonNilStrings(ingredients),
		StrengthRaw:          nonNilStrings(strengths),
		DosageForm:           dosageForm,
		Route:                route,
		ReleaseType:          releaseType,
		Manufacturer:         manufacturer,
		PackRaw:              packRaw,
		LotNumber:            curRow.LotNumber,
		ExpiryDate:           curRow.ExpiryDate,
		QtyPacks:             qtyPacks,
		OrderUnit:            orderUnit,
		UnitPriceVnd:         unitPrice,
		PriceBasis:           priceBasis,
		TaxBps:               taxBps,
		LineTotalVnd:         curRow.LineTotalVnd,
		Notes:                curRow.Notes,
		Provenance:           "USER_VERIFIED",
		ConfidenceBps:        10000,
		EvidenceIds:          nonNilStrings(evidenceIDs),
		Warnings:             nonNilStrings(curRow.Warnings),
		Issues:               []string{},
		PromptInjectionFlags: nonNilStrings(curRow.PromptInjectionFlags),
	})
	if err != nil {
		return command.Result{}, err
	}
	if err := tx.Queries().AdvanceExtractedRowRevision(ctx, q.AdvanceExtractedRowRevisionParams{
		CurrentRevisionNo: nextRevNo,
		ID:                curRow.ID,
	}); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().UpdateReviewTaskRowRevision(ctx, q.UpdateReviewTaskRowRevisionParams{
		RowRevisionID: insertedRev.ID,
		ID:            task.ID,
	}); err != nil {
		return command.Result{}, err
	}

	var rematchJobID *string
	if in.TriggerRematch {
		doc, derr := tx.Queries().GetDocumentForUpdate(ctx, task.DocumentID)
		if derr != nil {
			return command.Result{}, derr
		}
		maxGen, gerr := tx.Queries().MaxJobGenerationForEntityStage(ctx, q.MaxJobGenerationForEntityStageParams{
			EntityID: doc.ID,
			Stage:    matching.StageMatchRows,
		})
		if gerr != nil {
			return command.Result{}, gerr
		}
		jobRow, jerr := matching.EnqueueMatchJob(ctx, tx, doc.ID, curRow.RunID, doc.Version, req.Actor, traceID, traceparent, maxGen+1)
		if jerr != nil {
			return command.Result{}, jerr
		}
		jid := jobRow.ID
		rematchJobID = &jid
	}

	meta, _ := json.Marshal(map[string]any{
		"revisionNo":     nextRevNo,
		"triggerRematch": in.TriggerRematch,
		"rematchJobId":   rematchJobID,
	})
	if _, err := tx.Queries().InsertReviewAction(ctx, q.InsertReviewActionParams{
		TenantID:      tx.ID(),
		TaskID:        task.ID,
		ActorID:       req.Actor,
		ActionType:    "CORRECTED",
		RowRevisionID: pgUUIDFromStr(insertedRev.ID),
		Reason:        in.Reason,
		Metadata:      meta,
	}); err != nil {
		return command.Result{}, err
	}

	updatedTask, err := tx.Queries().GetReviewTaskByID(ctx, task.ID)
	if err != nil {
		return command.Result{}, err
	}
	updatedRow, err := tx.Queries().GetExtractedRowByID(ctx, curRow.ID)
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updatedTask.ID, updatedTask.Version, RowCorrectionResultView{
		Task:         taskViewFromGetRow(updatedTask),
		Row:          extractedRowFromGetRow(updatedRow),
		RematchJobID: rematchJobID,
	})
}

func decideReviewTask(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in ReviewDecisionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	switch in.Decision {
	case "CONFIRM_MATCH", "EXCLUDE_ROW", "ESCALATE":
	default:
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}

	task, err := tx.Queries().LockReviewTaskWithClock(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if task.Status == "RESOLVED_MATCH" || task.Status == "RESOLVED_EXCLUDED" || task.Status == "SUPERSEDED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	if task.LeaseActive.Bool && task.ClaimedBy.Valid && uuidVal(task.ClaimedBy) != req.Actor {
		return command.Result{}, nil, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}
	if task.Version != req.Version {
		return command.Result{}, nil, &command.Failure{Code: "CLAIM_CONFLICT", Status: 409, Current: task.Version}
	}

	actorUUID, err := parsePGUUID(req.Actor)
	if err != nil {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}

	var nextTaskStatus string
	var selectedSkuID, selectedSkuRevID *string
	var exclusionCode pgtype.Text
	var failedGates []string
	actionMeta := []byte(`{}`)

	switch in.Decision {
	case "CONFIRM_MATCH":
		if in.SkuID == nil || uuid.Validate(*in.SkuID) != nil {
			return command.Result{}, nil, command.Problem("INVALID", 422)
		}
		curRow, rerr := tx.Queries().GetExtractedRowByID(ctx, task.RowID)
		if rerr != nil {
			return command.Result{}, nil, rerr
		}
		doc, err := tx.Queries().GetDocument(ctx, curRow.DocumentID)
		if err != nil {
			return command.Result{}, nil, err
		}
		gateSum, skuRow, gerr := matching.VerifyRowAgainstSKUFromSQL(ctx, tx, matching.SQLRowIdentity{
			SupplierID:           doc.SupplierID.String(),
			RawName:              textVal(curRow.RawName),
			SupplierSku:          textVal(curRow.SupplierSku),
			Barcode:              textVal(curRow.Barcode),
			Brand:                textVal(curRow.Brand),
			IngredientsRaw:       curRow.IngredientsRaw,
			StrengthRaw:          curRow.StrengthRaw,
			DosageForm:           textVal(curRow.DosageForm),
			Route:                textVal(curRow.Route),
			ReleaseType:          textVal(curRow.ReleaseType),
			Manufacturer:         textVal(curRow.Manufacturer),
			PackRaw:              textVal(curRow.PackRaw),
			OrderUnit:            textVal(curRow.OrderUnit),
			EvidenceIds:          curRow.EvidenceIds,
			Issues:               curRow.Issues,
			PromptInjectionFlags: curRow.PromptInjectionFlags,
		}, *in.SkuID, "", true)
		if gerr != nil {
			if errors.Is(gerr, pgx.ErrNoRows) {
				return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
			}
			return command.Result{}, nil, gerr
		}
		if !gateSum.AllPassed {
			// INV-14: Zero override — never allow confirming a match when any G01-G11 gate fails or is unknown.
			return command.Result{}, nil, command.Problem("HARD_GATE_CONFLICT", 422)
		}
		nextTaskStatus = "RESOLVED_MATCH"
		sid := skuRow.SkuID
		srid := skuRow.SkuRevisionID
		selectedSkuID = &sid
		selectedSkuRevID = &srid
		if err := tx.Queries().UpdateMatchDecisionFromReview(ctx, q.UpdateMatchDecisionFromReviewParams{
			Decision:              "MANUAL_MATCHED",
			DecisionReason:        "HUMAN_CONFIRMED",
			SelectedSkuID:         pgUUIDFromPtr(selectedSkuID),
			SelectedSkuRevisionID: pgUUIDFromPtr(selectedSkuRevID),
			RowRevisionID:         curRow.RowRevisionID,
			RowID:                 curRow.ID,
		}); err != nil {
			return command.Result{}, nil, err
		}
		if err := tx.Queries().UpdateExtractedRowDisposition(ctx, q.UpdateExtractedRowDispositionParams{
			Disposition: "MATCHED",
			ID:          curRow.ID,
		}); err != nil {
			return command.Result{}, nil, err
		}
		actionMeta, _ = json.Marshal(map[string]any{"skuRevisionId": srid, "gates": gateSum.Gates})

	case "EXCLUDE_ROW":
		code := "EXCLUDED_BY_REVIEWER"
		if in.ExclusionCode != nil && strings.TrimSpace(*in.ExclusionCode) != "" {
			code = strings.TrimSpace(*in.ExclusionCode)
		}
		if utf8.RuneCountInString(code) > 80 {
			return command.Result{}, nil, command.Problem("INVALID", 422)
		}
		nextTaskStatus = "RESOLVED_EXCLUDED"
		exclusionCode = pgtype.Text{String: code, Valid: true}
		if err := tx.Queries().UpdateMatchDecisionFromReview(ctx, q.UpdateMatchDecisionFromReviewParams{
			Decision:              "EXCLUDED",
			DecisionReason:        code,
			SelectedSkuID:         pgtype.UUID{},
			SelectedSkuRevisionID: pgtype.UUID{},
			RowRevisionID:         task.RowRevisionID,
			RowID:                 task.RowID,
		}); err != nil {
			return command.Result{}, nil, err
		}
		if err := tx.Queries().UpdateExtractedRowDisposition(ctx, q.UpdateExtractedRowDispositionParams{
			Disposition: "EXCLUDED",
			ID:          task.RowID,
		}); err != nil {
			return command.Result{}, nil, err
		}
		actionMeta, _ = json.Marshal(map[string]any{"exclusionCode": code})

	case "ESCALATE":
		nextTaskStatus = "ESCALATED"
	}

	if _, err := tx.Queries().DecideReviewTask(ctx, q.DecideReviewTaskParams{
		Status:                nextTaskStatus,
		SelectedSkuID:         pgUUIDFromPtr(selectedSkuID),
		SelectedSkuRevisionID: pgUUIDFromPtr(selectedSkuRevID),
		ExclusionCode:         exclusionCode,
		ResolutionReason:      pgtype.Text{String: in.Reason, Valid: true},
		ResolvedBy:            actorUUID,
		ID:                    task.ID,
	}); err != nil {
		return command.Result{}, nil, err
	}

	if _, err := tx.Queries().InsertReviewAction(ctx, q.InsertReviewActionParams{
		TenantID:      tx.ID(),
		TaskID:        task.ID,
		ActorID:       req.Actor,
		ActionType:    in.Decision,
		RowRevisionID: pgUUIDFromStr(task.RowRevisionID),
		SelectedSkuID: pgUUIDFromPtr(selectedSkuID),
		Reason:        in.Reason,
		Metadata:      actionMeta,
	}); err != nil {
		return command.Result{}, nil, err
	}

	doc, err := tx.Queries().GetDocumentForUpdate(ctx, task.DocumentID)
	if err != nil {
		return command.Result{}, nil, err
	}
	docStatus := doc.Status
	unresolved, err := tx.Queries().CountUnresolvedReviewTasksForDocument(ctx, doc.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if unresolved == 0 && doc.Status == "NEEDS_REVIEW" {
		updDoc, uerr := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
			Status:          "READY",
			RejectionReason: pgtype.Text{},
			RetentionState:  "ACTIVE",
			ID:              doc.ID,
		})
		if uerr != nil {
			return command.Result{}, nil, uerr
		}
		docStatus = updDoc.Status
	}

	updatedTask, err := tx.Queries().GetReviewTaskByID(ctx, task.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "review.task.decided.v1", "REVIEW_TASK", updatedTask.ID, updatedTask.Version, nil, nil, tp, map[string]any{
		"task_id":         updatedTask.ID,
		"document_id":     updatedTask.DocumentID,
		"row_id":          updatedTask.RowID,
		"decision":        in.Decision,
		"selected_sku_id": selectedSkuID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	if failedGates == nil {
		failedGates = []string{}
	}
	res, err := command.Item(updatedTask.ID, updatedTask.Version, ReviewDecisionResultView{
		Task:                  taskViewFromGetRow(updatedTask),
		DocumentStatus:        docStatus,
		Decision:              in.Decision,
		SelectedSkuID:         selectedSkuID,
		SelectedSkuRevisionID: selectedSkuRevID,
		FailedGates:           failedGates,
	})
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func taskViewFromListRow(r q.ListReviewTasksRow) ReviewTaskView {
	return buildTaskView(r.ID, r.Version, r.DocumentID, r.DocumentFilename, r.RowID, r.RowRevisionID, r.SourceRowKey, r.Status, r.Priority, r.ReasonCodes, r.ClaimedBy, r.ClaimedByName, r.LeaseUntil, r.SelectedSkuID, r.SelectedSkuRevisionID, r.ExclusionCode, r.ResolutionReason, r.ResolvedBy, r.ResolvedAt, r.CreatedAt, r.UpdatedAt)
}

func taskViewFromGetRow(r q.GetReviewTaskByIDRow) ReviewTaskView {
	return buildTaskView(r.ID, r.Version, r.DocumentID, r.DocumentFilename, r.RowID, r.RowRevisionID, r.SourceRowKey, r.Status, r.Priority, r.ReasonCodes, r.ClaimedBy, r.ClaimedByName, r.LeaseUntil, r.SelectedSkuID, r.SelectedSkuRevisionID, r.ExclusionCode, r.ResolutionReason, r.ResolvedBy, r.ResolvedAt, r.CreatedAt, r.UpdatedAt)
}

func buildTaskView(id string, version int64, docID, docFilename, rowID, rowRevID, sourceRowKey, status string, priority int32, reasons []string, claimedBy pgtype.UUID, claimedByName pgtype.Text, leaseUntil pgtype.Timestamptz, selSku, selSkuRev pgtype.UUID, exclCode, resReason pgtype.Text, resolvedBy pgtype.UUID, resolvedAt, createdAt, updatedAt pgtype.Timestamptz) ReviewTaskView {
	if reasons == nil {
		reasons = []string{}
	}
	return ReviewTaskView{
		ID:                    id,
		Version:               version,
		DocumentID:            docID,
		DocumentFilename:      docFilename,
		RowID:                 rowID,
		RowRevisionID:         rowRevID,
		SourceRowKey:          sourceRowKey,
		Status:                status,
		Priority:              priority,
		ReasonCodes:           reasons,
		ClaimedBy:             uuidPtr(claimedBy),
		ClaimedByName:         textPtr(claimedByName),
		LeaseUntil:            tsPtr(leaseUntil),
		SelectedSkuID:         uuidPtr(selSku),
		SelectedSkuRevisionID: uuidPtr(selSkuRev),
		ExclusionCode:         textPtr(exclCode),
		ResolutionReason:      textPtr(resReason),
		ResolvedBy:            uuidPtr(resolvedBy),
		ResolvedAt:            tsPtr(resolvedAt),
		CreatedAt:             tsStr(createdAt),
		UpdatedAt:             tsStr(updatedAt),
	}
}

func actionViewFromRow(a q.ListReviewActionsByTaskRow) ReviewActionView {
	meta := map[string]any{}
	if len(a.Metadata) > 0 {
		_ = json.Unmarshal(a.Metadata, &meta)
	}
	return ReviewActionView{
		ID:            a.ID,
		TaskID:        a.TaskID,
		ActorID:       a.ActorID,
		ActionType:    a.ActionType,
		RowRevisionID: uuidPtr(a.RowRevisionID),
		SelectedSkuID: uuidPtr(a.SelectedSkuID),
		Reason:        a.Reason,
		Metadata:      meta,
		CreatedAt:     tsStr(a.CreatedAt),
	}
}

func extractedRowFromGetRow(r q.GetExtractedRowByIDRow) documents.ExtractedRow {
	id := r.ID
	return documents.ExtractedRow{
		ID:                   &id,
		RevisionNo:           r.RevisionNo,
		SourceRowKey:         r.SourceRowKey,
		Ordinal:              r.Ordinal,
		RawName:              textPtr(r.RawName),
		NormalizedName:       textPtr(r.NormalizedName),
		SupplierSku:          textPtr(r.SupplierSku),
		Barcode:              textPtr(r.Barcode),
		Brand:                textPtr(r.Brand),
		IngredientsRaw:       nonNilStrings(r.IngredientsRaw),
		StrengthRaw:          nonNilStrings(r.StrengthRaw),
		DosageForm:           textPtr(r.DosageForm),
		Route:                textPtr(r.Route),
		ReleaseType:          textPtr(r.ReleaseType),
		Manufacturer:         textPtr(r.Manufacturer),
		PackRaw:              textPtr(r.PackRaw),
		LotNumber:            textPtr(r.LotNumber),
		ExpiryDate:           textPtr(r.ExpiryDate),
		QtyPacks:             int4Ptr(r.QtyPacks),
		OrderUnit:            textPtr(r.OrderUnit),
		UnitPriceVnd:         int8StrPtr(r.UnitPriceVnd),
		PriceBasis:           textPtr(r.PriceBasis),
		TaxBps:               int4Ptr(r.TaxBps),
		LineTotalVnd:         int8StrPtr(r.LineTotalVnd),
		Notes:                textPtr(r.Notes),
		Provenance:           r.Provenance,
		ConfidenceBps:        r.ConfidenceBps,
		EvidenceIDs:          nonNilStrings(r.EvidenceIds),
		Warnings:             nonNilStrings(r.Warnings),
		Issues:               nonNilStrings(r.Issues),
		PromptInjectionFlags: nonNilStrings(r.PromptInjectionFlags),
	}
}

func extractedRowFromRevisionRow(r q.ListRowRevisionsByRowIDRow) documents.ExtractedRow {
	id := r.ID
	return documents.ExtractedRow{
		ID:                   &id,
		RevisionNo:           r.RevisionNo,
		SourceRowKey:         r.SourceRowKey,
		Ordinal:              r.Ordinal,
		RawName:              textPtr(r.RawName),
		NormalizedName:       textPtr(r.NormalizedName),
		SupplierSku:          textPtr(r.SupplierSku),
		Barcode:              textPtr(r.Barcode),
		Brand:                textPtr(r.Brand),
		IngredientsRaw:       nonNilStrings(r.IngredientsRaw),
		StrengthRaw:          nonNilStrings(r.StrengthRaw),
		DosageForm:           textPtr(r.DosageForm),
		Route:                textPtr(r.Route),
		ReleaseType:          textPtr(r.ReleaseType),
		Manufacturer:         textPtr(r.Manufacturer),
		PackRaw:              textPtr(r.PackRaw),
		LotNumber:            textPtr(r.LotNumber),
		ExpiryDate:           textPtr(r.ExpiryDate),
		QtyPacks:             int4Ptr(r.QtyPacks),
		OrderUnit:            textPtr(r.OrderUnit),
		UnitPriceVnd:         int8StrPtr(r.UnitPriceVnd),
		PriceBasis:           textPtr(r.PriceBasis),
		TaxBps:               int4Ptr(r.TaxBps),
		LineTotalVnd:         int8StrPtr(r.LineTotalVnd),
		Notes:                textPtr(r.Notes),
		Provenance:           r.Provenance,
		ConfidenceBps:        r.ConfidenceBps,
		EvidenceIDs:          nonNilStrings(r.EvidenceIds),
		Warnings:             nonNilStrings(r.Warnings),
		Issues:               nonNilStrings(r.Issues),
		PromptInjectionFlags: nonNilStrings(r.PromptInjectionFlags),
	}
}

func mergeText(cur pgtype.Text, in *string) pgtype.Text {
	if in == nil {
		return cur
	}
	s := strings.TrimSpace(*in)
	if s == "" {
		return pgtype.Text{}
	}
	return pgtype.Text{String: s, Valid: true}
}

func nonNilStrings(in []string) []string {
	if in == nil {
		return []string{}
	}
	return in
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
	s := t.String
	return &s
}

func int4Ptr(v pgtype.Int4) *int32 {
	if !v.Valid {
		return nil
	}
	n := v.Int32
	return &n
}

func int8StrPtr(v pgtype.Int8) *string {
	if !v.Valid {
		return nil
	}
	s := strconv.FormatInt(v.Int64, 10)
	return &s
}

func tsPtr(t pgtype.Timestamptz) *string {
	if !t.Valid {
		return nil
	}
	s := t.Time.UTC().Format(time.RFC3339)
	return &s
}

func tsStr(t pgtype.Timestamptz) string {
	if !t.Valid {
		return ""
	}
	return t.Time.UTC().Format(time.RFC3339)
}

func uuidVal(u pgtype.UUID) string {
	if !u.Valid {
		return ""
	}
	return uuid.UUID(u.Bytes).String()
}

func uuidPtr(u pgtype.UUID) *string {
	if !u.Valid {
		return nil
	}
	s := uuid.UUID(u.Bytes).String()
	return &s
}

func parsePGUUID(s string) (pgtype.UUID, error) {
	u, err := uuid.Parse(s)
	if err != nil {
		return pgtype.UUID{}, err
	}
	return pgtype.UUID{Bytes: u, Valid: true}, nil
}

func pgUUIDFromStr(s string) pgtype.UUID {
	u, err := uuid.Parse(s)
	if err != nil {
		return pgtype.UUID{}
	}
	return pgtype.UUID{Bytes: u, Valid: true}
}

func pgUUIDFromPtr(s *string) pgtype.UUID {
	if s == nil || *s == "" {
		return pgtype.UUID{}
	}
	return pgUUIDFromStr(*s)
}
