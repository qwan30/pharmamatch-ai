package copilot

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"slices"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func RunTool(ctx context.Context, tx *db.TenantTx, grant TurnGrant, name, key, requestID, traceID string, input ToolRequest, read ExecuteRead) (ToolReply, *command.Failure, error) {
	var reply ToolReply
	spec, ok := Tool(name)
	if name == "get_purchase_status" {
		var ids map[string]string
		if err := command.Decode(input.Arguments, &ids); err != nil || len(ids) != 1 {
			return reply, command.Problem("INVALID", 422), nil
		}
		if _, receipt := ids["receiptId"]; receipt {
			spec = ToolSpec{"getGoodsReceipt", "receiving.read", "receiptId", "/receiving/"}
		}
	}
	if !ok || !slices.Contains(grant.Tools, name) {
		if err := RecordToolDenial(ctx, tx, grant, requestID, traceID, "TOOL_SCOPE"); err != nil {
			return reply, nil, err
		}
		return reply, command.Problem("FORBIDDEN", 403), nil
	}
	x := tx.Queries()
	turn, err := x.GetCopilotMessage(ctx, q.GetCopilotMessageParams{
		ID: grant.TurnID, ThreadID: grant.ThreadID, ActorID: grant.ActorID,
	})
	if err != nil {
		return reply, nil, err
	}
	if turn.State != "RUNNING" || !turn.Deadline.Time.After(time.Now()) {
		return reply, command.Problem("TURN_EXPIRED", 409), nil
	}
	member, err := x.CheckMember(ctx, grant.ActorID)
	if err != nil {
		return reply, nil, err
	}
	permitted := member.Status == "ACTIVE" && slices.Contains(db.Permissions(member.Roles), spec.Permission)
	if err := x.LockKey(ctx, grant.TurnID+":"+key); err != nil {
		return reply, nil, err
	}
	sum := sha256.Sum256(append([]byte(name+":"), input.Arguments...))
	digest := hex.EncodeToString(sum[:])
	existing, err := x.FindCopilotToolRun(ctx, q.FindCopilotToolRunParams{TurnID: grant.TurnID, RequestKey: key})
	if err == nil {
		if existing.InputHash != digest {
			return reply, command.Problem("IDEMPOTENCY_CONFLICT", 409), nil
		}
		if _, weekly := researchTools[name]; !permitted || (weekly && !weeklyAccess(db.Permissions(member.Roles))) {
			if err := RecordToolDenial(ctx, tx, grant, requestID, traceID, "ROLE_CHANGED"); err != nil {
				return reply, nil, err
			}
			return reply, command.Problem("FORBIDDEN", 403), nil
		}
		if existing.State != "SUCCEEDED" {
			return reply, command.Problem("TOOL_UNAVAILABLE", 409), nil
		}
		err = json.Unmarshal(existing.Result, &reply)
		return publicToolReply(name, existing.ID, reply), nil, err
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return reply, nil, err
	}
	event, err := json.Marshal(TurnEvent{Type: "tool.started", At: time.Now().UTC(), ToolName: name})
	if err != nil {
		return reply, nil, err
	}
	if _, err := x.ReserveCopilotTool(ctx, q.ReserveCopilotToolParams{
		TurnID: grant.TurnID, ThreadID: grant.ThreadID, ActorID: grant.ActorID, Event: event,
	}); err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return reply, command.Problem("TOOL_LIMIT", 429), nil
		}
		return reply, nil, err
	}
	runID, err := x.InsertCopilotToolRun(ctx, q.InsertCopilotToolRunParams{
		TenantID: tx.ID(), TurnID: grant.TurnID, ToolName: name, RequestKey: key, InputHash: digest,
	})
	if err != nil {
		return reply, nil, err
	}

	state := "SUCCEEDED"
	var denied *command.Failure
	switch {
	case !permitted:
		state, denied = "DENIED", command.Problem("FORBIDDEN", 403)
	case name == "optimize_weekly_procurement" || name == "get_weekly_procurement_snapshot":
		reply, err = executeResearchTool(ctx, tx, name, grant.ActorID, input.Arguments, grant.Scope)
	case name == "propose_purchase_draft":
		reply, err = proposeDraft(ctx, tx, grant, input.Arguments)
	default:
		reply, err = executeDomainTool(ctx, tx, name, spec, grant.ActorID, input.Arguments, read)
	}
	if err != nil {
		if errors.As(err, &denied) {
			state = "DENIED"
		} else if errors.Is(err, pgx.ErrNoRows) {
			state, denied = "DENIED", command.Problem("NOT_FOUND", 404)
		} else {
			return reply, nil, err
		}
	}
	var stored []byte
	if denied == nil {
		stored, err = json.Marshal(reply)
		if err != nil {
			return ToolReply{}, nil, err
		}
		if len(stored) > 60*1024 {
			state, denied, stored = "FAILED", command.Problem("TOOL_RESULT_LIMIT", 422), nil
		}
	}
	if _, err := x.FinishCopilotToolRun(ctx, q.FinishCopilotToolRunParams{
		ID: runID, TurnID: grant.TurnID, State: state, Result: stored,
	}); err != nil {
		return ToolReply{}, nil, err
	}
	finished := TurnEvent{Type: "tool.finished", At: time.Now().UTC(), Text: state, ToolName: name}
	if denied == nil {
		finished.Sources = reply.SourceRefs
		finished.ProposalID, _ = reply.Data["proposalId"].(string)
		if spec.Operation != "" {
			finished.Result = reply.Data
		}
		if name == "optimize_weekly_procurement" && reply.Data != nil {
			if rawPkt, ok := reply.Data["packet"]; ok {
				if pktBytes, merr := json.Marshal(rawPkt); merr == nil {
					finished.DecisionPacket = pktBytes
				}
			}
		}
	}
	event, err = json.Marshal(finished)
	if err != nil {
		return ToolReply{}, nil, err
	}
	if _, err := x.RecordCopilotToolCompletion(ctx, q.RecordCopilotToolCompletionParams{TurnID: grant.TurnID, Event: event}); err != nil {
		return ToolReply{}, nil, err
	}
	diff, err := json.Marshal(map[string]string{"tool": name, "state": state})
	if err != nil {
		return ToolReply{}, nil, err
	}
	if err := tx.RecordAudit(ctx, q.RecordParams{
		TenantID: tx.ID(), ActorID: grant.ActorID, Entity: "copilot_tool_run", EntityID: runID,
		Action: "runCopilotTool", Version: 1, Reason: state, Diff: diff, RequestID: requestID, TraceID: traceID,
	}); err != nil {
		return ToolReply{}, nil, err
	}
	return publicToolReply(name, runID, reply), denied, nil
}

