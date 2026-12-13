package supplier

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"strings"
	"testing"

	"github.com/google/uuid"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestAT16TenantComparison(t *testing.T) {
	dsn := os.Getenv("INTEGRATION_URL")
	if dsn == "" {
		t.Skip("requires seeded integration database")
	}
	ctx := context.Background()
	store, err := db.Open(ctx, dsn)
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	const org = "11111111-1111-4111-8111-111111111111"
	const warehouse = "11111111-0000-4000-8000-000000000001"
	manager := db.Identity{ID: "10000000-0000-4000-8000-000000000002", Grants: []db.Grant{{ID: org, Active: true}}}
	rollback := errors.New("discard synthetic fixtures")
	err = store.InTenant(ctx, manager, org, "offer.write", true, func(tx *db.TenantTx) error {
		code := "SYN-" + uuid.NewString()
		sku, revision := uuid.NewString(), uuid.NewString()
		x := tx.Queries()
		if _, e := x.AddManufacturer(ctx, q.AddManufacturerParams{TenantID: org, Code: code, CanonicalName: code, Aliases: []string{}, CreatedBy: manager.ID}); e != nil {
			return e
		}
		if e := x.NewFamily(ctx, q.NewFamilyParams{TenantID: org, Code: code}); e != nil {
			return e
		}
		if e := x.NewSKU(ctx, q.NewSKUParams{TenantID: org, ID: sku, SkuCode: code, Family: code,
			CurrentRevisionID: revision, Status: "ACTIVE", CreatedBy: manager.ID}); e != nil {
			return e
		}
		if e := x.AddRevision(ctx, q.AddRevisionParams{
			TenantID: org, ID: revision, SkuID: sku, RevisionNo: 1, Brand: code, Manufacturer: code,
			OrderUnit: "BOX", BaseUnit: "TABLET", BaseUnitsPerOrderPack: 100, Active: true,
			IdentitySignature: strings.Repeat("a", 64), Provenance: "synthetic", CreatedBy: manager.ID, Snapshot: []byte("{}"),
		}); e != nil {
			return e
		}

		run := func(op string, body any) command.Result {
			t.Helper()
			raw, e := json.Marshal(body)
			if e != nil {
				t.Fatal(e)
			}
			result, e := Run(ctx, tx, command.Request{Operation: op, Actor: manager.ID, Body: raw})
			if e != nil {
				t.Fatal(op, e)
			}
			return result
		}
		supplier := run("createSupplier", map[string]any{
			"code": code, "name": "Synthetic", "status": "ACTIVE", "leadDays": 0, "warehouseIds": []string{warehouse},
		})
		offer := run("createOffer", map[string]any{
			"supplierId": supplier.ID, "supplierSkuCode": code, "skuId": sku, "skuRevisionId": revision,
			"orderUnit": "BOX", "baseUnitsPerOrderPack": 100, "priceVnd": "95000", "taxBps": 500, "moq": 2,
			"availablePacks": 20, "validFrom": "2020-01-01", "validTo": "2099-12-31", "leadDays": 0, "source": "synthetic", "shippingVnd": "0",
		})
		compare := func() Comparison {
			t.Helper()
			result := run("compareOffers", CompareInput{SKUID: sku, WarehouseID: warehouse, QtyPacks: 20})
			var out Comparison
			if e := json.Unmarshal(result.Data, &out); e != nil {
				t.Fatal(e)
			}
			return out
		}
		before := compare()
		if !before.Feasible || len(before.Allocations) != 1 || before.Allocations[0].OfferID != offer.ID ||
			before.Allocations[0].Total == nil || *before.Allocations[0].Total != 1995000 {
			t.Fatalf("before archive %+v", before)
		}
		if e := x.ArchiveSKU(ctx, sku); e != nil {
			return e
		}
		after := compare()
		if after.Feasible || len(after.Offers) != 1 || after.Offers[0].Reason != "STALE_SKU" {
			t.Fatalf("after archive %+v", after)
		}
		return rollback
	}, func(*db.TenantTx) error { return db.ErrDenied })
	if !errors.Is(err, rollback) {
		t.Fatal(err)
	}
}
