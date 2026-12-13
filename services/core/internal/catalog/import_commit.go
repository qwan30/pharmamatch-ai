package catalog

import (
	"context"
	"encoding/json"
	"slices"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/db/queries"
)

func commitImport(ctx context.Context, t *db.TenantTx, r command.Request, batch *queries.GetCatalogImportRow) error {
	input := struct {
		SelectedRows []int32 `json:"selectedRows"`
		ChunkSize    int32   `json:"chunkSize"`
	}{ChunkSize: 50}
	if err := command.Decode(r.Body, &input); err != nil {
		return err
	}
	if input.ChunkSize < 1 || input.ChunkSize > 100 {
		return command.Problem("INVALID_CHUNK_SIZE", 422)
	}
	if batch.Status == "UPLOADED" {
		return command.Problem("INVALID_IMPORT_STATE", 409)
	}
	q := t.Queries()
	rows, err := q.CatalogImportRows(ctx, batch.ID)
	if err != nil {
		return err
	}
	selection, err := selectRows(input.SelectedRows, rows, *batch)
	if err != nil {
		return err
	}
	if batch.Status == "COMMITTED" {
		return nil
	}
	if batch.Status == "PREVIEW" {
		if err := q.ExcludeImportRows(ctx, queries.ExcludeImportRowsParams{ImportID: batch.ID, Selected: input.SelectedRows}); err != nil {
			return err
		}
	}
	pending, err := q.PendingImportRows(ctx, queries.PendingImportRowsParams{ImportID: batch.ID, ChunkSize: input.ChunkSize + 1})
	if err != nil {
		return err
	}
	status := "COMMITTED"
	if len(pending) > int(input.ChunkSize) {
		status = "PARTIALLY_COMMITTED"
		pending = pending[:input.ChunkSize]
	}
	for _, row := range pending {
		if err := applyImportRow(ctx, t, r, row); err != nil {
			return err
		}
	}
	return advanceImport(ctx, t, batch, status, selection)
}

func applyImportRow(ctx context.Context, t *db.TenantTx, r command.Request, row queries.PendingImportRowsRow) error {
	var sku SKU
	if err := json.Unmarshal(row.Snapshot, &sku); err != nil {
		return err
	}
	issue, err := checkImport(ctx, t, sku)
	if err != nil {
		return err
	}
	update := queries.ApplyImportRowParams{Batch: r.ID, RowNo: row.RowNumber, Issues: row.Issues}
	switch issue {
	case "":
		r.ID = ""
		result, err := saveSKU(ctx, t, r, sku)
		if err != nil {
			return err
		}
		update.Sku = result.ID
		update.Outcome = "COMMITTED"
	case "UNCHANGED":
		update.Outcome = "UNCHANGED"
	default:
		update.Outcome = "CONFLICT"
		if !slices.Contains(update.Issues, issue) {
			update.Issues = append(update.Issues, issue)
		}
	}
	count, err := t.Queries().ApplyImportRow(ctx, update)
	if err != nil {
		return err
	}
	if count != 1 {
		return command.Problem("IMPORT_ROW_CHANGED", 409)
	}
	return nil
}
