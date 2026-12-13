package tenant

import (
	"context"

	"pharmamatch/core/internal/copilot"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
)

func (s *Service) RunCopilotTool(ctx context.Context, grant copilot.TurnGrant, name, key, requestID, traceID string, input copilot.ToolRequest) (copilot.ToolReply, *Failure) {
	var output copilot.ToolReply
	var bad *Failure
	delegated := db.Identity{ID: grant.ActorID, Grants: []db.Grant{{ID: grant.TenantID, Active: true}}}
	err := s.Store.InTenant(ctx, delegated, grant.TenantID, "copilot.read", true,
		func(tx *db.TenantTx) error {
			read := func(ctx context.Context, tx *db.TenantTx, cmd command.Request) (command.Result, error) {
				req := Request{
					Operation: cmd.Operation, ID: cmd.ID, Filters: cmd.Filters, Limit: cmd.Limit, Body: cmd.Body,
					Tenant: grant.TenantID, User: delegated, RequestID: requestID, TraceID: traceID,
				}
				result, _, err := req.master(ctx, tx, cmd.After, s)
				return result, err
			}
			var err error
			output, bad, err = copilot.RunTool(ctx, tx, grant, name, key, requestID, traceID, input, read)
			return err
		}, func(tx *db.TenantTx) error {
			bad = Problem("FORBIDDEN", 403)
			return copilot.RecordToolDenial(ctx, tx, grant, requestID, traceID, "MEMBERSHIP_CHANGED")
		},
	)
	if err != nil {
		return copilot.ToolReply{}, classify(err)
	}
	return output, bad
}
