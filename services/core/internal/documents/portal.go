package documents

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"
	"net/http"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"regexp"
	"strings"
)

var externalIDPattern = regexp.MustCompile(`^[A-Za-z0-9._-]{1,80}$`)

type portalSubmission struct {
	ExternalID   string  `json:"externalId"`
	SupplierCode *string `json:"supplierCode"`
	Filename     string  `json:"filename"`
	ContentType  string  `json:"contentType"`
	DeclaredType string  `json:"declaredType"`
	Content      []byte  `json:"contentBase64"`
}

func (in portalSubmission) valid() bool {
	if in.SupplierCode == nil || len(*in.SupplierCode) > 160 || strings.ContainsRune(*in.SupplierCode, 0) || !externalIDPattern.MatchString(in.ExternalID) || len(in.Content) > 2<<20 || (in.DeclaredType != "SUPPLIER_QUOTE" && in.DeclaredType != "SUPPLIER_INVOICE") {
		return false
	}
	switch in.ContentType {
	case "application/pdf", "image/png", "image/jpeg":
		return http.DetectContentType(in.Content) == in.ContentType
	}
	return false
}

func portalConflict(f q.PortalConflictRow, claimed, bound string) string {
	switch {
	case f.DeliveryTaken:
		return "DUPLICATE_ID"
	case !f.DigestTaken.Valid || f.DigestTaken.Bool:
		return "DUPLICATE_CONTENT"
	case f.Matches > 1:
		return "AMBIGUOUS"
	case f.Matches == 0:
		return "UNKNOWN_CODE"
	case !strings.EqualFold(claimed, bound):
		return "IDENTITY_CONFLICT"
	}
	return ""
}

func portalCommand(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) (command.Result, []events.Event, error) {
	x := tx.Queries()
	var ev []events.Event
	var err error
	switch req.Operation {
	case "listPortalDeliveries", "listDeliveryReviews":
		filter := q.PortalDeliveryViewsParams{AfterID: req.After, PageSize: req.Limit + 1, HeldOnly: req.Operation == "listDeliveryReviews"}
		if !filter.HeldOnly {
			filter.Actor = req.Actor
		}
		rows, e := x.PortalDeliveryViews(ctx, filter)
		if e != nil {
			return command.Result{}, nil, e
		}
		out, e := command.List(rows)
		return out, nil, e
	case "submitPortalDelivery":
		req.ID, ev, err = submitDelivery(ctx, tx, req, deps)
	case "decideDeliveryReview", "retryPortalDelivery":
		ev, err = changeDelivery(ctx, tx, req, deps)
	}
	if err != nil {
		return command.Result{}, nil, err
	}
	rows, err := x.PortalDeliveryViews(ctx, q.PortalDeliveryViewsParams{OneDoc: req.ID, AfterID: uuid.Nil.String(), PageSize: 1})
	if err != nil {
		return command.Result{}, nil, err
	}
	if len(rows) != 1 {
		return command.Result{}, nil, pgx.ErrNoRows
	}
	var v struct{ Version int64 }
	if err = json.Unmarshal(rows[0], &v); err != nil {
		return command.Result{}, nil, err
	}
	return command.Result{ID: req.ID, Version: v.Version, Data: rows[0]}, ev, nil
}

