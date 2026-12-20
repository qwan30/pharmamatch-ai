package copilot

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/procurement"
)

type Thread struct {
	ID        string    `json:"id"`
	Title     string    `json:"title"`
	Version   int64     `json:"version"`
	CreatedAt time.Time `json:"createdAt"`
	UpdatedAt time.Time `json:"updatedAt"`
}

type Turn struct {
	ID        string          `json:"id"`
	ThreadID  string          `json:"threadId"`
	Message   string          `json:"message"`
	Locale    string          `json:"locale"`
	State     string          `json:"state"`
	Version   int64           `json:"version"`
	Events    json.RawMessage `json:"events"`
	CreatedAt time.Time       `json:"createdAt"`
}

type TurnEvent struct {
	ID             int             `json:"id,omitempty"`
	Type           string          `json:"type"`
	At             time.Time       `json:"at"`
	Text           string          `json:"text,omitempty"`
	ToolName       string          `json:"toolName,omitempty"`
	Sources        []Source        `json:"sources,omitempty"`
	ProposalID     string          `json:"proposalId,omitempty"`
	Result         map[string]any  `json:"result,omitempty"`
	DecisionPacket json.RawMessage `json:"decisionPacket,omitempty"`
}

type ResearchAnalysisRequest struct {
	WarehouseID  *string `json:"warehouseId,omitempty"`
	WeekStartVN  *string `json:"weekStartVn,omitempty"`
	AsOf         *string `json:"asOf,omitempty"`
	BudgetCapVnd int64   `json:"budgetCapVnd"`
	RequestID    *string `json:"requestId,omitempty"`
}

type ResearchTurnInput struct {
	Goal            string                   `json:"goal,omitempty"`
	Message         string                   `json:"message"`
	Locale          string                   `json:"locale"`
	Architecture    string                   `json:"architecture"`
	MaxModelTurns   *int64                   `json:"maxModelTurns,omitempty"`
	AnalysisRequest *ResearchAnalysisRequest `json:"analysisRequest,omitempty"`
}

func threadView(row q.GetCopilotThreadRow) Thread {
	return Thread{ID: row.ID, Title: row.Title, Version: row.Version, CreatedAt: row.CreatedAt.Time, UpdatedAt: row.UpdatedAt.Time}
}

func turnView(row q.GetCopilotMessageRow) Turn {
	out := Turn{
		ID: row.ID, ThreadID: row.ThreadID, Message: row.Message, Locale: row.Locale,
		State: row.State, Version: row.Version, CreatedAt: row.CreatedAt.Time, Events: row.Events,
	}
	if out.State == "RUNNING" && !row.Deadline.Time.After(time.Now()) {
		var events []json.RawMessage
		if json.Unmarshal(row.Events, &events) == nil {
			ev, err := json.Marshal(TurnEvent{
				ID: len(events) + 1, Type: "turn.error", At: row.Deadline.Time, Text: summary("GAP", row.Locale),
			})
			if err == nil {
				out.Events, _ = json.Marshal(append(events, ev))
				out.State = "FAILED"
			}
		}
	}
	return out
}

func ThreadCommand(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	switch req.Operation {
	case "listCopilotThreads":
		return listThreads(ctx, tx, req)
	case "createCopilotThread":
		return createThread(ctx, tx, req)
	case "getCopilotThread":
		return getThread(ctx, tx, req)
	case "deleteCopilotThread":
		return deleteThread(ctx, tx, req)
	case "startCopilotTurn":
		return startTurn(ctx, tx, req)
	case "startResearchCopilotTurn":
		return startResearchTurn(ctx, tx, req)
	case "cancelCopilotTurn":
		return cancelTurn(ctx, tx, req)
	case "streamCopilotTurnEvents":
		row, err := tx.Queries().GetCopilotMessage(ctx, q.GetCopilotMessageParams{
			ID: req.MappingID, ThreadID: req.ID, ActorID: req.Actor,
		})
		if err != nil {
			return command.Result{}, err
		}
		return command.Item(row.ID, row.Version, turnView(row))
	default:
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
}

func listThreads(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	rows, err := tx.Queries().ListCopilotThreads(ctx, q.ListCopilotThreadsParams{
		OwnerID: req.Actor, ID: after, Limit: req.Limit + 1,
	})
	if err != nil {
		return command.Result{}, err
	}
	items := make([][]byte, 0, len(rows))
	for _, row := range rows {
		item, err := json.Marshal(threadView(q.GetCopilotThreadRow(row)))
		if err != nil {
			return command.Result{}, err
		}
		items = append(items, item)
	}
	return command.List(items)
}

func createThread(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in struct{ Title string }
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	title := strings.TrimSpace(in.Title)
	if title == "" || utf8.RuneCountInString(title) > 100 || strings.ContainsRune(title, 0) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	row, err := tx.Queries().CreateCopilotThread(ctx, q.CreateCopilotThreadParams{TenantID: tx.ID(), OwnerID: req.Actor, Title: title})
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, threadView(q.GetCopilotThreadRow(row)))
}

func getThread(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	thread, err := tx.Queries().GetCopilotThread(ctx, q.GetCopilotThreadParams{ID: req.ID, OwnerID: req.Actor})
	if err != nil {
		return command.Result{}, err
	}
	rows, err := tx.Queries().ListCopilotMessages(ctx, q.ListCopilotMessagesParams{ThreadID: thread.ID, ActorID: req.Actor})
	if err != nil {
		return command.Result{}, err
	}
	turns := make([]Turn, len(rows))
	for i, row := range rows {
		turns[len(rows)-1-i] = turnView(q.GetCopilotMessageRow(row))
	}
	return command.Item(thread.ID, thread.Version, map[string]any{"thread": threadView(thread), "turns": turns})
}

