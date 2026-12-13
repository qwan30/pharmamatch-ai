package supplier

import (
	"context"
	"encoding/json"
	"strings"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

var invalid = command.Problem("INVALID", 422)

func text(s string) bool {
	return s != "" && strings.TrimSpace(s) == s && utf8.RuneCountInString(s) <= 160 && !strings.ContainsRune(s, 0)
}

func validID(s string) bool {
	id, err := uuid.Parse(s)
	return err == nil && id != uuid.Nil && id.String() == s
}

func Run(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	var id string
	var err error
	switch r.Operation {
	case "createSupplier", "editSupplier":
		id, err = writeSupplier(ctx, t, r)
		r.Operation, r.ID = "getSupplier", id
	case "createMapping", "verifyMapping":
		id, err = writeMapping(ctx, t, r)
		r.Operation, r.MappingID = "getMapping", id
	case "createOffer", "editOffer":
		id, err = writeOffer(ctx, t, r)
		r.Operation, r.ID = "getOffer", id
	case "compareOffers":
		return compareOffers(ctx, t, r.Body)
	case "getSupplier", "getOffer", "listSuppliers", "listMappings", "listOffers":
	default:
		return command.Result{}, command.Problem("NOT_FOUND", 404)
	}
	if err != nil {
		return command.Result{}, err
	}
	return read(ctx, t, r)
}

func read(ctx context.Context, t *db.TenantTx, r command.Request) (command.Result, error) {
	x := t.Queries()
	var rows [][]byte
	var err error
	after, limit := r.After, r.Limit+1
	list := strings.HasPrefix(r.Operation, "list")
	if !list || after == "" {
		after = uuid.Nil.String()
	}
	if !list {
		limit = 1
	}
	switch r.Operation {
	case "getSupplier", "listSuppliers":
		rows, err = x.SupplierPage(ctx, q.SupplierPageParams{AfterID: after, ItemID: r.ID, PageSize: limit})
	case "getMapping", "listMappings":
		if list {
			if _, err = x.SupplierState(ctx, r.ID); err != nil {
				return command.Result{}, err
			}
		}
		rows, err = x.MappingPage(ctx, q.MappingPageParams{AfterID: after, ItemID: r.MappingID, PageSize: limit, SupplierID: r.ID})
	case "getOffer", "listOffers":
		sku, supplier := r.Filters.Get("skuId"), r.Filters.Get("supplierId")
		if (sku != "" && !validID(sku)) || (supplier != "" && !validID(supplier)) {
			return command.Result{}, invalid
		}
		rows, err = x.OfferPage(ctx, q.OfferPageParams{AfterID: after, ItemID: r.ID, PageSize: limit, SkuID: sku, SupplierID: supplier})
	}
	if err != nil {
		return command.Result{}, err
	}
	if list {
		return command.List(rows)
	}
	if len(rows) == 0 {
		return command.Result{}, pgx.ErrNoRows
	}
	var meta struct {
		ID      string
		Version int64
	}
	if err = json.Unmarshal(rows[0], &meta); err != nil {
		return command.Result{}, err
	}
	return command.Item(meta.ID, meta.Version, json.RawMessage(rows[0]))
}

type supplierInput struct {
	Code, Name, Status, Contact, ExternalRef, Notes string
	LeadDays                                        *int32
	WarehouseIDs                                    []string
}

func writeSupplier(ctx context.Context, t *db.TenantTx, r command.Request) (string, error) {
	var v supplierInput
	if command.Decode(r.Body, &v) != nil || !text(v.Code) || !text(v.Name) ||
		(v.Status != "ACTIVE" && v.Status != "INACTIVE" && v.Status != "ARCHIVED") ||
		(v.Contact != "" && !text(v.Contact)) || (v.ExternalRef != "" && !text(v.ExternalRef)) ||
		strings.ContainsRune(v.Notes, 0) || v.LeadDays == nil || *v.LeadDays < 0 {
		return "", invalid
	}
	for _, id := range v.WarehouseIDs {
		if !validID(id) {
			return "", invalid
		}
	}
	x := t.Queries()
	var id string
	var err error
	if r.Operation == "createSupplier" {
		id, err = x.AddSupplier(ctx, q.AddSupplierParams{
			TenantID: t.ID(), Code: v.Code, Name: v.Name, Status: v.Status, LeadDays: *v.LeadDays,
			Contact: v.Contact, ExternalRef: v.ExternalRef, Notes: v.Notes, CreatedBy: r.Actor,
		})
	} else {
		state, e := x.SupplierState(ctx, r.ID)
		if e != nil {
			return "", e
		}
		if state.Version != r.Version {
			return "", command.Stale(state.Version)
		}
		if state.Status == "ARCHIVED" {
			return "", command.Problem("SUPPLIER_ARCHIVED", 409)
		}
		id, err = x.UpdateSupplier(ctx, q.UpdateSupplierParams{
			ID: r.ID, Version: r.Version, Code: v.Code, Name: v.Name, Status: v.Status, LeadDays: *v.LeadDays,
			Contact: v.Contact, ExternalRef: v.ExternalRef, Notes: v.Notes,
		})
		if err == nil {
			err = x.ClearSupplierWarehouses(ctx, id)
		}
	}
	if err != nil || len(v.WarehouseIDs) == 0 {
		return id, err
	}
	n, err := x.SetSupplierWarehouses(ctx, q.SetSupplierWarehousesParams{SupplierID: id, WarehouseIds: v.WarehouseIDs})
	if err == nil && n != int64(len(v.WarehouseIDs)) {
		return "", command.Problem("INVALID_WAREHOUSE", 422)
	}
	return id, err
}

func currentSKU(ctx context.Context, t *db.TenantTx, supplierID, skuID, code string) (q.SupplierSKURow, error) {
	x := t.Queries()
	state, err := x.SupplierState(ctx, supplierID)
	if err != nil {
		return q.SupplierSKURow{}, err
	}
	if state.Status != "ACTIVE" {
		return q.SupplierSKURow{}, command.Problem("SUPPLIER_INACTIVE", 409)
	}
	sku, err := x.SupplierSKU(ctx, skuID)
	if err != nil {
		return sku, err
	}
	if sku.Status != "ACTIVE" || sku.IdentitySignature == "" || sku.IdentitySignature == "UNKNOWN" {
		return sku, command.Problem("SKU_INACTIVE", 409)
	}
	conflict, err := x.SupplierCodeConflict(ctx, q.SupplierCodeConflictParams{
		SupplierID: supplierID, Code: code, SkuID: skuID, Signature: sku.IdentitySignature,
	})
	if err != nil {
		return sku, err
	}
	if !conflict.Valid || conflict.Bool {
		return sku, command.Problem("CODE_CONFLICT", 409)
	}
	return sku, nil
}

func writeMapping(ctx context.Context, t *db.TenantTx, r command.Request) (string, error) {
	x := t.Queries()
	if r.Operation == "createMapping" {
		var v struct{ SupplierSKUCode, SKUID, SKURevisionID, Source string }
		if command.Decode(r.Body, &v) != nil || !text(v.SupplierSKUCode) || !validID(v.SKUID) || !text(v.Source) ||
			v.SKURevisionID != "" && !validID(v.SKURevisionID) {
			return "", invalid
		}
		sku, err := currentSKU(ctx, t, r.ID, v.SKUID, v.SupplierSKUCode)
		if err != nil {
			return "", err
		}
		if v.SKURevisionID != "" && sku.RevisionID != v.SKURevisionID {
			return "", command.Problem("STALE_SKU", 409)
		}
		return x.AddSupplierMapping(ctx, q.AddSupplierMappingParams{
			TenantID: t.ID(), SupplierID: r.ID, SkuID: v.SKUID, SkuRevisionID: sku.RevisionID, SupplierSkuCode: v.SupplierSKUCode,
			IdentitySignature: sku.IdentitySignature, Source: v.Source, ProposedBy: r.Actor,
		})
	}
	var v struct{ Reason string }
	if command.Decode(r.Body, &v) != nil || !text(v.Reason) {
		return "", invalid
	}
	actor, err := uuid.Parse(r.Actor)
	if err != nil {
		return "", invalid
	}
	m, err := x.SupplierMappingState(ctx, q.SupplierMappingStateParams{ID: r.MappingID, SupplierID: r.ID})
	if err != nil {
		return "", err
	}
	if m.Version != r.Version {
		return "", command.Stale(m.Version)
	}
	if m.Status != "PROPOSED" {
		return "", command.Problem("MAPPING_STATE", 409)
	}
	if actor.String() == m.ProposedBy {
		return "", command.Problem("SELF_APPROVAL", 409)
	}
	sku, err := currentSKU(ctx, t, r.ID, m.SkuID, m.SupplierSkuCode)
	if err != nil {
		return "", err
	}
	if sku.IdentitySignature != m.IdentitySignature {
		return "", command.Problem("STALE_SKU", 409)
	}
	return x.VerifySupplierMapping(ctx, q.VerifySupplierMappingParams{
		SupplierID: r.ID, ID: r.MappingID, Version: r.Version, VerifiedBy: pgtype.UUID{Bytes: actor, Valid: true},
		VerificationReason: pgtype.Text{String: v.Reason, Valid: true},
	})
}
