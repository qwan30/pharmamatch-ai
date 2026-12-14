package receiving

import (
	"context"
	"errors"
	"slices"
	"testing"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
)

func TestReceivingRunUnknownOperation(t *testing.T) {
	_, _, err := Run(context.Background(), nil, command.Request{Operation: "unknownReceivingOp"}, "")
	var failure *command.Failure
	if !errors.As(err, &failure) || failure.Status != 404 || failure.Code != "NOT_FOUND" {
		t.Fatalf("expected 404 NOT_FOUND problem, got %v", err)
	}
}

func TestReceivingPermissionsAndViewHelpers(t *testing.T) {
	whPerms := db.Permissions([]string{"Warehouse"})
	if !slices.Contains(whPerms, "receiving.read") || !slices.Contains(whPerms, "receiving.write") {
		t.Fatalf("expected Warehouse to have receiving.read and receiving.write: %v", whPerms)
	}
	buyerPerms := db.Permissions([]string{"Buyer"})
	if !slices.Contains(buyerPerms, "receiving.read") || slices.Contains(buyerPerms, "receiving.write") {
		t.Fatalf("expected Buyer to have read-only receiving permissions: %v", buyerPerms)
	}

	if got := toPGText(nil); got.Valid {
		t.Fatalf("expected invalid pgtype.Text for nil, got %+v", got)
	}
	blank := "   \t  "
	if got := toPGText(&blank); got.Valid {
		t.Fatalf("expected invalid pgtype.Text for blank input, got %+v", got)
	}
	rawNote := "  Dock lane 2  "
	pgNote := toPGText(&rawNote)
	if !pgNote.Valid || pgNote.String != "Dock lane 2" {
		t.Fatalf("expected trimmed note, got %+v", pgNote)
	}
	if ptr := textPtr(pgNote); ptr == nil || *ptr != "Dock lane 2" {
		t.Fatalf("expected textPtr to match trimmed value, got %v", ptr)
	}

	validUUID := uuid.NewString()
	parsed := pgUUIDFromStr(validUUID)
	if !parsed.Valid || uuidPtr(parsed) == nil || *uuidPtr(parsed) != validUUID {
		t.Fatalf("UUID round-trip mismatch for %s", validUUID)
	}
	if bad := pgUUIDFromStr("not-a-uuid"); bad.Valid || uuidPtr(bad) != nil {
		t.Fatalf("expected invalid UUID to produce nil pointer")
	}

	ts := time.Date(2026, 12, 14, 9, 30, 0, 0, time.UTC)
	d := pgtype.Date{Time: ts, Valid: true}
	if dateStr(d) != "2026-12-14" || dateStr(pgtype.Date{}) != "" {
		t.Fatalf("unexpected date formatting: %q", dateStr(d))
	}
	pgTS := pgtype.Timestamptz{Time: ts, Valid: true}
	if ptr := tsPtr(pgTS); ptr == nil || *ptr != "2026-12-14T09:30:00Z" || tsPtr(pgtype.Timestamptz{}) != nil {
		t.Fatalf("unexpected timestamp pointer formatting: %v", ptr)
	}

	view := buildReceiptView(
		validUUID, "GR-001", 2, validUUID, "PO-001", validUUID, validUUID, "Hanoi Central",
		"POSTED", pgtype.Text{String: "DN-1", Valid: true}, pgNote,
		12, 1200, 0, 100, validUUID, parsed, pgTS, pgTS, pgTS,
	)
	if view.ReceiptNo != "GR-001" || view.Status != "POSTED" || view.TotalReceivedPacks != 12 || view.AcceptedBaseUnits != 1200 || view.RejectedBaseUnits != 100 {
		t.Fatalf("unexpected GoodsReceiptView projection: %+v", view)
	}
	if view.PostedBy == nil || *view.PostedBy != validUUID || view.DeliveryNoteRef == nil || *view.DeliveryNoteRef != "DN-1" {
		t.Fatalf("unexpected nullable projections in GoodsReceiptView: %+v", view)
	}
}
