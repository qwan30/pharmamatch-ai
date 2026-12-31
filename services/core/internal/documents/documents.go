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
	"pharmamatch/core/internal/storage"
)

const (
	MaxFileBytes         int64 = 26214400
	MaxActivePerTenant   int64 = 10
	UploadCapabilityTTL        = 15 * time.Minute
	PreviewCapabilityTTL       = 5 * time.Minute
)

var sha256Pattern = regexp.MustCompile(`^[a-f0-9]{64}$`)

type UploadURLInput struct {
	Filename     string  `json:"filename"`
	ContentType  string  `json:"contentType"`
	SizeBytes    int64   `json:"sizeBytes"`
	DeclaredType string  `json:"declaredType"`
	SupplierID   *string `json:"supplierId"`
	ClientSHA256 *string `json:"clientSha256"`
}

type CapabilityUpload struct {
	Method           string            `json:"method"`
	URL              string            `json:"url"`
	Path             string            `json:"path"`
	Token            string            `json:"token"`
	ExpiresAt        string            `json:"expiresAt"`
	ExpiresInSeconds int64             `json:"expiresInSeconds"`
	MaxBytes         int64             `json:"maxBytes"`
	RequiredHeaders  map[string]string `json:"requiredHeaders"`
}

type CapabilityDownload struct {
	DocumentID       string `json:"documentId"`
	Method           string `json:"method"`
	URL              string `json:"url"`
	Path             string `json:"path"`
	Token            string `json:"token"`
	ContentType      string `json:"contentType"`
	Filename         string `json:"filename"`
	ExpiresAt        string `json:"expiresAt"`
	ExpiresInSeconds int64  `json:"expiresInSeconds"`
}

type DocumentView struct {
	ID              string  `json:"id"`
	Version         int64   `json:"version"`
	Filename        string  `json:"filename"`
	DeclaredType    string  `json:"declaredType"`
	ContentType     string  `json:"contentType"`
	DetectedMime    *string `json:"detectedMime"`
	SizeBytes       int64   `json:"sizeBytes"`
	SHA256          *string `json:"sha256"`
	Status          string  `json:"status"`
	SupplierID      *string `json:"supplierId"`
	DuplicateOfID   *string `json:"duplicateOfId"`
	UploadedBy      string  `json:"uploadedBy"`
	PageCount       *int32  `json:"pageCount"`
	RejectionReason *string `json:"rejectionReason"`
	CreatedAt       string  `json:"createdAt"`
	UpdatedAt       string  `json:"updatedAt"`
}

type UploadInitView struct {
	Document DocumentView     `json:"document"`
	Upload   CapabilityUpload `json:"upload"`
}

type UploadReceiptView struct {
	DocumentID  string `json:"documentId"`
	ObjectKey   string `json:"objectKey"`
	SizeBytes   int64  `json:"sizeBytes"`
	SHA256      string `json:"sha256"`
	ContentType string `json:"contentType"`
	UploadedAt  string `json:"uploadedAt"`
}

type FinalizeInput struct {
	SHA256         *string `json:"sha256"`
	AllowDuplicate *bool   `json:"allowDuplicate"`
}

type FinalizeResultView struct {
	Document      DocumentView `json:"document"`
	Job           jobs.JobView `json:"job"`
	DuplicateOfID *string      `json:"duplicateOfId"`
}

type PageView struct {
	ID          string  `json:"id"`
	DocumentID  string  `json:"documentId"`
	PageNo      int32   `json:"pageNo"`
	WidthPx     *int32  `json:"widthPx"`
	HeightPx    *int32  `json:"heightPx"`
	Checksum    *string `json:"checksum"`
	ArtifactKey *string `json:"artifactKey"`
	CreatedAt   string  `json:"createdAt"`
}

type ScanResultView struct {
	ID             string   `json:"id"`
	DocumentID     string   `json:"documentId"`
	JobID          string   `json:"jobId"`
	Verdict        string   `json:"verdict"`
	DetectedMime   string   `json:"detectedMime"`
	ServerSHA256   string   `json:"serverSha256"`
	SizeBytes      int64    `json:"sizeBytes"`
	PageCount      *int32   `json:"pageCount"`
	ReasonCodes    []string `json:"reasonCodes"`
	ScannerVersion string   `json:"scannerVersion"`
	CreatedAt      string   `json:"createdAt"`
}

type DetailView struct {
	Document    DocumentView     `json:"document"`
	Pages       []PageView       `json:"pages"`
	ScanResults []ScanResultView `json:"scanResults"`
	Jobs        []jobs.JobView   `json:"jobs"`
}

type ScanResultInput struct {
	JobID          string   `json:"jobId"`
	WorkerID       string   `json:"workerId"`
	FenceToken     int64    `json:"fenceToken"`
	InputHash      string   `json:"inputHash"`
	Verdict        string   `json:"verdict"`
	DetectedMime   string   `json:"detectedMime"`
	ServerSHA256   string   `json:"serverSha256"`
	SizeBytes      int64    `json:"sizeBytes"`
	PageCount      *int32   `json:"pageCount"`
	ReasonCodes    []string `json:"reasonCodes"`
	ScannerVersion string   `json:"scannerVersion"`
	Retryable      bool     `json:"retryable"`
}

type ScanRecordedView struct {
	DocumentID     string `json:"documentId"`
	DocumentStatus string `json:"documentStatus"`
	JobID          string `json:"jobId"`
	JobState       string `json:"jobState"`
	ScanResultID   string `json:"scanResultId"`
	Verdict        string `json:"verdict"`
}

