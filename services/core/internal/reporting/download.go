package reporting

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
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

func DownloadExport(ctx context.Context, store *db.Store, objects *storage.Client, signer *storage.Signer, actor db.Identity, tenantID, token string) ([]byte, string, string, *command.Failure) {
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
	var digest string
	err = store.InTenant(ctx, actor, tenantID, exportPermission, false, func(tx *db.TenantTx) error {
		row, err := tx.Queries().GetReportExport(ctx, q.GetReportExportParams{ID: claim.DocumentID, ActorID: actor.ID})
		if err != nil {
			return err
		}
		if row.State != "SUCCEEDED" || !row.ObjectKey.Valid || !row.Sha256.Valid || row.ObjectKey.String != claim.ObjectKey {
			return pgx.ErrNoRows
		}
		digest = row.Sha256.String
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
	body, meta, err := objects.GetObject(ctx, claim.ObjectKey)
	if err != nil {
		return nil, "", "", command.Problem("UNAVAILABLE", 503)
	}
	defer func() { _ = body.Close() }()
	content, ok := readExport(body, meta.SizeBytes, digest)
	if !ok {
		return nil, "", "", command.Problem("EXPORT_INTEGRITY", 502)
	}
	return content, exportContentType(filters.Format), exportName(filters.Format), nil
}

func readExport(src io.Reader, size int64, digest string) ([]byte, bool) {
	if size < 1 || size > maxReportExportBytes {
		return nil, false
	}
	data, err := io.ReadAll(io.LimitReader(src, size+1))
	if err != nil || int64(len(data)) != size {
		return nil, false
	}
	sum := sha256.Sum256(data)
	if hex.EncodeToString(sum[:]) != digest {
		return nil, false
	}
	return data, true
}
