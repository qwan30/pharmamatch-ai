package tenant

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"net/url"
	"pharmamatch/core/internal/copilot"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/telemetry"
	"pharmamatch/core/internal/storage"
	"slices"
	"strconv"
	"strings"
)

type Service struct {
	Store        *db.Store
	CursorKey    []byte
	Storage      *storage.Client
	Signer       *storage.Signer
	PublicOrigin string
	Hub          *events.Hub
	Copilot      *copilot.Runner
}
type Request struct {
	User                                                                db.Identity
	MappingID                                                           string
	Revision                                                            int64
	Filters                                                             url.Values
	Operation, Tenant, ID, Key, RequestID, TraceID, Traceparent, Cursor string
	Version                                                             int64
	Limit                                                               int32
	Body                                                                json.RawMessage
}
type Meta struct {
	RequestID string  `json:"request_id"`
	Version   int64   `json:"version"`
	More      *bool   `json:"has_more,omitempty"`
	Next      *string `json:"next_cursor,omitempty"`
}
type Result struct {
	Status int    `json:"-"`
	Data   any    `json:"data"`
	Meta   Meta   `json:"meta"`
	Replay []byte `json:"-"`
}
type Failure = command.Failure

func Problem(code string, n int) *Failure { return &Failure{Code: code, Status: n} }
func classify(err error) *Failure {
	var f *Failure
	var pe *pgconn.PgError
	switch {
	case errors.As(err, &f):
		return f
	case errors.Is(err, db.ErrDenied):
		return Problem("FORBIDDEN", 403)
	case errors.Is(err, pgx.ErrNoRows):
		return Problem("NOT_FOUND", 404)
	case errors.As(err, &pe):
		if pe.Code == "23505" {
			return Problem("CONFLICT", 409)
		}
		if pe.Code == "23503" {
			return Problem("NOT_FOUND", 404)
		}
		if pe.Code == "23514" || pe.Code == "22003" || pe.Code == "22P02" {
			return Problem("INVALID", 422)
		}
	}
	return Problem("UNAVAILABLE", 503)
}
func NewResult(r Request, data any, version int64) Result {
	return Result{Status: 200, Data: data, Meta: Meta{RequestID: r.RequestID, Version: version}}
}
func (r Request) self() (Result, *Failure) {
	var active any
	grants := []db.Grant{}
	perms := []string{}
	for _, g := range r.User.Grants {
		if !g.Active {
			continue
		}
		grants = append(grants, g)
		if g.ID == r.Tenant {
			active = g.ID
			perms = g.Permissions
		}
	}
	if r.Tenant != "" && active == nil {
		return Result{}, Problem("FORBIDDEN", 403)
	}
	return NewResult(r, map[string]any{"actor": map[string]string{"id": r.User.ID, "name": r.User.Name}, "permissions": perms, "activeOrganization": active, "memberships": grants}, 1), nil
}
func (s *Service) Execute(ctx context.Context, r Request) (Result, *Failure) {
	if r.Operation == "getProfile" {
		return r.self()
	}
	if r.Operation == "listOrganizations" {
		return s.organizations(r)
	}
	if r.Operation == "selectOrganization" {
		r.Tenant = r.ID
	}
	if r.Operation == "createOrganization" {
		r.Tenant = uuid.NewSHA1(uuid.NameSpaceOID, []byte(r.User.ID+"."+r.Key)).String()
	}
	if _, err := uuid.Parse(r.Tenant); err != nil {
		return Result{}, Problem("INVALID", 422)
	}
	var out Result
	var denied *Failure
	var emitted []events.Event
	logDenial := func(tx *db.TenantTx, reason string) error {
		if r.ID == "" {
			return logEvent(ctx, tx, r, "denied", r.Tenant, max(r.Version, 1), reason)
		}
		return logEvent(ctx, tx, r, "denied", r.ID, max(r.Version, 1), reason)
	}
	auditDenial := func(tx *db.TenantTx) error {
		denied = Problem("FORBIDDEN", 403)
		return logDenial(tx, "Authorization denied")
	}
	perform := func(tx *db.TenantTx) error {
		if r.Operation == "submitPortalDelivery" || r.Operation == "retryPortalDelivery" || r.Operation == "listPortalDeliveries" {
			if _, e := tx.Queries().PortalBinding(ctx, r.User.ID); errors.Is(e, pgx.ErrNoRows) {
				return auditDenial(tx)
			} else if e != nil {
				return e
			}
		}
		if r.Operation == "previewSourcingPlan" || r.Operation == "commitSourcingPlan" {
			var scope struct{ Strategy string }
			if json.Unmarshal(r.Body, &scope) == nil && scope.Strategy == "LOWEST_LANDED_COST" {
				member, e := tx.Queries().CheckMember(ctx, r.User.ID)
				if e != nil {
					return e
				}
				permissions := db.Permissions(member.Roles)
				for _, p := range []string{"procurement.write", "document.read", "inventory.read"} {
					if !slices.Contains(permissions, p) {
						return auditDenial(tx)
					}
				}
			}
		}
		var err error
		if r.Key != "" {
			out, emitted, err = s.mutate(ctx, tx, r)
		} else {
			out, err = s.read(ctx, tx, r)
		}
		if _, master := Master(r.Operation); !master && errors.Is(err, pgx.ErrNoRows) {
			denied = Problem("NOT_FOUND", 404)
			return logDenial(tx, "Resource unavailable")
		}
		return err
	}
	var err error
	if r.Operation == "createOrganization" {
		err = s.Store.Provision(ctx, r.User, r.Tenant, perform)
	} else {
		permission := ""
		switch r.Operation {
		case "editSettings", "createWarehouse", "editWarehouse", "createPolicy", "activatePolicy":
			permission = "org.manage"
		case "listMembers", "addMember", "editMember":
			permission = "member.manage"
		case "listAudit":
			permission = "audit.read"
		case "selectOrganization":
		case "getSettings", "listPolicies", "listWarehouses":
			permission = "internal.member"
		default:
			route, ok := Master(r.Operation)
			if !ok {
				return Result{}, Problem("NOT_FOUND", 404)
			}
			permission = route.Permission
		}
		err = s.Store.InTenant(ctx, r.User, r.Tenant, permission, r.Key != "", perform, auditDenial)
		if errors.Is(err, db.ErrDenied) {
			telemetry.RecordDeniedScope()
		}
	}
	if err != nil {
		return Result{}, classify(err)
	}
	if denied == nil && r.Operation == "createExport" {
		s.export(r, out)
	}
	if denied == nil && r.Operation == "startCopilotTurn" && out.Replay == nil && s.Copilot != nil {
		if wire, ok := out.Data.(json.RawMessage); ok {
			var turn copilot.Turn
			if json.Unmarshal(wire, &turn) == nil && turn.ID != "" {
				s.Copilot.Start(r.User, r.Tenant, turn.ThreadID, turn.ID, r.RequestID, r.TraceID, r.Traceparent)
			}
		}
	}
	if denied == nil && r.Operation == "startResearchCopilotTurn" && out.Replay == nil && s.Copilot != nil {
		if wire, ok := out.Data.(json.RawMessage); ok {
			var turn copilot.Turn
			var in copilot.ResearchTurnInput
			if json.Unmarshal(wire, &turn) == nil && turn.ID != "" && json.Unmarshal(r.Body, &in) == nil {
				s.Copilot.StartResearch(r.User, r.Tenant, turn.ThreadID, turn.ID, r.RequestID, r.TraceID, r.Traceparent, in)
			}
		}
	}
	if denied == nil && s.Hub != nil {
		for _, ev := range emitted {
			s.Hub.Publish(ctx, ev)
		}
	}
	return out, denied
}
func logEvent(ctx context.Context, t *db.TenantTx, r Request, action, id string, version int64, reason string) error {
	diff, err := json.Marshal(map[string]any{"operation": r.Operation, "revision": version})
	if err != nil {
		return err
	}
	if action == "createReportExport" {
		diff = r.Body
	}
	entity := "organization"
	if route, ok := Master(r.Operation); ok {
		entity = route.Entity()
	}
	switch {
	case action == "denied" && r.ID == "":
		entity = "organization"
	case strings.Contains(r.Operation, "Warehouse"):
		entity = "warehouse"
	case strings.Contains(r.Operation, "Member"):
		entity = "membership"
	case strings.Contains(r.Operation, "Policy"):
		entity = "approval_policy"
	}
	return t.RecordAudit(ctx, q.RecordParams{TenantID: t.ID(), ActorID: r.User.ID, Action: action, Entity: entity, EntityID: id, Version: version, Reason: reason, Diff: diff, RequestID: r.RequestID, TraceID: r.TraceID})
}
func (s *Service) mutate(ctx context.Context, t *db.TenantTx, r Request) (Result, []events.Event, error) {
	scope := q.RecallParams{TenantID: t.ID(), ActorID: r.User.ID, Route: r.Operation + "/" + r.ID, Key: r.Key}
	if r.MappingID != "" {
		scope.Route += "/" + r.MappingID
	}
	x := t.Queries()
	if err := x.LockKey(ctx, scope.TenantID+scope.ActorID+scope.Route+scope.Key); err != nil {
		return Result{}, nil, err
	}
	if err := x.ForgetExpired(ctx, q.ForgetExpiredParams(scope)); err != nil {
		return Result{}, nil, err
	}
	digest := sha256.Sum256(append([]byte(strconv.FormatInt(r.Version, 10)+":"), r.Body...))
	old, err := x.Recall(ctx, scope)
	if err == nil {
		if !hmac.Equal(old.RequestHash, digest[:]) {
			return Result{}, nil, Problem("IDEMPOTENCY_CONFLICT", 409)
		}
		var replay struct {
			Meta Meta `json:"meta"`
		}
		if err = json.Unmarshal(old.Response, &replay); err != nil {
			return Result{}, nil, err
		}
		return Result{Status: int(old.Status), Replay: old.Response, Meta: replay.Meta}, nil, nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return Result{}, nil, err
	}
	var item []byte
	var emitted []events.Event
	var resource struct {
		ID      string
		Version int64
	}
	route, master := Master(r.Operation)
	if master {
		v, evs, e := r.master(ctx, t, "", s)
		if e != nil {
			return Result{}, nil, e
		}
		item, resource.ID, resource.Version, emitted = v.Data, v.ID, v.Version, evs
	} else {
		item, err = change(ctx, t, r)
		if err != nil {
			return Result{}, nil, err
		}
		if err = json.Unmarshal(item, &resource); err != nil {
			return Result{}, nil, err
		}
	}
	if resource.Version == 0 {
		resource.Version = 1
	}
	action := r.Operation
	if r.Operation == "editMember" {
		var state struct{ Active bool }
		if err = json.Unmarshal(item, &state); err != nil {
			return Result{}, nil, err
		}
		if !state.Active {
			action = "revokeMember"
		}
	}
	reason := "Authorized " + action
	if action == "cancelGoodsReceipt" || action == "decideDeliveryReview" || action == "retryPortalDelivery" || action == "runInvoicePilot" {
		var input struct{ Reason string }
		if err = json.Unmarshal(r.Body, &input); err != nil {
			return Result{}, nil, err
		}
		reason = strings.TrimSpace(input.Reason)
	}
	if err = logEvent(ctx, t, r, action, resource.ID, resource.Version, reason); err != nil {
		return Result{}, nil, err
	}
	result := NewResult(r, json.RawMessage(item), resource.Version)
	if master {
		result.Status = route.Status
	} else if slices.Contains([]string{"createOrganization", "addMember", "createWarehouse", "createPolicy"}, r.Operation) {
		result.Status = 201
	}
	wire, err := json.Marshal(result)
	if err != nil {
		return Result{}, nil, err
	}
	err = x.Remember(ctx, q.RememberParams{TenantID: t.ID(), ActorID: r.User.ID, Route: scope.Route, Key: r.Key, RequestHash: digest[:], Response: wire, Status: int32(result.Status)})
	return result, emitted, err
}
func (s *Service) sign(r Request, id string) string {
	h := hmac.New(sha256.New, s.CursorKey)
	h.Write([]byte(r.Tenant + "/" + r.User.ID + "/" + r.Operation + "/" + r.ID + "/" + r.Filters.Encode() + "/" + id))
	return base64.RawURLEncoding.EncodeToString(append([]byte(id), h.Sum(nil)...))
}
func (s *Service) start(r Request) (string, *Failure) {
	if r.Cursor == "" {
		return uuid.Nil.String(), nil
	}
	raw, err := base64.RawURLEncoding.DecodeString(r.Cursor)
	if err != nil || len(raw) != 68 || !hmac.Equal([]byte(s.sign(r, string(raw[:36]))), []byte(r.Cursor)) {
		return "", Problem("INVALID_CURSOR", 422)
	}
	return string(raw[:36]), nil
}
func (s *Service) page(r Request, items []json.RawMessage) (Result, error) {
	more := len(items) > int(r.Limit)
	out := NewResult(r, items, 1)
	out.Meta.More = &more
	if more {
		var last struct{ ID, RevisionID, StepID string }
		if err := json.Unmarshal(items[r.Limit-1], &last); err != nil {
			return Result{}, err
		}
		switch r.Operation {
		case "listRevisions":
			last.ID = last.RevisionID
		case "listPendingApprovals":
			last.ID = last.StepID
		}
		cursor := s.sign(r, last.ID)
		out.Meta.Next = &cursor
		out.Data = items[:r.Limit]
	}
	return out, nil
}
func (s *Service) organizations(r Request) (Result, *Failure) {
	after, bad := s.start(r)
	if bad != nil {
		return Result{}, bad
	}
	items := []json.RawMessage{}
	for _, org := range r.User.Grants {
		if org.Active && org.ID > after {
			item, err := json.Marshal(map[string]any{"id": org.ID, "name": org.Name, "slug": org.Slug, "version": org.Version})
			if err != nil {
				return Result{}, classify(err)
			}
			items = append(items, item)
		}
	}
	res, err := s.page(r, items)
	if err != nil {
		return Result{}, classify(err)
	}
	return res, nil
}
func (s *Service) read(ctx context.Context, t *db.TenantTx, r Request) (Result, error) {
	x := t.Queries()
	if r.Operation == "getSettings" {
		raw, err := x.Settings(ctx, t.ID())
		if err != nil {
			return Result{}, err
		}
		var settings struct{ Version int64 }
		if err = json.Unmarshal(raw, &settings); err != nil {
			return Result{}, err
		}
		return NewResult(r, json.RawMessage(raw), settings.Version), nil
	}
	after, bad := s.start(r)
	if bad != nil {
		return Result{}, bad
	}
	if _, ok := Master(r.Operation); ok {
		v, _, e := r.master(ctx, t, after, s)
		if e != nil {
			return Result{}, e
		}
		if r.Operation == "getExport" {
			var data struct{ Status string }
			if e = json.Unmarshal(v.Data, &data); e != nil {
				return Result{}, e
			}
			if data.Status == "READY" {
				if e = logEvent(ctx, t, r, "downloadExport", v.ID, v.Version, "Authorized catalog CSV download"); e != nil {
					return Result{}, e
				}
			}
		}
		if v.Rows != nil {
			return s.page(r, v.Rows)
		}
		return NewResult(r, v.Data, v.Version), nil
	}
	params := q.ListWarehouseParams{AfterID: after, PageSize: r.Limit + 1}
	var rows [][]byte
	var err error
	switch r.Operation {
	case "listWarehouses":
		rows, err = x.ListWarehouse(ctx, params)
	case "listMembers":
		rows, err = x.ListMember(ctx, q.ListMemberParams(params))
	case "listPolicies":
		rows, err = x.ListPolicy(ctx, q.ListPolicyParams(params))
	case "listAudit":
		rows, err = x.ListAudit(ctx, q.ListAuditParams{
			AfterID: after, PageSize: r.Limit + 1,
			ActionFilter: r.Filters.Get("action"), Search: r.Filters.Get("q"),
		})
	default:
		return Result{}, Problem("NOT_FOUND", 404)
	}
	if err != nil {
		return Result{}, err
	}
	items := make([]json.RawMessage, len(rows))
	for i, row := range rows {
		items[i] = row
	}
	return s.page(r, items)
}
