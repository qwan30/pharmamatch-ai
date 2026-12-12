package db

import (
	"context"
	"errors"
	"os"
	"testing"

	"github.com/google/uuid"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestAllWritesRollBack(t *testing.T) {
	dsn := os.Getenv("INTEGRATION_URL")
	if dsn == "" {
		t.Skip("requires make test-integration")
	}
	ctx := context.Background()
	store, err := Open(ctx, dsn)
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	const org = "11111111-1111-4111-8111-111111111111"
	const wh = "11111111-0000-4000-8000-000000000001"
	user := Identity{ID: "10000000-0000-4000-8000-000000000002", Grants: []Grant{{ID: org, Active: true}}}
	denied := func(*TenantTx) error { return ErrDenied }
	key := uuid.NewString()
	failed := errors.New("deliberate failure after three successful writes")
	var original int64
	err = store.InTenant(ctx, user, org, "org.manage", true, func(tx *TenantTx) error {
		queries := tx.Queries()
		before, e := queries.WarehouseVersion(ctx, wh)
		if e != nil {
			return e
		}
		original = before
		if _, e = queries.EditWarehouse(ctx, q.EditWarehouseParams{ID: wh, Name: "rollback", Code: "TEMP", Location: "test", Version: before, Active: true}); e != nil {
			return e
		}
		if e = queries.Remember(ctx, q.RememberParams{TenantID: org, ActorID: user.ID, Route: "rollback", Key: key, RequestHash: []byte(key), Response: []byte("{}"), Status: 200}); e != nil {
			return e
		}
		if e = queries.Record(ctx, q.RecordParams{TenantID: org, ActorID: user.ID, Action: "editWarehouse", Entity: "warehouse", EntityID: wh, Version: before + 1, Reason: "probe", Diff: []byte("{}"), RequestID: key, TraceID: key}); e != nil {
			return e
		}
		return failed
	}, denied)
	if !errors.Is(err, failed) {
		t.Fatal("did not reach rollback point", err)
	}
	err = store.InTenant(ctx, user, org, "org.manage", false, func(tx *TenantTx) error {
		var version int64
		var audit, replay bool
		if e := tx.raw.QueryRow(ctx, "SELECT version, EXISTS(SELECT FROM audit_events WHERE request_id=$1), EXISTS(SELECT FROM idempotency_keys WHERE key=$1) FROM warehouses WHERE id=$2", key, wh).Scan(&version, &audit, &replay); e != nil {
			return e
		}
		if original != version || audit || replay {
			return errors.New("business, audit or idempotency write persisted after rollback")
		}
		return nil
	}, denied)
	if err != nil {
		t.Fatal(err)
	}
}
