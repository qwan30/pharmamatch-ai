package catalog

import (
	"context"
	"encoding/json"
	"errors"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"slices"
)

func checkImport(ctx context.Context, t *db.TenantTx, s SKU) (string, error) {
	if issue := normalize(&s); issue != "" {
		return issue, nil
	}
	old, e := t.Queries().SKUByCode(ctx, s.SKUCode)
	if e == nil {
		if issue, err := references(ctx, t, s, old.ID); issue != "" || err != nil {
			return issue, err
		}
		var current SKU
		if err := json.Unmarshal(old.Snapshot, &current); err != nil {
			return "", err
		}
		if !slices.Equal(s.Identifiers, current.Identifiers) {
			return "IDENTITY_CONFLICT", nil
		}
		if old.Status == "ACTIVE" && s.Status == "ACTIVE" && s.IdentitySignature != "" && old.IdentitySignature == s.IdentitySignature {
			return "UNCHANGED", nil
		}
		return "IDENTITY_CONFLICT", nil
	}
	if !errors.Is(e, pgx.ErrNoRows) {
		return "", e
	}
	return references(ctx, t, s, uuid.Nil.String())
}

func references(ctx context.Context, t *db.TenantTx, s SKU, except string) (string, error) {
	codes := make([]string, len(s.Components))
	for i, c := range s.Components {
		codes[i] = c.IngredientCode
	}
	tax, e := t.Queries().CheckTaxonomy(ctx, q.CheckTaxonomyParams{Manufacturer: s.ManufacturerCode, Codes: codes})
	if e != nil {
		return "", e
	}
	if !tax.Known && s.ManufacturerCode != "" && s.ManufacturerCode != "UNKNOWN" {
		return "UNKNOWN_MANUFACTURER", nil
	}
	if tax.Ingredients != int64(len(codes)) {
		return "UNKNOWN_INGREDIENT", nil
	}
	b, e := json.Marshal(s.Identifiers)
	if e != nil {
		return "", e
	}
	taken, e := t.Queries().IdentifierTaken(ctx, q.IdentifierTakenParams{Items: b, ExceptID: except})
	if taken {
		return "IDENTIFIER_CONFLICT", nil
	}
	return "", e
}
func invalidate(ctx context.Context, t *db.TenantTx, id string) error {
	x := t.Queries()
	ids, e := x.InvalidateAliases(ctx, id)
	if e != nil {
		return e
	}
	for _, alias := range ids {
		if e = x.AliasEvent(ctx, alias); e != nil {
			return e
		}
	}
	return x.InvalidateMappings(ctx, id)
}

func saveSKU(ctx context.Context, t *db.TenantTx, r command.Request, s SKU) (command.Result, error) {
	var empty command.Result
	if issue := normalize(&s); issue != "" {
		return empty, command.Problem(issue, 422)
	}
	x := t.Queries()
	s.ID = uuid.NewString()
	s.Version = 1
	s.Revision = 1
	revision, e := uuid.NewV7()
	if e != nil {
		return empty, e
	}
	s.RevisionID = revision.String()
	changed := false
	if r.ID != "" {
		old, e := x.SKUState(ctx, r.ID)
		if e != nil {
			return empty, e
		}
		if old.Version != r.Version {
			return empty, command.Stale(old.Version)
		}
		if old.Status == "ARCHIVED" || old.SkuCode != s.SKUCode {
			return empty, command.Problem("SKU_CONFLICT", 409)
		}
		s.ID = r.ID
		s.Version = old.Version + 1
		s.Revision = old.RevisionNo + 1
		changed = old.IdentitySignature != s.IdentitySignature
	}
	issue, e := references(ctx, t, s, s.ID)
	if e != nil {
		return empty, e
	}
	if issue == "IDENTIFIER_CONFLICT" {
		return empty, command.Problem(issue, 409)
	}
	if issue != "" {
		return empty, command.Problem(issue, 422)
	}
	if e = x.NewFamily(ctx, q.NewFamilyParams{TenantID: t.ID(), Code: s.FamilyCode}); e != nil {
		return empty, e
	}
	if r.ID == "" {
		e = x.NewSKU(ctx, q.NewSKUParams{TenantID: t.ID(), ID: s.ID, SkuCode: s.SKUCode, CurrentRevisionID: s.RevisionID, Status: s.Status, CreatedBy: r.Actor, Family: s.FamilyCode})
	} else {
		e = x.UpdateSKU(ctx, q.UpdateSKUParams{ID: s.ID, CurrentRevisionID: s.RevisionID, Status: s.Status, Family: s.FamilyCode})
	}
	if e != nil {
		return empty, e
	}
	result, e := command.Item(s.ID, s.Version, s)
	if e != nil {
		return empty, e
	}
	if e = writeRevision(ctx, t, s, result.Data, r.Actor); e != nil {
		return empty, e
	}
	if changed {
		if e = invalidate(ctx, t, s.ID); e != nil {
			return empty, e
		}
	}
	return result, x.SKUEvent(ctx, s.ID)
}
func writeRevision(ctx context.Context, t *db.TenantTx, s SKU, snapshot []byte, actor string) error {
	x := t.Queries()
	e := x.AddRevision(ctx, q.AddRevisionParams{TenantID: t.ID(), ID: s.RevisionID, SkuID: s.ID, RevisionNo: s.Revision, Brand: s.Brand, GenericName: s.GenericName, DosageForm: s.DosageForm, Route: s.Route, ReleaseType: s.ReleaseType, Manufacturer: s.ManufacturerCode, BaseUnit: s.Pack.BaseUnit, OrderUnit: s.Pack.OrderUnit, BaseUnitsPerOrderPack: s.Pack.BaseUnitsPerOrderPack, IdentitySignature: s.IdentitySignature, Provenance: s.Provenance, Active: s.Status == "ACTIVE", CreatedBy: actor, Snapshot: snapshot})
	if e != nil {
		return e
	}
	components, e := json.Marshal(s.Components)
	if e != nil {
		return e
	}
	if e = x.AddComponents(ctx, q.AddComponentsParams{TenantID: t.ID(), RevisionID: s.RevisionID, Items: components}); e != nil {
		return e
	}
	for i, v := range s.Pack.Levels {
		if e = x.AddPackLevel(ctx, q.AddPackLevelParams{TenantID: t.ID(), RevisionID: s.RevisionID, Ordinal: int32(i + 1), Level: v.Unit, Count: v.Count, Child: v.Child, BaseUnitsPerOrderPack: s.Pack.BaseUnitsPerOrderPack}); e != nil {
			return e
		}
	}
	if e = x.RevokeIdentifiers(ctx, s.ID); e != nil {
		return e
	}
	ids, e := json.Marshal(s.Identifiers)
	if e != nil {
		return e
	}
	return x.AddIdentifiers(ctx, q.AddIdentifiersParams{TenantID: t.ID(), SkuID: s.ID, Items: ids, Source: s.Provenance})
}

func archive(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	var empty command.Result
	x := t.Queries()
	s, e := x.SKUState(ctx, r.ID)
	if e != nil {
		return empty, e
	}
	if r.Version != s.Version {
		return empty, command.Stale(s.Version)
	}
	if s.Status == "ARCHIVED" {
		return empty, command.Problem("ARCHIVED", 409)
	}
	if e = x.ArchiveSKU(ctx, r.ID); e != nil {
		return empty, e
	}
	if e = invalidate(ctx, t, r.ID); e != nil {
		return empty, e
	}
	if e = x.SKUEvent(ctx, r.ID); e != nil {
		return empty, e
	}
	return current(ctx, t, r.ID)
}
