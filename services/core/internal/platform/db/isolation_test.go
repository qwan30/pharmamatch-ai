package db_test

import (
	"context"
	"errors"
	"os"
	"reflect"
	"testing"

	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

func TestReuse(t *testing.T) {
	url := os.Getenv("INTEGRATION_URL")
	if url == "" {
		t.Skip("requires make test-integration")
	}
	ctx := context.Background()
	config, err := pgxpool.ParseConfig(url)
	if err != nil {
		t.Fatal(err)
	}
	config.MaxConns = 1
	pool, err := pgxpool.NewWithConfig(ctx, config)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(pool.Close)
	const a = "11111111-1111-4111-8111-111111111111"
	const b = "22222222-2222-4222-8222-222222222222"
	var pid uint32
	for index, c := range []struct {
		tenant string
		ids    []string
	}{{"", nil}, {a, []string{"11111111-0000-4000-8000-000000000001"}}, {"", nil}, {b, []string{"22222222-0000-4000-8000-000000000002"}}, {"", nil}, {"", nil}} {
		tx, err := pool.Begin(ctx)
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { _ = tx.Rollback(ctx) })
		if _, err = tx.Exec(ctx, "SET LOCAL ROLE pharmamatch_app"); err != nil {
			t.Fatal(err)
		}
		if c.tenant != "" || index == 5 {
			if _, err = tx.Exec(ctx, "SELECT set_config('app.current_tenant_id',$1,true)", c.tenant); err != nil {
				t.Fatal(err)
			}
		}
		var restricted bool
		var current uint32
		err = tx.QueryRow(ctx, "SELECT pg_backend_pid(), NOT rolbypassrls AND NOT rolsuper AND NOT pg_has_role(relowner,'USAGE') FROM pg_roles,pg_class WHERE rolname=current_user AND pg_class.oid = 'warehouses'::regclass").Scan(&current, &restricted)
		if index == 0 {
			pid = current
		}
		if err != nil || current == 0 || current != pid || !restricted {
			t.Fatalf("wrong backend/role: %v %v", restricted, err)
		}
		rows, err := tx.Query(ctx, "SELECT id::text FROM warehouses ORDER BY id")
		if err != nil {
			t.Fatal(err)
		}
		var ids []string
		for rows.Next() {
			var id string
			if err := rows.Scan(&id); err != nil {
				t.Fatal(err)
			}
			ids = append(ids, id)
		}
		if rows.Err() != nil || !reflect.DeepEqual(ids, c.ids) {
			t.Fatalf("stage %d got %v, wanted %v %v", index, ids, c.ids, rows.Err())
		}
		t.Logf("step=%d pid=%d rows=%v", index, current, ids)
		if index == 3 {
			err = tx.Rollback(ctx)
		} else {
			err = tx.Commit(ctx)
		}
		if err != nil {
			t.Fatal(err)
		}
	}
	for _, stmt := range []string{
		"INSERT INTO warehouses(tenant_id,code,name,location) VALUES ('" + b + "','X','X','X')",
		"UPDATE warehouses SET tenant_id='" + b + "' WHERE tenant_id='" + a + "'",
		"UPDATE audit_events SET action='tampered'", "DELETE FROM audit_events", "TRUNCATE audit_events",
	} {
		tx, err := pool.Begin(ctx)
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { _ = tx.Rollback(ctx) })
		if _, err = tx.Exec(ctx, "SET LOCAL ROLE pharmamatch_app;SELECT set_config('app.current_tenant_id','"+a+"',true)"); err != nil {
			t.Fatal(err)
		}
		_, err = tx.Exec(ctx, stmt)
		var failure *pgconn.PgError
		if !errors.As(err, &failure) || failure.Code != "42501" {
			t.Fatal("expected insufficient privilege, got", err, stmt)
		}
		if err = tx.Rollback(ctx); err != nil {
			t.Fatal(err)
		}
	}
}
