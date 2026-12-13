package catalog

import (
	"context"
	"encoding/csv"
	"net/url"
	"strings"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

func catalogExport(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	q := t.Queries()
	if r.Operation == "createExport" {
		var input struct {
			Status string `json:"status"`
			Q      string `json:"q"`
		}
		if err := command.Decode(r.Body, &input); err != nil {
			return command.Result{}, err
		}
		if (input.Status != "" && input.Status != "ACTIVE" && input.Status != "DRAFT" && input.Status != "ARCHIVED") || (input.Q != "" && !identity.Text(input.Q)) {
			return command.Result{}, command.Problem("INVALID_FILTER", 422)
		}
		id, err := q.CreateCatalogExport(ctx, queries.CreateCatalogExportParams{TenantID: t.ID(), ActorID: r.Actor, StatusFilter: input.Status, SearchTerm: input.Q})
		if err != nil {
			return command.Result{}, err
		}
		r.ID = id
	}
	export, err := q.GetCatalogExport(ctx, queries.GetCatalogExportParams{ID: r.ID, ActorID: r.Actor})
	if err != nil {
		return command.Result{}, err
	}
	data := map[string]any{
		"id": export.ID, "version": export.Version, "status": export.Status, "expiresAt": export.ExpiresAt.Time.UTC(),
	}
	if export.Status == "READY" {
		data["csv"] = export.Csv
	}
	return command.Item(export.ID, export.Version, data)
}

func ProcessExport(ctx context.Context, t *db.TenantTx, id, actor string) error {
	q := t.Queries()
	job, err := q.LockCatalogExport(ctx, queries.LockCatalogExportParams{ID: id, ActorID: actor})
	if err != nil || job.Status != "QUEUED" {
		return err
	}
	filters := url.Values{}
	if job.StatusFilter != "" {
		filters.Set("status", job.StatusFilter)
	}
	if job.SearchTerm != "" {
		filters.Set("q", job.SearchTerm)
	}
	data, err := renderCatalog(ctx, t, command.Request{Actor: actor, After: uuid.Nil.String(), Limit: 100, Filters: filters})
	outcome := queries.FinishCatalogExportParams{ID: id, Status: "READY", Csv: data}
	if err != nil {
		outcome.Status = "FAILED"
		outcome.Csv = ""
	}
	return q.FinishCatalogExport(ctx, outcome)
}

func renderCatalog(ctx context.Context, t *db.TenantTx, r command.Request) (string, error) {
	var result strings.Builder
	writer := csv.NewWriter(&result)
	columns := append([]string{}, catalogColumns...)
	if err := writer.Write(append(columns, "id", "version", "revision", "revisionId", "identitySignature")); err != nil {
		return "", err
	}
	for {
		rows, err := listSKUs(ctx, t, r)
		if err != nil {
			return "", err
		}
		more := len(rows) > int(r.Limit)
		if more {
			rows = rows[:r.Limit]
		}
		r.After, err = writeCSVPage(writer, rows)
		if err != nil {
			return "", err
		}
		writer.Flush()
		if err = writer.Error(); err != nil {
			return "", err
		}
		if result.Len() > 25<<20 {
			return "", command.Problem("EXPORT_TOO_LARGE", 413)
		}
		if !more {
			return result.String(), nil
		}
	}
}
