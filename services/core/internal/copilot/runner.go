package copilot

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"os"
	"time"

	"pharmamatch/core/internal/auth"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

const (
	Complete = "COMPLETED"
	Failed   = "FAILED"
)

type Runner struct {
	store       *db.Store
	origin      string
	workloadKey []byte
	grantKey    []byte
	http        *http.Client
	active      chan struct{}
}

func NewRunner(store *db.Store, origin string, workloadKey, grantKey []byte) *Runner {
	return &Runner{
		store: store, origin: origin, workloadKey: workloadKey, grantKey: grantKey,
		http: &http.Client{
			Timeout:       45 * time.Second,
			CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
		},
		active: make(chan struct{}, 32),
	}
}

func (r *Runner) Start(actor db.Identity, tenant, thread, turn, requestID, traceID, traceparent string) {
	go func() {
		outcome, state := "GAP", Failed
		var locale string
		select {
		case r.active <- struct{}{}:
			defer func() { <-r.active }()
			ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
			defer cancel()
			var err error
			outcome, locale, err = r.execute(ctx, actor, tenant, thread, turn, requestID, traceparent)
			if err != nil {
				slog.Warn("copilot turn interrupted", "request_id", requestID)
			} else {
				state = Complete
			}
		default:
			slog.Warn("copilot runner capacity exceeded", "request_id", requestID)
		}
		if err := r.finish(actor, tenant, turn, state, outcome, locale, requestID, traceID); err != nil {
			slog.Warn("copilot turn completion unavailable", "request_id", requestID)
		}
	}()
}

func (r *Runner) StartResearch(actor db.Identity, tenant, thread, turn, requestID, traceID, traceparent string, in ResearchTurnInput) {
	if os.Getenv("PM_COPILOT_FORCE_WP09") == "true" || in.Architecture == "WP09" {
		r.Start(actor, tenant, thread, turn, requestID, traceID, traceparent)
		return
	}
	go func() {
		outcome, state := "GAP", Failed
		var locale string
		var packet json.RawMessage
		select {
		case r.active <- struct{}{}:
			defer func() { <-r.active }()
			ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
			defer cancel()
			var err error
			outcome, locale, packet, err = r.executeResearch(ctx, actor, tenant, thread, turn, requestID, traceID, traceparent, in)
			if err != nil {
				slog.Warn("research copilot turn interrupted", "request_id", requestID)
			} else {
				state = Complete
			}
		default:
			slog.Warn("copilot runner capacity exceeded", "request_id", requestID)
		}
		if err := r.finishResearch(actor, tenant, turn, state, outcome, locale, requestID, traceID, packet); err != nil {
			slog.Warn("research copilot completion unavailable", "request_id", requestID)
		}
	}()
}