type RuntimeDeps struct {
	Storage      *storage.Client
	Signer       *storage.Signer
	PublicOrigin string
	TraceID      string
	Traceparent  string
	Hub          *events.Hub
}

func ValidateUploadURLInput(in UploadURLInput) *command.Failure {
	name := strings.TrimSpace(in.Filename)
	if name == "" || len(name) > 255 || strings.Contains(name, "..") || strings.ContainsAny(name, `/\`) {
		return command.Problem("INVALID", 422)
	}
	for _, r := range name {
		if r < 32 || r == 127 {
			return command.Problem("INVALID", 422)
		}
	}
	if strings.HasSuffix(strings.ToLower(name), ".xlsm") {
		return command.Problem("UNSUPPORTED_MIME", 422)
	}
	if !allowedContentType(in.ContentType) {
		return command.Problem("UNSUPPORTED_MIME", 422)
	}
	if in.SizeBytes < 1 {
		return command.Problem("INVALID", 422)
	}
	if in.SizeBytes > MaxFileBytes {
		return command.Problem("TOO_LARGE", 413)
	}
	if !validDeclaredType(in.DeclaredType) {
		return command.Problem("INVALID", 422)
	}
	if in.SupplierID != nil && *in.SupplierID != "" && uuid.Validate(*in.SupplierID) != nil {
		return command.Problem("INVALID", 422)
	}
	if in.ClientSHA256 != nil && *in.ClientSHA256 != "" && !sha256Pattern.MatchString(*in.ClientSHA256) {
		return command.Problem("INVALID", 422)
	}
	return nil
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "finalizeDocument", "retryDocument", "cancelDocument":
		portal, err := tx.Queries().IsPortalDelivery(ctx, req.ID)
		if err != nil {
			return command.Result{}, nil, err
		}
		if portal {
			return command.Result{}, nil, command.Problem("FORBIDDEN", 403)
		}
	case "listPortalDeliveries", "listDeliveryReviews", "submitPortalDelivery", "decideDeliveryReview", "retryPortalDelivery":
		return portalCommand(ctx, tx, req, deps)
	}
	switch req.Operation {
	case "createDocumentUploadUrl":
		res, err := createUploadURL(ctx, tx, req, deps)
		return res, nil, err
	case "finalizeDocument":
		return finalizeDocument(ctx, tx, req, deps)
	case "listDocuments":
		res, err := listDocuments(ctx, tx, req)
		return res, nil, err
	case "getDocument":
		res, err := getDocument(ctx, tx, req.ID)
		return res, nil, err
	case "getDocumentExtracted":
		res, err := getDocumentExtracted(ctx, tx, req.ID)
		return res, nil, err
	case "getDocumentPageImageUrl":
		res, err := getPageImageURL(ctx, tx, req.ID, int32(req.Revision), deps)
		return res, nil, err
	case "getDocumentPreviewUrl":
		res, err := getPreviewURL(ctx, tx, req.ID, deps)
		return res, nil, err
	case "cancelDocument":
		return cancelDocument(ctx, tx, req)
	case "retryDocument":
		return retryDocument(ctx, tx, req, deps)
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func createUploadURL(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) (command.Result, error) {
	var in UploadURLInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	if fail := ValidateUploadURLInput(in); fail != nil {
		return command.Result{}, fail
	}
	if deps.Signer == nil {
		return command.Result{}, command.Problem("UNAVAILABLE", 503)
	}
	active, err := tx.Queries().CountActiveDocuments(ctx)
	if err != nil {
		return command.Result{}, err
	}
	if active >= MaxActivePerTenant {
		return command.Result{}, command.Problem("QUOTA_EXCEEDED", 429)
	}
	docID := uuid.NewString()
	objectKey := fmt.Sprintf("tenants/%s/quarantine/%s/original", tx.ID(), docID)
	var clientHash pgtype.Text
	if in.ClientSHA256 != nil && *in.ClientSHA256 != "" {
		clientHash = pgtype.Text{String: *in.ClientSHA256, Valid: true}
	}
	row, err := tx.Queries().InsertDocument(ctx, q.InsertDocumentParams{
		ID:           docID,
		TenantID:     tx.ID(),
		SupplierID:   toPGUUID(in.SupplierID),
		UploadedBy:   req.Actor,
		Filename:     strings.TrimSpace(in.Filename),
		DeclaredType: in.DeclaredType,
		ContentType:  in.ContentType,
		SizeBytes:    in.SizeBytes,
		ClientSha256: clientHash,
		ObjectKey:    objectKey,
	})
	if err != nil {
		return command.Result{}, err
	}
	expiresAt := time.Now().UTC().Add(UploadCapabilityTTL)
	token, err := deps.Signer.Sign(storage.Capability{
		Op:          storage.OpUpload,
		TenantID:    tx.ID(),
		DocumentID:  docID,
		ObjectKey:   objectKey,
		ContentType: in.ContentType,
		Filename:    row.Filename,
		MaxBytes:    in.SizeBytes,
		ExpiresAt:   expiresAt,
	})
	if err != nil {
		return command.Result{}, err
	}
	path := "/api/v1/documents/upload/" + token
	fullURL := strings.TrimRight(deps.PublicOrigin, "/") + path
	out := UploadInitView{
		Document: docViewFromInsert(row),
		Upload: CapabilityUpload{
			Method:           "PUT",
			URL:              fullURL,
			Path:             path,
			Token:            token,
			ExpiresAt:        expiresAt.Format(time.RFC3339),
			ExpiresInSeconds: int64(UploadCapabilityTTL.Seconds()),
			MaxBytes:         in.SizeBytes,
			RequiredHeaders: map[string]string{
				"Content-Type": "application/octet-stream",
			},
		},
	}
	return command.Item(row.ID, row.Version, out)
}

func UploadContent(ctx context.Context, store *db.Store, s3 *storage.Client, signer *storage.Signer, token string, body io.Reader) (UploadReceiptView, int64, *command.Failure) {
	if s3 == nil || !s3.Configured() || signer == nil {
		return UploadReceiptView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	claim, err := signer.Verify(token, storage.OpUpload, time.Now().UTC())
	if err != nil {
		return UploadReceiptView{}, 0, command.Problem("UNAUTHORIZED", 401)
	}
	var docVersion int64 = 1
	var contentType string
	if err := store.InSystemTenant(ctx, claim.TenantID, func(tx *db.TenantTx) error {
		doc, err := tx.Queries().GetDocument(ctx, claim.DocumentID)
		if err != nil {
			return err
		}
		if doc.Status != "UPLOADING" {
			return command.Problem("INVALID_STATE", 409)
		}
		if doc.ObjectKey != claim.ObjectKey {
			return command.Problem("FORBIDDEN", 403)
		}
		docVersion = doc.Version
		contentType = doc.ContentType
		return nil
	}); err != nil {
		var f *command.Failure
		if errors.As(err, &f) {
			return UploadReceiptView{}, 0, f
		}
		if errors.Is(err, pgx.ErrNoRows) {
			return UploadReceiptView{}, 0, command.Problem("NOT_FOUND", 404)
		}
		return UploadReceiptView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	putRes, err := s3.PutObject(ctx, claim.ObjectKey, contentType, body, claim.MaxBytes)
	if err != nil {
		if errors.Is(err, storage.ErrTooLarge) {
			return UploadReceiptView{}, 0, command.Problem("TOO_LARGE", 413)
		}
		if errors.Is(err, storage.ErrEmpty) {
			return UploadReceiptView{}, 0, command.Problem("INVALID", 422)
		}
		return UploadReceiptView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	var rec q.RecordDocumentUploadRow
	if err := store.InSystemTenant(ctx, claim.TenantID, func(tx *db.TenantTx) error {
		var e error
		rec, e = tx.Queries().RecordDocumentUpload(ctx, q.RecordDocumentUploadParams{
			UploadedSizeBytes: pgtype.Int8{Int64: putRes.SizeBytes, Valid: true},
			Sha256:            pgtype.Text{String: putRes.SHA256, Valid: true},
			ID:                claim.DocumentID,
		})
		return e
	}); err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return UploadReceiptView{}, 0, command.Problem("INVALID_STATE", 409)
		}
		return UploadReceiptView{}, 0, command.Problem("UNAVAILABLE", 503)
	}
	return UploadReceiptView{
		DocumentID:  rec.ID,
		ObjectKey:   rec.ObjectKey,
		SizeBytes:   putRes.SizeBytes,
		SHA256:      putRes.SHA256,
		ContentType: rec.ContentType,
		UploadedAt:  rec.UpdatedAt.Time.UTC().Format(time.RFC3339),
	}, docVersion, nil
}

func finalizeDocument(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) (command.Result, []events.Event, error) {
	var in FinalizeInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	if in.SHA256 != nil && *in.SHA256 != "" && !sha256Pattern.MatchString(*in.SHA256) {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	if deps.Storage == nil || !deps.Storage.Configured() {
		return command.Result{}, nil, command.Problem("UNAVAILABLE", 503)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if doc.Version != req.Version {
		return command.Result{}, nil, command.Stale(doc.Version)
	}
	if doc.Status != "UPLOADING" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	meta, err := deps.Storage.HeadObject(ctx, doc.ObjectKey)
	if err != nil {
		if errors.Is(err, storage.ErrNotFound) {
			return command.Result{}, nil, command.Problem("OBJECT_MISSING", 422)
		}
		return command.Result{}, nil, command.Problem("UNAVAILABLE", 503)
	}
	if meta.SizeBytes < 1 || meta.SizeBytes > MaxFileBytes {
		return command.Result{}, nil, command.Problem("TOO_LARGE", 413)
	}
	serverSHA := textVal(doc.Sha256)
	if serverSHA == "" {
		rc, _, gerr := deps.Storage.GetObject(ctx, doc.ObjectKey)
		if gerr != nil {
			return command.Result{}, nil, command.Problem("UNAVAILABLE", 503)
		}
		h := sha256.New()
		n, cerr := io.Copy(h, io.LimitReader(rc, MaxFileBytes+1))
		_ = rc.Close()
		if cerr != nil {
			return command.Result{}, nil, command.Problem("UNAVAILABLE", 503)
		}
		if n > MaxFileBytes || n != meta.SizeBytes {
			return command.Result{}, nil, command.Problem("INVALID", 422)
		}
		serverSHA = hex.EncodeToString(h.Sum(nil))
	}
	if in.SHA256 != nil && *in.SHA256 != "" && *in.SHA256 != serverSHA {
		return command.Result{}, nil, command.Problem("DIGEST_MISMATCH", 422)
	}
	var duplicateID *string
	dup, derr := tx.Queries().FindDuplicateDocument(ctx, q.FindDuplicateDocumentParams{
		ID:           doc.ID,
		Sha256:       pgtype.Text{String: serverSHA, Valid: true},
		DeclaredType: doc.DeclaredType,
		SupplierID:   doc.SupplierID,
	})
	if derr == nil && dup != "" {
		if in.AllowDuplicate != nil && !*in.AllowDuplicate {
			return command.Result{}, nil, command.Problem("DUPLICATE_DOCUMENT", 409)
		}
		duplicateID = &dup
	} else if derr != nil && !errors.Is(derr, pgx.ErrNoRows) {
		return command.Result{}, nil, derr
	}

	finalized, err := tx.Queries().FinalizeDocumentRow(ctx, q.FinalizeDocumentRowParams{
		Sha256:            pgtype.Text{String: serverSHA, Valid: true},
		UploadedSizeBytes: pgtype.Int8{Int64: meta.SizeBytes, Valid: true},
		DuplicateOfID:     toPGUUID(duplicateID),
		ID:                doc.ID,
		Version:           req.Version,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	jobRow, obRow, err := enqueueScanJob(ctx, tx, finalized.ID, finalized.Version, finalized.Filename, finalized.ContentType, serverSHA, meta.SizeBytes, req.Actor, deps.TraceID, deps.Traceparent, 1)
	if err != nil {
		return command.Result{}, nil, err
	}
	out := FinalizeResultView{
		Document:      docViewFromFinalize(finalized),
		Job:           jobs.ViewFromInsertRow(jobRow),
		DuplicateOfID: duplicateID,
	}
	res, err := command.Item(finalized.ID, finalized.Version, out)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func enqueueScanJob(ctx context.Context, tx *db.TenantTx, docID string, docVersion int64, filename, contentType, serverSHA string, sizeBytes int64, actorID, traceID, traceparent string, generation int32) (q.InsertJobRow, q.OutboxEvent, error) {
	tp := outbox.NormalizeTraceparent(traceparent)
	inputHash := scanInputHash(docID, serverSHA, generation)
	payload, _ := json.Marshal(map[string]any{
		"document_id":   docID,
		"filename":      filename,
		"declared_mime": contentType,
		"size_bytes":    sizeBytes,
		"sha256":        serverSHA,
	})
	jobRow, err := tx.Queries().InsertJob(ctx, q.InsertJobParams{
		TenantID:    tx.ID(),
		EntityType:  "DOCUMENT",
		EntityID:    docID,
		RunID:       docID,
		Stage:       jobs.StageDocumentScan,
		ChunkID:     "0",
		Queue:       jobs.QueueScan,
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
		return q.InsertJobRow{}, q.OutboxEvent{}, err
	}
	jid := jobRow.ID
	qu := jobs.QueueScan
	obRow, err := outbox.Enqueue(ctx, tx, "document.upload.finalized.v1", "DOCUMENT", docID, docVersion, &jid, &qu, tp, map[string]any{
		"document_id": docID,
		"job_id":      jobRow.ID,
		"stage":       jobs.StageDocumentScan,
		"queue":       jobs.QueueScan,
		"sha256":      serverSHA,
	})
	return jobRow, obRow, err
}

func scanInputHash(docID, serverSHA string, generation int32) string {
	h := sha256.Sum256([]byte(fmt.Sprintf("scan:v1:%s:%s:%d", docID, serverSHA, generation)))
	return hex.EncodeToString(h[:])
}

func listDocuments(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	typeFilter := strings.TrimSpace(req.Filters.Get("declaredType"))
	supplierFilter := strings.TrimSpace(req.Filters.Get("supplierId"))
	searchTerm := strings.TrimSpace(req.Filters.Get("q"))
	if statusFilter != "" && !validDocStatus(statusFilter) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if typeFilter != "" && !validDeclaredType(typeFilter) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if supplierFilter != "" && uuid.Validate(supplierFilter) != nil {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	rows, err := tx.Queries().ListDocuments(ctx, q.ListDocumentsParams{
		AfterID:            req.After,
		StatusFilter:       statusFilter,
		DeclaredTypeFilter: typeFilter,
		SupplierFilter:     supplierFilter,
		SearchTerm:         searchTerm,
		PageSize:           req.Limit + 1,
	})
	if err != nil {
		return command.Result{}, err
	}
	items := make([][]byte, 0, len(rows))
	for _, r := range rows {
		raw, err := json.Marshal(docViewFromList(r))
		if err != nil {
			return command.Result{}, err
		}
		items = append(items, raw)
	}
	return command.List(items)
}

func getDocument(ctx context.Context, tx *db.TenantTx, docID string) (command.Result, error) {
	doc, err := tx.Queries().GetDocument(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	pages, err := tx.Queries().ListDocumentPages(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	scans, err := tx.Queries().ListDocumentScanResults(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	jobRows, err := tx.Queries().ListEntityJobs(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	pageViews := make([]PageView, 0, len(pages))
	for _, p := range pages {
		pageViews = append(pageViews, PageView{
			ID:          p.ID,
			DocumentID:  p.DocumentID,
			PageNo:      p.PageNo,
			WidthPx:     int4Ptr(p.WidthPx),
			HeightPx:    int4Ptr(p.HeightPx),
			Checksum:    textPtr(p.Checksum),
			ArtifactKey: textPtr(p.ArtifactKey),
			CreatedAt:   p.CreatedAt.Time.UTC().Format(time.RFC3339),
		})
	}
	scanViews := make([]ScanResultView, 0, len(scans))
	for _, s := range scans {
		reasons := s.ReasonCodes
		if reasons == nil {
			reasons = []string{}
		}
		scanViews = append(scanViews, ScanResultView{
			ID:             s.ID,
			DocumentID:     s.DocumentID,
			JobID:          s.JobID,
			Verdict:        s.Verdict,
			DetectedMime:   s.DetectedMime,
			ServerSHA256:   s.ServerSha256,
			SizeBytes:      s.SizeBytes,
			PageCount:      int4Ptr(s.PageCount),
			ReasonCodes:    reasons,
			ScannerVersion: s.ScannerVersion,
			CreatedAt:      s.CreatedAt.Time.UTC().Format(time.RFC3339),
		})
	}
	jobViews := make([]jobs.JobView, 0, len(jobRows))
	for _, j := range jobRows {
		jobViews = append(jobViews, jobs.ViewFromEntityRow(j))
	}
	return command.Item(doc.ID, doc.Version, DetailView{
		Document:    docViewFromGet(doc),
		Pages:       pageViews,
		ScanResults: scanViews,
		Jobs:        jobViews,
	})
}

func getPreviewURL(ctx context.Context, tx *db.TenantTx, docID string, deps RuntimeDeps) (command.Result, error) {
	if deps.Signer == nil {
		return command.Result{}, command.Problem("UNAVAILABLE", 503)
	}
	doc, err := tx.Queries().GetDocument(ctx, docID)
	if err != nil {
		return command.Result{}, err
	}
	if !CanPreviewStatus(doc.Status, hasCleanScan(ctx, tx, doc.ID, doc.Status)) {
		return command.Result{}, command.Problem("DOCUMENT_NOT_PREVIEWABLE", 409)
	}
	expiresAt := time.Now().UTC().Add(PreviewCapabilityTTL)
	ct := doc.ContentType
	if doc.DetectedMime.Valid && doc.DetectedMime.String != "" {
		ct = doc.DetectedMime.String
	}
	token, err := deps.Signer.Sign(storage.Capability{
		Op:          storage.OpDownload,
		TenantID:    tx.ID(),
		DocumentID:  doc.ID,
		ObjectKey:   doc.ObjectKey,
		ContentType: ct,
		Filename:    doc.Filename,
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
		ContentType:      ct,
		Filename:         doc.Filename,
		ExpiresAt:        expiresAt.Format(time.RFC3339),
		ExpiresInSeconds: int64(PreviewCapabilityTTL.Seconds()),
	})
}

func DownloadContent(ctx context.Context, store *db.Store, s3 *storage.Client, signer *storage.Signer, token string) (io.ReadCloser, string, string, *command.Failure) {
	if s3 == nil || !s3.Configured() || signer == nil {
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	claim, err := signer.Verify(token, storage.OpDownload, time.Now().UTC())
	if err != nil {
		return nil, "", "", command.Problem("UNAUTHORIZED", 401)
	}
	var objectKey, contentType, filename string
	if err := store.InSystemTenant(ctx, claim.TenantID, func(tx *db.TenantTx) error {
		doc, err := tx.Queries().GetDocument(ctx, claim.DocumentID)
		if err != nil {
			return err
		}
		if !CanPreviewStatus(doc.Status, hasCleanScan(ctx, tx, doc.ID, doc.Status)) {
			return command.Problem("DOCUMENT_NOT_PREVIEWABLE", 409)
		}
		if doc.ObjectKey == claim.ObjectKey {
			objectKey = doc.ObjectKey
			contentType = doc.ContentType
			if doc.DetectedMime.Valid && doc.DetectedMime.String != "" {
				contentType = doc.DetectedMime.String
			}
			filename = doc.Filename
			return nil
		}
		art, aerr := tx.Queries().GetDocumentArtifactByKey(ctx, q.GetDocumentArtifactByKeyParams{
			DocumentID: doc.ID,
			ObjectKey:  claim.ObjectKey,
		})
		if aerr != nil {
			return command.Problem("FORBIDDEN", 403)
		}
		objectKey = art.ObjectKey
		contentType = art.MediaType
		filename = art.ArtifactName
		return nil
	}); err != nil {
		var f *command.Failure
		if errors.As(err, &f) {
			return nil, "", "", f
		}
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, "", "", command.Problem("NOT_FOUND", 404)
		}
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	rc, _, err := s3.GetObject(ctx, objectKey)
	if err != nil {
		if errors.Is(err, storage.ErrNotFound) {
			return nil, "", "", command.Problem("NOT_FOUND", 404)
		}
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	return rc, contentType, filename, nil
}

func cancelDocument(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, []events.Event, error) {
	var in jobs.ActionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	reason := strings.TrimSpace(in.Reason)
	if reason == "" || len(reason) > 240 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if doc.Version != req.Version {
		return command.Result{}, nil, command.Stale(doc.Version)
	}
	if doc.Status == "APPLIED" || doc.Status == "REJECTED" || doc.Status == "CANCELLED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	cancelledJobs, err := tx.Queries().CancelEntityActiveJobs(ctx, q.CancelEntityActiveJobsParams{
		LastErrorMessage: pgtype.Text{String: reason, Valid: true},
		EntityID:         doc.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	for _, cj := range cancelledJobs {
		if err := tx.Queries().CancelRunningAttemptsForEntity(ctx, q.CancelRunningAttemptsForEntityParams{
			ErrorMessage: pgtype.Text{String: reason, Valid: true},
			JobID:        cj.ID,
		}); err != nil {
			return command.Result{}, nil, err
		}
	}
	updated, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
		Status:          "CANCELLED",
		RejectionReason: pgtype.Text{String: reason, Valid: true},
		RetentionState:  "ACTIVE",
		ID:              doc.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := command.Item(updated.ID, updated.Version, docViewFromUpdate(updated))
	return res, nil, err
}

func retryDocument(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) (command.Result, []events.Event, error) {
	var in jobs.ActionInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	reason := strings.TrimSpace(in.Reason)
	if reason == "" || len(reason) > 240 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if doc.Version != req.Version {
		return command.Result{}, nil, command.Stale(doc.Version)
	}
	if doc.Status != "FAILED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	serverSHA := textVal(doc.Sha256)
	if serverSHA == "" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}
	maxGen, err := tx.Queries().MaxJobGenerationForEntityStage(ctx, q.MaxJobGenerationForEntityStageParams{
		EntityID: doc.ID,
		Stage:    jobs.StageDocumentScan,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	updated, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
		Status:          "QUARANTINED",
		RejectionReason: pgtype.Text{},
		RetentionState:  "ACTIVE",
		ID:              doc.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	sizeBytes := doc.SizeBytes
	if doc.UploadedSizeBytes.Valid {
		sizeBytes = doc.UploadedSizeBytes.Int64
	}
	jobRow, obRow, err := enqueueScanJob(ctx, tx, updated.ID, updated.Version, updated.Filename, updated.ContentType, serverSHA, sizeBytes, req.Actor, deps.TraceID, deps.Traceparent, maxGen+1)
	if err != nil {
		return command.Result{}, nil, err
	}
	out := FinalizeResultView{
		Document:      docViewFromUpdate(updated),
		Job:           jobs.ViewFromInsertRow(jobRow),
		DuplicateOfID: uuidPtr(updated.DuplicateOfID),
	}
	res, err := command.Item(updated.ID, updated.Version, out)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func RecordScanResult(ctx context.Context, tx *db.TenantTx, docID, requestID, traceparent string, in ScanResultInput) (ScanRecordedView, int64, []events.Event, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	in.ScannerVersion = strings.TrimSpace(in.ScannerVersion)
	if uuid.Validate(in.JobID) != nil || in.WorkerID == "" || in.FenceToken < 1 || in.InputHash == "" || !sha256Pattern.MatchString(in.ServerSHA256) || in.ScannerVersion == "" {
		return ScanRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if in.Verdict != "CLEAN" && in.Verdict != "REJECTED" && in.Verdict != "FAILED" {
		return ScanRecordedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	curJob, err := tx.Queries().LockJobWithClock(ctx, in.JobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return ScanRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if curJob.EntityID != docID || curJob.Stage != jobs.StageDocumentScan {
		return ScanRecordedView{}, 0, nil, command.Problem("CONFLICT", 409)
	}
	if fail := jobs.ValidateActiveLease(curJob.State, textVal(curJob.LeaseOwner), in.WorkerID, curJob.FenceToken, in.FenceToken, curJob.LeaseValid); fail != nil {
		return ScanRecordedView{}, 0, nil, fail
	}
	if curJob.InputHash != in.InputHash {
		return ScanRecordedView{}, 0, nil, command.Problem("INPUT_HASH_MISMATCH", 409)
	}
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, docID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return ScanRecordedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if doc.Status != "QUARANTINED" {
		return ScanRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
	}
	reasons := in.ReasonCodes
	if reasons == nil {
		reasons = []string{}
	}
	var pageCount pgtype.Int4
	if in.PageCount != nil {
		pageCount = pgtype.Int4{Int32: *in.PageCount, Valid: true}
	}
	scanRow, err := tx.Queries().InsertFileScanResult(ctx, q.InsertFileScanResultParams{
		TenantID:       tx.ID(),
		DocumentID:     docID,
		JobID:          in.JobID,
		Verdict:        in.Verdict,
		DetectedMime:   in.DetectedMime,
		ServerSha256:   in.ServerSHA256,
		SizeBytes:      in.SizeBytes,
		PageCount:      pageCount,
		ReasonCodes:    reasons,
		ScannerVersion: in.ScannerVersion,
	})
	if err != nil {
		return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	var emitted []events.Event
	var docStatus, jobState string
	var docVersion int64

	switch in.Verdict {
	case "CLEAN":
		if in.PageCount != nil && *in.PageCount > 0 {
			limit := *in.PageCount
			if limit > 50 {
				limit = 50
			}
			for p := int32(1); p <= limit; p++ {
				_ = tx.Queries().InsertDocumentPage(ctx, q.InsertDocumentPageParams{
					TenantID:   tx.ID(),
					DocumentID: docID,
					PageNo:     p,
				})
			}
		}
		updatedDoc, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
			Status:          "QUEUED",
			DetectedMime:    pgtype.Text{String: in.DetectedMime, Valid: in.DetectedMime != ""},
			Sha256:          pgtype.Text{String: in.ServerSHA256, Valid: true},
			PageCount:       pageCount,
			RejectionReason: pgtype.Text{},
			RetentionState:  "ACTIVE",
			ID:              docID,
		})
		if err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		resJSON, _ := json.Marshal(map[string]any{"verdict": "CLEAN", "scan_result_id": scanRow.ID, "detected_mime": in.DetectedMime})
		comp, err := tx.Queries().CompleteJobRow(ctx, q.CompleteJobRowParams{
			ResultDigest: pgtype.Text{String: in.ServerSHA256, Valid: true},
			Result:       resJSON,
			ID:           in.JobID,
			LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
			FenceToken:   in.FenceToken,
		})
		if err != nil {
			if errors.Is(err, pgx.ErrNoRows) {
				return ScanRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
			}
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
			Outcome:    "SUCCEEDED",
			JobID:      in.JobID,
			FenceToken: in.FenceToken,
		}); err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		detectedMime := in.DetectedMime
		if detectedMime == "" {
			detectedMime = doc.ContentType
		}
		obRow, err := outbox.Enqueue(ctx, tx, "document.scan.passed.v1", "DOCUMENT", docID, updatedDoc.Version, nil, nil, tp, map[string]any{
			"document_id":    docID,
			"job_id":         in.JobID,
			"scan_result_id": scanRow.ID,
			"detected_mime":  detectedMime,
			"server_sha256":  in.ServerSHA256,
		})
		if err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		emitted = append(emitted, outbox.ToSSEEvent(obRow))
		sizeBytes := in.SizeBytes
		if sizeBytes <= 0 {
			sizeBytes = doc.SizeBytes
		}
		if _, err := enqueueExtractJob(ctx, tx, docID, updatedDoc.Version, doc.Filename, doc.ContentType, detectedMime, doc.DeclaredType, in.ServerSHA256, sizeBytes, curJob.RequestedBy, curJob.TraceID, tp, 1); err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		docStatus, jobState, docVersion = updatedDoc.Status, comp.State, updatedDoc.Version

	case "REJECTED":
		if len(reasons) == 0 {
			reasons = []string{"FILE_INVALID"}
		}
		reasonText := strings.Join(reasons, ",")
		updatedDoc, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
			Status:          "REJECTED",
			DetectedMime:    pgtype.Text{String: in.DetectedMime, Valid: in.DetectedMime != ""},
			Sha256:          pgtype.Text{String: in.ServerSHA256, Valid: true},
			PageCount:       pageCount,
			RejectionReason: pgtype.Text{String: reasonText, Valid: true},
			RetentionState:  "QUARANTINE_PURGE_PENDING",
			ID:              docID,
		})
		if err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		resJSON, _ := json.Marshal(map[string]any{"verdict": "REJECTED", "scan_result_id": scanRow.ID, "reason_codes": reasons})
		comp, err := tx.Queries().CompleteJobRow(ctx, q.CompleteJobRowParams{
			ResultDigest: pgtype.Text{String: in.ServerSHA256, Valid: true},
			Result:       resJSON,
			ID:           in.JobID,
			LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
			FenceToken:   in.FenceToken,
		})
		if err != nil {
			if errors.Is(err, pgx.ErrNoRows) {
				return ScanRecordedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
			}
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
			Outcome:    "SUCCEEDED",
			JobID:      in.JobID,
			FenceToken: in.FenceToken,
		}); err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		obRow, err := outbox.Enqueue(ctx, tx, "document.scan.rejected.v1", "DOCUMENT", docID, updatedDoc.Version, nil, nil, tp, map[string]any{
			"document_id":    docID,
			"job_id":         in.JobID,
			"scan_result_id": scanRow.ID,
			"reason_codes":   reasons,
		})
		if err != nil {
			return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		emitted = append(emitted, outbox.ToSSEEvent(obRow))
		docStatus, jobState, docVersion = updatedDoc.Status, comp.State, updatedDoc.Version

	case "FAILED":
		errCode := "SCAN_INFRA_FAILED"
		if len(reasons) > 0 {
			errCode = reasons[0]
		}
		failRec, _, sseEv, fail := jobs.Fail(ctx, tx, in.JobID, jobs.FailInput{
			WorkerID:     in.WorkerID,
			FenceToken:   in.FenceToken,
			ErrorCode:    errCode,
			ErrorMessage: "Isolated scanner failed: " + errCode,
			Retryable:    in.Retryable,
		}, requestID)
		if fail != nil {
			return ScanRecordedView{}, 0, nil, fail
		}
		if sseEv != nil {
			emitted = append(emitted, *sseEv)
		}
		jobState = failRec.State
		if failRec.State == jobs.StateDeadLetter {
			updatedDoc, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
				Status:          "FAILED",
				RejectionReason: pgtype.Text{String: errCode, Valid: true},
				RetentionState:  "ACTIVE",
				ID:              docID,
			})
			if err != nil {
				return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
			}
			docStatus, docVersion = updatedDoc.Status, updatedDoc.Version
		} else {
			docStatus, docVersion = doc.Status, doc.Version
		}
	}

	diff, _ := json.Marshal(map[string]any{"verdict": in.Verdict, "scan_result_id": scanRow.ID, "document_status": docStatus, "job_state": jobState})
	if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
		TenantID:  tx.ID(),
		ActorID:   curJob.RequestedBy,
		Action:    "recordDocumentScanResult",
		Entity:    "document",
		EntityID:  docID,
		Version:   docVersion,
		Reason:    "Isolated scanner verdict " + in.Verdict,
		Diff:      diff,
		RequestID: requestID,
		TraceID:   curJob.TraceID,
	}); err != nil {
		return ScanRecordedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	return ScanRecordedView{
		DocumentID:     docID,
		DocumentStatus: docStatus,
		JobID:          in.JobID,
		JobState:       jobState,
		ScanResultID:   scanRow.ID,
		Verdict:        in.Verdict,
	}, docVersion, emitted, nil
}

type QuarantineMeta struct {
	SHA256       string
	Filename     string
	DeclaredMime string
}

func OpenQuarantineContent(ctx context.Context, store *db.Store, s3 *storage.Client, docID, jobID, workerID string, fenceToken int64) (io.ReadCloser, QuarantineMeta, *command.Failure) {
	if s3 == nil || !s3.Configured() {
		return nil, QuarantineMeta{}, command.Problem("UNAVAILABLE", 503)
	}
	tenantID, err := store.DocumentTenant(ctx, docID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, QuarantineMeta{}, command.Problem("NOT_FOUND", 404)
		}
		return nil, QuarantineMeta{}, command.Problem("UNAVAILABLE", 503)
	}
	var objectKey string
	var meta QuarantineMeta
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
		doc, err := tx.Queries().GetDocument(ctx, docID)
		if err != nil {
			return err
		}
		if doc.Status != "QUARANTINED" && doc.Status != "QUEUED" && doc.Status != "PROCESSING" {
			return command.Problem("INVALID_STATE", 409)
		}
		objectKey = doc.ObjectKey
		meta = QuarantineMeta{
			SHA256:       textVal(doc.Sha256),
			Filename:     doc.Filename,
			DeclaredMime: doc.ContentType,
		}
		return nil
	}); err != nil {
		var f *command.Failure
		if errors.As(err, &f) {
			return nil, QuarantineMeta{}, f
		}
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, QuarantineMeta{}, command.Problem("NOT_FOUND", 404)
		}
		return nil, QuarantineMeta{}, command.Problem("UNAVAILABLE", 503)
	}
	rc, _, err := s3.GetObject(ctx, objectKey)
	if err != nil {
		if errors.Is(err, storage.ErrNotFound) {
			return nil, QuarantineMeta{}, command.Problem("NOT_FOUND", 404)
		}
		return nil, QuarantineMeta{}, command.Problem("UNAVAILABLE", 503)
	}
	return rc, meta, nil
}

func allowedContentType(ct string) bool {
	switch ct {
	case "application/pdf",
		"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
		"text/csv",
		"image/png",
		"image/jpeg":
		return true
	default:
		return false
	}
}

func validDeclaredType(t string) bool {
	switch t {
	case "SUPPLIER_QUOTE", "PURCHASE_LIST", "SUPPLIER_INVOICE", "UNKNOWN":
		return true
	default:
		return false
	}
}

func validDocStatus(s string) bool {
	switch s {
	case "UPLOADING", "QUARANTINED", "QUEUED", "PROCESSING", "QUEUED_FOR_MATCH", "NEEDS_REVIEW", "READY", "APPLIED", "REJECTED", "FAILED", "CANCELLED":
		return true
	default:
		return false
	}
}

func docViewFromInsert(r q.InsertDocumentRow) DocumentView {
	return buildDocView(r.ID, r.Version, r.Filename, r.DeclaredType, r.ContentType, r.DetectedMime, r.SizeBytes, r.UploadedSizeBytes, r.Sha256, r.Status, r.SupplierID, r.DuplicateOfID, r.UploadedBy, r.PageCount, r.RejectionReason, r.CreatedAt, r.UpdatedAt)
}

func docViewFromFinalize(r q.FinalizeDocumentRowRow) DocumentView {
	return buildDocView(r.ID, r.Version, r.Filename, r.DeclaredType, r.ContentType, r.DetectedMime, r.SizeBytes, r.UploadedSizeBytes, r.Sha256, r.Status, r.SupplierID, r.DuplicateOfID, r.UploadedBy, r.PageCount, r.RejectionReason, r.CreatedAt, r.UpdatedAt)
}

func docViewFromUpdate(r q.UpdateDocumentStatusRow) DocumentView {
	return buildDocView(r.ID, r.Version, r.Filename, r.DeclaredType, r.ContentType, r.DetectedMime, r.SizeBytes, r.UploadedSizeBytes, r.Sha256, r.Status, r.SupplierID, r.DuplicateOfID, r.UploadedBy, r.PageCount, r.RejectionReason, r.CreatedAt, r.UpdatedAt)
}

func docViewFromList(r q.ListDocumentsRow) DocumentView {
	return buildDocView(r.ID, r.Version, r.Filename, r.DeclaredType, r.ContentType, r.DetectedMime, r.SizeBytes, r.UploadedSizeBytes, r.Sha256, r.Status, r.SupplierID, r.DuplicateOfID, r.UploadedBy, r.PageCount, r.RejectionReason, r.CreatedAt, r.UpdatedAt)
}

func docViewFromGet(r q.GetDocumentRow) DocumentView {
	return buildDocView(r.ID, r.Version, r.Filename, r.DeclaredType, r.ContentType, r.DetectedMime, r.SizeBytes, r.UploadedSizeBytes, r.Sha256, r.Status, r.SupplierID, r.DuplicateOfID, r.UploadedBy, r.PageCount, r.RejectionReason, r.CreatedAt, r.UpdatedAt)
}

func DocViewFromGet(r q.GetDocumentRow) DocumentView {
	return docViewFromGet(r)
}

func buildDocView(id string, version int64, filename, declaredType, contentType string, detectedMime pgtype.Text, sizeBytes int64, uploadedSize pgtype.Int8, sha pgtype.Text, status string, supplierID, duplicateOfID pgtype.UUID, uploadedBy string, pageCount pgtype.Int4, rejectionReason pgtype.Text, createdAt, updatedAt pgtype.Timestamptz) DocumentView {
	sz := sizeBytes
	if uploadedSize.Valid && uploadedSize.Int64 > 0 {
		sz = uploadedSize.Int64
	}
	return DocumentView{
		ID:              id,
		Version:         version,
		Filename:        filename,
		DeclaredType:    declaredType,
		ContentType:     contentType,
		DetectedMime:    textPtr(detectedMime),
		SizeBytes:       sz,
		SHA256:          textPtr(sha),
		Status:          status,
		SupplierID:      uuidPtr(supplierID),
		DuplicateOfID:   uuidPtr(duplicateOfID),
		UploadedBy:      uploadedBy,
		PageCount:       int4Ptr(pageCount),
		RejectionReason: textPtr(rejectionReason),
		CreatedAt:       createdAt.Time.UTC().Format(time.RFC3339),
		UpdatedAt:       updatedAt.Time.UTC().Format(time.RFC3339),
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
