package reporting

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/url"
	"slices"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/storage"
)

const (
	ExportStage      = "REPORT_EXPORT"
	ExportQueue      = "general"
	exportPermission = "report.procurement.read"
)

type exportFilters struct {
	Format      string `json:"format"`
	StartDate   string `json:"startDate,omitempty"`
	EndDate     string `json:"endDate,omitempty"`
	WarehouseID string `json:"warehouseId,omitempty"`
	SupplierID  string `json:"supplierId,omitempty"`
	Status      string `json:"status,omitempty"`
}

type exportView struct {
	ID            string        `json:"id"`
	JobID         string        `json:"jobId"`
	Version       int64         `json:"version"`
	State         string        `json:"state"`
	Filters       exportFilters `json:"filters"`
	CreatedAt     time.Time     `json:"createdAt"`
	ExpiresAt     time.Time     `json:"expiresAt"`
	DownloadToken string        `json:"downloadToken,omitempty"`
}

func (f exportFilters) query() url.Values {
	filters := make(url.Values)
	for name, value := range map[string]string{
		"startDate": f.StartDate, "endDate": f.EndDate, "warehouseId": f.WarehouseID,
		"supplierId": f.SupplierID, "status": f.Status,
	} {
		if value != "" {
			filters.Set(name, value)
		}
	}
	return filters
}

func Exports(ctx context.Context, tx *db.TenantTx, req command.Request, signer *storage.Signer, requestID, traceID, traceparent string) (command.Result, error) {
	switch req.Operation {
	case "listReportExports":
		rows, err := tx.Queries().ListReportExports(ctx, q.ListReportExportsParams{
			ActorID: req.Actor, AfterID: req.After, PageSize: req.Limit + 1,
		})
		if err != nil {
			return command.Result{}, err
		}
		return command.List(rows)
	case "createReportExport":
		id, err := enqueueExport(ctx, tx, req, traceID, traceparent)
		if err != nil {
			return command.Result{}, err
		}
		req.ID = id
	}
	row, err := tx.Queries().GetReportExport(ctx, q.GetReportExportParams{ID: req.ID, ActorID: req.Actor})
	if err != nil {
		return command.Result{}, err
	}
	view := exportView{
		ID: row.ID, JobID: row.JobID, Version: row.Version, State: row.State,
		CreatedAt: row.CreatedAt.Time, ExpiresAt: row.ExpiresAt.Time,
	}
	if err := json.Unmarshal(row.Filters, &view.Filters); err != nil {
		return command.Result{}, err
	}
	if req.Operation == "getReportExportDownload" {
		now := time.Now().UTC()
		if row.State != "SUCCEEDED" || !row.ObjectKey.Valid || !now.Before(view.ExpiresAt) {
			return command.Result{}, command.Problem("EXPORT_NOT_AVAILABLE", 409)
		}
		if signer == nil {
			return command.Result{}, command.Problem("UNAVAILABLE", 503)
		}
		expires := now.Add(5 * time.Minute)
		if view.ExpiresAt.Before(expires) {
			expires = view.ExpiresAt
		}
		view.DownloadToken, err = signer.Sign(storage.Capability{
			Op: storage.OpReportDownload, TenantID: tx.ID(), ActorID: req.Actor, DocumentID: row.ID,
			ObjectKey: row.ObjectKey.String, ExpiresAt: expires,
		})
		if err != nil {
			return command.Result{}, err
		}
		if err := tx.Queries().Record(ctx, q.RecordParams{
			TenantID: tx.ID(), ActorID: req.Actor, Entity: "report_export", EntityID: row.ID,
			Action: req.Operation, Version: row.Version, Reason: "Authorized report download capability",
			Diff: row.Filters, RequestID: requestID, TraceID: traceID,
		}); err != nil {
			return command.Result{}, err
		}
	}
	return command.Item(row.ID, row.Version, view)
}

func enqueueExport(ctx context.Context, tx *db.TenantTx, req command.Request, traceID, traceparent string) (string, error) {
	var input exportFilters
	if err := command.Decode(req.Body, &input); err != nil {
		return "", err
	}
	if input.Format != "CSV" && input.Format != "XLSX" {
		return "", command.Problem("INVALID_FILTER", 422)
	}
	filters := input.query()
	window, invalid := readWindow(filters, time.Now().UTC())
	if invalid != nil {
		return "", invalid
	}
	if _, _, _, invalid := procurementFilters(filters); invalid != nil {
		return "", invalid
	}
	input.StartDate = window.from.Time.Format(time.DateOnly)
	input.EndDate = window.to.Time.Format(time.DateOnly)
	wire, err := json.Marshal(input)
	if err != nil {
		return "", err
	}
	id := uuid.NewString()
	digest := sha256.Sum256(wire)
	tp := outbox.NormalizeTraceparent(traceparent)
	job, err := tx.Queries().InsertJob(ctx, q.InsertJobParams{
		TenantID: tx.ID(), RequestedBy: req.Actor, EntityType: "REPORT_EXPORT", EntityID: id, RunID: id,
		Stage: ExportStage, Queue: ExportQueue, ChunkID: "0", Generation: 1,
		MaxAttempts: jobs.DefaultMaxAttempts, DueAt: pgtype.Timestamptz{Time: time.Now().UTC(), Valid: true},
		InputHash: hex.EncodeToString(digest[:]), Payload: wire, TraceID: traceID, Traceparent: tp,
	})
	if err != nil {
		return "", err
	}
	if err := tx.Queries().CreateReportExport(ctx, q.CreateReportExportParams{
		ID: id, TenantID: tx.ID(), ActorID: req.Actor, JobID: job.ID, Filters: wire,
	}); err != nil {
		return "", err
	}
	queue := ExportQueue
	_, err = outbox.Enqueue(ctx, tx, "job.dispatch.requested.v1", "REPORT_EXPORT", id, 1, &job.ID, &queue, tp,
		map[string]any{"job_id": job.ID, "stage": ExportStage, "queue": queue, "generation": 1})
	return id, err
}

func actorCanExport(ctx context.Context, tx *db.TenantTx, actor string) (bool, error) {
	member, err := tx.Queries().CheckMember(ctx, actor)
	if err != nil {
		return false, err
	}
	return member.Status == "ACTIVE" && slices.Contains(db.Permissions(member.Roles), exportPermission), nil
}

func exportContentType(format string) string {
	if format == "XLSX" {
		return xlsxType
	}
	return csvType
}

func exportName(format string) string {
	return "procurement-simulation." + strings.ToLower(format)
}
