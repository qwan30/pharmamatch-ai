package tenant

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/url"
	"strings"
	"time"

	"pharmamatch/core/internal/aiusage"
	"pharmamatch/core/internal/catalog"
	"pharmamatch/core/internal/copilot"
	"pharmamatch/core/internal/documents"
	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/inventory"
	"pharmamatch/core/internal/invoicing"
	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/procurement"
	"pharmamatch/core/internal/receiving"
	"pharmamatch/core/internal/reporting"
	"pharmamatch/core/internal/review"
	"pharmamatch/core/internal/supplier"
)

type Route struct {
	Method, Path, Operation, Permission, Filters string
	Status                                       int
	Conditional                                  bool
}

var MasterRoutes = []Route{
	{"GET", "/reports/impact", "listImpactReport", "report.ai.read", "startDate endDate", 200, false},
	{"POST", "/reports/impact", "createImpactObservation", "evaluation.manage", "", 201, false},
	{"GET", "/eval-runs", "listEvalRuns", "evaluation.manage", "", 200, false},
	{"POST", "/eval-runs", "createEvalRun", "evaluation.manage", "", 202, false},
	{"GET", "/eval-runs/{id}", "getEvalRun", "evaluation.manage", "", 200, false},
	{"GET", "/dashboard", "listDashboard", "report.procurement.read", "", 200, false},
	{"GET", "/reports/procurement", "listProcurementReport", "report.procurement.read", "startDate endDate warehouseId supplierId status", 200, false},
	{"GET", "/reports/ai-quality", "listAIQualityReport", "report.ai.read", "startDate endDate", 200, false},
	{"GET", "/exports", "listReportExports", "report.procurement.read", "", 200, false},
	{"POST", "/exports", "createReportExport", "report.procurement.read", "", 202, false},
	{"GET", "/exports/{id}", "getReportExport", "report.procurement.read", "", 200, false},
	{"GET", "/exports/{id}/download-url", "getReportExportDownload", "report.procurement.read", "", 200, false},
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
	{"GET", "/portal-deliveries", "listPortalDeliveries", "portal.submit", "", 200, false},
	{"POST", "/portal-deliveries", "submitPortalDelivery", "portal.submit", "", 201, false},
	{"POST", "/portal-deliveries/{id}/retry", "retryPortalDelivery", "portal.submit", "", 200, true},
	{"GET", "/delivery-reviews", "listDeliveryReviews", "review.decide", "", 200, false},
	{"POST", "/delivery-reviews/{id}/decide", "decideDeliveryReview", "review.decide", "", 200, true},
	{"GET", "/invoices/{id}/pilot", "getInvoicePilot", "invoice.write", "", 200, false},
	{"POST", "/invoices/{id}/pilot", "runInvoicePilot", "invoice.write", "", 200, true},
	{"POST", "/documents/upload-url", "createDocumentUploadUrl", "document.upload", "", 201, false},
	{"POST", "/documents/{id}/finalize", "finalizeDocument", "document.upload", "", 202, true},
	{"GET", "/documents", "listDocuments", "document.read", "status declaredType supplierId q", 200, false},
	{"GET", "/documents/{id}", "getDocument", "document.read", "", 200, false},
	{"GET", "/documents/{id}/extracted", "getDocumentExtracted", "document.read", "", 200, false},
	{"GET", "/documents/{id}/matches", "getDocumentMatches", "document.read", "", 200, false},
	{"POST", "/documents/{id}/rematch", "rematchDocument", "document.upload", "", 202, true},
	{"GET", "/documents/{id}/pages/{revision}/image-url", "getDocumentPageImageUrl", "document.read", "", 200, false},
	{"GET", "/documents/{id}/preview-url", "getDocumentPreviewUrl", "document.read", "", 200, false},
	{"POST", "/documents/{id}/cancel", "cancelDocument", "document.upload", "", 200, true},
	{"POST", "/documents/{id}/retry", "retryDocument", "document.upload", "", 202, true},
	{"POST", "/documents/{id}/apply", "applyDocument", "review.apply", "", 200, true},
	{"GET", "/review/tasks", "listReviewTasks", "review.read", "status documentId assignedToMe q", 200, false},
	{"GET", "/review/tasks/{id}", "getReviewTask", "review.read", "", 200, false},
	{"POST", "/review/tasks/{id}/claim", "claimReviewTask", "review.decide", "", 200, true},
	{"POST", "/review/tasks/{id}/release", "releaseReviewTask", "review.decide", "", 200, true},
	{"POST", "/review/tasks/{id}/correct", "correctReviewRow", "review.decide", "", 200, true},
	{"POST", "/review/tasks/{id}/decide", "decideReviewTask", "review.decide", "", 200, true},
	{"GET", "/purchase-requests", "listPurchaseRequests", "procurement.read", "status warehouseId q", 200, false},
	{"POST", "/purchase-requests", "createPurchaseRequest", "procurement.write", "", 201, false},
	{"GET", "/purchase-requests/{id}", "getPurchaseRequest", "procurement.read", "", 200, false},
	{"POST", "/purchase-requests/{id}/sourcing/preview", "previewSourcingPlan", "procurement.read", "", 200, false},
	{"POST", "/purchase-requests/{id}/sourcing/commit", "commitSourcingPlan", "procurement.write", "", 201, true},
	{"POST", "/purchase-requests/{id}/cancel", "cancelPurchaseRequest", "procurement.write", "", 200, true},
	{"GET", "/purchase-orders", "listPurchaseOrders", "procurement.read", "status supplierId warehouseId requestId q", 200, false},
	{"POST", "/purchase-orders", "createPurchaseOrder", "procurement.write", "", 201, false},
	{"GET", "/purchase-orders/{id}", "getPurchaseOrder", "procurement.read", "", 200, false},
	{"PATCH", "/purchase-orders/{id}", "updatePurchaseOrder", "procurement.write", "", 200, true},
	{"GET", "/purchase-orders/{id}/revisions", "listPurchaseOrderRevisions", "procurement.read", "", 200, false},
	{"POST", "/purchase-orders/{id}/submit", "submitPurchaseOrder", "procurement.write", "", 200, true},
	{"POST", "/purchase-orders/{id}/approve", "approvePurchaseOrder", "po.approve", "", 200, true},
	{"POST", "/purchase-orders/{id}/reject", "rejectPurchaseOrder", "po.approve", "", 200, true},
	{"POST", "/purchase-orders/{id}/revise", "revisePurchaseOrder", "procurement.write", "", 200, true},
	{"POST", "/purchase-orders/{id}/dispatch", "dispatchPurchaseOrder", "po.dispatch", "", 200, true},
	{"POST", "/purchase-orders/{id}/cancel", "cancelPurchaseOrder", "procurement.write", "", 200, true},
	{"POST", "/purchase-orders/{id}/close", "closePurchaseOrder", "procurement.write", "", 200, true},
	{"GET", "/approvals", "listPendingApprovals", "procurement.read", "status", 200, false},
	{"GET", "/goods-receipts", "listGoodsReceipts", "receiving.read", "purchaseOrderId warehouseId status", 200, false},
	{"POST", "/goods-receipts", "createGoodsReceipt", "receiving.write", "", 201, false},
	{"GET", "/goods-receipts/{id}", "getGoodsReceipt", "receiving.read", "", 200, false},
	{"POST", "/goods-receipts/{id}/post", "postGoodsReceipt", "receiving.write", "", 200, true},
	{"POST", "/goods-receipts/{id}/cancel", "cancelGoodsReceipt", "receiving.write", "", 200, true},
	{"GET", "/inventory/stock", "listInventoryStock", "inventory.read", "warehouseId skuId q", 200, false},
	{"GET", "/inventory/lots", "listInventoryLots", "inventory.read", "warehouseId skuId disposition nearExpiryDays", 200, false},
	{"GET", "/inventory/movements", "listStockMovements", "inventory.read", "warehouseId skuId lotId", 200, false},
	{"POST", "/inventory/lots/{id}/disposition", "updateLotDisposition", "inventory.write", "", 200, true},
	{"GET", "/inventory/adjustments", "listInventoryAdjustments", "inventory.read", "warehouseId status", 200, false},
	{"POST", "/inventory/adjustments", "createInventoryAdjustment", "inventory.write", "", 201, false},
	{"POST", "/inventory/adjustments/{id}/approve", "approveInventoryAdjustment", "inventory.approve", "", 200, true},
	{"POST", "/inventory/adjustments/{id}/reject", "rejectInventoryAdjustment", "inventory.approve", "", 200, true},
	{"GET", "/inventory/returns", "listInventoryReturns", "inventory.read", "purchaseOrderId status", 200, false},
	{"POST", "/inventory/returns", "createInventoryReturn", "inventory.write", "", 201, false},
	{"POST", "/inventory/returns/{id}/approve", "approveInventoryReturn", "inventory.approve", "", 200, true},
	{"POST", "/inventory/returns/{id}/reject", "rejectInventoryReturn", "inventory.approve", "", 200, true},
	{"GET", "/invoices", "listSupplierInvoices", "invoice.read", "supplierId purchaseOrderId status", 200, false},
	{"POST", "/invoices", "createSupplierInvoice", "invoice.write", "", 201, false},
	{"GET", "/invoices/{id}", "getSupplierInvoice", "invoice.read", "", 200, false},
	{"POST", "/invoices/{id}/reconcile", "reconcileSupplierInvoice", "invoice.write", "", 200, true},
	{"POST", "/invoices/{id}/issues/{mappingId}/resolve", "resolveInvoiceIssue", "invoice.approve", "", 200, true},
	{"POST", "/invoices/{id}/accept", "acceptSupplierInvoice", "invoice.approve", "", 200, true},
	{"POST", "/invoices/{id}/reject", "rejectSupplierInvoice", "invoice.approve", "", 200, true},
	{"GET", "/catalog/index/status", "getCatalogIndexStatus", "catalog.read", "", 200, false},
	{"POST", "/catalog/index/rebuild", "rebuildCatalogIndex", "org.manage", "", 202, false},
	{"GET", "/jobs", "listJobs", "job.inspect", "state stage entityId", 200, false},
	{"GET", "/jobs/{id}", "getJob", "job.inspect", "", 200, false},
	{"POST", "/jobs/{id}/retry", "retryJob", "job.retry", "", 202, true},
	{"POST", "/jobs/{id}/cancel", "cancelJob", "job.retry", "", 200, true},
	{"GET", "/ai/trace", "getAiTrace", "job.inspect", "kind id", 200, false},
	{"GET", "/ai/usage", "listAiUsage", "audit.read", "day stage", 200, false},
	{"GET", "/copilot/threads", "listCopilotThreads", "copilot.read", "", 200, false},
	{"POST", "/copilot/threads", "createCopilotThread", "copilot.read", "", 201, false},
	{"GET", "/copilot/threads/{id}", "getCopilotThread", "copilot.read", "", 200, false},
	{"DELETE", "/copilot/threads/{id}", "deleteCopilotThread", "copilot.read", "", 200, true},
	{"POST", "/copilot/threads/{id}/messages", "startCopilotTurn", "copilot.read", "", 202, false},
	{"POST", "/copilot/threads/{id}/research-messages", "startResearchCopilotTurn", "copilot.read", "", 202, false},
	{"GET", "/copilot/threads/{id}/turns/{mappingId}/events", "streamCopilotTurnEvents", "copilot.read", "", 200, false},
	{"POST", "/copilot/threads/{id}/turns/{mappingId}/cancel", "cancelCopilotTurn", "copilot.read", "", 200, true},
	{"GET", "/copilot/proposals/{id}", "getCopilotProposal", "copilot.read", "", 200, false},
	{"POST", "/copilot/proposals/{id}/confirm", "confirmCopilotProposal", "procurement.write", "", 200, true},
	{"POST", "/copilot/proposals/{id}/cancel", "cancelCopilotProposal", "copilot.read", "", 200, true},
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
	if m.Path == "/reports/impact" {
		return "impact_observation"
	}
	if strings.HasPrefix(m.Path, "/eval-runs") {
		return "eval_run"
	}
	if strings.HasPrefix(m.Path, "/exports") {
		return "report_export"
	}
	if strings.HasPrefix(m.Path, "/review/") {
		return "review_task"
	}
	if strings.HasPrefix(m.Path, "/purchase-requests") {
		return "purchase_request"
	}
	if strings.HasPrefix(m.Path, "/purchase-orders") || m.Path == "/approvals" {
		return "purchase_order"
	}
	if strings.HasPrefix(m.Path, "/goods-receipts") {
		return "goods_receipt"
	}
	if strings.HasPrefix(m.Path, "/inventory/") {
		return "inventory"
	}
	if strings.HasPrefix(m.Path, "/invoices") {
		return "supplier_invoice"
	}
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
func (r Request) master(ctx context.Context, t *db.TenantTx, after string, s *Service) (command.Result, []events.Event, error) {
	req := command.Request{Operation: r.Operation, Actor: r.User.ID, ID: r.ID, MappingID: r.MappingID, Version: r.Version, Revision: r.Revision, Limit: r.Limit, After: after, Filters: url.Values(r.Filters), Body: r.Body}
	route, _ := Master(r.Operation)
	switch {
	case strings.HasPrefix(route.Path, "/eval-runs"):
		res, err := reporting.Evaluations(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/exports"):
		res, err := reporting.Exports(ctx, t, req, s.Signer, r.RequestID, r.TraceID, r.Traceparent)
		return res, nil, err
	case route.Path == "/dashboard" || strings.HasPrefix(route.Path, "/reports/"):
		res, err := reporting.Run(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/copilot/proposals/"):
		res, err := copilot.ProposalCommand(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/copilot/threads"):
		res, err := copilot.ThreadCommand(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/goods-receipts"):
		return receiving.Run(ctx, t, req, r.Traceparent)
	case strings.HasPrefix(route.Path, "/inventory/"):
		return inventory.Run(ctx, t, req, r.Traceparent)
	case r.Operation == "runInvoicePilot" || r.Operation == "getInvoicePilot":
		res, err := invoicing.Pilot(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/invoices"):
		return invoicing.Run(ctx, t, req, r.Traceparent)
	case strings.HasPrefix(route.Path, "/purchase-requests") || strings.HasPrefix(route.Path, "/purchase-orders") || route.Path == "/approvals":
		return procurement.Run(ctx, t, req, r.Traceparent)
	case strings.HasPrefix(route.Path, "/review/") || r.Operation == "applyDocument":
		return review.Run(ctx, t, req, r.TraceID, r.Traceparent)
	case r.Operation == "getDocumentMatches" || r.Operation == "rematchDocument" || r.Operation == "getCatalogIndexStatus" || r.Operation == "rebuildCatalogIndex":
		return matching.Run(ctx, t, req, r.TraceID, r.Traceparent)
	case strings.HasPrefix(route.Path, "/catalog/"):
		res, err := catalog.Run(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/documents"), strings.HasPrefix(route.Path, "/portal-deliveries"), strings.HasPrefix(route.Path, "/delivery-reviews"):
		return documents.Run(ctx, t, req, documents.RuntimeDeps{
			Storage:      s.Storage,
			Signer:       s.Signer,
			PublicOrigin: s.PublicOrigin,
			TraceID:      r.TraceID,
			Traceparent:  r.Traceparent,
			Hub:          s.Hub,
		})
	case strings.HasPrefix(route.Path, "/jobs"):
		res, err := jobs.Run(ctx, t, req)
		return res, nil, err
	case r.Operation == "getAiTrace":
		res, err := jobs.Trace(ctx, t, req)
		return res, nil, err
	case strings.HasPrefix(route.Path, "/ai/"):
		res, err := aiusage.Run(ctx, t, req)
		return res, nil, err
	default:
		res, err := supplier.Run(ctx, t, req)
		return res, nil, err
	}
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
