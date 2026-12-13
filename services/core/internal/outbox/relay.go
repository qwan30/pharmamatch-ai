package outbox

import (
	"context"
	"encoding/json"

	"github.com/google/uuid"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type ClaimedEvent struct {
	Row           q.OutboxEvent
	EventID       string
	JobID         string
	Queue         string
	Stage         string
	Generation    int32
	SchemaVersion int32
	Traceparent   string
	SSE           events.Event
}

func ClaimDue(ctx context.Context, tx *db.TenantTx, owner string, claimSeconds, batchSize int32) ([]ClaimedEvent, error) {
	rows, err := tx.Queries().ClaimDueOutboxEvents(ctx, q.ClaimDueOutboxEventsParams{
		Owner:        owner,
		ClaimSeconds: claimSeconds,
		BatchSize:    batchSize,
	})
	if err != nil {
		return nil, err
	}
	out := make([]ClaimedEvent, 0, len(rows))
	for _, r := range rows {
		ce := ClaimedEvent{
			Row:           r,
			EventID:       r.EventID,
			SchemaVersion: r.SchemaVersion,
			Traceparent:   NormalizeTraceparent(r.Traceparent),
			SSE:           ToSSEEvent(r),
		}
		if r.JobID.Valid {
			ce.JobID = uuid.UUID(r.JobID.Bytes).String()
		}
		if r.Queue.Valid {
			ce.Queue = r.Queue.String
		}
		var env Envelope
		if json.Unmarshal(r.Payload, &env) == nil && env.Data != nil {
			if st, ok := env.Data["stage"].(string); ok {
				ce.Stage = st
			}
			if gen, ok := env.Data["generation"].(float64); ok && gen >= 1 {
				ce.Generation = int32(gen)
			}
		}
		if ce.Generation < 1 {
			ce.Generation = 1
		}
		if ce.JobID != "" && ce.Stage == "" {
			if jobRow, jerr := tx.Queries().GetJob(ctx, ce.JobID); jerr == nil {
				ce.Stage = jobRow.Stage
				ce.Generation = jobRow.Generation
				if ce.Queue == "" {
					ce.Queue = jobRow.Queue
				}
			}
		}
		out = append(out, ce)
	}
	return out, nil
}

func MarkPublished(ctx context.Context, tx *db.TenantTx, id, owner, jobID string) error {
	if err := tx.Queries().MarkOutboxPublished(ctx, q.MarkOutboxPublishedParams{
		ID:         id,
		ClaimOwner: toText(owner),
	}); err != nil {
		return err
	}
	if jobID != "" {
		return tx.Queries().MarkJobDispatched(ctx, jobID)
	}
	return nil
}

func ReleaseForRetry(ctx context.Context, tx *db.TenantTx, id, owner string, backoffSeconds int32) error {
	return tx.Queries().ReleaseOutboxForRetry(ctx, q.ReleaseOutboxForRetryParams{
		ID:             id,
		ClaimOwner:     toText(owner),
		BackoffSeconds: backoffSeconds,
	})
}