func (r *Runner) executeResearch(ctx context.Context, actor db.Identity, tenant, thread, turn, requestID, traceID, traceparent string, in ResearchTurnInput) (string, string, json.RawMessage, error) {
	var row q.GetCopilotMessageRow
	var allowed []string
	err := r.store.InTenant(ctx, actor, tenant, "copilot.read", false,
		func(tx *db.TenantTx) error {
			member, err := tx.Queries().CheckMember(ctx, actor.ID)
			if err != nil {
				return err
			}
			allowed = researchToolNames(db.Permissions(member.Roles))
			row, err = tx.Queries().GetCopilotMessage(ctx, q.GetCopilotMessageParams{
				ID: turn, ThreadID: thread, ActorID: actor.ID,
			})
			return err
		}, denied,
	)
	if err != nil || row.State != "RUNNING" || !row.Deadline.Time.After(time.Now()) {
		return "GAP", row.Locale, nil, errors.New("turn unavailable")
	}
	maxTurns := int64(5)
	if in.Architecture == "M1_3TURN" {
		maxTurns = 3
	}
	if in.MaxModelTurns != nil && *in.MaxModelTurns >= 1 && *in.MaxModelTurns <= 5 {
		maxTurns = *in.MaxModelTurns
	}
	bound := TurnGrant{TenantID: tenant, ActorID: actor.ID, ThreadID: thread, TurnID: turn, Expires: row.Deadline.Time.Unix(), Tools: allowed, Scope: in.AnalysisRequest}
	if in.Architecture == "D0" {
		outcome, err := r.completeWeekly(ctx, actor, bound, requestID, traceID, in, nil)
		return outcome, row.Locale, nil, err
	}
	grant, err := signGrant(r.grantKey, bound)
	if err != nil {
		return "GAP", row.Locale, nil, err
	}
	payloadMap := map[string]any{
		"turnId": turn, "message": row.Message, "locale": row.Locale,
		"allowedTools": allowed, "toolGrant": grant, "deadline": row.Deadline.Time,
		"architecture": in.Architecture, "maxModelTurns": maxTurns,
	}
	if in.AnalysisRequest != nil {
		payloadMap["analysisRequest"] = in.AnalysisRequest
	}
	input, err := json.Marshal(payloadMap)
	if err != nil {
		return "GAP", row.Locale, nil, err
	}
	token, err := auth.SignWorkload(r.workloadKey, "core", "pm-ai", "copilot.turn")
	if err != nil {
		return "GAP", row.Locale, nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, r.origin+"/internal/v1/copilot/research/turn", bytes.NewReader(input))
	if err != nil {
		return "GAP", row.Locale, nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+token)
	req.Header.Set("Idempotency-Key", turn)
	req.Header.Set("X-Request-Id", requestID)
	req.Header.Set("traceparent", traceparent)
	response, err := r.http.Do(req)
	if err != nil {
		return "GAP", row.Locale, nil, err
	}
	defer func() { _ = response.Body.Close() }()
	if response.StatusCode != http.StatusOK {
		return "GAP", row.Locale, nil, errors.New("research orchestrator unavailable")
	}
	var output struct {
		Data struct {
			Outcome        string          `json:"outcome"`
			ModelTurns     int64           `json:"modelTurns"`
			ToolCalls      int64           `json:"toolCalls"`
			DecisionPacket json.RawMessage `json:"decisionPacket,omitempty"`
		} `json:"data"`
	}
	if err := json.NewDecoder(io.LimitReader(response.Body, 128*1024)).Decode(&output); err != nil {
		return "GAP", row.Locale, nil, err
	}
	switch output.Data.Outcome {
	case "BOUNDARY", "CLARIFY", "READ_RESULTS", "GAP", "PROPOSAL", "DECISION_PACKET":
		if output.Data.ModelTurns >= 0 && output.Data.ModelTurns <= maxTurns && output.Data.ToolCalls <= 6 {
			if output.Data.Outcome == "DECISION_PACKET" || output.Data.Outcome == "PROPOSAL" {
				outcome, err := r.completeWeekly(ctx, actor, bound, requestID, traceID, in, output.Data.DecisionPacket)
				return outcome, row.Locale, nil, err
			}
			return output.Data.Outcome, row.Locale, nil, nil
		}
	}
	return "GAP", row.Locale, nil, errors.New("invalid research orchestrator outcome")
}

func (r *Runner) execute(ctx context.Context, actor db.Identity, tenant, thread, turn, requestID, traceparent string) (string, string, error) {
	var row q.GetCopilotMessageRow
	var allowed []string
	err := r.store.InTenant(ctx, actor, tenant, "copilot.read", false,
		func(tx *db.TenantTx) error {
			member, err := tx.Queries().CheckMember(ctx, actor.ID)
			if err != nil {
				return err
			}
			allowed = toolNames(db.Permissions(member.Roles))
			row, err = tx.Queries().GetCopilotMessage(ctx, q.GetCopilotMessageParams{
				ID: turn, ThreadID: thread, ActorID: actor.ID,
			})
			return err
		}, denied,
	)
	if err != nil || row.State != "RUNNING" || !row.Deadline.Time.After(time.Now()) {
		return "GAP", row.Locale, errors.New("turn unavailable")
	}
	grant, err := signGrant(r.grantKey, TurnGrant{
		TenantID: tenant, ActorID: actor.ID, ThreadID: thread, TurnID: turn, Expires: row.Deadline.Time.Unix(),
		Tools: allowed,
	})
	if err != nil {
		return "GAP", row.Locale, err
	}
	input, err := json.Marshal(map[string]any{
		"turnId": turn, "message": row.Message, "locale": row.Locale,
		"allowedTools": allowed, "toolGrant": grant, "deadline": row.Deadline.Time,
	})
	if err != nil {
		return "GAP", row.Locale, err
	}
	token, err := auth.SignWorkload(r.workloadKey, "core", "pm-ai", "copilot.turn")
	if err != nil {
		return "GAP", row.Locale, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, r.origin+"/internal/v1/copilot/turn", bytes.NewReader(input))
	if err != nil {
		return "GAP", row.Locale, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+token)
	req.Header.Set("Idempotency-Key", turn)
	req.Header.Set("X-Request-Id", requestID)
	req.Header.Set("traceparent", traceparent)
	response, err := r.http.Do(req)
	if err != nil {
		return "GAP", row.Locale, err
	}
	defer func() { _ = response.Body.Close() }()
	if response.StatusCode != http.StatusOK {
		return "GAP", row.Locale, errors.New("orchestrator unavailable")
	}
	var output struct {
		Data struct {
			Outcome string `json:"outcome"`
			Steps   int    `json:"steps"`
		} `json:"data"`
	}
	if err := json.NewDecoder(io.LimitReader(response.Body, 4096)).Decode(&output); err != nil {
		return "GAP", row.Locale, err
	}
	switch output.Data.Outcome {
	case "BOUNDARY", "CLARIFY", "READ_RESULTS", "GAP", "PROPOSAL":
		if output.Data.Steps <= 3 && output.Data.Steps >= 1 {
			return output.Data.Outcome, row.Locale, nil
		}
	}
	return "GAP", row.Locale, errors.New("invalid orchestrator outcome")
}