func submitDelivery(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) (string, []events.Event, error) {
	var in portalSubmission
	if command.Decode(req.Body, &in) != nil || !in.valid() {
		return "", nil, command.Problem("INVALID", 422)
	}
	if deps.Storage == nil || !deps.Storage.Configured() {
		return "", nil, command.Problem("UNAVAILABLE", 503)
	}
	x := tx.Queries()
	b, err := x.PortalBinding(ctx, req.Actor)
	if err != nil {
		return "", nil, err
	}
	sum := sha256.Sum256(in.Content)
	digest := hex.EncodeToString(sum[:])
	prior, err := x.ExistingDelivery(ctx, q.ExistingDeliveryParams{UserID: req.Actor, ExternalID: in.ExternalID, Digest: digest})
	if err == nil {
		return prior, nil, nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return "", nil, err
	}
	claimed := strings.TrimSpace(*in.SupplierCode)
	f, err := x.PortalConflict(ctx, q.PortalConflictParams{Doc: uuid.Nil.String(), Supplier: b.ID, ExternalID: in.ExternalID, Digest: digest, Claimed: claimed})
	if err != nil {
		return "", nil, err
	}
	conflict := portalConflict(f, claimed, b.Code)
	req.Body, err = json.Marshal(UploadURLInput{Filename: in.Filename, ContentType: in.ContentType, DeclaredType: in.DeclaredType, SizeBytes: int64(len(in.Content)), SupplierID: &b.ID})
	if err != nil {
		return "", nil, err
	}
	init, err := createUploadURL(ctx, tx, req, deps)
	if err != nil {
		return "", nil, err
	}
	doc, err := x.GetDocument(ctx, init.ID)
	if err != nil {
		return "", nil, err
	}
	put, err := deps.Storage.PutObject(ctx, doc.ObjectKey, doc.ContentType, bytes.NewReader(in.Content), doc.SizeBytes)
	if err != nil || put.SHA256 != digest || put.SizeBytes != doc.SizeBytes {
		return "", nil, command.Problem("UNAVAILABLE", 503)
	}
	if _, err = x.RecordDocumentUpload(ctx, q.RecordDocumentUploadParams{ID: init.ID, Sha256: pgtype.Text{String: digest, Valid: true}, UploadedSizeBytes: pgtype.Int8{Int64: put.SizeBytes, Valid: true}}); err != nil {
		return "", nil, err
	}
	state := "RELEASED"
	if conflict != "" {
		state = "HELD"
	}
	if err = x.InsertPortalDelivery(ctx, q.InsertPortalDeliveryParams{TenantID: tx.ID(), DocumentID: init.ID, UserID: req.Actor, SupplierID: b.ID, ExternalID: in.ExternalID, ClaimedCode: claimed, Digest: digest, State: state, Conflict: conflict}); err != nil {
		return "", nil, err
	}
	if state == "HELD" {
		return init.ID, nil, nil
	}
	req.ID, req.Version, req.Body = init.ID, init.Version, json.RawMessage(`{"allowDuplicate":false}`)
	_, ev, err := finalizeDocument(ctx, tx, req, deps)
	return init.ID, ev, err
}

func changeDelivery(ctx context.Context, tx *db.TenantTx, req command.Request, deps RuntimeDeps) ([]events.Event, error) {
	x := tx.Queries()
	p, err := x.GetPortalDelivery(ctx, req.ID)
	if err != nil {
		return nil, err
	}
	if req.Operation == "retryPortalDelivery" {
		if p.UserID != req.Actor {
			return nil, pgx.ErrNoRows
		}
		if p.State != "RELEASED" {
			return nil, command.Problem("INVALID_STATE", 409)
		}
		_, ev, e := retryDocument(ctx, tx, req, deps)
		return ev, e
	}
	var in struct{ Decision, Reason string }
	if command.Decode(req.Body, &in) != nil || strings.TrimSpace(in.Reason) == "" || len(in.Reason) > 240 || (in.Decision != "RELEASE" && in.Decision != "REJECT") {
		return nil, command.Problem("INVALID", 422)
	}
	doc, err := x.GetDocumentForUpdate(ctx, p.DocumentID)
	if err != nil {
		return nil, err
	}
	if doc.Version != req.Version {
		return nil, command.Stale(doc.Version)
	}
	if p.State != "HELD" || doc.Status != "UPLOADING" {
		return nil, command.Problem("INVALID_STATE", 409)
	}
	resolution := q.ResolvePortalDeliveryParams{DocumentID: p.DocumentID, Reason: strings.TrimSpace(in.Reason), State: "REJECTED"}
	var ev []events.Event
	if in.Decision == "RELEASE" {
		member, e := x.CheckMember(ctx, p.UserID)
		if e != nil {
			return nil, e
		}
		if member.Status != "ACTIVE" || len(member.Roles) != 1 || member.Roles[0] != "SupplierPortal" {
			return nil, command.Problem("INVALID_STATE", 409)
		}
		b, e := x.PortalBinding(ctx, p.UserID)
		if e != nil {
			return nil, e
		}
		f, e := x.PortalConflict(ctx, q.PortalConflictParams{Doc: p.DocumentID, Supplier: b.ID, ExternalID: p.ExternalID, Digest: p.Digest, Claimed: p.ClaimedCode})
		if e != nil {
			return nil, e
		}
		if f.Matches != 1 || b.ID != p.SupplierID {
			return nil, command.Problem("INVALID_STATE", 409)
		}
		if f.DeliveryTaken || !f.DigestTaken.Valid || f.DigestTaken.Bool {
			return nil, command.Problem("DUPLICATE_DOCUMENT", 409)
		}
		resolution.State = "RELEASED"
		req.Body = json.RawMessage(`{"allowDuplicate":false}`)
		_, ev, err = finalizeDocument(ctx, tx, req, deps)
	} else {
		_, err = x.UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{ID: req.ID, Status: "REJECTED", RetentionState: "QUARANTINE_PURGE_PENDING", RejectionReason: pgtype.Text{String: "PORTAL_REJECTED", Valid: true}})
	}
	if err != nil {
		return nil, err
	}
	return ev, x.ResolvePortalDelivery(ctx, resolution)
}
