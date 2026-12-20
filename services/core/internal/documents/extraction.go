package documents

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/storage"
)

var (
	artifactNamePattern = regexp.MustCompile(`^[A-Za-z0-9._-]{1,128}$`)
	vndStringPattern    = regexp.MustCompile(`^(0|[1-9][0-9]{0,18})$`)
)

type EvidenceAnchor struct {
	EvidenceID     string  `json:"evidenceId"`
	ArtifactID     *string `json:"artifactId"`
	SourceType     string  `json:"sourceType"`
	PageNo         *int32  `json:"pageNo"`
	BboxMilli      []int32 `json:"bboxMilli"`
	SheetName      *string `json:"sheetName"`
	CellRef        *string `json:"cellRef"`
	SpanStart      *int32  `json:"spanStart"`
	SpanEnd        *int32  `json:"spanEnd"`
	RawText        string  `json:"rawText"`
	ArtifactSHA256 string  `json:"artifactSha256"`
}

type ExtractionIssue struct {
	Code     string `json:"code"`
	Severity string `json:"severity"`
	Scope    string `json:"scope"`
	Message  string `json:"message"`
}

type ExtractedHeader struct {
	DocumentType  string   `json:"documentType"`
	SupplierName  *string  `json:"supplierName"`
	ReferenceNo   *string  `json:"referenceNo"`
	IssueDate     *string  `json:"issueDate"`
	ValidUntil    *string  `json:"validUntil"`
	Currency      *string  `json:"currency"`
	NetTotalVnd   *string  `json:"netTotalVnd"`
	TaxTotalVnd   *string  `json:"taxTotalVnd"`
	GrossTotalVnd *string  `json:"grossTotalVnd"`
	EvidenceIDs   []string `json:"evidenceIds"`
	Provenance    string   `json:"provenance"`
	ConfidenceBps int32    `json:"confidenceBps"`
}

type ExtractedPage struct {
	PageNo         int32   `json:"pageNo"`
	Routing        string  `json:"routing"`
	WidthPx        *int32  `json:"widthPx"`
	HeightPx       *int32  `json:"heightPx"`
	RotationDeg    int32   `json:"rotationDeg"`
	ArtifactKey    *string `json:"artifactKey"`
	Checksum       *string `json:"checksum"`
	TextQualityBps int32   `json:"textQualityBps"`
	PreviewPath    *string `json:"previewPath"`
}

type ExtractedRow struct {
	ID                   *string  `json:"id"`
	RevisionNo           int32    `json:"revisionNo"`
	SourceRowKey         string   `json:"sourceRowKey"`
	Ordinal              int32    `json:"ordinal"`
	RawName              *string  `json:"rawName"`
	NormalizedName       *string  `json:"normalizedName"`
	SupplierSku          *string  `json:"supplierSku"`
	Barcode              *string  `json:"barcode"`
	Brand                *string  `json:"brand"`
	IngredientsRaw       []string `json:"ingredientsRaw"`
	StrengthRaw          []string `json:"strengthRaw"`
	DosageForm           *string  `json:"dosageForm"`
	Route                *string  `json:"route"`
	ReleaseType          *string  `json:"releaseType"`
	Manufacturer         *string  `json:"manufacturer"`
	PackRaw              *string  `json:"packRaw"`
	LotNumber            *string  `json:"lotNumber"`
	ExpiryDate           *string  `json:"expiryDate"`
	QtyPacks             *int32   `json:"qtyPacks"`
	OrderUnit            *string  `json:"orderUnit"`
	UnitPriceVnd         *string  `json:"unitPriceVnd"`
	PriceBasis           *string  `json:"priceBasis"`
	TaxBps               *int32   `json:"taxBps"`
	LineTotalVnd         *string  `json:"lineTotalVnd"`
	Notes                *string  `json:"notes"`
	Provenance           string   `json:"provenance"`
	ConfidenceBps        int32    `json:"confidenceBps"`
	EvidenceIDs          []string `json:"evidenceIds"`
	Warnings             []string `json:"warnings"`
	Issues               []string `json:"issues"`
	PromptInjectionFlags []string `json:"promptInjectionFlags"`
}

type DocumentRunView struct {
	ID               string  `json:"id"`
	DocumentID       string  `json:"documentId"`
	RunNo            int32   `json:"runNo"`
	Status           string  `json:"status"`
	ExtractionMethod string  `json:"extractionMethod"`
	ParserVersion    string  `json:"parserVersion"`
	ModelVersion     string  `json:"modelVersion"`
	PromptVersion    string  `json:"promptVersion"`
	IsCurrent        bool    `json:"isCurrent"`
	CreatedAt        string  `json:"createdAt"`
	CompletedAt      *string `json:"completedAt"`
}