func RecordToolDenial(ctx context.Context, tx *db.TenantTx, grant TurnGrant, requestID, traceID, reason string) error {
	return tx.RecordAudit(ctx, q.RecordParams{
		TenantID: tx.ID(), ActorID: grant.ActorID, Entity: "copilot_turn", EntityID: grant.TurnID,
		Action: "denyCopilotTool", Version: 1, Reason: reason, Diff: []byte("{}"), RequestID: requestID, TraceID: traceID,
	})
}

func proposeDraft(ctx context.Context, tx *db.TenantTx, grant TurnGrant, body json.RawMessage) (ToolReply, error) {
	result := ToolReply{AsOf: time.Now().UTC(), SourceRefs: []Source{}, Warnings: []string{"SIMULATION_ONLY"}}
	var in struct{ PreviewID string }
	if err := command.Decode(body, &in); err != nil || len(in.PreviewID) != 36 || uuid.Validate(in.PreviewID) != nil {
		return result, command.Problem("INVALID", 422)
	}
	raw, err := tx.Queries().GetCopilotDraftPreview(ctx, q.GetCopilotDraftPreviewParams{ID: in.PreviewID, TurnID: grant.TurnID})
	if err != nil {
		return result, err
	}
	var record struct {
		Data struct {
			Preview      json.RawMessage `json:"preview"`
			Inputs       json.RawMessage `json:"inputs"`
			ExpectedHash string          `json:"expectedHash"`
		} `json:"data"`
	}
	if err := json.Unmarshal(raw, &record); err != nil {
		return result, err
	}
	row, err := tx.Queries().CreateCopilotProposal(ctx, q.CreateCopilotProposalParams{
		TenantID: tx.ID(), ThreadID: grant.ThreadID, TurnID: grant.TurnID, ActorID: grant.ActorID,
		PreviewRunID: in.PreviewID, Preview: record.Data.Preview, Inputs: record.Data.Inputs, ExpectedHash: record.Data.ExpectedHash,
	})
	if err != nil {
		return result, err
	}
	result.Data = map[string]any{"proposalId": row.ID}
	return result, nil
}

func publicToolReply(name, runID string, result ToolReply) ToolReply {
	if name == "preview_purchase_draft" && result.Data != nil {
		result.Data = map[string]any{"previewId": runID, "preview": result.Data["preview"]}
	}
	return result
}