func (r *Runner) finish(actor db.Identity, tenant, turn, state, outcome, locale, requestID, traceID string) error {
	return r.finishResearch(actor, tenant, turn, state, outcome, locale, requestID, traceID, nil)
}

func (r *Runner) finishResearch(actor db.Identity, tenant, turn, state, outcome, locale, requestID, traceID string, packet json.RawMessage) error {
	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Second)
	defer cancel()
	eventType := "turn.completed"
	if state == Failed {
		eventType = "turn.error"
	}
	ev := TurnEvent{Type: eventType, At: time.Now().UTC(), Text: summary(outcome, locale)}
	if len(packet) > 0 && string(packet) != "null" {
		ev.DecisionPacket = packet
	}
	event, err := json.Marshal(ev)
	if err != nil {
		return err
	}
	diff, err := json.Marshal(map[string]string{"state": state, "outcome": outcome})
	if err != nil {
		return err
	}
	return r.store.InTenant(ctx, actor, tenant, "copilot.read", true,
		func(tx *db.TenantTx) error {
			version, err := tx.Queries().FinishCopilotTurn(ctx, q.FinishCopilotTurnParams{
				TurnID: turn, ActorID: actor.ID, State: state, Event: event,
			})
			if err != nil {
				return err
			}
			return tx.RecordAudit(ctx, q.RecordParams{
				TenantID: tenant, ActorID: actor.ID, Entity: "copilot_turn", EntityID: turn,
				Action: "finishCopilotTurn", Version: version, Reason: outcome,
				Diff: diff, RequestID: requestID, TraceID: traceID,
			})
		}, denied,
	)
}

func denied(*db.TenantTx) error { return db.ErrDenied }

func summary(outcome, locale string) string {
	en, vi := "I could not verify all the details for that request.", "Tôi chưa xác minh được đủ thông tin cho yêu cầu này."
	switch outcome {
	case "BOUNDARY":
		en, vi = "I can look up procurement records and prepare a draft for your review.", "Tôi có thể tra cứu dữ liệu mua hàng và chuẩn bị bản nháp để bạn xem xét."
	case "CLARIFY":
		en, vi = "Please provide the exact record or SKU, and include the warehouse and quantity for an offer or draft.", "Hãy cung cấp đúng hồ sơ hoặc mã SKU, cùng kho và số lượng nếu cần báo giá hoặc bản nháp."
	case "READ_RESULTS":
		en, vi = "Review the verified records from this turn.", "Xem các hồ sơ đã xác minh trong lượt này."
	case "PROPOSAL":
		en, vi = "Review the draft proposal and its expiry before confirming.", "Hãy xem đề xuất đơn nháp và thời hạn trước khi xác nhận."
	case "DECISION_PACKET":
		en, vi = "Review the verified procurement decision packet and source references.", "Hãy xem gói quyết định thu mua đã xác minh cùng các tài liệu dẫn chứng."
	}
	if locale == "vi" {
		return vi
	}
	return en
}
