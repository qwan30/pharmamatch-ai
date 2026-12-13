package outbox

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"regexp"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

var traceparentPattern = regexp.MustCompile(`^00-[a-f0-9]{32}-[a-f0-9]{16}-[a-f0-9]{2}$`)

type Envelope struct {
	EventID          string         `json:"event_id"`
	EventType        string         `json:"event_type"`
	SchemaVersion    int32          `json:"schema_version"`
	TenantID         string         `json:"tenant_id"`
	AggregateType    string         `json:"aggregate_type"`
	AggregateID      string         `json:"aggregate_id"`
	AggregateVersion int64          `json:"aggregate_version"`
	OccurredAt       string         `json:"occurred_at"`
	Traceparent      string         `json:"traceparent"`
	Data             map[string]any `json:"data"`
}

func NormalizeTraceparent(tp string) string {
	if traceparentPattern.MatchString(tp) {
		return tp
	}
	var traceBytes [16]byte
	var spanBytes [8]byte
	_, _ = rand.Read(traceBytes[:])
	_, _ = rand.Read(spanBytes[:])
	traceBytes[0] |= 1
	spanBytes[0] |= 1
	return "00-" + hex.EncodeToString(traceBytes[:]) + "-" + hex.EncodeToString(spanBytes[:]) + "-01"
}

func BuildEnvelope(tenantID, eventType, aggregateType, aggregateID string, aggregateVersion int64, traceparent string, data map[string]any) (Envelope, []byte, error) {
	if aggregateVersion < 1 {
		aggregateVersion = 1
	}
	if data == nil {
		data = map[string]any{}
	}
	env := Envelope{
		EventID:          uuid.NewString(),
		EventType:        eventType,
		SchemaVersion:    1,
		TenantID:         tenantID,
		AggregateType:    aggregateType,
		AggregateID:      aggregateID,
		AggregateVersion: aggregateVersion,
		OccurredAt:       time.Now().UTC().Format(time.RFC3339),
		Traceparent:      NormalizeTraceparent(traceparent),
		Data:             data,
	}
	raw, err := json.Marshal(env)
	if err != nil {
		return Envelope{}, nil, err
	}
	return env, raw, nil
}

func Enqueue(ctx context.Context, tx *db.TenantTx, eventType, aggregateType, aggregateID string, aggregateVersion int64, jobID *string, queue *string, traceparent string, data map[string]any) (q.OutboxEvent, error) {
	env, raw, err := BuildEnvelope(tx.ID(), eventType, aggregateType, aggregateID, aggregateVersion, traceparent, data)
	if err != nil {
		return q.OutboxEvent{}, err
	}
	var jobUUID pgtype.UUID
	if jobID != nil && *jobID != "" {
		if parsed, parseErr := uuid.Parse(*jobID); parseErr == nil {
			jobUUID = pgtype.UUID{Bytes: parsed, Valid: true}
		}
	}
	var queueText pgtype.Text
	if queue != nil && *queue != "" {
		queueText = pgtype.Text{String: *queue, Valid: true}
	}
	return tx.Queries().InsertOutboxEvent(ctx, q.InsertOutboxEventParams{
		TenantID:         tx.ID(),
		EventID:          env.EventID,
		AggregateType:    env.AggregateType,
		AggregateID:      env.AggregateID,
		AggregateVersion: env.AggregateVersion,
		EventType:        env.EventType,
		SchemaVersion:    env.SchemaVersion,
		JobID:            jobUUID,
		Queue:            queueText,
		Payload:          raw,
		Traceparent:      env.Traceparent,
		AvailableAt:      pgtype.Timestamptz{Time: time.Now().UTC(), Valid: true},
	})
}

func ToSSEEvent(row q.OutboxEvent) events.Event {
	data := map[string]any{}
	var env Envelope
	if json.Unmarshal(row.Payload, &env) == nil && env.Data != nil {
		data = env.Data
	}
	occurred := row.CreatedAt.Time.UTC().Format(time.RFC3339)
	if env.OccurredAt != "" {
		occurred = env.OccurredAt
	}
	return events.Event{
		ID:            row.EventID,
		Type:          row.EventType,
		TenantID:      row.TenantID,
		AggregateType: row.AggregateType,
		AggregateID:   row.AggregateID,
		Version:       row.AggregateVersion,
		OccurredAt:    occurred,
		Data:          data,
	}
}
