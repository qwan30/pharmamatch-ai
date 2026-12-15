package main

import (
	"context"
	"fmt"
	"github.com/jackc/pgx/v5"
	"log"
	"os"
	"strings"
)

const north = "11111111-1111-4111-8111-111111111111"
const south = "22222222-2222-4222-8222-222222222222"

func main() {
	if err := seed(context.Background()); err != nil {
		log.Fatal(err)
	}
}
func seed(ctx context.Context) error {
	issuer := os.Getenv("PHARMAMATCH_OIDC_ISSUER")
	if issuer != "http://127.0.0.1:8180/realms/pharmamatch" || os.Getenv("MIGRATION_URL") == "" {
		return fmt.Errorf("local seed only")
	}
	conn, err := pgx.Connect(ctx, os.Getenv("MIGRATION_URL"))
	if err != nil {
		return err
	}
	defer func() {
		if err := conn.Close(ctx); err != nil {
			log.Print("database close failed")
		}
	}()
	tx, err := conn.Begin(ctx)
	if err != nil {
		return err
	}
	defer func() {
		if err := tx.Rollback(ctx); err != nil && err != pgx.ErrTxClosed {
			log.Print("seed rollback failed")
		}
	}()
	for i, name := range []string{"buyer", "manager", "admin", "south", "invite"} {
		uid := fmt.Sprintf("10000000-0000-4000-8000-%012d", i+1)
		_, err = tx.Exec(ctx, "INSERT INTO users(id,oidc_issuer,oidc_subject,email,name) VALUES($1,$2,$3,$4,$5) ON CONFLICT (id) DO NOTHING", uid, issuer, uid, name+"@example.invalid", strings.ToUpper(name[:1])+name[1:]+" Synthetic")
		if err != nil {
			return err
		}
	}
	for _, org := range []struct {
		id, slug, name, wh, location string
		admins                       []string
	}{
		{north, "hanoi", "Hanoi Pharmacy", "11111111-0000-4000-8000-000000000001", "Hanoi Central", []string{"admin", "manager"}},
		{south, "saigon", "Saigon Pharmacy", "22222222-0000-4000-8000-000000000002", "Saigon Central", []string{"south"}},
	} {
		if _, err = tx.Exec(ctx, "INSERT INTO organizations(id,tenant_id,slug,name) VALUES($1,$1,$2,$3) ON CONFLICT(id) DO NOTHING", org.id, org.slug, org.name); err != nil {
			return err
		}
		for _, name := range append(org.admins, "buyer") {
			role := "Admin"
			if name == "buyer" {
				role = "Buyer"
			}
			_, err = tx.Exec(ctx, `INSERT INTO memberships(tenant_id,user_id,display_name,status,roles)
    SELECT $1,id,name,'ACTIVE',ARRAY[$2]::text[] FROM users WHERE email=$3 AND oidc_issuer=$4 ON CONFLICT (tenant_id,user_id) DO NOTHING`, org.id, role, name+"@example.invalid", issuer)
			if err != nil {
				return err
			}
		}
		if _, err = tx.Exec(ctx, `WITH actor AS (SELECT user_id FROM memberships WHERE tenant_id=$1 AND 'Admin'=ANY(roles) ORDER BY user_id LIMIT 1),
    ingredients_seed AS (INSERT INTO ingredients(tenant_id,code,canonical_name,aliases,created_by)
      SELECT $1,code,name,aliases,user_id FROM actor CROSS JOIN (VALUES ('ING-A','Paracetamol (synthetic)', ARRAY['Paracetamol', 'Acetaminophen']),('ING-B','Caffeine (synthetic)', ARRAY['Caffeine'])) v(code,name,aliases)
      ON CONFLICT DO NOTHING)
    INSERT INTO manufacturers(tenant_id,code,canonical_name,created_by) SELECT $1,'SYN-MFR-01','Synthetic Labs',user_id FROM actor ON CONFLICT DO NOTHING`, org.id); err != nil {
			return err
		}
		if _, err = tx.Exec(ctx, "INSERT INTO warehouses(id,tenant_id,code,name,location) VALUES($1,$2,$3,$4,$4) ON CONFLICT(id) DO NOTHING", org.wh, org.id, strings.ToUpper(org.slug), org.location); err != nil {
			return err
		}
		if _, err = tx.Exec(ctx, `INSERT INTO approval_policies(id,tenant_id,name,threshold_vnd,approvers,active,enabled_at)
   VALUES($1,$1,'Independent approval',20000000,2,true,now()) ON CONFLICT DO NOTHING`, org.id); err != nil {
			return err
		}
	}
	if err = tx.Commit(ctx); err == nil {
		fmt.Println("Verified two synthetic tenant fixtures")
	}
	return err
}
