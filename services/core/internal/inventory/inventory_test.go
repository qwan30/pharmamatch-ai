package inventory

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

func TestInventoryRunUnknownOperation(t *testing.T) {
	_, _, err := Run(context.Background(), nil, command.Request{Operation: "unknownInventoryOp"}, "")
	var failure *command.Failure
	if !errors.As(err, &failure) || failure.Status != 404 || failure.Code != "NOT_FOUND" {
		t.Fatalf("expected 404 NOT_FOUND problem, got %v", err)
	}
}

func TestInventoryPermissionsMatrix(t *testing.T) {
	cases := []struct {
		role    string
		read    bool
		write   bool
		approve bool
	}{
		{"Admin", true, true, true},
		{"Warehouse", true, true, false},
		{"Approver", true, false, true},
		{"Buyer", true, false, false},
		{"Finance", true, false, false},
		{"Auditor", true, false, false},
		{"Unknown", false, false, false},
	}
	for _, tc := range cases {
		perms := db.Permissions([]string{tc.role})
		if slices.Contains(perms, "inventory.read") != tc.read ||
			slices.Contains(perms, "inventory.write") != tc.write ||
			slices.Contains(perms, "inventory.approve") != tc.approve {
			t.Fatalf("role %s permissions mismatch: %v", tc.role, perms)
		}
	}
}

func TestBuildLotViewAndHelpers(t *testing.T) {
	id := uuid.NewString()
	parsed := pgUUIDFromStr(id)
	if !parsed.Valid || uuidPtr(parsed) == nil || *uuidPtr(parsed) != id {
		t.Fatalf("expected valid UUID round-trip")
	}
	if bad := pgUUIDFromStr("invalid"); bad.Valid || uuidPtr(bad) != nil {
		t.Fatalf("expected invalid UUID to produce nil")
	}

	ts := time.Date(2028, 6, 15, 10, 0, 0, 0, time.UTC)
	exp := pgtype.Date{Time: ts, Valid: true}
	if ptr := datePtr(exp); ptr == nil || *ptr != "2028-06-15" || datePtr(pgtype.Date{}) != nil {
		t.Fatalf("unexpected datePtr output: %v", ptr)
	}
	pgTS := pgtype.Timestamptz{Time: ts, Valid: true}

	expiredLot := buildLotView(
		id, 3, id, "Hanoi Central", id, "AMX-500", "Amoxicillin 500mg", "LOT-EXP",
		exp, "EXPIRED", 300, 0, true, parsed, pgTS, pgTS,
	)
	if !expiredLot.IsExpired || expiredLot.AvailableBaseUnits != 0 || expiredLot.PhysicalBaseUnits != 300 {
		t.Fatalf("expired lot must expose 0 available units: %+v", expiredLot)
	}
	if expiredLot.SourceReceiptID == nil || *expiredLot.SourceReceiptID != id {
		t.Fatalf("expected SourceReceiptID projection, got %+v", expiredLot)
	}
}
