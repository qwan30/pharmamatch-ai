package reporting

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"time"

	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/storage"
)

func DownloadExport(ctx context.Context, store *db.Store, objects *storage.Client, signer *storage.Signer, actor db.Identity, tenantID, token string) (io.ReadCloser, string, string, *command.Failure) {
	if !objects.Configured() || signer == nil {
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	claim, err := signer.Verify(token, storage.OpReportDownload, time.Now().UTC())
	if err != nil {
		return nil, "", "", command.Problem("UNAUTHORIZED", 401)
	}
	if claim.ActorID != actor.ID || claim.TenantID != tenantID {
		return nil, "", "", command.Problem("FORBIDDEN", 403)
	}
	var filters exportFilters
	err = store.InTenant(ctx, actor, tenantID, exportPermission, false, func(tx *db.TenantTx) error {
		row, err := tx.Queries().GetReportExport(ctx, q.GetReportExportParams{ID: claim.DocumentID, ActorID: actor.ID})
		if err != nil {
			return err
		}
		if row.State != "SUCCEEDED" || !row.ObjectKey.Valid || row.ObjectKey.String != claim.ObjectKey {
			return pgx.ErrNoRows
		}
		return json.Unmarshal(row.Filters, &filters)
	}, func(*db.TenantTx) error { return db.ErrDenied })
	switch {
	case errors.Is(err, db.ErrDenied):
		return nil, "", "", command.Problem("FORBIDDEN", 403)
	case errors.Is(err, pgx.ErrNoRows):
		return nil, "", "", command.Problem("NOT_FOUND", 404)
	case err != nil:
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	body, _, err := objects.GetObject(ctx, claim.ObjectKey)
	if err != nil {
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	return body, exportContentType(filters.Format), exportName(filters.Format), nil
}
