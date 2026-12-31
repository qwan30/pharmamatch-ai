package copilot

import (
	"encoding/json"
	"slices"
	"testing"
	"time"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/db"
)

func TestResearchToolsAndGrantSeparation(t *testing.T) {
	wp09Perms := toolNames(db.Permissions([]string{"Admin"}))
	if slices.Contains(wp09Perms, "get_weekly_procurement_snapshot") || slices.Contains(wp09Perms, "optimize_weekly_procurement") {
		t.Fatalf("WP09 toolNames leaked research tools: %v", wp09Perms)
	}
	resPerms := researchToolNames(db.Permissions([]string{"Buyer"}))
	if !slices.Contains(resPerms, "get_weekly_procurement_snapshot") || !slices.Contains(resPerms, "optimize_weekly_procurement") {
		t.Fatalf("Buyer researchToolNames missing weekly tools: %v", resPerms)
	}

	key := []byte("0123456789abcdef0123456789abcdef")
	now := time.Unix(1_760_000_000, 0).UTC()
	resGrant := TurnGrant{
		TenantID: uuid.NewString(),
		ActorID:  uuid.NewString(),
		ThreadID: uuid.NewString(),
		TurnID:   uuid.NewString(),
		Expires:  now.Unix() + 30,
		Tools:    resPerms,
	}
	tok, err := signGrant(key, resGrant)
	if err != nil {
		t.Fatalf("signGrant research failed: %v", err)
	}
	verified, err := VerifyGrant(key, "Bearer "+tok, now)
	if err != nil {
		t.Fatalf("VerifyGrant research failed: %v", err)
	}
	if len(verified.Tools) != len(resPerms) {
		t.Fatalf("expected %d research tools, got %d", len(resPerms), len(verified.Tools))
	}
}

func TestParseWeeklyArgsValidation(t *testing.T) {
	wh := uuid.NewString()
	_, _, _, badDay := parseWeeklyArgs("optimize_weekly_procurement", json.RawMessage(`{"warehouseId":"`+wh+`","weekStartVn":"2026-12-08"}`))
	if badDay == nil {
		t.Fatal("expected non-Monday weekStartVn to be rejected")
	}
	_, _, _, badCap := parseWeeklyArgs("optimize_weekly_procurement", json.RawMessage(`{"warehouseId":"`+wh+`","weekStartVn":"2026-12-07","budgetCapVnd":500000001}`))
	if badCap == nil {
		t.Fatal("expected budgetCapVnd > 500M to be rejected")
	}
	_, _, _, badSnapCap := parseWeeklyArgs("get_weekly_procurement_snapshot", json.RawMessage(`{"warehouseId":"`+wh+`","weekStartVn":"2026-12-07","budgetCapVnd":1000}`))
	if badSnapCap == nil {
		t.Fatal("expected budgetCapVnd on snapshot tool to be rejected")
	}
	args, _, capVnd, okErr := parseWeeklyArgs("optimize_weekly_procurement", json.RawMessage(`{"warehouseId":"`+wh+`","weekStartVn":"2026-12-07","budgetCapVnd":500000000,"asOf":"2026-12-10T04:00:00Z"}`))
	if okErr != nil || args.WarehouseID != wh || capVnd != 500000000 {
		t.Fatalf("valid optimize args failed: args=%+v cap=%d err=%v", args, capVnd, okErr)
	}
}

func TestParseNeedByDateUsesVietnamTimezone(t *testing.T) {
	due, err := parseNeedByDate("2026-12-29")
	if err != nil {
		t.Fatalf("parseNeedByDate failed: %v", err)
	}
	if due.Location() != vnLocation || due.UTC().Format(time.RFC3339) != "2026-12-28T17:00:00Z" {
		t.Fatalf("expected Vietnam-local midnight, got %v", due)
	}
}

func TestWeeklyProposalRequiresExplicitScope(t *testing.T) {
	warehouse, week, req := uuid.NewString(), "2026-12-07", uuid.NewString()
	input := ResearchTurnInput{Architecture: "D0", Goal: "PROPOSE", AnalysisRequest: &ResearchAnalysisRequest{WarehouseID: &warehouse, WeekStartVN: &week, BudgetCapVnd: 500000000}}
	if validateWeeklyScope(input) == nil {
		t.Fatal("whole-warehouse proposal accepted")
	}
	input.AnalysisRequest.RequestID = &req
	if err := validateWeeklyScope(input); err != nil {
		t.Fatal(err)
	}
	asOf := "2027-01-01T04:00:00Z"
	input.AnalysisRequest.AsOf = &asOf
	if validateWeeklyScope(input) == nil {
		t.Fatal("external clock accepted")
	}
}
