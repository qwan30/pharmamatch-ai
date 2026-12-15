package copilot

import (
	"context"
	"encoding/json"
	"net/url"
	"slices"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	"pharmamatch/core/internal/procurement"
)

type ToolSpec struct {
	Operation, Permission, IDKey, SourcePath string
}

var tools = map[string]ToolSpec{
	"search_catalog":         {"listSearch", "catalog.read", "", "/catalog/"},
	"get_sku":                {"getSku", "catalog.read", "skuId", "/catalog/"},
	"get_inventory":          {"listInventoryStock", "inventory.read", "", "/inventory"},
	"compare_offers":         {"compareOffers", "catalog.read", "", "/offers/"},
	"get_document_status":    {"getDocument", "document.read", "documentId", "/documents/"},
	"list_review_tasks":      {"listReviewTasks", "review.read", "", "/review/"},
	"get_purchase_status":    {"getPurchaseOrder", "procurement.read", "poId", "/purchase-orders/"},
	"get_invoice_exceptions": {"getSupplierInvoice", "invoice.read", "invoiceId", "/invoices/"},
	"preview_purchase_draft": {"", "procurement.write", "", ""},
	"propose_purchase_draft": {"", "procurement.write", "", ""},
}

func Tool(name string) (ToolSpec, bool) {
	if spec, ok := tools[name]; ok {
		return spec, true
	}
	spec, ok := researchTools[name]
	return spec, ok
}

func maxGrantTools(granted []string) int {
	for _, name := range granted {
		if _, ok := researchTools[name]; ok {
			return len(tools) + len(researchTools)
		}
	}
	return len(tools)
}

func toolNames(permissions []string) []string {
	names := make([]string, 0, len(tools))
	for name, tool := range tools {
		if slices.Contains(permissions, tool.Permission) {
			names = append(names, name)
		}
	}
	slices.Sort(names)
	return names
}

type ToolRequest struct {
	Arguments json.RawMessage `json:"arguments"`
}

type Source struct {
	Label string    `json:"label"`
	Href  string    `json:"href"`
	AsOf  time.Time `json:"asOf"`
}

type ToolReply struct {
	Data       map[string]any `json:"data"`
	AsOf       time.Time      `json:"asOf"`
	SourceRefs []Source       `json:"sourceRefs"`
	Warnings   []string       `json:"warnings"`
	Truncated  bool           `json:"truncated"`
}

type ExecuteRead func(context.Context, *db.TenantTx, command.Request) (command.Result, error)

func parseTool(name string, spec ToolSpec, actor string, arguments json.RawMessage) (command.Request, error) {
	req := command.Request{
		Operation: spec.Operation, Actor: actor, After: uuid.Nil.String(), Limit: 10, Filters: make(url.Values),
	}
	invalid := command.Problem("INVALID", 422)
	idValid := func(id string) bool { return len(id) == 36 && uuid.Validate(id) == nil }
	if spec.IDKey != "" {
		var input map[string]string
		if err := command.Decode(arguments, &input); err != nil || len(input) != 1 || !idValid(input[spec.IDKey]) {
			return req, invalid
		}
		req.ID = input[spec.IDKey]
		return req, nil
	}
	switch name {
	case "search_catalog":
		var args struct {
			Query string
			Limit *int32
		}
		if err := command.Decode(arguments, &args); err != nil {
			return req, err
		}
		args.Query = strings.TrimSpace(args.Query)
		if args.Query == "" || utf8.RuneCountInString(args.Query) > 120 || strings.ContainsRune(args.Query, 0) {
			return req, invalid
		}
		if args.Limit != nil {
			if *args.Limit < 1 || *args.Limit > 10 {
				return req, invalid
			}
			req.Limit = *args.Limit
		}
		req.Filters.Set("q", args.Query)
		req.Filters.Set("status", "ACTIVE")
	case "get_inventory":
		var args struct{ SkuID, WarehouseID string }
		if err := command.Decode(arguments, &args); err != nil || !idValid(args.SkuID) || args.WarehouseID != "" && !idValid(args.WarehouseID) {
			return req, invalid
		}
		req.Filters.Set("skuId", args.SkuID)
		if args.WarehouseID != "" {
			req.Filters.Set("warehouseId", args.WarehouseID)
		}
	case "compare_offers":
		var args struct {
			SkuID, WarehouseID string
			QtyPacks           int64
		}
		if err := command.Decode(arguments, &args); err != nil || !idValid(args.SkuID) || !idValid(args.WarehouseID) || args.QtyPacks < 1 || args.QtyPacks > 100_000 {
			return req, invalid
		}
		req.Body = arguments
	case "list_review_tasks":
		var args struct {
			DocumentID, Status string
			Limit              *int32
		}
		if err := command.Decode(arguments, &args); err != nil || args.DocumentID != "" && !idValid(args.DocumentID) || utf8.RuneCountInString(args.Status) > 40 {
			return req, invalid
		}
		if args.Limit != nil {
			if *args.Limit < 1 || *args.Limit > 20 {
				return req, invalid
			}
			req.Limit = *args.Limit
		}
		req.Filters.Set("documentId", args.DocumentID)
		req.Filters.Set("status", args.Status)
	default:
		return req, invalid
	}
	return req, nil
}

