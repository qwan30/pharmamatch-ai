package tenant

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/url"
	"strings"
	"time"

	"pharmamatch/core/internal/catalog"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/supplier"
)

type Route struct {
	Method, Path, Operation, Permission, Filters string
	Status                                       int
	Conditional                                  bool
}

var MasterRoutes = []Route{
	{"GET", "/catalog/skus", "listSkus", "catalog.read", "q brand ingredient strength form manufacturer pack status quality", 200, false},
	{"POST", "/catalog/skus", "createSku", "catalog.write", "", 201, false},
	{"GET", "/catalog/skus/{id}", "getSku", "catalog.read", "", 200, false},
	{"PATCH", "/catalog/skus/{id}", "editSku", "catalog.write", "", 200, true},
	{"GET", "/catalog/ingredients", "listIngredients", "catalog.read", "", 200, false},
	{"POST", "/catalog/ingredients", "createIngredient", "catalog.write", "", 201, false},
	{"GET", "/catalog/manufacturers", "listManufacturers", "catalog.read", "", 200, false},
	{"POST", "/catalog/manufacturers", "createManufacturer", "catalog.write", "", 201, false},
	{"GET", "/catalog/aliases", "listAliases", "catalog.read", "skuId", 200, false},
	{"POST", "/catalog/aliases", "createAlias", "catalog.write", "", 201, false},
	{"GET", "/suppliers", "listSuppliers", "catalog.read", "", 200, false},
	{"POST", "/suppliers", "createSupplier", "supplier.write", "", 201, false},
	{"GET", "/suppliers/{id}", "getSupplier", "catalog.read", "", 200, false},
	{"PATCH", "/suppliers/{id}", "editSupplier", "supplier.write", "", 200, true},
	{"GET", "/offers", "listOffers", "catalog.read", "skuId supplierId", 200, false},
	{"POST", "/offers", "createOffer", "offer.write", "", 201, false},
	{"GET", "/offers/{id}", "getOffer", "catalog.read", "", 200, false},
	{"PATCH", "/offers/{id}", "editOffer", "offer.write", "", 200, true},
	{"GET", "/suppliers/{id}/mappings", "listMappings", "catalog.read", "", 200, false},
	{"POST", "/suppliers/{id}/mappings", "createMapping", "supplier.write", "", 201, false},
	{"GET", "/catalog/search", "listSearch", "catalog.read", "q brand ingredient strength form manufacturer pack status quality", 200, false},
	{"GET", "/catalog/skus/{id}/revisions", "listRevisions", "catalog.read", "", 200, false},
	{"GET", "/catalog/skus/{id}/revisions/{revision}", "getRevision", "catalog.read", "", 200, false},
	{"POST", "/catalog/skus/{id}/archive", "archiveSku", "catalog.write", "", 200, true},
	{"POST", "/catalog/aliases/{id}/approve", "approveAlias", "alias.approve", "", 200, true},
	{"POST", "/catalog/aliases/{id}/revoke", "revokeAlias", "alias.approve", "", 200, true},
	{"POST", "/catalog/imports", "createImport", "catalog.write", "", 201, false},
	{"GET", "/catalog/imports/{id}", "getImport", "catalog.write", "", 200, false},
	{"POST", "/catalog/exports", "createExport", "catalog.read", "", 202, false},
	{"GET", "/catalog/exports/{id}", "getExport", "catalog.read", "", 200, false},
	{"POST", "/catalog/imports/{id}/finalize", "finalizeImport", "catalog.write", "", 200, true},
	{"POST", "/catalog/imports/{id}/commit", "commitImport", "catalog.write", "", 200, true},
	{"POST", "/suppliers/{id}/mappings/{mappingId}/verify", "verifyMapping", "alias.approve", "", 200, true},
	{"POST", "/offers/compare", "compareOffers", "offer.write", "", 200, false},
}

func Master(op string) (Route, bool) {
	for _, r := range MasterRoutes {
		if r.Operation == op {
			return r, true
		}
	}
	return Route{}, false
}
func (m Route) Entity() string {
	if strings.Contains(m.Path, "mappings") {
		return "supplier_mapping"
	}
	path := strings.TrimPrefix(strings.TrimPrefix(m.Path, "/catalog/"), "/")
	entity, _, _ := strings.Cut(path, "/")
	if m.Operation == "compareOffers" {
		return "sku"
	}
	return entity
}
func (r Request) master(ctx context.Context, t *db.TenantTx, after string) (command.Result, error) {
	req := command.Request{Operation: r.Operation, Actor: r.User.ID, ID: r.ID, MappingID: r.MappingID, Version: r.Version, Revision: r.Revision, Limit: r.Limit, After: after, Filters: url.Values(r.Filters), Body: r.Body}
	route, _ := Master(r.Operation)
	if strings.HasPrefix(route.Path, "/catalog/") {
		return catalog.Run(ctx, t, req)
	}
	return supplier.Run(ctx, t, req)
}
func (s *Service) export(r Request, result Result) {
	data, _ := json.Marshal(result.Data)
	if result.Replay != nil {
		var stored struct{ Data json.RawMessage }
		if json.Unmarshal(result.Replay, &stored) != nil {
			return
		}
		data = stored.Data
	}
	var job struct{ ID string }
	if json.Unmarshal(data, &job) != nil || job.ID == "" {
		return
	}
	go func() {
		ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
		defer cancel()
		err := s.Store.InTenant(ctx, r.User, r.Tenant, "catalog.read", true, func(t *db.TenantTx) error { return catalog.ProcessExport(ctx, t, job.ID, r.User.ID) }, func(*db.TenantTx) error { return db.ErrDenied })
		if err != nil {
			slog.Error("catalog export failed", "request_id", r.RequestID)
		}
	}()
}
