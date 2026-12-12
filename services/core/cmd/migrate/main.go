package main

import (
	"context"
	"database/sql"
	"fmt"
	_ "github.com/jackc/pgx/v5/stdlib"
	"github.com/pressly/goose/v3"
	"log"
	"os"
)

func main() {
	if err := run(); err != nil {
		log.Fatal(err)
	}
}
func run() error {
	dsn := os.Getenv("MIGRATION_URL")
	pass := os.Getenv("PM_APP_PASSWORD")
	if dsn == "" || len(pass) < 32 {
		return fmt.Errorf("migration settings missing")
	}
	conn, e := sql.Open("pgx", dsn)
	if e != nil {
		return e
	}
	defer func() {
		if err := conn.Close(); err != nil {
			log.Print("database close failed")
		}
	}()
	ctx := context.Background()
	_, e = conn.ExecContext(ctx, `DO $$ BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='pharmamatch_app') THEN CREATE ROLE pharmamatch_app NOLOGIN NOINHERIT NOBYPASSRLS; END IF;
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='pharmamatch_login') THEN CREATE ROLE pharmamatch_login LOGIN NOINHERIT NOBYPASSRLS; END IF;
 IF EXISTS (SELECT FROM pg_roles WHERE rolname IN ('pharmamatch_login','pharmamatch_app') AND (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolinherit)) THEN RAISE EXCEPTION 'unsafe database role'; END IF;
 GRANT pharmamatch_app TO pharmamatch_login;
 END $$`)
	if e != nil {
		return e
	}
	var change string
	if e = conn.QueryRowContext(ctx, "SELECT format('ALTER ROLE pharmamatch_login PASSWORD %L', $1::text)", pass).Scan(&change); e != nil {
		return e
	}
	if _, e = conn.ExecContext(ctx, change); e != nil {
		return fmt.Errorf("database role setup failed")
	}
	if e = goose.SetDialect("postgres"); e != nil {
		return e
	}
	dir := "../../db/migrations"
	if len(os.Args) == 2 && os.Args[1] == "recovery" {
		var name string
		if e = conn.QueryRowContext(ctx, "select current_database()").Scan(&name); e != nil || name != "wp01_disposable" {
			return fmt.Errorf("recovery requires isolated empty test database")
		}
		if e = goose.Up(conn, dir); e != nil {
			return e
		}
		if e = goose.Down(conn, dir); e != nil {
			return e
		}
	}
	return goose.Up(conn, dir)
}
