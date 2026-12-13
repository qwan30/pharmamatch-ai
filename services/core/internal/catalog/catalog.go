package catalog

import (
	"context"
	"encoding/json"
	"github.com/google/uuid"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

func listSKUs(ctx context.Context, t *db.TenantTx, r command.Request) ([][]byte, error) {
	f := func(k string) string { return identity.Canonical(r.Filters.Get(k)) }
	return t.Queries().SKUs(ctx, q.SKUsParams{AfterID: r.After, PageSize: r.Limit + 1, Term: f("q"), BrandFilter: f("brand"), FormFilter: f("form"), StatusFilter: f("status"), Ingredient: f("ingredient"), Manufacturer: f("manufacturer"), PackFilter: f("pack"), Strength: f("strength"), Quality: f("quality")})
}
func current(ctx context.Context, t *db.TenantTx, id string) (command.Result, error) {
	row, e := t.Queries().SKUState(ctx, id)
	if e != nil {
		return command.Result{}, e
	}
	var s SKU
	if e = json.Unmarshal(row.Snapshot, &s); e != nil {
		return command.Result{}, e
	}
	s.Status = row.Status
	s.Version = row.Version
	if s.Status == "ARCHIVED" {
		s.Quality = append(s.Quality, "STALE_REFERENCE")
	}
	return command.Item(s.ID, s.Version, s)
}
func Run(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	var rows [][]byte
	var err error
	var empty command.Result
	x := t.Queries()
	page := q.IngredientListParams{AfterID: r.After, PageSize: r.Limit + 1}
	switch r.Operation {
	case "listSkus", "listSearch":
		rows, err = listSKUs(ctx, t, r)
	case "createSku", "editSku":
		var s SKU
		var fields map[string]json.RawMessage
		if json.Unmarshal(r.Body, &fields) != nil {
			return empty, command.Problem("INVALID", 422)
		}
		for key, v := range fields {
			switch key {
			case "skuCode", "brand", "genericName", "familyCode", "manufacturerCode", "dosageForm", "route", "releaseType", "provenance", "status", "components", "pack", "identifiers":
				if string(v) == "null" {
					return empty, command.Problem("INVALID", 422)
				}
			default:
				return empty, command.Problem("INVALID", 422)
			}
		}
		if e := command.Decode(r.Body, &s); e != nil {
			return empty, e
		}
		return saveSKU(ctx, t, r, s)
	case "getSku":
		return current(ctx, t, r.ID)
	case "listRevisions":
		if _, e := x.SKUState(ctx, r.ID); e != nil {
			return empty, e
		}
		rows, err = x.SKUHistory(ctx, q.SKUHistoryParams{SkuID: r.ID, AfterID: r.After, PageSize: r.Limit + 1})
	case "getRevision":
		raw, e := x.SKURevision(ctx, q.SKURevisionParams{SkuID: r.ID, RevisionNo: r.Revision})
		if e != nil {
			return empty, e
		}
		return command.Item(r.ID, r.Revision, json.RawMessage(raw))
	case "archiveSku":
		if command.Decode(r.Body, &struct{}{}) != nil {
			return empty, command.Problem("INVALID", 422)
		}
		return archive(ctx, t, r)
	case "listIngredients":
		rows, err = x.IngredientList(ctx, page)
	case "listManufacturers":
		rows, err = x.ManufacturerList(ctx, q.ManufacturerListParams(page))
	case "createIngredient", "createManufacturer":
		return taxon(ctx, t, r)
	case "listAliases":
		rows, err = x.Aliases(ctx, q.AliasesParams{AfterID: r.After, Sku: r.Filters.Get("skuId"), PageSize: r.Limit + 1})
	case "createAlias", "approveAlias", "revokeAlias":
		return alias(ctx, t, r)
	default:
		return bulk(ctx, t, r)
	}
	if err != nil {
		return empty, err
	}
	return command.List(rows)
}

func taxon(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	var input struct {
		Code, Name, Country string
		Aliases             []string
	}
	var empty command.Result
	if e := command.Decode(r.Body, &input); e != nil {
		return empty, e
	}
	input.Code = identity.Canonical(input.Code)
	if !identity.Code(input.Code) || !identity.Known(input.Name) || input.Country != "" && !identity.Text(input.Country) || len(input.Aliases) > 32 {
		return empty, command.Problem("INVALID_TAXON", 422)
	}
	for _, s := range input.Aliases {
		if !identity.Text(s) {
			return empty, command.Problem("INVALID_ALIAS", 422)
		}
	}
	if input.Aliases == nil {
		input.Aliases = []string{}
	}
	p := q.AddIngredientParams{TenantID: t.ID(), Code: input.Code, CanonicalName: input.Name, Aliases: input.Aliases, CreatedBy: r.Actor, CountryName: input.Country}
	var b []byte
	var e error
	if r.Operation == "createIngredient" {
		b, e = t.Queries().AddIngredient(ctx, p)
	} else {
		b, e = t.Queries().AddManufacturer(ctx, q.AddManufacturerParams(p))
	}
	if e != nil {
		return empty, e
	}
	var result struct{ ID string }
	if e = json.Unmarshal(b, &result); e != nil {
		return empty, e
	}
	return command.Item(result.ID, 1, json.RawMessage(b))
}
func alias(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	var a struct {
		SKUID                                           string `json:"skuId"`
		SupplierID                                      string `json:"supplierId"`
		RawAlias, Status, ProposedBy, IdentitySignature string
		Version                                         int64
	}
	var empty command.Result
	x := t.Queries()
	if r.ID == "" {
		var input struct{ SKUID, SupplierID, RawAlias string }
		if command.Decode(r.Body, &input) != nil {
			return empty, command.Problem("INVALID_ALIAS", 422)
		}
		a.SKUID, a.SupplierID, a.RawAlias = input.SKUID, input.SupplierID, input.RawAlias
		if uuid.Validate(a.SKUID) != nil || !identity.Known(a.RawAlias) {
			return empty, command.Problem("INVALID_ALIAS", 422)
		}
	} else {
		if command.Decode(r.Body, &struct{}{}) != nil {
			return empty, command.Problem("INVALID", 422)
		}
		b, e := x.Alias(ctx, r.ID)
		if e != nil {
			return empty, e
		}
		if e = json.Unmarshal(b, &a); e != nil {
			return empty, e
		}
		if a.Version != r.Version {
			return empty, command.Stale(a.Version)
		}
	}
	if r.Operation == "revokeAlias" {
		if a.Status == "REVOKED" {
			return empty, command.Problem("REVOKED", 409)
		}
		if e := x.ChangeAlias(ctx, q.ChangeAliasParams{ID: r.ID, State: "REVOKED", Actor: r.Actor}); e != nil {
			return empty, e
		}
	} else {
		s, e := x.SKUState(ctx, a.SKUID)
		if e != nil {
			return empty, e
		}
		if s.Status != "ACTIVE" {
			return empty, command.Problem("INACTIVE_SKU", 409)
		}
		if a.SupplierID != "" {
			if uuid.Validate(a.SupplierID) != nil {
				return empty, command.Problem("INVALID", 422)
			}
			ok, e := x.ActiveSupplierExists(ctx, a.SupplierID)
			if e != nil {
				return empty, e
			}
			if !ok {
				return empty, command.Problem("NOT_FOUND", 404)
			}
		}
		if r.Operation == "createAlias" {
			r.ID, e = x.ProposeAlias(ctx, q.ProposeAliasParams{TenantID: t.ID(), SkuID: s.ID, RawAlias: a.RawAlias, NormalizedAlias: identity.Canonical(a.RawAlias), IdentitySignature: s.IdentitySignature, ProposedBy: r.Actor, Supplier: a.SupplierID})
		} else {
			if a.ProposedBy == r.Actor {
				return empty, command.Problem("SELF_APPROVAL", 409)
			}
			if a.Status != "PROPOSED" || s.IdentitySignature != a.IdentitySignature {
				return empty, command.Problem("STALE_ALIAS", 409)
			}
			e = x.ChangeAlias(ctx, q.ChangeAliasParams{ID: r.ID, State: "VERIFIED", Actor: r.Actor})
		}
		if e != nil {
			return empty, e
		}
	}
	if e := x.AliasEvent(ctx, r.ID); e != nil {
		return empty, e
	}
	b, e := x.Alias(ctx, r.ID)
	if e != nil {
		return empty, e
	}
	return command.Item(r.ID, a.Version+1, json.RawMessage(b))
}