type ExtractionSummary struct {
	ExtractionMethod     string            `json:"extractionMethod"`
	ExtractionStatus     string            `json:"extractionStatus"`
	ConfidenceBps        int32             `json:"confidenceBps"`
	PageCount            int32             `json:"pageCount"`
	RowCount             int32             `json:"rowCount"`
	BlockingIssueCount   int32             `json:"blockingIssueCount"`
	WarningCount         int32             `json:"warningCount"`
	Warnings             []string          `json:"warnings"`
	PromptInjectionFlags []string          `json:"promptInjectionFlags"`
	Issues               []ExtractionIssue `json:"issues"`
}

type DocumentExtractedView struct {
	Document          DocumentView      `json:"document"`
	Runs              []DocumentRunView `json:"runs"`
	Headers           []ExtractedHeader `json:"headers"`
	Pages             []ExtractedPage   `json:"pages"`
	ExtractedRows     []ExtractedRow    `json:"extractedRows"`
	EvidenceAnchors   []EvidenceAnchor  `json:"evidenceAnchors"`
	ExtractionSummary ExtractionSummary `json:"extractionSummary"`
}

type ExtractionResultInput struct {
	Observations         []jobs.StageObservation `json:"observations"`
	JobID                string                  `json:"jobId"`
	RunID                string                  `json:"runId"`
	WorkerID             string                  `json:"workerId"`
	FenceToken           int64                   `json:"fenceToken"`
	InputHash            string                  `json:"inputHash"`
	ExtractionMethod     string                  `json:"extractionMethod"`
	ExtractionStatus     string                  `json:"extractionStatus"`
	ConfidenceBps        int32                   `json:"confidenceBps"`
	ParserVersion        string                  `json:"parserVersion"`
	ModelVersion         string                  `json:"modelVersion"`
	PromptVersion        string                  `json:"promptVersion"`
	Header               ExtractedHeader         `json:"header"`
	Pages                []ExtractedPage         `json:"pages"`
	Rows                 []ExtractedRow          `json:"rows"`
	EvidenceAnchors      []EvidenceAnchor        `json:"evidenceAnchors"`
	Warnings             []string                `json:"warnings"`
	PromptInjectionFlags []string                `json:"promptInjectionFlags"`
	Issues               []ExtractionIssue       `json:"issues"`
	Retryable            bool                    `json:"retryable"`
}

type ExtractionRecordedView struct {
	DocumentID     string `json:"documentId"`
	DocumentStatus string `json:"documentStatus"`
	RunID          string `json:"runId"`
	JobID          string `json:"jobId"`
	JobState       string `json:"jobState"`
	RowCount       int32  `json:"rowCount"`
	PageCount      int32  `json:"pageCount"`
}

type ArtifactUploadedView struct {
	ArtifactID   string `json:"artifactId"`
	DocumentID   string `json:"documentId"`
	ObjectKey    string `json:"objectKey"`
	ArtifactName string `json:"artifactName"`
	Kind         string `json:"kind"`
	ContentType  string `json:"contentType"`
	SizeBytes    int64  `json:"sizeBytes"`
	SHA256       string `json:"sha256"`
}

func CanPreviewStatus(status string, hasCleanScan bool) bool {
	switch status {
	case "UPLOADING", "QUARANTINED", "REJECTED", "CANCELLED":
		return false
	case "FAILED":
		return hasCleanScan
	default:
		return true
	}
}

func ValidateArtifactName(name string) error {
	if !artifactNamePattern.MatchString(name) || strings.Contains(name, "..") {
		return errors.New("invalid artifact name")
	}
	return nil
}

func ParseOptionalVnd(s *string) (pgtype.Int8, error) {
	if s == nil || *s == "" {
		return pgtype.Int8{}, nil
	}
	if !vndStringPattern.MatchString(*s) {
		return pgtype.Int8{}, errors.New("invalid vnd amount")
	}
	v, err := strconv.ParseInt(*s, 10, 64)
	if err != nil || v < 0 {
		return pgtype.Int8{}, errors.New("vnd amount overflow")
	}
	return pgtype.Int8{Int64: v, Valid: true}, nil
}

func extractInputHash(docID, serverSHA string, generation int32) string {
	h := sha256.Sum256([]byte(fmt.Sprintf("extract:v1:%s:%s:%d", docID, serverSHA, generation)))
	return hex.EncodeToString(h[:])
}

