package db

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"slices"
	"testing"

	"github.com/jackc/pgx/v5/pgconn"
)

func TestCatalogPermissions(t *testing.T) {
	for _, role := range []string{"Operator", "unknown", ""} {
		if len(Permissions([]string{role})) > 0 {
			t.Fatalf("unexpected grants to %q", role)
		}
	}
	if !slices.Contains(Permissions([]string{"Operator", "Catalog"}), "alias.approve") {
		t.Fatal("lost business role")
	}
}

func TestCatalogEvidence(t *testing.T) {
	id := os.Getenv("PM_EVIDENCE_SKU")
	if id == "" {
		t.Skip("requires live WP02 API fixtures")
	}
	ctx := context.Background()
	s, err := Open(ctx, os.Getenv("INTEGRATION_URL"))
	if err != nil {
		t.Fatal(err)
	}
	defer s.Close()
	const org = "11111111-1111-4111-8111-111111111111"
	actor := Identity{ID: "10000000-0000-4000-8000-000000000003", Grants: []Grant{{ID: org, Active: true}}}
	err = s.InTenant(ctx, actor, org, "audit.read", false, func(tx *TenantTx) error {
		var data json.RawMessage
		const sql = `SELECT jsonb_build_object(
     'id',id,'status',status,'version',version,
     'revisions',(SELECT count(*) FROM sku_revisions WHERE sku_id=p.id),
     'components',(SELECT count(*) FROM sku_components WHERE revision_id=p.current_revision_id),
     'levels',(SELECT count(*) FROM sku_pack_levels WHERE revision_id=p.current_revision_id),
     'revisionEvents',(SELECT count(*) FROM catalog_events WHERE sku_id=p.id AND name='catalog.sku.revised.v1'),
     'aliasEvents',(SELECT count(*) FROM catalog_events WHERE sku_id=p.id AND name='catalog.alias.changed.v1'),
     'duplicateVerified',(SELECT count(*) FROM (SELECT 1 FROM product_identifiers WHERE verified AND revoked_at IS NULL GROUP BY tenant_id,kind,value HAVING count(*)>1) d),
     'missingEvents',(SELECT count(*) FROM sku_revisions r WHERE NOT EXISTS(SELECT 1 FROM catalog_events a WHERE a.revision_id=r.id AND a.name='catalog.sku.revised.v1')),
     'restrictedTables',(SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
     'changes',(SELECT count(*) FROM audit_events WHERE entity_id=p.id AND action IN ('createSku','editSku','archiveSku')),
     'changedOffers',(SELECT count(*) FROM supplier_offers o WHERE o.sku_id=p.id AND o.version>1),
     'offerRevisions',(SELECT count(*) FROM offer_revisions WHERE sku_id=p.id),
     'downloadAudited',EXISTS(SELECT FROM audit_events WHERE entity_id=$2 AND action='downloadExport'),
     'trigram',EXISTS(SELECT 1 FROM pg_extension WHERE extname='pg_trgm')
    )::jsonb AS evidence FROM product_skus p WHERE id=$1;`
		if e := tx.raw.QueryRow(ctx, sql, id, os.Getenv("PM_EVIDENCE_EXPORT")).Scan(&data); e != nil {
			return e
		}
		var result struct {
			ID, Status                                         string
			Revisions, Levels, Components, Changes             int
			RevisionEvents, AliasEvents, Version               int
			DuplicateVerified, MissingEvents, RestrictedTables int
			ChangedOffers, OfferRevisions                      int
			Trigram, DownloadAudited                           bool
		}
		if e := json.Unmarshal(data, &result); e != nil {
			return e
		}
		if result.ID != id || result.Status != "ARCHIVED" || result.Version != 3 ||
			result.Revisions != 2 || result.Levels != 2 || result.Components != 2 ||
			result.Changes != 3 || result.RevisionEvents != 3 || result.AliasEvents != 3 ||
			result.DuplicateVerified != 0 || result.MissingEvents != 0 ||
			result.RestrictedTables != 24 || !result.Trigram || !result.DownloadAudited ||
			result.ChangedOffers < 1 || result.OfferRevisions < 3 {
			t.Errorf("catalog invariants: %s", data)
		}
		for _, file := range []string{"at02-sku-revision-collision.log", "db-invariants.json"} {
			if e := os.WriteFile("../../../../../artifacts/wp02/"+file, data, 0600); e != nil {
				return e
			}
		}
		for index, statement := range []string{
			"UPDATE sku_revisions SET brand='forbidden' WHERE sku_id=$1",
			"DELETE FROM offer_revisions WHERE sku_id=$1",
			"INSERT INTO sku_pack_levels(tenant_id,revision_id,ordinal,level,count,child,base_units_per_order_pack) SELECT tenant_id,current_revision_id,3,'TABLET',1,'BOX',100 FROM product_skus WHERE id=$1",
			"INSERT INTO sku_pack_levels(tenant_id,revision_id,ordinal,level,count,child,base_units_per_order_pack) SELECT tenant_id,current_revision_id,3,'TABLET',0,'BOX',100 FROM product_skus WHERE id=$1",
		} {
			probe, e := tx.raw.Begin(ctx)
			if e != nil {
				return e
			}
			_, e = probe.Exec(ctx, statement, id)
			var problem *pgconn.PgError
			if !errors.As(e, &problem) || problem.Code != []string{"42501", "42501", "23514", "23514"}[index] {
				t.Errorf("expected a database guard for probe %d, got %v", index, e)
			}
			if e = probe.Rollback(ctx); e != nil {
				return e
			}
		}
		return nil
	}, func(*TenantTx) error { return ErrDenied })
	if err != nil {
		t.Fatal(err)
	}
}
