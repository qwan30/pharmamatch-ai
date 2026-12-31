package db

import (
	"context"
	"encoding/json"
	"errors"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"log/slog"
	"pharmamatch/core/internal/platform/db/queries"
	"slices"
	"sync/atomic"
)

var failedAudits atomic.Uint64

func AuditFailures() uint64 { return failedAudits.Load() }

func (t *TenantTx) RecordAudit(ctx context.Context, event queries.RecordParams) error {
	err := t.Queries().Record(ctx, event)
	if err != nil {
		failedAudits.Add(1)
	}
	return err
}

func (t *TenantTx) RecordSystemAudit(ctx context.Context, event queries.RecordSystemAuditParams) error {
	err := t.Queries().RecordSystemAudit(ctx, event)
	if err != nil {
		failedAudits.Add(1)
	}
	return err
}

type Store struct{ pool *pgxpool.Pool }

func Open(ctx context.Context, dsn string) (*Store, error) {
	pool, err := pgxpool.New(ctx, dsn)
	if err != nil {
		return nil, err
	}
	return &Store{pool}, nil
}
func (s *Store) Close() { s.pool.Close() }
func (s *Store) Ready(ctx context.Context) bool {
	var ok bool
	err := s.pool.QueryRow(ctx, "SELECT current_user='pharmamatch_login' AND NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit AND to_regclass('public.warehouses') IS NOT NULL FROM pg_roles WHERE rolname=current_user").Scan(&ok)
	return err == nil && ok
}

type Grant struct {
	Slug        string   `json:"slug"`
	Version     int64    `json:"version"`
	ID          string   `json:"id"`
	Name        string   `json:"name"`
	Active      bool     `json:"active"`
	Roles       []string `json:"roles"`
	Permissions []string `json:"permissions"`
}

func Permissions(roles []string) []string {
	if slices.Contains(roles, "SupplierPortal") {
		return []string{"portal.submit"}
	}
	result := []string{}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Auditor", "Approver", "Reviewer", "Catalog", "Finance", "Warehouse"}, role) {
			result = append(result, "catalog.read", "copilot.read")
			break
		}
	}
	admin := slices.Contains(roles, "Admin")
	if admin {
		result = append(result, "org.manage", "member.manage", "evaluation.manage")
	}
	if admin || slices.Contains(roles, "Auditor") {
		result = append(result, "audit.read", "report.ai.read")
	}
	if admin || slices.Contains(roles, "Auditor") || slices.Contains(roles, "Buyer") || slices.Contains(roles, "Finance") {
		result = append(result, "report.procurement.read")
	}
	if admin || slices.Contains(roles, "Catalog") {
		result = append(result, "catalog.write", "alias.approve")
	}
	if admin || slices.Contains(roles, "Buyer") {
		result = append(result, "supplier.write", "offer.write")
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Reviewer", "Finance", "Warehouse"}, role) {
			result = append(result, "document.upload", "document.read")
			break
		}
	}
	if !slices.Contains(result, "document.read") && slices.Contains(roles, "Auditor") {
		result = append(result, "document.read")
	}
	if admin || slices.Contains(roles, "Auditor") {
		result = append(result, "job.inspect")
	}
	if admin {
		result = append(result, "job.retry")
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Reviewer", "Catalog", "Finance", "Auditor"}, role) {
			result = append(result, "review.read")
			break
		}
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Reviewer", "Catalog"}, role) {
			result = append(result, "review.decide")
			break
		}
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Reviewer"}, role) {
			result = append(result, "review.apply")
			break
		}
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Approver", "Finance", "Auditor", "Warehouse", "Reviewer"}, role) {
			result = append(result, "procurement.read")
			break
		}
	}
	if admin || slices.Contains(roles, "Buyer") {
		result = append(result, "procurement.write", "po.dispatch")
	}
	if admin || slices.Contains(roles, "Approver") {
		result = append(result, "po.approve")
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Warehouse", "Finance", "Auditor", "Approver"}, role) {
			result = append(result, "receiving.read", "inventory.read")
			break
		}
	}
	if admin || slices.Contains(roles, "Warehouse") {
		result = append(result, "receiving.write", "inventory.write")
	}
	if admin || slices.Contains(roles, "Approver") {
		result = append(result, "inventory.approve")
	}
	for _, role := range roles {
		if slices.Contains([]string{"Admin", "Buyer", "Finance", "Auditor", "Approver"}, role) {
			result = append(result, "invoice.read")
			break
		}
	}
	if admin || slices.Contains(roles, "Finance") {
		result = append(result, "invoice.write", "invoice.approve")
	}
	return result
}

type Identity struct {
	ID, Name, Issuer string
	Grants           []Grant
}

