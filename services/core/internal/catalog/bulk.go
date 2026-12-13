package catalog

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"path"
	"strings"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

func bulk(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	var empty command.Result
	q := t.Queries()
	switch r.Operation {
	case "createExport", "getExport":
		return catalogExport(ctx, t, r)
	case "createImport":
		id, err := uploadImport(ctx, t, r)
		if err != nil {
			return empty, err
		}
		r.ID = id
	case "finalizeImport", "commitImport", "getImport":
	default:
		return empty, command.Problem("NOT_FOUND", 404)
	}
	batch, err := q.GetCatalogImport(ctx, queries.GetCatalogImportParams{ID: r.ID, ActorID: r.Actor})
	if err != nil {
		return empty, err
	}
	if r.Operation == "finalizeImport" || r.Operation == "commitImport" {
		if r.Version != batch.Version {
			return empty, command.Stale(batch.Version)
		}
		if r.Operation == "finalizeImport" {
			err = finalizeImport(ctx, t, r, &batch)
		} else {
			err = commitImport(ctx, t, r, &batch)
		}
		if err != nil {
			return empty, err
		}
	}
	rows, err := q.CatalogImportRows(ctx, batch.ID)
	if err != nil {
		return empty, err
	}
	return importResult(batch, rows)
}

func uploadImport(ctx context.Context, t *db.TenantTx, r command.Request) (string, error) {
	var input struct {
		Filename       string `json:"filename"`
		MappingVersion string `json:"mappingVersion"`
		ContentBase64  string `json:"contentBase64"`
	}
	if err := command.Decode(r.Body, &input); err != nil {
		return "", err
	}
	if input.MappingVersion != "v1" || !identity.Text(input.Filename) || strings.ContainsAny(input.Filename, "/\\") {
		return "", command.Problem("INVALID_UPLOAD", 422)
	}
	ext := strings.ToLower(path.Ext(input.Filename))
	if ext != ".csv" && ext != ".xlsx" {
		return "", command.Problem("UNSUPPORTED_FILE", 415)
	}
	const limit = 2 << 20
	if len(input.ContentBase64) > base64.StdEncoding.EncodedLen(limit) {
		return "", command.Problem("FILE_TOO_LARGE", 413)
	}
	data, err := base64.StdEncoding.Strict().DecodeString(input.ContentBase64)
	if err != nil || len(data) == 0 {
		return "", command.Problem("INVALID_UPLOAD", 422)
	}
	if len(data) > limit {
		return "", command.Problem("FILE_TOO_LARGE", 413)
	}
	return t.Queries().CreateCatalogImport(ctx, queries.CreateCatalogImportParams{
		TenantID: t.ID(), ActorID: r.Actor, Filename: input.Filename, Content: data,
		MappingVersion: input.MappingVersion, Checksum: fmt.Sprintf("%x", sha256.Sum256(data)),
	})
}

func finalizeImport(ctx context.Context, t *db.TenantTx, r command.Request, batch *queries.GetCatalogImportRow) error {
	if err := command.Decode(r.Body, &struct{}{}); err != nil {
		return err
	}
	if batch.Status != "UPLOADED" {
		return command.Problem("INVALID_IMPORT_STATE", 409)
	}
	q := t.Queries()
	data, err := q.CatalogUpload(ctx, batch.ID)
	if err != nil {
		return err
	}
	source, err := readSpreadsheet(batch.Filename, data)
	if err != nil {
		return command.Problem("INVALID_SPREADSHEET", 422)
	}
	rows := previewRows(source)
	for i := range rows {
		row := &rows[i]
		if row.Status == "INVALID" {
			continue
		}
		issue, err := checkImport(ctx, t, row.Snapshot)
		if err != nil {
			return err
		}
		if issue == "" && row.Snapshot.Status == "DRAFT" {
			issue = "DRAFT"
		}
		row.flag(issue)
	}
	preview, err := json.Marshal(rows)
	if err != nil {
		return err
	}
	if err := q.ImportPreview(ctx, queries.ImportPreviewParams{TenantID: t.ID(), ImportID: batch.ID, Preview: preview}); err != nil {
		return err
	}
	return advanceImport(ctx, t, batch, "PREVIEW", "")
}

func advanceImport(ctx context.Context, t *db.TenantTx, batch *queries.GetCatalogImportRow, status, selection string) error {
	version, err := t.Queries().AdvanceCatalogImport(ctx, queries.AdvanceCatalogImportParams{
		ID: batch.ID, Version: batch.Version, Status: status, SelectionHash: selection,
	})
	if err != nil {
		return err
	}
	batch.Version = version
	batch.Status = status
	return nil
}

func importResult(batch queries.GetCatalogImportRow, rows []queries.CatalogImportRowsRow) (command.Result, error) {
	summary := map[string]int{"valid": 0, "warning": 0, "invalid": 0, "committed": 0, "unchanged": 0, "excluded": 0, "conflict": 0, "pending": 0}
	items := make([]map[string]any, 0, len(rows))
	for _, row := range rows {
		summary[strings.ToLower(row.Status)]++
		summary[strings.ToLower(row.Outcome)]++
		item := map[string]any{
			"rowNumber": row.RowNumber, "status": row.Status, "code": row.SkuCode, "issues": row.Issues, "outcome": row.Outcome,
		}
		if row.SkuID != "" {
			item["skuId"] = row.SkuID
		}
		items = append(items, item)
	}
	return command.Item(batch.ID, batch.Version, map[string]any{
		"id": batch.ID, "version": batch.Version, "status": batch.Status, "filename": batch.Filename,
		"checksum": batch.Checksum, "mappingVersion": batch.MappingVersion, "rows": items, "summary": summary,
	})
}