func enqueueExtractJob(ctx context.Context, tx *db.TenantTx, docID string, docVersion int64, filename, declaredMime, detectedMime, declaredType, serverSHA string, sizeBytes int64, actorID, traceID, traceparent string, generation int32) (q.InsertJobRow, error) {
	runID := uuid.NewString()
	tp := outbox.NormalizeTraceparent(traceparent)
	inputHash := extractInputHash(docID, serverSHA, generation)
	payload, _ := json.Marshal(map[string]any{
		"document_id":   docID,
		"run_id":        runID,
		"filename":      filename,
		"declared_mime": declaredMime,
		"detected_mime": detectedMime,
		"declared_type": declaredType,
		"size_bytes":    sizeBytes,
		"sha256":        serverSHA,
	})
	jobRow, err := tx.Queries().InsertJob(ctx, q.InsertJobParams{
		TenantID:    tx.ID(),
		EntityType:  "DOCUMENT",
		EntityID:    docID,
		RunID:       runID,
		Stage:       jobs.StageDocumentExtract,
		ChunkID:     "0",
		Queue:       jobs.QueueExtract,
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
	qu := jobs.QueueExtract
	if _, err := outbox.Enqueue(ctx, tx, "job.dispatch.requested.v1", "DOCUMENT", docID, docVersion, &jid, &qu, tp, map[string]any{
		"document_id": docID,
		"run_id":      runID,
		"job_id":      jobRow.ID,
		"stage":       jobs.StageDocumentExtract,
		"queue":       jobs.QueueExtract,
		"generation":  generation,
	}); err != nil {
		return q.InsertJobRow{}, err
	}
	return jobRow, nil
}

func getDocumentExtracted(ctx context.Context, tx *db.TenantTx, docID string) (command.Result, error) {
	doc, err := tx.Queries().GetDocument(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	runRows, err := tx.Queries().ListDocumentRuns(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	pageRows, err := tx.Queries().ListDocumentPagesExtracted(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}

	runs := make([]DocumentRunView, 0, len(runRows))
	var currentRun *q.ListDocumentRunsRow
	for i := range runRows {
		r := runRows[i]
		var comp *string
		if r.CompletedAt.Valid {
			s := r.CompletedAt.Time.UTC().Format(time.RFC3339)
			comp = &s
		}
		runs = append(runs, DocumentRunView{
			ID:               r.ID,
			DocumentID:       r.DocumentID,
			RunNo:            r.RunNo,
			Status:           r.Status,
			ExtractionMethod: r.ExtractionMethod,
			ParserVersion:    r.ParserVersion,
			ModelVersion:     r.ModelVersion,
			PromptVersion:    r.PromptVersion,
			IsCurrent:        r.IsCurrent,
			CreatedAt:        r.CreatedAt.Time.UTC().Format(time.RFC3339),
			CompletedAt:      comp,
		})
		if r.IsCurrent && currentRun == nil {
			currentRun = &runRows[i]
		}
	}
	if currentRun == nil && len(runRows) > 0 {
		currentRun = &runRows[0]
	}

	pages := make([]ExtractedPage, 0, len(pageRows))
	for _, p := range pageRows {
		var previewPath *string
		if p.ArtifactKey.Valid && p.ArtifactKey.String != "" {
			s := fmt.Sprintf("/api/v1/documents/%s/pages/%d/image-url", docID, p.PageNo)
			previewPath = &s
		}
		pages = append(pages, ExtractedPage{
			PageNo:         p.PageNo,
			Routing:        p.Routing,
			WidthPx:        int4Ptr(p.WidthPx),
			HeightPx:       int4Ptr(p.HeightPx),
			RotationDeg:    p.RotationDeg,
			ArtifactKey:    textPtr(p.ArtifactKey),
			Checksum:       textPtr(p.Checksum),
			TextQualityBps: p.TextQualityBps,
			PreviewPath:    previewPath,
		})
	}

	headers := []ExtractedHeader{}
	extractedRows := []ExtractedRow{}
	anchors := []EvidenceAnchor{}
	summary := ExtractionSummary{
		ExtractionMethod:     "PDF_NATIVE_DOCLING",
		ExtractionStatus:     "NEEDS_REVIEW",
		ConfidenceBps:        0,
		PageCount:            int32(len(pages)),
		RowCount:             0,
		BlockingIssueCount:   0,
		WarningCount:         0,
		Warnings:             []string{},
		PromptInjectionFlags: []string{},
		Issues:               []ExtractionIssue{},
	}

	if currentRun != nil {
		hdrRows, err := tx.Queries().ListDocumentHeadersByRun(ctx, currentRun.ID)
		if err != nil {
			return command.Result{}, err
		}
		for _, h := range hdrRows {
			headers = append(headers, ExtractedHeader{
				DocumentType:  h.DocumentType,
				SupplierName:  textPtr(h.SupplierName),
				ReferenceNo:   textPtr(h.ReferenceNo),
				IssueDate:     textPtr(h.IssueDate),
				ValidUntil:    textPtr(h.ValidUntil),
				Currency:      textPtr(h.Currency),
				NetTotalVnd:   vndStrPtr(h.NetTotalVnd),
				TaxTotalVnd:   vndStrPtr(h.TaxTotalVnd),
				GrossTotalVnd: vndStrPtr(h.GrossTotalVnd),
				EvidenceIDs:   nonNilSlice(h.EvidenceIds),
				Provenance:    h.Provenance,
				ConfidenceBps: h.ConfidenceBps,
			})
		}
		rRows, err := tx.Queries().ListExtractedRowsByRun(ctx, currentRun.ID)
		if err != nil {
			return command.Result{}, err
		}
		for _, rr := range rRows {
			rid := rr.ID
			extractedRows = append(extractedRows, ExtractedRow{
				ID:                   &rid,
				RevisionNo:           rr.CurrentRevisionNo,
				SourceRowKey:         rr.SourceRowKey,
				Ordinal:              rr.Ordinal,
				RawName:              textPtr(rr.RawName),
				NormalizedName:       textPtr(rr.NormalizedName),
				SupplierSku:          textPtr(rr.SupplierSku),
				Barcode:              textPtr(rr.Barcode),
				Brand:                textPtr(rr.Brand),
				IngredientsRaw:       nonNilSlice(rr.IngredientsRaw),
				StrengthRaw:          nonNilSlice(rr.StrengthRaw),
				DosageForm:           textPtr(rr.DosageForm),
				Route:                textPtr(rr.Route),
				ReleaseType:          textPtr(rr.ReleaseType),
				Manufacturer:         textPtr(rr.Manufacturer),
				PackRaw:              textPtr(rr.PackRaw),
				LotNumber:            textPtr(rr.LotNumber),
				ExpiryDate:           textPtr(rr.ExpiryDate),
				QtyPacks:             int4Ptr(rr.QtyPacks),
				OrderUnit:            textPtr(rr.OrderUnit),
				UnitPriceVnd:         vndStrPtr(rr.UnitPriceVnd),
				PriceBasis:           textPtr(rr.PriceBasis),
				TaxBps:               int4Ptr(rr.TaxBps),
				LineTotalVnd:         vndStrPtr(rr.LineTotalVnd),
				Notes:                textPtr(rr.Notes),
				Provenance:           rr.Provenance,
				ConfidenceBps:        rr.ConfidenceBps,
				EvidenceIDs:          nonNilSlice(rr.EvidenceIds),
				Warnings:             nonNilSlice(rr.Warnings),
				Issues:               nonNilSlice(rr.Issues),
				PromptInjectionFlags: nonNilSlice(rr.PromptInjectionFlags),
			})
		}
		_ = json.Unmarshal(currentRun.EvidenceAnchors, &anchors)
		var warns []string
		var flags []string
		var issues []ExtractionIssue
		_ = json.Unmarshal(currentRun.Warnings, &warns)
		_ = json.Unmarshal(currentRun.PromptInjectionFlags, &flags)
		_ = json.Unmarshal(currentRun.Issues, &issues)
		if warns == nil {
			warns = []string{}
		}
		if flags == nil {
			flags = []string{}
		}
		if issues == nil {
			issues = []ExtractionIssue{}
		}
		var blocking, warnCount int32
		for _, iss := range issues {
			if iss.Severity == "BLOCKING" {
				blocking++
			} else {
				warnCount++
			}
		}
		warnCount += int32(len(warns))
		summary = ExtractionSummary{
			ExtractionMethod:     currentRun.ExtractionMethod,
			ExtractionStatus:     currentRun.Status,
			ConfidenceBps:        currentRun.ConfidenceBps,
			PageCount:            int32(len(pages)),
			RowCount:             int32(len(extractedRows)),
			BlockingIssueCount:   blocking,
			WarningCount:         warnCount,
			Warnings:             warns,
			PromptInjectionFlags: flags,
			Issues:               issues,
		}
	}

	return command.Item(doc.ID, doc.Version, DocumentExtractedView{
		Document:          docViewFromGet(doc),
		Runs:              runs,
		Headers:           headers,
		Pages:             pages,
		ExtractedRows:     extractedRows,
		EvidenceAnchors:   anchors,
		ExtractionSummary: summary,
	})
}

func getPageImageURL(ctx context.Context, tx *db.TenantTx, docID string, pageNo int32, deps RuntimeDeps) (command.Result, error) {
	if deps.Signer == nil {
		return command.Result{}, command.Problem("UNAVAILABLE", 503)
	}
	if pageNo < 1 || pageNo > 50 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	doc, err := tx.Queries().GetDocument(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	hasClean := hasCleanScan(ctx, tx, doc.ID, doc.Status)
	if !CanPreviewStatus(doc.Status, hasClean) {
		return command.Result{}, command.Problem("DOCUMENT_NOT_PREVIEWABLE", 409)
	}
	page, err := tx.Queries().GetDocumentPageByNo(ctx, q.GetDocumentPageByNoParams{
		DocumentID: docID,
		PageNo:     pageNo,
	})
	if err != nil {
		return command.Result{}, err
	}
	if !page.ArtifactKey.Valid || page.ArtifactKey.String == "" {
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
	expiresAt := time.Now().UTC().Add(PreviewCapabilityTTL)
	filename := fmt.Sprintf("page-%d.png", pageNo)
	token, err := deps.Signer.Sign(storage.Capability{
		Op:          storage.OpDownload,
		TenantID:    tx.ID(),
		DocumentID:  doc.ID,
		ObjectKey:   page.ArtifactKey.String,
		ContentType: "image/png",
		Filename:    filename,
		ExpiresAt:   expiresAt,
	})
	if err != nil {
		return command.Result{}, err
	}
	path := "/api/v1/documents/download/" + token
	fullURL := strings.TrimRight(deps.PublicOrigin, "/") + path
	return command.Item(doc.ID, doc.Version, CapabilityDownload{
		DocumentID:       doc.ID,
		Method:           "GET",
		URL:              fullURL,
		Path:             path,
		Token:            token,
		ContentType:      "image/png",
		Filename:         filename,
		ExpiresAt:        expiresAt.Format(time.RFC3339),
		ExpiresInSeconds: int64(PreviewCapabilityTTL.Seconds()),
	})
}

func UploadArtifact(ctx context.Context, store *db.Store, s3 *storage.Client, docID, jobID, workerID, artifactName, kind string, fenceToken int64, body io.Reader) (ArtifactUploadedView, int64, *command.Failure) {
	if s3 == nil || !s3.Configured() {
		return ArtifactUploadedView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	if err := ValidateArtifactName(artifactName); err != nil {
		return ArtifactUploadedView{}, 0, command.Problem("INVALID", 422)
	}
	if kind != "PAGE_PNG" && kind != "DOCUMENT_IR" && kind != "THUMBNAIL" {
		return ArtifactUploadedView{}, 0, command.Problem("INVALID", 422)
	}
	tenantID, err := store.DocumentTenant(ctx, docID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return ArtifactUploadedView{}, 0, command.Problem("NOT_FOUND", 404)
		}
		return ArtifactUploadedView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	var stage string
	if err := store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		curJob, err := tx.Queries().LockJobWithClock(ctx, jobID)
		if err != nil {
			return err
		}
		if curJob.EntityID != docID {
			return command.Problem("CONFLICT", 409)
		}
		if fail := jobs.ValidateActiveLease(curJob.State, textVal(curJob.LeaseOwner), workerID, curJob.FenceToken, fenceToken, curJob.LeaseValid); fail != nil {
			return fail
		}
		stage = curJob.Stage
		return nil
	}); err != nil {
		var f *command.Failure
		if errors.As(err, &f) {
			return ArtifactUploadedView{}, 0, f
		}
		if errors.Is(err, pgx.ErrNoRows) {
			return ArtifactUploadedView{}, 0, command.Problem("NOT_FOUND", 404)
		}
		return ArtifactUploadedView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	objectKey := fmt.Sprintf("tenants/%s/artifacts/%s/%s", tenantID, docID, artifactName)
	mediaType := "image/png"
	if kind == "DOCUMENT_IR" {
		mediaType = "application/json"
	}
	putRes, err := s3.PutObject(ctx, objectKey, mediaType, body, MaxFileBytes)
	if err != nil {
		if errors.Is(err, storage.ErrTooLarge) {
			return ArtifactUploadedView{}, 0, command.Problem("TOO_LARGE", 413)
		}
		if errors.Is(err, storage.ErrEmpty) {
			return ArtifactUploadedView{}, 0, command.Problem("INVALID", 422)
		}
		return ArtifactUploadedView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	var rec q.UpsertDocumentArtifactRow
	if err := store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		var e error
		rec, e = tx.Queries().UpsertDocumentArtifact(ctx, q.UpsertDocumentArtifactParams{
			TenantID:     tx.ID(),
			DocumentID:   docID,
			Stage:        stage,
			ArtifactKind: kind,
			ArtifactName: artifactName,
			ObjectKey:    objectKey,
			Sha256:       putRes.SHA256,
			MediaType:    mediaType,
			SizeBytes:    putRes.SizeBytes,
		})
		return e
	}); err != nil {
		return ArtifactUploadedView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	return ArtifactUploadedView{
		ArtifactID:   rec.ID,
		DocumentID:   rec.DocumentID,
		ObjectKey:    rec.ObjectKey,
		ArtifactName: rec.ArtifactName,
		Kind:         rec.ArtifactKind,
		ContentType:  rec.MediaType,
		SizeBytes:    rec.SizeBytes,
		SHA256:       rec.Sha256,
	}, 1, nil
}

func RecordExtractionResult(ctx context.Context, tx *db.TenantTx, docID, requestID, traceparent string, in ExtractionResultInput) (ExtractionRecordedView, int64, []events.Event, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	if uuid.Validate(in.JobID) != nil || uuid.Validate(in.RunID) != nil || in.WorkerID == "" || in.FenceToken < 1 || in.InputHash == "" {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if !validExtractionMethod(in.ExtractionMethod) || !validExtractionStatus(in.ExtractionStatus) {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if in.ConfidenceBps < 0 || in.ConfidenceBps > 10000 || strings.TrimSpace(in.ParserVersion) == "" || strings.TrimSpace(in.ModelVersion) == "" || strings.TrimSpace(in.PromptVersion) == "" {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	curJob, err := tx.Queries().LockJobWithClock(ctx, in.JobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return ExtractionRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if curJob.EntityID != docID || curJob.Stage != jobs.StageDocumentExtract {
		return ExtractionRecordedView{}, 0, nil, command.Problem("CONFLICT", 409)
	}
	if fail := jobs.ValidateActiveLease(curJob.State, textVal(curJob.LeaseOwner), in.WorkerID, curJob.FenceToken, in.FenceToken, curJob.LeaseValid); fail != nil {
		return ExtractionRecordedView{}, 0, nil, fail
	}
	metrics, bad := jobs.ObservationMetrics(curJob.Stage, in.Observations)
	if bad != nil {
		return ExtractionRecordedView{}, 0, nil, bad
	}
	if curJob.InputHash != in.InputHash {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INPUT_HASH_MISMATCH", 409)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, docID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return ExtractionRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if doc.Status != "QUEUED" && doc.Status != "PROCESSING" {
		return ExtractionRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
	}

	netVnd, err := ParseOptionalVnd(in.Header.NetTotalVnd)
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	taxVnd, err := ParseOptionalVnd(in.Header.TaxTotalVnd)
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	grossVnd, err := ParseOptionalVnd(in.Header.GrossTotalVnd)
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if !validDeclaredType(in.Header.DocumentType) || !validProvenance(in.Header.Provenance) {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	var emitted []events.Event

	if in.ExtractionStatus == "FAILED" {
		errCode := "EXTRACTION_FAILED"
		if len(in.Issues) > 0 && in.Issues[0].Code != "" {
			errCode = in.Issues[0].Code
		}
		failRec, _, sseEv, fail := jobs.Fail(ctx, tx, in.JobID, jobs.FailInput{
			Observations: in.Observations,
			WorkerID:     in.WorkerID,
			FenceToken:   in.FenceToken,
			ErrorCode:    errCode,
			ErrorMessage: "Document extraction failed: " + errCode,
			Retryable:    in.Retryable,
		}, requestID)
		if fail != nil {
			return ExtractionRecordedView{}, 0, nil, fail
		}
		if sseEv != nil {
			emitted = append(emitted, *sseEv)
		}
		docStatus := doc.Status
		docVersion := doc.Version
		if failRec.State == jobs.StateDeadLetter {
			upd, uerr := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
				Status:          "FAILED",
				RejectionReason: pgtype.Text{String: errCode, Valid: true},
				RetentionState:  "ACTIVE",
				ID:              docID,
			})
			if uerr != nil {
				return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
			}
			docStatus, docVersion = upd.Status, upd.Version
		}
		obRow, err := outbox.Enqueue(ctx, tx, "document.extraction.failed.v1", "DOCUMENT_RUN", in.RunID, docVersion, nil, nil, tp, map[string]any{
			"document_id": docID,
			"run_id":      in.RunID,
			"job_id":      in.JobID,
			"error_code":  errCode,
			"retryable":   in.Retryable,
		})
		if err != nil {
			return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		emitted = append(emitted, outbox.ToSSEEvent(obRow))
		return ExtractionRecordedView{
			DocumentID:     docID,
			DocumentStatus: docStatus,
			RunID:          in.RunID,
			JobID:          in.JobID,
			JobState:       failRec.State,
			RowCount:       0,
			PageCount:      0,
		}, docVersion, emitted, nil
	}

	fields, err := in.validateRows(doc.DeclaredType, textVal(doc.Sha256))
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if err := tx.Queries().ClearCurrentDocumentRuns(ctx, docID); err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	nextRunNo, err := tx.Queries().NextDocumentRunNo(ctx, docID)
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	warnJSON, _ := json.Marshal(nonNilSlice(in.Warnings))
	flagJSON, _ := json.Marshal(nonNilSlice(in.PromptInjectionFlags))
	issuesList := in.Issues
	if issuesList == nil {
		issuesList = []ExtractionIssue{}
	}
	issuesJSON, _ := json.Marshal(issuesList)
	anchorsList := in.EvidenceAnchors
	if anchorsList == nil {
		anchorsList = []EvidenceAnchor{}
	}
	anchorsJSON, _ := json.Marshal(anchorsList)

	runRow, err := tx.Queries().InsertDocumentRun(ctx, q.InsertDocumentRunParams{
		ID:                   in.RunID,
		TenantID:             tx.ID(),
		DocumentID:           docID,
		RunNo:                nextRunNo,
		Status:               in.ExtractionStatus,
		ExtractionMethod:     in.ExtractionMethod,
		ConfidenceBps:        in.ConfidenceBps,
		ParserVersion:        strings.TrimSpace(in.ParserVersion),
		ModelVersion:         strings.TrimSpace(in.ModelVersion),
		PromptVersion:        strings.TrimSpace(in.PromptVersion),
		Warnings:             warnJSON,
		PromptInjectionFlags: flagJSON,
		Issues:               issuesJSON,
		EvidenceAnchors:      anchorsJSON,
	})
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	for _, p := range in.Pages {
		if p.PageNo < 1 || !validPageRouting(p.Routing) {
			return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID", 422)
		}
		if p.ArtifactKey != nil && *p.ArtifactKey != "" {
			if err := storage.ValidateObjectKey(tx.ID(), *p.ArtifactKey); err != nil {
				return ExtractionRecordedView{}, 0, nil, command.Problem("INVALID_OBJECT_KEY", 422)
			}
		}
		if err := tx.Queries().UpsertDocumentPageExtracted(ctx, q.UpsertDocumentPageExtractedParams{
			TenantID:       tx.ID(),
			DocumentID:     docID,
			PageNo:         p.PageNo,
			Routing:        p.Routing,
			WidthPx:        toPGInt4(p.WidthPx),
			HeightPx:       toPGInt4(p.HeightPx),
			RotationDeg:    p.RotationDeg,
			Checksum:       toPGText(p.Checksum),
			ArtifactKey:    toPGText(p.ArtifactKey),
			TextQualityBps: p.TextQualityBps,
		}); err != nil {
			return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
	}

	if _, err := tx.Queries().InsertDocumentHeader(ctx, q.InsertDocumentHeaderParams{
		TenantID:      tx.ID(),
		DocumentID:    docID,
		RunID:         runRow.ID,
		RevisionNo:    1,
		DocumentType:  in.Header.DocumentType,
		SupplierName:  toPGText(in.Header.SupplierName),
		ReferenceNo:   toPGText(in.Header.ReferenceNo),
		IssueDate:     toPGText(in.Header.IssueDate),
		ValidUntil:    toPGText(in.Header.ValidUntil),
		Currency:      toPGText(in.Header.Currency),
		NetTotalVnd:   netVnd,
		TaxTotalVnd:   taxVnd,
		GrossTotalVnd: grossVnd,
		EvidenceIds:   nonNilSlice(in.Header.EvidenceIDs),
		Provenance:    in.Header.Provenance,
		ConfidenceBps: in.Header.ConfidenceBps,
	}); err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	for i, r := range in.Rows {
		disp := "PENDING"
		if len(r.Issues) > 0 || len(r.PromptInjectionFlags) > 0 {
			disp = "NEEDS_REVIEW"
		}
		erow, err := tx.Queries().InsertExtractedRow(ctx, q.InsertExtractedRowParams{
			TenantID:     tx.ID(),
			DocumentID:   docID,
			RunID:        runRow.ID,
			SourceRowKey: strings.TrimSpace(r.SourceRowKey),
			Ordinal:      r.Ordinal,
			Disposition:  disp,
		})
		if err != nil {
			return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		if _, err := tx.Queries().InsertRowRevision(ctx, q.InsertRowRevisionParams{
			TenantID:             tx.ID(),
			RowID:                erow.ID,
			RevisionNo:           1,
			RawName:              toPGText(r.RawName),
			NormalizedName:       toPGText(r.NormalizedName),
			SupplierSku:          toPGText(r.SupplierSku),
			Barcode:              toPGText(r.Barcode),
			Brand:                toPGText(r.Brand),
			IngredientsRaw:       nonNilSlice(r.IngredientsRaw),
			StrengthRaw:          nonNilSlice(r.StrengthRaw),
			DosageForm:           toPGText(r.DosageForm),
			Route:                toPGText(r.Route),
			ReleaseType:          toPGText(r.ReleaseType),
			Manufacturer:         toPGText(r.Manufacturer),
			PackRaw:              toPGText(r.PackRaw),
			LotNumber:            toPGText(r.LotNumber),
			ExpiryDate:           toPGText(r.ExpiryDate),
			QtyPacks:             fields[i].Qty,
			OrderUnit:            toPGText(r.OrderUnit),
			UnitPriceVnd:         fields[i].Price,
			PriceBasis:           fields[i].Basis,
			TaxBps:               toPGInt4(r.TaxBps),
			LineTotalVnd:         fields[i].Total,
			Notes:                toPGText(r.Notes),
			Provenance:           r.Provenance,
			ConfidenceBps:        r.ConfidenceBps,
			EvidenceIds:          nonNilSlice(r.EvidenceIDs),
			Warnings:             nonNilSlice(r.Warnings),
			Issues:               nonNilSlice(r.Issues),
			PromptInjectionFlags: nonNilSlice(r.PromptInjectionFlags),
		}); err != nil {
			return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
	}

	nextDocStatus := "NEEDS_REVIEW"
	if in.ExtractionStatus == "QUEUED_FOR_MATCH" {
		nextDocStatus = "QUEUED_FOR_MATCH"
	}
	pageCount := int32(len(in.Pages))
	updatedDoc, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
		Status:          nextDocStatus,
		PageCount:       pgtype.Int4{Int32: pageCount, Valid: pageCount > 0},
		RejectionReason: pgtype.Text{},
		RetentionState:  "ACTIVE",
		ID:              docID,
	})
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	resJSON, _ := json.Marshal(map[string]any{
		"run_id":            runRow.ID,
		"extraction_method": in.ExtractionMethod,
		"extraction_status": in.ExtractionStatus,
		"row_count":         len(in.Rows),
		"page_count":        len(in.Pages),
	})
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
			return ExtractionRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
		}
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
		Outcome:    "SUCCEEDED",
		Metrics:    metrics,
		JobID:      in.JobID,
		FenceToken: in.FenceToken,
	}); err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	obRow, err := outbox.Enqueue(ctx, tx, "document.extraction.completed.v1", "DOCUMENT_RUN", runRow.ID, updatedDoc.Version, nil, nil, tp, map[string]any{
		"document_id":       docID,
		"run_id":            runRow.ID,
		"job_id":            in.JobID,
		"extraction_method": in.ExtractionMethod,
		"extraction_status": in.ExtractionStatus,
		"page_count":        len(in.Pages),
		"row_count":         len(in.Rows),
	})
	if err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	emitted = append(emitted, outbox.ToSSEEvent(obRow))
	if nextDocStatus == "QUEUED_FOR_MATCH" && len(in.Rows) > 0 {
		if _, err := matching.EnqueueMatchJob(ctx, tx, docID, runRow.ID, updatedDoc.Version, curJob.RequestedBy, curJob.TraceID, tp, 1); err != nil {
			return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
	}

	diff, _ := json.Marshal(map[string]any{"run_id": runRow.ID, "method": in.ExtractionMethod, "status": nextDocStatus, "rows": len(in.Rows)})
	if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
		TenantID:  tx.ID(),
		ActorID:   curJob.RequestedBy,
		Action:    "recordDocumentExtractionResult",
		Entity:    "document",
		EntityID:  docID,
		Version:   updatedDoc.Version,
		Reason:    "Document extraction completed: " + in.ExtractionStatus,
		Diff:      diff,
		RequestID: requestID,
		TraceID:   curJob.TraceID,
	}); err != nil {
		return ExtractionRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	return ExtractionRecordedView{
		DocumentID:     docID,
		DocumentStatus: updatedDoc.Status,
		RunID:          runRow.ID,
		JobID:          in.JobID,
		JobState:       comp.State,
		RowCount:       int32(len(in.Rows)),
		PageCount:      int32(len(in.Pages)),
	}, updatedDoc.Version, emitted, nil
}

func hasCleanScan(ctx context.Context, tx *db.TenantTx, docID, status string) bool {
	if status != "FAILED" {
		return status != "UPLOADING" && status != "QUARANTINED" && status != "REJECTED" && status != "CANCELLED"
	}
	scans, err := tx.Queries().ListDocumentScanResults(ctx, docID)
	if err != nil {
		return false
	}
	for _, s := range scans {
		if s.Verdict == "CLEAN" {
			return true
		}
	}
	return false
}

func validExtractionMethod(s string) bool {
	switch s {
	case "XLSX_DETERMINISTIC", "CSV_DETERMINISTIC", "PDF_NATIVE_DOCLING", "PDF_OCR_PADDLE", "PDF_MIXED_ROUTED", "IMAGE_OCR_PADDLE", "LLM_FALLBACK":
		return true
	default:
		return false
	}
}

func validExtractionStatus(s string) bool {
	switch s {
	case "NEEDS_REVIEW", "QUEUED_FOR_MATCH", "EXTRACTION_INCOMPLETE", "FAILED":
		return true
	default:
		return false
	}
}

func validProvenance(s string) bool {
	switch s {
	case "DETERMINISTIC", "OCR", "MODEL_EXTRACTED", "USER_VERIFIED":
		return true
	default:
		return false
	}
}

func validPageRouting(s string) bool {
	switch s {
	case "SHEET", "PDF_NATIVE", "PDF_OCR", "IMAGE_OCR":
		return true
	default:
		return false
	}
}

func vndStrPtr(v pgtype.Int8) *string {
	if !v.Valid {
		return nil
	}
	s := strconv.FormatInt(v.Int64, 10)
	return &s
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

func nonNilSlice(s []string) []string {
	if s == nil {
		return []string{}
	}
	return s
}