func (s *Store) Identity(ctx context.Context, iss, subject string) (Identity, error) {
	user := Identity{Issuer: iss}
	var data []byte
	err := s.pool.QueryRow(ctx, "SELECT uid::text,display_name,grants FROM pm_identity($1,$2)", iss, subject).Scan(&user.ID, &user.Name, &data)
	if err != nil {
		return user, err
	}
	if err = json.Unmarshal(data, &user.Grants); err != nil {
		return user, err
	}
	for i, g := range user.Grants {
		user.Grants[i].Permissions = Permissions(g.Roles)
	}
	return user, nil
}
func (u Identity) Membership(id string) (Grant, bool) {
	for _, g := range u.Grants {
		if g.ID == id {
			return g, true
		}
	}
	return Grant{}, false
}

type TenantTx struct {
	raw    pgx.Tx
	q      *queries.Queries
	tenant string
}

func (t *TenantTx) Queries() *queries.Queries { return t.q }
func (t *TenantTx) ID() string                { return t.tenant }
func (t *TenantTx) Invitee(ctx context.Context, issuer, email string) (string, string, error) {
	var id, name string
	err := t.raw.QueryRow(ctx, "SELECT uid::text,display_name FROM pm_invitee($1,$2)", issuer, email).Scan(&id, &name)
	return id, name, err
}

var ErrDenied = errors.New("access denied")

type Operation func(*TenantTx) error

func (s *Store) InTenant(ctx context.Context, user Identity, id string, permission string, mutation bool, allowed, denied Operation) error {
	grant, exists := user.Membership(id)
	if !exists {
		return ErrDenied
	}
	return s.scoped(ctx, id, func(t *TenantTx) error {
		if mutation {
			if _, e := t.q.OrgLock(ctx, id); e != nil {
				return e
			}
		}
		member, e := t.q.CheckMember(ctx, user.ID)
		if e != nil {
			return e
		}
		if permission == "internal.member" && !slices.Contains(member.Roles, "SupplierPortal") {
			permission = ""
		}
		if !grant.Active || member.Status != "ACTIVE" || permission != "" && !slices.Contains(Permissions(member.Roles), permission) {
			return denied(t)
		}
		return allowed(t)
	})
}

func (s *Store) Provision(ctx context.Context, user Identity, id string, fn Operation) error {
	for _, g := range user.Grants {
		if g.Active && slices.Contains(g.Permissions, "org.manage") {
			return s.scoped(ctx, id, fn)
		}
	}
	return ErrDenied
}

func (s *Store) DueTenants(ctx context.Context) ([]string, error) {
	return s.systemTenantIDs(ctx, "SELECT tenant_id::text FROM pm_due_tenants()")
}

func (s *Store) CatalogProjectionTenants(ctx context.Context) ([]string, error) {
	return s.systemTenantIDs(ctx, "SELECT tenant_id::text FROM pm_catalog_projection_tenants()")
}

func (s *Store) systemTenantIDs(ctx context.Context, sql string) ([]string, error) {
	rows, err := s.pool.Query(ctx, sql)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []string{}
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			return nil, err
		}
		out = append(out, id)
	}
	return out, rows.Err()
}

func (s *Store) JobTenant(ctx context.Context, jobID string) (string, error) {
	var id string
	err := s.pool.QueryRow(ctx, "SELECT pm_job_tenant($1::uuid)::text", jobID).Scan(&id)
	if err != nil {
		return "", err
	}
	if id == "" {
		return "", pgx.ErrNoRows
	}
	return id, nil
}

func (s *Store) DocumentTenant(ctx context.Context, docID string) (string, error) {
	var id string
	err := s.pool.QueryRow(ctx, "SELECT pm_document_tenant($1::uuid)::text", docID).Scan(&id)
	if err != nil {
		return "", err
	}
	if id == "" {
		return "", pgx.ErrNoRows
	}
	return id, nil
}

func (s *Store) InSystemTenant(ctx context.Context, tenantID string, fn Operation) error {
	return s.scoped(ctx, tenantID, fn)
}

func (s *Store) scoped(ctx context.Context, id string, fn Operation) error {
	tx, e := s.pool.Begin(ctx)
	if e != nil {
		return e
	}
	defer func() {
		if err := tx.Rollback(context.Background()); err != nil && !errors.Is(err, pgx.ErrTxClosed) {
			slog.Error("transaction rollback failed")
		}
	}()
	if _, e = tx.Exec(ctx, "SET LOCAL ROLE pharmamatch_app"); e != nil {
		return e
	}
	if _, e = tx.Exec(ctx, "SELECT set_config('app.current_tenant_id',$1,true)", id); e != nil {
		return e
	}
	if e = fn(&TenantTx{tx, queries.New(tx), id}); e != nil {
		return e
	}
	return tx.Commit(ctx)
}
