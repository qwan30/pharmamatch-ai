package copilot

import (
	"context"
	"encoding/json"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/procurement"
)

type Proposal struct {
	ID                           string          `json:"id"`
	ThreadID                     string          `json:"threadId"`
	Version                      int64           `json:"version"`
	State                        string          `json:"state"`
	ActionType                   string          `json:"actionType"`
	ExpiresAt                    time.Time       `json:"expiresAt"`
	Preview                      json.RawMessage `json:"preview"`
	RequiresExplicitConfirmation bool            `json:"requiresExplicitConfirmation"`
	PurchaseOrderID              *string         `json:"purchaseOrderId,omitempty"`
}

func proposalView(row q.GetCopilotProposalRow, now time.Time) Proposal {
	state := row.State
	if state == "PENDING_CONFIRMATION" && !row.ExpiresAt.Time.After(now) {
		state = "EXPIRED"
	}
	result := Proposal{
		ID: row.ID, ThreadID: row.ThreadID, Version: row.Version, State: state,
		ActionType: "CREATE_PO_DRAFT", ExpiresAt: row.ExpiresAt.Time, Preview: row.Preview,
		RequiresExplicitConfirmation: true,
	}
	if row.PurchaseOrderID.Valid {
		v := row.PurchaseOrderID.String()
		result.PurchaseOrderID = &v
	}
	return result
}

func ProposalCommand(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	if req.Operation == "getCopilotProposal" {
		row, err := tx.Queries().GetCopilotProposal(ctx, q.GetCopilotProposalParams{ID: req.ID, ActorID: req.Actor})
		if err != nil {
			return command.Result{}, err
		}
		return command.Item(row.ID, row.Version, proposalView(row, time.Now()))
	}
	switch req.Operation {
	case "confirmCopilotProposal":
		var confirmation struct{ Confirm bool }
		if err := command.Decode(req.Body, &confirmation); err != nil {
			return command.Result{}, err
		}
		if !confirmation.Confirm {
			return command.Result{}, command.Problem("INVALID", 422)
		}
	case "cancelCopilotProposal":
		if err := command.Decode(req.Body, &struct{}{}); err != nil {
			return command.Result{}, err
		}
	default:
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}

	row, err := tx.Queries().LockCopilotProposal(ctx, q.LockCopilotProposalParams{ID: req.ID, ActorID: req.Actor})
	if err != nil {
		return command.Result{}, err
	}
	if req.Operation == "confirmCopilotProposal" && row.State == "CONSUMED" {
		view := proposalView(q.GetCopilotProposalRow{
			ID: row.ID, ThreadID: row.ThreadID, Version: row.Version, State: row.State,
			Preview: row.Preview, PurchaseOrderID: row.PurchaseOrderID, ExpiresAt: row.ExpiresAt,
		}, time.Now())
		return command.Item(row.ID, row.Version, view)
	}
	if row.Version != req.Version {
		return command.Result{}, command.Stale(row.Version)
	}
	if row.Expired || row.State != "PENDING_CONFIRMATION" {
		return command.Result{}, command.Problem("PROPOSAL_STALE", 409)
	}

	state := "CANCELLED"
	var poID pgtype.UUID
	if req.Operation == "confirmCopilotProposal" {
		var in procurement.CopilotDraftInput
		if err := json.Unmarshal(row.Inputs, &in); err != nil {
			return command.Result{}, err
		}
		if err := validateWeeklyDraft(ctx, tx, req.Actor, in); err != nil {
			return command.Result{}, err
		}
		order, err := procurement.CreateConfirmedCopilotDraft(ctx, tx, req.Actor, in, row.ExpectedHash)
		if err != nil {
			return command.Result{}, err
		}
		if err := poID.Scan(order); err != nil {
			return command.Result{}, err
		}
		state = "CONSUMED"
	}
	updated, err := tx.Queries().ChangeCopilotProposal(ctx, q.ChangeCopilotProposalParams{
		ID: req.ID, ActorID: req.Actor, Version: req.Version, State: state, PurchaseOrderID: poID,
	})
	if errors.Is(err, pgx.ErrNoRows) {
		return command.Result{}, command.Problem("PROPOSAL_STALE", 409)
	}
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(updated.ID, updated.Version, proposalView(q.GetCopilotProposalRow(updated), time.Now()))
}
