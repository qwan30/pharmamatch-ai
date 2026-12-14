package copilot

import (
	"encoding/json"
	"errors"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestGrantSignVerifyAndTamperRejection(t *testing.T) {
	key := []byte("0123456789abcdef0123456789abcdef")
	now := time.Unix(1_760_000_000, 0).UTC()
	base := TurnGrant{
		TenantID: uuid.NewString(),
		ActorID:  uuid.NewString(),
		ThreadID: uuid.NewString(),
		TurnID:   uuid.NewString(),
		Expires:  now.Unix() + 30,
		Tools:    []string{"search_catalog", "get_inventory"},
	}
	token, err := signGrant(key, base)
	if err != nil {
		t.Fatalf("signGrant failed: %v", err)
	}
	verified, err := VerifyGrant(key, "Bearer "+token, now)
	if err != nil {
		t.Fatalf("VerifyGrant failed: %v", err)
	}
	if verified.ActorID != base.ActorID || !slices.Equal(verified.Tools, base.Tools) {
		t.Fatalf("grant mismatch: %+v vs %+v", verified, base)
	}

	if _, err := VerifyGrant(key, token, now); err == nil {
		t.Fatal("expected missing Bearer prefix to fail")
	}
	if _, err := VerifyGrant(key, "Bearer "+token+"tampered", now); err == nil {
		t.Fatal("expected tampered signature to fail")
	}
	if _, err := VerifyGrant([]byte("short-key"), "Bearer "+token, now); err == nil {
		t.Fatal("expected short key to fail")
	}
	if _, err := VerifyGrant(key, "Bearer "+token, time.Unix(base.Expires, 0)); err == nil {
		t.Fatal("expected expired grant to fail")
	}

	cases := []struct {
		name   string
		mutate func(*TurnGrant)
	}{
		{"too-far-future", func(g *TurnGrant) { g.Expires = now.Unix() + 46 }},
		{"bad-tenant", func(g *TurnGrant) { g.TenantID = "bad" }},
		{"unknown-tool", func(g *TurnGrant) { g.Tools = []string{"approve_purchase_order"} }},
		{"too-many-tools", func(g *TurnGrant) { g.Tools = make([]string, len(tools)+1) }},
	}
	for _, tc := range cases {
		g := base
		tc.mutate(&g)
		badTok, err := signGrant(key, g)
		if err != nil {
			t.Fatalf("%s signGrant error: %v", tc.name, err)
		}
		if _, err := VerifyGrant(key, "Bearer "+badTok, now); err == nil {
			t.Fatalf("%s expected VerifyGrant rejection", tc.name)
		}
	}
}

func TestCopilotRegistryAndRBACFiltering(t *testing.T) {
	expected := []string{
		"compare_offers",
		"get_document_status",
		"get_inventory",
		"get_invoice_exceptions",
		"get_purchase_status",
		"get_sku",
		"list_review_tasks",
		"preview_purchase_draft",
		"propose_purchase_draft",
		"search_catalog",
	}
	adminTools := toolNames(db.Permissions([]string{"Admin"}))
	if !slices.Equal(adminTools, expected) {
		t.Fatalf("Admin toolNames mismatch: got %v want %v", adminTools, expected)
	}
	for _, forbidden := range []string{"approve_purchase_order", "dispatch_purchase_order", "change_role", "execute_sql"} {
		if _, ok := Tool(forbidden); ok {
			t.Fatalf("prohibited tool %q must not exist in registry", forbidden)
		}
	}
	auditorTools := toolNames(db.Permissions([]string{"Auditor"}))
	for _, draftTool := range []string{"preview_purchase_draft", "propose_purchase_draft"} {
		if slices.Contains(auditorTools, draftTool) {
			t.Fatalf("Auditor must not hold write proposal tool %q", draftTool)
		}
	}
	buyerTools := toolNames(db.Permissions([]string{"Buyer"}))
	if !slices.Contains(buyerTools, "propose_purchase_draft") || !slices.Contains(buyerTools, "search_catalog") {
		t.Fatalf("expected Buyer to hold draft proposal + search tools: %v", buyerTools)
	}
	if len(toolNames(db.Permissions([]string{"Unknown"}))) != 0 {
		t.Fatal("unknown role must receive zero Copilot tools")
	}
}

func TestParseToolValidation(t *testing.T) {
	idA := uuid.NewString()
	idB := uuid.NewString()
	actor := uuid.NewString()

	spec, _ := Tool("search_catalog")
	req, err := parseTool("search_catalog", spec, actor, json.RawMessage(`{"query":"  Paracetamol  ","limit":5}`))
	if err != nil || req.Filters.Get("q") != "Paracetamol" || req.Filters.Get("status") != "ACTIVE" || req.Limit != 5 {
		t.Fatalf("unexpected search_catalog parse: req=%+v err=%v", req, err)
	}
	if _, err := parseTool("search_catalog", spec, actor, json.RawMessage(`{"query":"   "}`)); err == nil {
		t.Fatal("expected blank search query to fail")
	}

	specSKU, _ := Tool("get_sku")
	if req, err := parseTool("get_sku", specSKU, actor, json.RawMessage(`{"skuId":"`+idA+`"}`)); err != nil || req.ID != idA {
		t.Fatalf("expected valid get_sku parse, got %v", err)
	}
	if _, err := parseTool("get_sku", specSKU, actor, json.RawMessage(`{"skuId":"bad"}`)); err == nil {
		t.Fatal("expected invalid SKU UUID to fail")
	}

	specInv, _ := Tool("get_inventory")
	if req, err := parseTool("get_inventory", specInv, actor, json.RawMessage(`{"skuId":"`+idA+`","warehouseId":"`+idB+`"}`)); err != nil || req.Filters.Get("warehouseId") != idB {
		t.Fatalf("expected valid get_inventory parse, got %v", err)
	}

	specOffers, _ := Tool("compare_offers")
	if _, err := parseTool("compare_offers", specOffers, actor, json.RawMessage(`{"skuId":"`+idA+`","warehouseId":"`+idB+`","qtyPacks":0}`)); err == nil {
		t.Fatal("expected qtyPacks=0 to fail compare_offers")
	}

	if _, err := parseTool("unknown", ToolSpec{}, actor, json.RawMessage(`{}`)); err == nil {
		t.Fatal("expected unknown tool name to fail")
	}
	var failure *command.Failure
	_, err = parseTool("get_purchase_status", ToolSpec{IDKey: "poId"}, actor, json.RawMessage(`{"poId":"x"}`))
	if !errors.As(err, &failure) || failure.Status != 422 {
		t.Fatalf("expected 422 failure for malformed poId, got %v", err)
	}
}

func TestProposalAndTurnExpiryTransitions(t *testing.T) {
	now := time.Date(2026, 12, 14, 1, 0, 0, 0, time.UTC)
	base := q.GetCopilotProposalRow{
		ID:        uuid.NewString(),
		ThreadID:  uuid.NewString(),
		Version:   1,
		State:     "PENDING_CONFIRMATION",
		Preview:   json.RawMessage(`{"totalVnd":"1000"}`),
		ExpiresAt: pgtype.Timestamptz{Time: now.Add(-time.Second), Valid: true},
	}
	expired := proposalView(base, now)
	if expired.State != "EXPIRED" || !expired.RequiresExplicitConfirmation {
		t.Fatalf("expected PENDING_CONFIRMATION past deadline to project EXPIRED, got %+v", expired)
	}
	base.State = "CONSUMED"
	poID := uuid.New()
	base.PurchaseOrderID = pgtype.UUID{Bytes: poID, Valid: true}
	consumed := proposalView(base, now)
	if consumed.State != "CONSUMED" || consumed.PurchaseOrderID == nil || *consumed.PurchaseOrderID != poID.String() {
		t.Fatalf("consumed proposal should preserve state and purchaseOrderId: %+v", consumed)
	}

	overdue := time.Now().UTC().Add(-time.Minute)
	turn := turnView(q.GetCopilotMessageRow{
		ID:       uuid.NewString(),
		ThreadID: base.ThreadID,
		Message:  "search",
		Locale:   "en",
		State:    "RUNNING",
		Version:  1,
		Deadline: pgtype.Timestamptz{Time: overdue, Valid: true},
		Events:   json.RawMessage(`[{"id":1,"type":"turn.started","at":"2026-12-13T00:59:00Z"}]`),
	})
	if turn.State != "FAILED" || !strings.Contains(string(turn.Events), `"turn.error"`) {
		t.Fatalf("overdue RUNNING turn must project FAILED with turn.error: %+v", turn)
	}
	if !strings.Contains(summary("PROPOSAL", "vi"), "đề xuất") || !strings.Contains(summary("BOUNDARY", "en"), "procurement records") {
		t.Fatal("unexpected localized copilot summary output")
	}
}
