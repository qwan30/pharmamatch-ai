package copilot

import (
	"context"
	"encoding/json"
	"errors"
	"reflect"
	"time"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/procurement"
)

func validateWeeklyScope(in ResearchTurnInput) error {
	bad := command.Problem("INVALID", 422)
	if in.Goal != "" && in.Goal != "ANALYZE" && in.Goal != "PROPOSE" {
		return bad
	}
	scope := in.AnalysisRequest
	if scope == nil || scope.WeekStartVN == nil || scope.WarehouseID == nil {
		if in.Architecture == "D0" || in.Goal != "" {
			return bad
		}
		return nil
	}
	wk, err := time.Parse(time.DateOnly, *scope.WeekStartVN)
	if err != nil || wk.Weekday() != time.Monday || scope.AsOf != nil || uuid.Validate(*scope.WarehouseID) != nil || scope.RequestID != nil && uuid.Validate(*scope.RequestID) != nil {
		return bad
	}
	if in.Goal == "PROPOSE" && scope.RequestID == nil {
		return bad
	}
	return nil
}

func weeklyDraft(packet procurement.WeeklyDecisionPacket) (procurement.CopilotDraftInput, error) {
	var in procurement.CopilotDraftInput
	stale := command.Problem("PROPOSAL_STALE", 409)
	if !packet.DraftEligible || packet.Status != "FEASIBLE" || packet.Certificate != "OPTIMAL" || packet.IsMultiSupplier || packet.Truncated || packet.Scope.RequestID == nil || packet.Scope.WarehouseID == nil || packet.Scope.WeekStartVN == nil || packet.ScopeSnapshotHash == nil || packet.InventoryRevision == nil || len(packet.Allocations) < 1 || len(packet.Allocations) > 20 {
		return in, stale
	}
	in = procurement.CopilotDraftInput{WarehouseID: *packet.Scope.WarehouseID, SupplierID: packet.Allocations[0].SupplierID, RequestID: packet.Scope.RequestID, WeekStartVN: packet.Scope.WeekStartVN, ScopeSnapshotHash: packet.ScopeSnapshotHash, InventoryRevision: packet.InventoryRevision, BudgetCapVnd: &packet.BudgetCapVnd}
	seen := map[string]bool{}
	for _, a := range packet.Allocations {
		if a.RequestID != *in.RequestID || a.SupplierID != in.SupplierID || a.QtyPacks < 1 || a.QtyPacks > 100000 || seen[a.SkuID] || seen[a.OfferRevisionID] {
			return in, stale
		}
		seen[a.SkuID], seen[a.OfferRevisionID] = true, true
		in.Lines = append(in.Lines, procurement.CopilotDraftLine{SkuID: a.SkuID, SkuRevisionID: a.SkuRevisionID, OfferRevisionID: a.OfferRevisionID, QtyPacks: int32(a.QtyPacks)})
	}
	return in, nil
}

func validateWeeklyDraft(ctx context.Context, tx *db.TenantTx, actor string, in procurement.CopilotDraftInput) error {
	if in.WeekStartVN == nil && in.BudgetCapVnd == nil && in.ScopeSnapshotHash == nil && in.InventoryRevision == nil {
		return nil
	}
	stale := command.Problem("PROPOSAL_STALE", 409)
	if in.WeekStartVN == nil || in.RequestID == nil || in.BudgetCapVnd == nil {
		return stale
	}
	scope := ResearchAnalysisRequest{WarehouseID: &in.WarehouseID, WeekStartVN: in.WeekStartVN, BudgetCapVnd: *in.BudgetCapVnd, RequestID: in.RequestID}
	raw, err := json.Marshal(weeklySnapshotArgs{WarehouseID: in.WarehouseID, WeekStartVN: *in.WeekStartVN, BudgetCapVnd: in.BudgetCapVnd})
	if err != nil {
		return err
	}
	result, err := executeResearchTool(ctx, tx, "optimize_weekly_procurement", actor, raw, &scope)
	if err != nil {
		return err
	}
	pkt, ok := result.Data["packet"].(procurement.WeeklyDecisionPacket)
	if !ok {
		return stale
	}
	expected, err := weeklyDraft(pkt)
	if err != nil || !reflect.DeepEqual(expected, in) {
		return stale
	}
	return nil
}

func (r *Runner) completeWeekly(ctx context.Context, actor db.Identity, grant TurnGrant, requestID, traceID string, in ResearchTurnInput, reported json.RawMessage) (string, error) {
	outcome := "DECISION_PACKET"
	err := r.store.InTenant(ctx, actor, grant.TenantID, "copilot.read", true, func(tx *db.TenantTx) error {
		run := func(name string, args any) (ToolReply, error) {
			wire, err := json.Marshal(args)
			if err != nil {
				return ToolReply{}, err
			}
			reply, bad, err := RunTool(ctx, tx, grant, name, "core:"+name, requestID, traceID, ToolRequest{Arguments: wire}, nil)
			if err != nil {
				return reply, err
			}
			if bad != nil {
				return reply, bad
			}
			return reply, nil
		}
		var pkt procurement.WeeklyDecisionPacket
		scope := grant.Scope
		if in.Architecture == "D0" {
			result, err := run("optimize_weekly_procurement", weeklySnapshotArgs{WarehouseID: *scope.WarehouseID, WeekStartVN: *scope.WeekStartVN, BudgetCapVnd: &scope.BudgetCapVnd})
			if err != nil {
				return err
			}
			var ok bool
			pkt, ok = result.Data["packet"].(procurement.WeeklyDecisionPacket)
			if !ok {
				return errors.New("weekly packet unavailable")
			}
		} else {
			row, err := tx.Queries().GetCopilotMessage(ctx, q.GetCopilotMessageParams{ID: grant.TurnID, ThreadID: grant.ThreadID, ActorID: actor.ID})
			if err != nil {
				return err
			}
			var events []TurnEvent
			if err = json.Unmarshal(row.Events, &events); err != nil {
				return err
			}
			var candidate procurement.WeeklyDecisionPacket
			if err = json.Unmarshal(reported, &candidate); err != nil {
				return err
			}
			for _, ev := range events {
				if ev.ToolName == "optimize_weekly_procurement" && len(ev.DecisionPacket) > 0 {
					if err = json.Unmarshal(ev.DecisionPacket, &pkt); err != nil {
						return err
					}
				}
			}
			if pkt.Status == "" || !reflect.DeepEqual(candidate, pkt) {
				return errors.New("weekly packet mismatch")
			}
		}
		if !pkt.DraftEligible || in.Goal != "PROPOSE" {
			return nil
		}
		draft, err := weeklyDraft(pkt)
		if err != nil {
			return err
		}
		grant.Tools = []string{"preview_purchase_draft", "propose_purchase_draft"}
		preview, err := run("preview_purchase_draft", draft)
		if err != nil {
			return err
		}
		if _, err = run("propose_purchase_draft", map[string]any{"previewId": preview.Data["previewId"]}); err != nil {
			return err
		}
		outcome = "PROPOSAL"
		return nil
	}, denied)
	return outcome, err
}