func deleteThread(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	if err := command.Decode(req.Body, &struct{}{}); err != nil {
		return command.Result{}, err
	}
	current, err := tx.Queries().GetCopilotThread(ctx, q.GetCopilotThreadParams{ID: req.ID, OwnerID: req.Actor})
	if err != nil {
		return command.Result{}, err
	}
	if current.Version != req.Version {
		return command.Result{}, command.Stale(current.Version)
	}
	row, err := tx.Queries().DeleteCopilotThread(ctx, q.DeleteCopilotThreadParams{ID: req.ID, OwnerID: req.Actor, Version: req.Version})
	if err != nil {
		return command.Result{}, err
	}
	if err := tx.Queries().CancelProposalsForThread(ctx, q.CancelProposalsForThreadParams{ThreadID: req.ID, ActorID: req.Actor}); err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, threadView(q.GetCopilotThreadRow(row)))
}

func startTurn(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in struct{ Message, Locale string }
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	message := strings.TrimSpace(in.Message)
	if message == "" || utf8.RuneCountInString(message) > 4000 || strings.ContainsRune(message, 0) || (in.Locale != "vi" && in.Locale != "en") {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if _, err := tx.Queries().GetCopilotThread(ctx, q.GetCopilotThreadParams{ID: req.ID, OwnerID: req.Actor}); err != nil {
		return command.Result{}, err
	}
	event, err := json.Marshal([]TurnEvent{{ID: 1, Type: "turn.started", At: time.Now().UTC()}})
	if err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().CreateCopilotMessage(ctx, q.CreateCopilotMessageParams{
		ThreadID: req.ID, ActorID: req.Actor, Message: message, Locale: in.Locale, Events: event,
	})
	if errors.Is(err, pgx.ErrNoRows) {
		return command.Result{}, command.Problem("COPILOT_TURN_LIMIT", 429)
	}
	if err != nil {
		return command.Result{}, err
	}
	view := turnView(q.GetCopilotMessageRow(row))
	return command.Item(view.ID, view.Version, view)
}

func startResearchTurn(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ResearchTurnInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	message := strings.TrimSpace(in.Message)
	if message == "" || utf8.RuneCountInString(message) > 4000 || strings.ContainsRune(message, 0) || (in.Locale != "vi" && in.Locale != "en") {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if in.Architecture != "D0" && os.Getenv("PM_RESEARCH_COPILOT_ENABLED") != "true" {
		return command.Result{}, command.Problem("RESEARCH_COPILOT_DISABLED", 403)
	}
	if err := validateWeeklyScope(in); err != nil {
		return command.Result{}, err
	}
	switch in.Architecture {
	case "D0", "WP09", "S1", "M1", "M1_3TURN", "M1_DET_VERIFIER", "M1_FIXED_ROLES":
	default:
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if in.MaxModelTurns != nil {
		if *in.MaxModelTurns < 1 || *in.MaxModelTurns > 5 || (in.Architecture == "WP09" && *in.MaxModelTurns > 3) {
			return command.Result{}, command.Problem("INVALID", 422)
		}
	}
	if in.AnalysisRequest != nil && (in.AnalysisRequest.BudgetCapVnd < 1 || in.AnalysisRequest.BudgetCapVnd > procurement.MaxWeeklyBudgetVnd) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	if _, err := tx.Queries().GetCopilotThread(ctx, q.GetCopilotThreadParams{ID: req.ID, OwnerID: req.Actor}); err != nil {
		return command.Result{}, err
	}
	event, err := json.Marshal([]TurnEvent{{ID: 1, Type: "turn.started", At: time.Now().UTC()}})
	if err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().CreateCopilotMessage(ctx, q.CreateCopilotMessageParams{
		ThreadID: req.ID, ActorID: req.Actor, Message: message, Locale: in.Locale, Events: event,
	})
	if errors.Is(err, pgx.ErrNoRows) {
		return command.Result{}, command.Problem("COPILOT_TURN_LIMIT", 429)
	}
	if err != nil {
		return command.Result{}, err
	}
	view := turnView(q.GetCopilotMessageRow(row))
	return command.Item(view.ID, view.Version, view)
}

func cancelTurn(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	if err := command.Decode(req.Body, &struct{}{}); err != nil {
		return command.Result{}, err
	}
	current, err := tx.Queries().GetCopilotMessage(ctx, q.GetCopilotMessageParams{ID: req.MappingID, ThreadID: req.ID, ActorID: req.Actor})
	if err != nil {
		return command.Result{}, err
	}
	if current.Version != req.Version {
		return command.Result{}, command.Stale(current.Version)
	}
	if current.State != "RUNNING" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	event, err := json.Marshal(TurnEvent{Type: "turn.error", At: time.Now().UTC(), Text: "CANCELLED"})
	if err != nil {
		return command.Result{}, err
	}
	row, err := tx.Queries().CancelCopilotMessage(ctx, q.CancelCopilotMessageParams{
		ID: current.ID, ThreadID: current.ThreadID, ActorID: req.Actor, Version: req.Version, Event: event,
	})
	if err != nil {
		return command.Result{}, err
	}
	return command.Item(row.ID, row.Version, turnView(q.GetCopilotMessageRow(row)))
}
