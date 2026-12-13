package reporting

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/storage"
)

const maxReportExportBytes = 16 << 20

func ProcessExport(ctx context.Context, store *db.Store, s3 *storage.Client, tenantID, jobID, worker string) error {
	ctx, cancel := context.WithTimeout(ctx, 24*time.Second)
	defer cancel()
	var claim jobs.ClaimResult
	var actor, id string
	err := store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		job, err := tx.Queries().GetJob(ctx, jobID)
		if err != nil {
			return err
		}
		if job.Stage != ExportStage || job.EntityType != "REPORT_EXPORT" {
			return errors.New("job is not a report export")
		}
		actor, id = job.RequestedBy, job.EntityID
		var failure *command.Failure
		claim, _, failure = jobs.Claim(ctx, tx, jobID, jobs.ClaimInput{
			WorkerID: worker, Queue: ExportQueue, LeaseSeconds: 45,
		})
		if failure != nil {
			return failure
		}
		return nil
	})
	if err != nil || !claim.Claimed {
		return err
	}

	requestID := uuid.NewString()
	var body []byte
	var contentType, format string
	err = store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		row, err := tx.Queries().GetReportExport(ctx, q.GetReportExportParams{ID: id, ActorID: actor})
		if err != nil {
			return err
		}
		if row.JobID != jobID || row.State == "EXPIRED" {
			return command.Problem("EXPORT_EXPIRED", 409)
		}
		allowed, err := actorCanExport(ctx, tx, actor)
		if err != nil {
			return err
		}
		if !allowed {
			return command.Problem("EXPORT_ACCESS_REVOKED", 403)
		}
		var filters exportFilters
		if err := json.Unmarshal(row.Filters, &filters); err != nil {
			return err
		}
		format = filters.Format
		body, contentType, err = renderProcurementExport(ctx, tx, filters)
		return err
	})
	if err != nil {
		return failExport(ctx, store, tenantID, claim, worker, requestID, err)
	}
	key := fmt.Sprintf("tenants/%s/report-exports/%s/%d/%s", tenantID, id, claim.FenceToken, exportName(format))
	artifact, err := s3.PutObject(ctx, key, contentType, bytes.NewReader(body), maxReportExportBytes)
	if err != nil {
		return failExport(ctx, store, tenantID, claim, worker, requestID, err)
	}

	err = store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		if _, err := tx.Queries().OrgLock(ctx, tenantID); err != nil {
			return err
		}
		allowed, err := actorCanExport(ctx, tx, actor)
		if err != nil {
			return err
		}
		if !allowed {
			return command.Problem("EXPORT_ACCESS_REVOKED", 403)
		}
		_, _, failure := jobs.Complete(ctx, tx, jobID, jobs.CompleteInput{
			WorkerID: worker, FenceToken: claim.FenceToken, InputHash: *claim.InputHash,
			OutputSchemaVersion: 1, ResultDigest: artifact.SHA256,
			Result: map[string]any{"exportId": id, "bytes": artifact.SizeBytes},
		}, requestID)
		if failure != nil {
			return failure
		}
		updated, err := tx.Queries().AttachReportExport(ctx, q.AttachReportExportParams{
			ID: id, ObjectKey: pgtype.Text{String: key, Valid: true},
			Sha256: pgtype.Text{String: artifact.SHA256, Valid: true},
		})
		if err != nil {
			return err
		}
		if updated != 1 {
			return command.Problem("EXPORT_EXPIRED", 409)
		}
		return nil
	})
	if err != nil {
		return failExport(ctx, store, tenantID, claim, worker, requestID, err)
	}
	return nil
}

func failExport(ctx context.Context, store *db.Store, tenantID string, claim jobs.ClaimResult, worker, requestID string, cause error) error {
	code, retry := "EXPORT_FAILED", true
	var problem *command.Failure
	switch {
	case errors.Is(cause, storage.ErrTooLarge):
		code, retry = "EXPORT_TOO_LARGE", false
	case errors.As(cause, &problem) && problem.Status < 500:
		code, retry = problem.Code, false
	}
	return store.InSystemTenant(ctx, tenantID, func(tx *db.TenantTx) error {
		_, _, _, failure := jobs.Fail(ctx, tx, claim.JobID, jobs.FailInput{
			WorkerID: worker, FenceToken: claim.FenceToken, Retryable: retry,
			ErrorCode: code, ErrorMessage: "Report export could not be completed",
		}, requestID)
		if failure != nil {
			return failure
		}
		return nil
	})
}

func renderProcurementExport(ctx context.Context, tx *db.TenantTx, filters exportFilters) ([]byte, string, error) {
	query := filters.query()
	window, invalid := readWindow(query, time.Now().UTC())
	if invalid != nil {
		return nil, "", invalid
	}
	warehouse, supplier, status, invalid := procurementFilters(query)
	if invalid != nil {
		return nil, "", invalid
	}
	orders, err := tx.Queries().ProcurementExportOrders(ctx, q.ProcurementExportOrdersParams{
		FromDay: window.from, ToDay: window.to, WarehouseID: warehouse, SupplierID: supplier, StatusFilter: status,
	})
	if err != nil {
		return nil, "", err
	}
	if len(orders) > 10_000 {
		return nil, "", command.Problem("EXPORT_TOO_LARGE", 413)
	}
	rows := make([][]string, 0, len(orders)+2)
	rows = append(rows,
		[]string{"Period UTC", filters.StartDate, filters.EndDate},
		[]string{"Order number", "Supplier", "Warehouse", "Status", "Order date UTC", "Total VND"},
	)
	for _, order := range orders {
		rows = append(rows, []string{order.PoNo, order.Supplier, order.Warehouse, order.Status, order.OrderDate, order.TotalVnd})
	}
	return exportFile(filters.Format, rows)
}
