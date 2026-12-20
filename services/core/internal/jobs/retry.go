package jobs

import (
	"context"
	"encoding/json"
	"errors"

	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func prepareRetry(ctx context.Context, tx *db.TenantTx, job q.LockJobWithClockRow) error {
	invalid := command.Problem("INVALID_STATE", 409)
	switch job.EntityType {
	case "CATALOG_INDEX":
		generation, err := tx.Queries().GetLatestCatalogIndexGeneration(ctx)
		if err != nil {
			return err
		}
		if generation.ID != job.EntityID || (generation.Status != "BUILDING" && generation.Status != "FAILED") {
			return invalid
		}
		return nil
	case "REPORT_EXPORT":
		export, err := tx.Queries().GetReportExport(ctx, q.GetReportExportParams{ID: job.EntityID, ActorID: job.RequestedBy})
		if err != nil {
			return err
		}
		if export.JobID != job.ID || export.State == "EXPIRED" {
			return invalid
		}
		return nil
	case "DOCUMENT":
		return prepareDocumentRetry(ctx, tx, job)
	default:
		return invalid
	}
}

func prepareDocumentRetry(ctx context.Context, tx *db.TenantTx, job q.LockJobWithClockRow) error {
	invalid := command.Problem("INVALID_STATE", 409)
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, job.EntityID)
	if err != nil {
		return err
	}
	latest, err := tx.Queries().LatestDocumentJob(ctx, doc.ID)
	if errors.Is(err, pgx.ErrNoRows) {
		return invalid
	}
	if err != nil {
		return err
	}
	next := retryDocumentStatus(job.Stage, doc.Status)
	if latest != job.ID || next == "" {
		return invalid
	}
	if job.Stage == "MATCH_ROWS" {
		run, err := tx.Queries().CurrentMatchInputRun(ctx, q.CurrentMatchInputRunParams{DocumentID: doc.ID, Generation: job.Generation})
		if errors.Is(err, pgx.ErrNoRows) {
			return invalid
		}
		if err != nil {
			return err
		}
		if run != job.RunID {
			return invalid
		}
		rows, err := tx.Queries().ListExtractedRowsByRun(ctx, run)
		if err != nil {
			return err
		}
		if !MatchRevisionsCurrent(job.Payload, rows) {
			return invalid
		}
	}
	if doc.Status != next {
		_, err = tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{ID: doc.ID, Status: next, RetentionState: "ACTIVE"})
	}
	return err
}

func retryDocumentStatus(stage, status string) string {
	switch stage {
	case StageDocumentScan:
		if status == "FAILED" || status == "QUARANTINED" {
			return "QUARANTINED"
		}
	case StageDocumentExtract:
		if status == "FAILED" || status == "PROCESSING" || status == "QUEUED" {
			return "QUEUED"
		}
	case "MATCH_ROWS":
		switch status {
		case "FAILED":
			return "QUEUED_FOR_MATCH"
		case "QUEUED_FOR_MATCH", "NEEDS_REVIEW", "READY":
			return status
		}
	}
	return ""
}

func MatchRevisionsCurrent(payload []byte, rows []q.ListExtractedRowsByRunRow) bool {
	if len(rows) == 0 {
		return false
	}
	var queued struct {
		Rows []struct {
			ID       string `json:"rowId"`
			Revision string `json:"rowRevisionId"`
		} `json:"rows"`
	}
	if json.Unmarshal(payload, &queued) != nil || len(queued.Rows) != len(rows) {
		return false
	}
	for i, r := range rows {
		if queued.Rows[i].ID != r.ID || queued.Rows[i].Revision != r.RowRevisionID {
			return false
		}
	}
	return true
}