func executeDomainTool(ctx context.Context, tx *db.TenantTx, name string, spec ToolSpec, actor string, arguments json.RawMessage, read ExecuteRead) (ToolReply, error) {
	reply := ToolReply{AsOf: time.Now().UTC(), SourceRefs: []Source{}, Warnings: []string{}}
	if _, isResearch := researchTools[name]; isResearch {
		return executeResearchTool(ctx, tx, name, actor, arguments)
	}
	if name == "preview_purchase_draft" {
		var in procurement.CopilotDraftInput
		if err := command.Decode(arguments, &in); err != nil {
			return reply, err
		}
		view, digest, err := procurement.PrepareCopilotDraft(ctx, tx, in)
		if err != nil {
			return reply, err
		}
		reply.Data = map[string]any{"preview": view, "inputs": in, "expectedHash": digest}
		return reply, nil
	}
	req, err := parseTool(name, spec, actor, arguments)
	if err != nil {
		return reply, err
	}
	result, err := read(ctx, tx, req)
	if err != nil {
		return reply, err
	}
	if result.Rows != nil {
		rows := result.Rows
		if len(rows) > int(req.Limit) {
			reply.Truncated = true
			rows = rows[:req.Limit]
		}
		key := "items"
		if name == "search_catalog" {
			key = "candidates"
		}
		items := make([]map[string]any, 0, len(rows))
		for _, row := range rows {
			var record map[string]any
			if err := json.Unmarshal(row, &record); err != nil {
				return reply, err
			}
			items = append(items, readFields(name, record))
			if name == "get_inventory" {
				continue
			}
			if id, _ := record["id"].(string); uuid.Validate(id) == nil {
				label, _ := record["skuCode"].(string)
				if label == "" {
					label = "Review task"
				}
				reply.SourceRefs = append(reply.SourceRefs, Source{label, spec.SourcePath + id, reply.AsOf})
			}
		}
		reply.Data = map[string]any{key: items}
		if name == "get_inventory" {
			reply.Data["known"] = len(rows) > 0
			reply.SourceRefs = append(reply.SourceRefs, Source{"Inventory", "/inventory", reply.AsOf})
		}
		return reply, nil
	}
	var record map[string]any
	if err := json.Unmarshal(result.Data, &record); err != nil {
		return reply, err
	}
	reply.Data = projectDetail(name, record)
	if name == "compare_offers" {
		if offers, ok := reply.Data["offers"].([]map[string]any); ok {
			for _, offer := range offers {
				if id, _ := offer["offerId"].(string); uuid.Validate(id) == nil {
					reply.SourceRefs = append(reply.SourceRefs, Source{"Supplier offer", spec.SourcePath + id, reply.AsOf})
				}
			}
		}
	}
	if req.ID != "" {
		reply.SourceRefs = append(reply.SourceRefs, Source{name, spec.SourcePath + req.ID, reply.AsOf})
	}
	return reply, nil
}

func fields(record map[string]any, names ...string) map[string]any {
	result := make(map[string]any, len(names))
	for _, key := range names {
		if value, exists := record[key]; exists {
			result[key] = value
		}
	}
	return result
}

func readFields(name string, record map[string]any) map[string]any {
	switch name {
	case "search_catalog", "get_sku":
		return fields(record, "id", "skuCode", "revisionId", "brand", "genericName", "dosageForm", "manufacturer", "pack")
	case "get_inventory":
		return fields(record, "skuId", "skuCode", "warehouseId", "warehouseName", "availableBaseUnits", "physicalBaseUnits", "baseUnit")
	case "list_review_tasks":
		return fields(record, "id", "documentId", "status", "reasonCodes")
	}
	return nil
}

func projectDetail(name string, record map[string]any) map[string]any {
	switch name {
	case "get_sku":
		return readFields(name, record)
	case "get_document_status":
		return fields(nested(record, "document"), "id", "status", "declaredType", "version", "pageCount")
	case "get_purchase_status":
		if receipt := nested(record, "receipt"); receipt != nil {
			return fields(receipt, "id", "receiptNo", "poNo", "warehouseName", "status", "version", "totalReceivedPacks")
		}
		return fields(nested(record, "purchaseOrder"), "id", "poNo", "status", "version", "totalVnd")
	case "get_invoice_exceptions":
		result := fields(nested(record, "invoice"), "id", "invoiceNo", "status", "version", "blockingIssueCount")
		result["issues"] = projectRows(record["issues"], 20, "issueCode", "severity", "status")
		return result
	case "compare_offers":
		result := fields(record, "skuId", "warehouseId", "qtyPacks", "asOf", "feasible")
		result["offers"] = projectRows(record["offers"], 10, "offerId", "revisionId", "supplierId", "priceVnd", "netVnd", "taxVnd", "shippingVnd", "totalVnd", "availablePacks", "validTo", "leadDays", "reason", "eligible", "requiresConfirmation")
		return result
	}
	return nil
}

func nested(record map[string]any, key string) map[string]any {
	value, _ := record[key].(map[string]any)
	return value
}

func projectRows(raw any, limit int, names ...string) []map[string]any {
	rows, _ := raw.([]any)
	result := make([]map[string]any, 0, min(len(rows), limit))
	for _, row := range rows[:min(len(rows), limit)] {
		if record, ok := row.(map[string]any); ok {
			result = append(result, fields(record, names...))
		}
	}
	return result
}
