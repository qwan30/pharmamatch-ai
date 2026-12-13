package invoicing

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/money"
)

var (
	vndPattern  = regexp.MustCompile(`^(0|[1-9][0-9]{0,18})$`)
	normInvNoRe = regexp.MustCompile(`[^A-Z0-9]+`)
)

type InvoiceLineInput struct {
	SkuID        string  `json:"skuId"`
	PoLineID     *string `json:"poLineId"`
	BilledPacks  int32   `json:"billedPacks"`
	UnitPriceVnd string  `json:"unitPriceVnd"`
	TaxBps       int32   `json:"taxBps"`
	DiscountVnd  string  `json:"discountVnd"`
	Notes        *string `json:"notes"`
}

type CreateInvoiceInput struct {
	SupplierID       string             `json:"supplierId"`
	PurchaseOrderID  *string            `json:"purchaseOrderId"`
	SourceDocumentID *string            `json:"sourceDocumentId"`
	InvoiceNo        string             `json:"invoiceNo"`
	InvoiceDate      string             `json:"invoiceDate"`
	ShippingVnd      string             `json:"shippingVnd"`
	Notes            *string            `json:"notes"`
	Lines            []InvoiceLineInput `json:"lines"`
}

type InvoiceLineView struct {
	ID              string  `json:"id"`
	InvoiceID       string  `json:"invoiceId"`
	LineNo          int32   `json:"lineNo"`
	SkuID           string  `json:"skuId"`
	SkuCode         string  `json:"skuCode"`
	SkuName         string  `json:"skuName"`
	PoLineID        *string `json:"poLineId"`
	BilledPacks     int32   `json:"billedPacks"`
	UnitPriceVnd    string  `json:"unitPriceVnd"`
	TaxBps          int32   `json:"taxBps"`
	DiscountVnd     string  `json:"discountVnd"`
	LineSubtotalVnd string  `json:"lineSubtotalVnd"`
	LineNetVnd      string  `json:"lineNetVnd"`
	LineTaxVnd      string  `json:"lineTaxVnd"`
	LineTotalVnd    string  `json:"lineTotalVnd"`
	Notes           *string `json:"notes"`
}

type InvoiceAllocationView struct {
	ID             string `json:"id"`
	InvoiceLineID  string `json:"invoiceLineId"`
	PoLineID       string `json:"poLineId"`
	ReceiptLineID  string `json:"receiptLineId"`
	AllocatedPacks int32  `json:"allocatedPacks"`
}

type ReconciliationIssueView struct {
	ID               string  `json:"id"`
	InvoiceID        string  `json:"invoiceId"`
	InvoiceLineID    *string `json:"invoiceLineId"`
	IssueCode        string  `json:"issueCode"`
	Severity         string  `json:"severity"`
	Waivable         bool    `json:"waivable"`
	Status           string  `json:"status"`
	ExpectedValue    *string `json:"expectedValue"`
	ActualValue      *string `json:"actualValue"`
	Detail           string  `json:"detail"`
	ResolvedBy       *string `json:"resolvedBy"`
	ResolutionReason *string `json:"resolutionReason"`
	ResolvedAt       *string `json:"resolvedAt"`
}

type SupplierInvoiceView struct {
	ID                  string  `json:"id"`
	Version             int64   `json:"version"`
	InvoiceNo           string  `json:"invoiceNo"`
	NormalizedInvoiceNo string  `json:"normalizedInvoiceNo"`
	SupplierID          string  `json:"supplierId"`
	SupplierName        string  `json:"supplierName"`
	PurchaseOrderID     *string `json:"purchaseOrderId"`
	SourceDocumentID    *string `json:"sourceDocumentId"`
	InvoiceDate         string  `json:"invoiceDate"`
	Status              string  `json:"status"`
	Currency            string  `json:"currency"`
	SubtotalVnd         string  `json:"subtotalVnd"`
	DiscountVnd         string  `json:"discountVnd"`
	NetTotalVnd         string  `json:"netTotalVnd"`
	TaxVnd              string  `json:"taxVnd"`
	ShippingVnd         string  `json:"shippingVnd"`
	TotalVnd            string  `json:"totalVnd"`
	BlockingIssueCount  int32   `json:"blockingIssueCount"`
	PaymentInitiated    bool    `json:"paymentInitiated"`
	CreatedBy           string  `json:"createdBy"`
	AcceptedBy          *string `json:"acceptedBy"`
	AcceptedAt          *string `json:"acceptedAt"`
	Notes               *string `json:"notes"`
	CreatedAt           string  `json:"createdAt"`
	UpdatedAt           string  `json:"updatedAt"`
}

type SupplierInvoiceDetailView struct {
	Invoice     SupplierInvoiceView       `json:"invoice"`
	Lines       []InvoiceLineView         `json:"lines"`
	Allocations []InvoiceAllocationView   `json:"allocations"`
	Issues      []ReconciliationIssueView `json:"issues"`
}

type ReconcileInput struct {
	PurchaseOrderID *string `json:"purchaseOrderId"`
}

type ResolveIssueInput struct {
	Action string `json:"action"`
	Reason string `json:"reason"`
}

type ReasonInput struct {
	Reason string `json:"reason"`
}

type DocumentInvoiceLine struct {
	SkuID        string
	BilledPacks  int32
	UnitPriceVnd int64
	TaxBps       int32
}

func NormalizeInvoiceNo(raw string) string {
	s := strings.ToUpper(strings.TrimSpace(raw))
	s = normInvNoRe.ReplaceAllString(s, "")
	if s == "" {
		return "UNKNOWN"
	}
	return s
}

// CreateSupplierInvoiceFromDocument creates (or returns existing idempotently) a draft SupplierInvoice
// when applying a SUPPLIER_INVOICE document (AT-15 WP08 closeout).
func CreateSupplierInvoiceFromDocument(ctx context.Context, tx *db.TenantTx, actorID, docID, supplierID string, poID, invoiceNo, invoiceDate *string, lines []DocumentInvoiceLine) (string, error) {
	if existing, err := tx.Queries().GetSupplierInvoiceBySourceDocument(ctx, pgUUIDFromStr(docID)); err == nil {
		return existing.ID, nil
	} else if !errors.Is(err, pgx.ErrNoRows) {
		return "", err
	}

	invNo := fmt.Sprintf("INV-%s", strings.ToUpper(strings.ReplaceAll(docID, "-", ""))[:10])
	if invoiceNo != nil && strings.TrimSpace(*invoiceNo) != "" {
		invNo = strings.TrimSpace(*invoiceNo)
	}
	invDate := time.Now().UTC().Truncate(24 * time.Hour)
	if invoiceDate != nil && strings.TrimSpace(*invoiceDate) != "" {
		parsed, err := time.Parse(time.DateOnly, strings.TrimSpace(*invoiceDate))
		if err != nil {
			return "", command.Problem("INVALID", 422)
		}
		invDate = parsed
	}
	if poID != nil && strings.TrimSpace(*poID) != "" && uuid.Validate(strings.TrimSpace(*poID)) != nil {
		return "", command.Problem("INVALID", 422)
	}

	inLines := make([]InvoiceLineInput, 0, len(lines))
	for _, l := range lines {
		qty := l.BilledPacks
		if qty < 1 {
			qty = 1
		}
		inLines = append(inLines, InvoiceLineInput{
			SkuID:        l.SkuID,
			BilledPacks:  qty,
			UnitPriceVnd: strconv.FormatInt(l.UnitPriceVnd, 10),
			TaxBps:       l.TaxBps,
			DiscountVnd:  "0",
		})
	}
	return insertInvoice(ctx, tx, actorID, supplierID, poID, &docID, invNo, invDate, 0, nil, inLines)
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	switch req.Operation {
	case "listSupplierInvoices":
		res, err := listInvoices(ctx, tx, req)
		return res, nil, err
	case "createSupplierInvoice":
		res, err := createInvoice(ctx, tx, req)
		return res, nil, err
	case "getSupplierInvoice":
		res, err := getInvoice(ctx, tx, req)
		return res, nil, err
	case "reconcileSupplierInvoice":
		return reconcileInvoice(ctx, tx, req, traceparent)
	case "resolveInvoiceIssue":
		res, err := resolveIssue(ctx, tx, req)
		return res, nil, err
	case "acceptSupplierInvoice":
		return acceptInvoice(ctx, tx, req, traceparent)
	case "rejectSupplierInvoice":
		res, err := rejectInvoice(ctx, tx, req)
		return res, nil, err
	default:
		return command.Result{}, nil, command.Problem("NOT_FOUND", 404)
	}
}

func insertInvoice(ctx context.Context, tx *db.TenantTx, actorID, supplierID string, poID, srcDocID *string, invoiceNo string, invDate time.Time, shippingVnd int64, notes *string, linesIn []InvoiceLineInput) (string, error) {
	if uuid.Validate(supplierID) != nil || strings.TrimSpace(invoiceNo) == "" || len(linesIn) == 0 || shippingVnd < 0 {
		return "", command.Problem("INVALID", 422)
	}
	var subAll, discAll, taxAll money.VndAmount
	type calcLine struct {
		in  InvoiceLineInput
		sub int64
		net int64
		tax int64
		tot int64
		prc int64
		dsc int64
	}
	calced := make([]calcLine, 0, len(linesIn))
	for _, ln := range linesIn {
		if uuid.Validate(ln.SkuID) != nil || ln.BilledPacks < 1 || ln.TaxBps < 0 || ln.TaxBps > 10000 {
			return "", command.Problem("INVALID", 422)
		}
		prc, err := parseVND(ln.UnitPriceVnd)
		if err != nil {
			return "", err
		}
		dscStr := ln.DiscountVnd
		if strings.TrimSpace(dscStr) == "" {
			dscStr = "0"
		}
		dsc, err := parseVND(dscStr)
		if err != nil {
			return "", err
		}
		sub, net, tax, tot, merr := money.LineBreakdown(prc, int64(ln.BilledPacks), int64(dsc), int64(ln.TaxBps))
		if merr != nil {
			return "", command.Problem("INVALID", 422)
		}
		subAll, err = money.CheckedAdd(subAll, sub)
		if err != nil {
			return "", command.Problem("INVALID", 422)
		}
		// Each discount is bounded by its subtotal, so this sum is bounded by subAll.
		discAll += dsc
		taxAll, err = money.CheckedAdd(taxAll, tax)
		if err != nil {
			return "", command.Problem("INVALID", 422)
		}
		calced = append(calced, calcLine{in: ln, sub: int64(sub), net: int64(net), tax: int64(tax), tot: int64(tot), prc: int64(prc), dsc: int64(dsc)})
	}
	netAll := subAll - discAll
	totAll, err := money.CheckedAdd(netAll, taxAll)
	if err != nil {
		return "", command.Problem("INVALID", 422)
	}
	grandTotal, err := money.CheckedAdd(totAll, money.VndAmount(shippingVnd))
	if err != nil {
		return "", command.Problem("INVALID", 422)
	}

	status := "DRAFT"
	if poID == nil || strings.TrimSpace(*poID) == "" {
		status = "NEEDS_LINK"
	} else {
		if uuid.Validate(*poID) != nil {
			return "", command.Problem("INVALID", 422)
		}
		po, err := tx.Queries().LockPurchaseOrder(ctx, *poID)
		if err != nil {
			return "", err
		}
		if po.Status == "CLOSED" || po.Status == "CANCELLED" {
			return "", command.Problem("INVALID_STATE", 409)
		}
	}
	invID := uuid.NewString()
	if _, err := tx.Queries().InsertSupplierInvoice(ctx, q.InsertSupplierInvoiceParams{
		ID:                  invID,
		TenantID:            tx.ID(),
		InvoiceNo:           strings.TrimSpace(invoiceNo),
		NormalizedInvoiceNo: NormalizeInvoiceNo(invoiceNo),
		SupplierID:          supplierID,
		PurchaseOrderID:     pgUUIDFromPtr(poID),
		SourceDocumentID:    pgUUIDFromPtr(srcDocID),
		InvoiceDate:         pgtype.Date{Time: invDate, Valid: true},
		Status:              status,
		SubtotalVnd:         int64(subAll),
		DiscountVnd:         int64(discAll),
		NetTotalVnd:         int64(netAll),
		TaxVnd:              int64(taxAll),
		ShippingVnd:         shippingVnd,
		TotalVnd:            int64(grandTotal),
		Notes:               toPGText(notes),
		CreatedBy:           actorID,
	}); err != nil {
		return "", err
	}
	for idx, c := range calced {
		if _, lerr := tx.Queries().InsertInvoiceLine(ctx, q.InsertInvoiceLineParams{
			TenantID:        tx.ID(),
			InvoiceID:       invID,
			LineNo:          int32(idx + 1),
			SkuID:           c.in.SkuID,
			PoLineID:        pgUUIDFromPtr(c.in.PoLineID),
			BilledPacks:     c.in.BilledPacks,
			UnitPriceVnd:    c.prc,
			TaxBps:          c.in.TaxBps,
			DiscountVnd:     c.dsc,
			LineSubtotalVnd: c.sub,
			LineNetVnd:      c.net,
			LineTaxVnd:      c.tax,
			LineTotalVnd:    c.tot,
			Notes:           toPGText(c.in.Notes),
		}); lerr != nil {
			return "", lerr
		}
	}
	return invID, nil
}

func listInvoices(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	supFilter := strings.TrimSpace(req.Filters.Get("supplierId"))
	poFilter := strings.TrimSpace(req.Filters.Get("purchaseOrderId"))
	statusFilter := strings.TrimSpace(req.Filters.Get("status"))
	if (supFilter != "" && uuid.Validate(supFilter) != nil) || (poFilter != "" && uuid.Validate(poFilter) != nil) {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	after := req.After
	if after == "" {
		after = uuid.Nil.String()
	}
	limit := req.Limit + 1
	if limit <= 1 {
		limit = 26
	}
	rows, err := tx.Queries().ListSupplierInvoices(ctx, q.ListSupplierInvoicesParams{
		SupplierIDFilter: supFilter,
		PoIDFilter:       poFilter,
		StatusFilter:     statusFilter,
		AfterID:          after,
		PageSize:         limit,
	})
	if err != nil {
		return command.Result{}, err
	}
	encoded := make([][]byte, 0, len(rows))
	for _, r := range rows {
		b, merr := json.Marshal(invViewFromList(r))
		if merr != nil {
			return command.Result{}, merr
		}
		encoded = append(encoded, b)
	}
	return command.List(encoded)
}

func createInvoice(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in CreateInvoiceInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	invDate, err := time.Parse(time.DateOnly, strings.TrimSpace(in.InvoiceDate))
	if err != nil || invDate.Year() < 1970 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	shipStr := in.ShippingVnd
	if strings.TrimSpace(shipStr) == "" {
		shipStr = "0"
	}
	shipVnd, err := parseVND(shipStr)
	if err != nil {
		return command.Result{}, err
	}
	invID, err := insertInvoice(ctx, tx, req.Actor, in.SupplierID, in.PurchaseOrderID, in.SourceDocumentID, in.InvoiceNo, invDate, int64(shipVnd), in.Notes, in.Lines)
	if err != nil {
		return command.Result{}, err
	}
	return loadInvoiceDetail(ctx, tx, invID)
}

func getInvoice(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	return loadInvoiceDetail(ctx, tx, req.ID)
}

func reconcileInvoice(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in ReconcileInput
	if len(req.Body) > 0 {
		if err := command.Decode(req.Body, &in); err != nil {
			return command.Result{}, nil, err
		}
	}
	inv, err := tx.Queries().LockSupplierInvoice(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if inv.Version != req.Version {
		return command.Result{}, nil, command.Stale(inv.Version)
	}
	if inv.Status == "ACCEPTED" || inv.Status == "REJECTED" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}

	poID := uuidVal(inv.PurchaseOrderID)
	if in.PurchaseOrderID != nil && strings.TrimSpace(*in.PurchaseOrderID) != "" {
		if uuid.Validate(strings.TrimSpace(*in.PurchaseOrderID)) != nil {
			return command.Result{}, nil, command.Problem("INVALID", 422)
		}
		poID = strings.TrimSpace(*in.PurchaseOrderID)
	}

	if err := tx.Queries().ResolveOpenReconciliationIssuesForInvoice(ctx, inv.ID); err != nil {
		return command.Result{}, nil, err
	}
	if err := tx.Queries().DeleteInvoiceAllocationsByInvoice(ctx, inv.ID); err != nil {
		return command.Result{}, nil, err
	}

	blockingCount := int32(0)
	addIssue := func(lineID pgtype.UUID, code, severity string, waivable bool, expected, actual, detail string) error {
		if severity == "BLOCKING" {
			blockingCount++
		}
		return tx.Queries().InsertReconciliationIssue(ctx, q.InsertReconciliationIssueParams{
			TenantID:      tx.ID(),
			InvoiceID:     inv.ID,
			InvoiceLineID: lineID,
			IssueCode:     code,
			Severity:      severity,
			Waivable:      waivable,
			ExpectedValue: pgtype.Text{String: expected, Valid: expected != ""},
			ActualValue:   pgtype.Text{String: actual, Valid: actual != ""},
			Detail:        detail,
		})
	}

	// 1. Duplicate invoice check across active invoices of same supplier (non-waivable).
	dupCount, err := tx.Queries().CountDuplicateActiveInvoices(ctx, q.CountDuplicateActiveInvoicesParams{
		SupplierID:          inv.SupplierID,
		NormalizedInvoiceNo: inv.NormalizedInvoiceNo,
		ID:                  inv.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	if dupCount > 0 {
		if err := addIssue(pgtype.UUID{}, "INVOICE_DUPLICATE", "BLOCKING", false, "unique", inv.InvoiceNo, "Duplicate active invoice number for supplier"); err != nil {
			return command.Result{}, nil, err
		}
	}

	nextStatus := "READY_FOR_ACCEPTANCE"
	if poID == "" {
		if err := addIssue(pgtype.UUID{}, "NO_PO_LINK", "BLOCKING", false, "purchaseOrderId", "null", "Invoice is not linked to a purchase order"); err != nil {
			return command.Result{}, nil, err
		}
		nextStatus = "NEEDS_LINK"
	} else {
		po, perr := tx.Queries().LockPurchaseOrder(ctx, poID)
		if perr != nil {
			return command.Result{}, nil, perr
		}
		if po.SupplierID != inv.SupplierID {
			if err := addIssue(pgtype.UUID{}, "SUPPLIER_MISMATCH", "BLOCKING", false, po.SupplierID, inv.SupplierID, "Invoice supplier does not match linked PO supplier"); err != nil {
				return command.Result{}, nil, err
			}
		}
		if po.Status == "CLOSED" || po.Status == "CANCELLED" {
			return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
		}
		pendingRet, err := tx.Queries().CountPendingReturnsForPO(ctx, po.ID)
		if err != nil {
			return command.Result{}, nil, err
		}
		if pendingRet > 0 {
			if err := addIssue(pgtype.UUID{}, "RETURN_PENDING", "BLOCKING", false, "0", strconv.FormatInt(pendingRet, 10), "Pending supplier return blocks invoice acceptance"); err != nil {
				return command.Result{}, nil, err
			}
		}
		poLines, err := tx.Queries().ListPOLinesOrdered(ctx, po.CurrentRevisionID)
		if err != nil {
			return command.Result{}, nil, err
		}
		poLineByID := map[string]q.ListPOLinesOrderedRow{}
		poLineBySKU := map[string]q.ListPOLinesOrderedRow{}
		for _, pl := range poLines {
			poLineByID[pl.ID] = pl
			poLineBySKU[pl.SkuID] = pl
		}

		recLines, err := tx.Queries().ListEligibleReceiptLinesForPO(ctx, q.ListEligibleReceiptLinesForPOParams{
			ExcludeInvoiceID: inv.ID,
			PurchaseOrderID:  po.ID,
		})
		if err != nil {
			return command.Result{}, nil, err
		}
		type recPool struct {
			receiptLineID string
			remaining     int32
		}
		poolsByPOLine := map[string][]*recPool{}
		totalReceivedByPOLine := map[string]int32{}
		totalAlreadyBilledByPOLine := map[string]int64{}
		totalAcceptedByPOLine := map[string]int64{}
		unresolvedByPOLine := map[string]bool{}
		for _, rl := range recLines {
			totalAcceptedByPOLine[rl.PoLineID] += rl.AcceptedAllocatedPacks
			if rl.Unresolved {
				unresolvedByPOLine[rl.PoLineID] = true
			}
			if rl.EligiblePacks == 0 {
				continue
			}
			rem := int64(rl.EligiblePacks) - rl.AlreadyAllocatedPacks
			if rem < 0 {
				rem = 0
			}
			totalReceivedByPOLine[rl.PoLineID] += rl.EligiblePacks
			totalAlreadyBilledByPOLine[rl.PoLineID] += rl.AlreadyAllocatedPacks
			poolsByPOLine[rl.PoLineID] = append(poolsByPOLine[rl.PoLineID], &recPool{
				receiptLineID: rl.ReceiptLineID,
				remaining:     int32(rem),
			})
		}

		invLines, err := tx.Queries().ListInvoiceLinesByInvoice(ctx, inv.ID)
		if err != nil {
			return command.Result{}, nil, err
		}
		expectedShipping := int64(0)
		priorBilled := make(map[string]int64)
		shippingShares := shippingByLine(po.ShippingVnd, poLines)
		for _, il := range invLines {
			var pl q.ListPOLinesOrderedRow
			var found bool
			if il.PoLineID.Valid {
				pl, found = poLineByID[uuidVal(il.PoLineID)]
			} else {
				pl, found = poLineBySKU[il.SkuID]
			}
			if !found || pl.SkuID != il.SkuID {
				if err := addIssue(pgUUIDFromStr(il.ID), "SKU_MISMATCH", "BLOCKING", false, "PO SKU", il.SkuID, "Invoice line SKU does not match any PO line"); err != nil {
					return command.Result{}, nil, err
				}
				continue
			}

			if il.UnitPriceVnd != pl.UnitPriceVnd {
				if err := addIssue(pgUUIDFromStr(il.ID), "UNIT_PRICE_VARIANCE", "BLOCKING", false, strconv.FormatInt(pl.UnitPriceVnd, 10), strconv.FormatInt(il.UnitPriceVnd, 10), "Invoice unit price differs from PO snapshot unit price"); err != nil {
					return command.Result{}, nil, err
				}
			}
			if il.TaxBps != pl.TaxBps {
				if err := addIssue(pgUUIDFromStr(il.ID), "TAX_VARIANCE", "BLOCKING", false, strconv.FormatInt(int64(pl.TaxBps), 10), strconv.FormatInt(int64(il.TaxBps), 10), "Invoice tax BPS differs from PO snapshot"); err != nil {
					return command.Result{}, nil, err
				}
			}
			if il.BilledPacks > pl.QtyPacks {
				if err := addIssue(pgUUIDFromStr(il.ID), "QTY_OVER_PO", "BLOCKING", false, strconv.FormatInt(int64(pl.QtyPacks), 10), strconv.FormatInt(int64(il.BilledPacks), 10), "Billed packs exceed PO ordered packs"); err != nil {
					return command.Result{}, nil, err
				}
			}
			ordered, billed := int64(pl.QtyPacks), int64(il.BilledPacks)
			before := totalAcceptedByPOLine[pl.ID] + priorBilled[pl.ID]
			priorBilled[pl.ID] += billed
			if before+billed <= ordered {
				discount := proration(pl.DiscountVnd, ordered, before, billed)
				expectedShipping += proration(shippingShares[pl.ID], ordered, before, billed)
				if discount != il.DiscountVnd {
					if err := addIssue(pgUUIDFromStr(il.ID), "TOTAL_VARIANCE", "BLOCKING", false, strconv.FormatInt(discount, 10), strconv.FormatInt(il.DiscountVnd, 10), "Invoice discount differs from the prorated PO line discount"); err != nil {
						return command.Result{}, nil, err
					}
				}
			}

			pools := poolsByPOLine[pl.ID]
			if totalReceivedByPOLine[pl.ID] == 0 {
				code := "NO_ELIGIBLE_RECEIPT"
				if unresolvedByPOLine[pl.ID] {
					code = "QUARANTINE_PENDING"
				}
				if err := addIssue(pgUUIDFromStr(il.ID), code, "BLOCKING", false, strconv.FormatInt(int64(il.BilledPacks), 10), "0", "No posted invoice-eligible goods receipt exists for PO line"); err != nil {
					return command.Result{}, nil, err
				}
				continue
			}

			need := il.BilledPacks
			for _, pool := range pools {
				if need <= 0 || pool.remaining <= 0 {
					continue
				}
				take := need
				if pool.remaining < take {
					take = pool.remaining
				}
				if err := tx.Queries().InsertInvoiceAllocation(ctx, q.InsertInvoiceAllocationParams{
					TenantID:       tx.ID(),
					InvoiceID:      inv.ID,
					InvoiceLineID:  il.ID,
					PoLineID:       pl.ID,
					ReceiptLineID:  pool.receiptLineID,
					AllocatedPacks: take,
				}); err != nil {
					return command.Result{}, nil, err
				}
				pool.remaining -= take
				need -= take
			}
			if need > 0 {
				if totalAlreadyBilledByPOLine[pl.ID] > 0 && int64(il.BilledPacks) <= int64(totalReceivedByPOLine[pl.ID]) {
					if err := addIssue(pgUUIDFromStr(il.ID), "ALREADY_BILLED", "BLOCKING", false, "unbilled receipt qty", strconv.FormatInt(int64(il.BilledPacks), 10), "Received packs were already billed on another active invoice"); err != nil {
						return command.Result{}, nil, err
					}
				} else {
					if err := addIssue(pgUUIDFromStr(il.ID), "QTY_OVER_RECEIPT", "BLOCKING", false, strconv.FormatInt(int64(totalReceivedByPOLine[pl.ID]), 10), strconv.FormatInt(int64(il.BilledPacks), 10), "Billed packs exceed eligible accepted receipt packs"); err != nil {
						return command.Result{}, nil, err
					}
				}
			}
		}

		if inv.ShippingVnd != expectedShipping {
			if err := addIssue(pgtype.UUID{}, "TOTAL_VARIANCE", "BLOCKING", false, strconv.FormatInt(expectedShipping, 10), strconv.FormatInt(inv.ShippingVnd, 10), "Invoice shipping differs from the prorated PO shipping"); err != nil {
				return command.Result{}, nil, err
			}
		}
		if blockingCount > 0 {
			nextStatus = "EXCEPTION"
		}
	}

	upd, err := tx.Queries().UpdateSupplierInvoiceState(ctx, q.UpdateSupplierInvoiceStateParams{
		PurchaseOrderID:    pgUUIDFromStr(poID),
		Status:             nextStatus,
		BlockingIssueCount: blockingCount,
		AcceptedBy:         pgtype.UUID{},
		ID:                 inv.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "supplier_invoice.reconciled.v1", "SUPPLIER_INVOICE", inv.ID, upd.Version, nil, nil, tp, map[string]any{
		"invoice_id":           inv.ID,
		"invoice_no":           inv.InvoiceNo,
		"supplier_id":          inv.SupplierID,
		"invoice_status":       nextStatus,
		"blocking_issue_count": blockingCount,
		"total_vnd":            strconv.FormatInt(inv.TotalVnd, 10),
		"payment_initiated":    false,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := loadInvoiceDetail(ctx, tx, inv.ID)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func resolveIssue(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ResolveIssueInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 || (in.Action != "WAIVE" && in.Action != "REJECT_INVOICE") {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	inv, err := tx.Queries().LockSupplierInvoice(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if inv.Version != req.Version {
		return command.Result{}, command.Stale(inv.Version)
	}
	if inv.Status == "ACCEPTED" || inv.Status == "REJECTED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	iss, err := tx.Queries().LockReconciliationIssue(ctx, q.LockReconciliationIssueParams{
		ID:        req.MappingID,
		InvoiceID: inv.ID,
	})
	if err != nil {
		return command.Result{}, err
	}
	if iss.Status != "OPEN" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if in.Action == "WAIVE" {
		if !iss.Waivable {
			// AT-26: Non-waivable hard identity/qty/duplicate issues can NEVER be waived.
			return command.Result{}, command.Problem("ISSUE_NOT_WAIVABLE", 422)
		}
		if err := tx.Queries().ResolveReconciliationIssue(ctx, q.ResolveReconciliationIssueParams{
			Status:           "WAIVED",
			ResolvedBy:       pgUUIDFromStr(req.Actor),
			ResolutionReason: pgtype.Text{String: in.Reason, Valid: true},
			ID:               iss.ID,
		}); err != nil {
			return command.Result{}, err
		}
		rem, err := tx.Queries().CountOpenBlockingIssuesForInvoice(ctx, inv.ID)
		if err != nil {
			return command.Result{}, err
		}
		nextStatus := inv.Status
		if rem == 0 {
			nextStatus = "READY_FOR_ACCEPTANCE"
		}
		if _, err := tx.Queries().UpdateSupplierInvoiceState(ctx, q.UpdateSupplierInvoiceStateParams{
			PurchaseOrderID:    inv.PurchaseOrderID,
			Status:             nextStatus,
			BlockingIssueCount: int32(rem),
			AcceptedBy:         pgtype.UUID{},
			ID:                 inv.ID,
		}); err != nil {
			return command.Result{}, err
		}
	} else {
		if err := tx.Queries().ResolveReconciliationIssue(ctx, q.ResolveReconciliationIssueParams{
			Status:           "RESOLVED",
			ResolvedBy:       pgUUIDFromStr(req.Actor),
			ResolutionReason: pgtype.Text{String: in.Reason, Valid: true},
			ID:               iss.ID,
		}); err != nil {
			return command.Result{}, err
		}
		if _, err := tx.Queries().UpdateSupplierInvoiceState(ctx, q.UpdateSupplierInvoiceStateParams{
			PurchaseOrderID:    inv.PurchaseOrderID,
			Status:             "REJECTED",
			BlockingIssueCount: inv.BlockingIssueCount,
			AcceptedBy:         pgtype.UUID{},
			ID:                 inv.ID,
		}); err != nil {
			return command.Result{}, err
		}
	}
	return loadInvoiceDetail(ctx, tx, inv.ID)
}

func acceptInvoice(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in ReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}
	inv, err := tx.Queries().LockSupplierInvoice(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if inv.Version != req.Version {
		return command.Result{}, nil, command.Stale(inv.Version)
	}
	if inv.Status != "READY_FOR_ACCEPTANCE" {
		return command.Result{}, nil, command.Problem("RECONCILIATION_BLOCKED", 422)
	}
	openBlockers, err := tx.Queries().CountOpenBlockingIssuesForInvoice(ctx, inv.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if openBlockers > 0 {
		return command.Result{}, nil, command.Problem("RECONCILIATION_BLOCKED", 422)
	}
	if err := validateCurrentAllocations(ctx, tx, inv); err != nil {
		return command.Result{}, nil, err
	}
	upd, err := tx.Queries().UpdateSupplierInvoiceState(ctx, q.UpdateSupplierInvoiceStateParams{
		PurchaseOrderID:    inv.PurchaseOrderID,
		Status:             "ACCEPTED",
		BlockingIssueCount: 0,
		AcceptedBy:         pgUUIDFromStr(req.Actor),
		ID:                 inv.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "supplier_invoice.reconciled.v1", "SUPPLIER_INVOICE", inv.ID, upd.Version, nil, nil, tp, map[string]any{
		"invoice_id":           inv.ID,
		"invoice_no":           inv.InvoiceNo,
		"supplier_id":          inv.SupplierID,
		"invoice_status":       "ACCEPTED",
		"blocking_issue_count": 0,
		"total_vnd":            strconv.FormatInt(inv.TotalVnd, 10),
		"payment_initiated":    false,
	})
	if err != nil {
		return command.Result{}, nil, err
	}
	res, err := loadInvoiceDetail(ctx, tx, inv.ID)
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}

func rejectInvoice(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	var in ReasonInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	inv, err := tx.Queries().LockSupplierInvoice(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	if inv.Version != req.Version {
		return command.Result{}, command.Stale(inv.Version)
	}
	if inv.Status == "ACCEPTED" || inv.Status == "REJECTED" {
		return command.Result{}, command.Problem("INVALID_STATE", 409)
	}
	if err := tx.Queries().DeleteInvoiceAllocationsByInvoice(ctx, inv.ID); err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().UpdateSupplierInvoiceState(ctx, q.UpdateSupplierInvoiceStateParams{
		PurchaseOrderID:    inv.PurchaseOrderID,
		Status:             "REJECTED",
		BlockingIssueCount: inv.BlockingIssueCount,
		AcceptedBy:         pgtype.UUID{},
		ID:                 inv.ID,
	}); err != nil {
		return command.Result{}, err
	}
	return loadInvoiceDetail(ctx, tx, inv.ID)
}

func loadInvoiceDetail(ctx context.Context, tx *db.TenantTx, invID string) (command.Result, error) {
	inv, err := tx.Queries().GetSupplierInvoiceByID(ctx, invID)
	if err != nil {
		return command.Result{}, err
	}
	lRows, err := tx.Queries().ListInvoiceLinesByInvoice(ctx, invID)
	if err != nil {
		return command.Result{}, err
	}
	lines := make([]InvoiceLineView, 0, len(lRows))
	for _, l := range lRows {
		lines = append(lines, InvoiceLineView{
			ID: l.ID, InvoiceID: l.InvoiceID, LineNo: l.LineNo, SkuID: l.SkuID, SkuCode: l.SkuCode, SkuName: l.SkuName,
			PoLineID: uuidPtr(l.PoLineID), BilledPacks: l.BilledPacks, UnitPriceVnd: strconv.FormatInt(l.UnitPriceVnd, 10),
			TaxBps: l.TaxBps, DiscountVnd: strconv.FormatInt(l.DiscountVnd, 10),
			LineSubtotalVnd: strconv.FormatInt(l.LineSubtotalVnd, 10), LineNetVnd: strconv.FormatInt(l.LineNetVnd, 10),
			LineTaxVnd: strconv.FormatInt(l.LineTaxVnd, 10), LineTotalVnd: strconv.FormatInt(l.LineTotalVnd, 10),
			Notes: textPtr(l.Notes),
		})
	}
	aRows, err := tx.Queries().ListInvoiceAllocationsByInvoice(ctx, invID)
	if err != nil {
		return command.Result{}, err
	}
	allocs := make([]InvoiceAllocationView, 0, len(aRows))
	for _, a := range aRows {
		allocs = append(allocs, InvoiceAllocationView{
			ID: a.ID, InvoiceLineID: a.InvoiceLineID, PoLineID: a.PoLineID, ReceiptLineID: a.ReceiptLineID, AllocatedPacks: a.AllocatedPacks,
		})
	}
	iRows, err := tx.Queries().ListReconciliationIssuesByInvoice(ctx, invID)
	if err != nil {
		return command.Result{}, err
	}
	issues := make([]ReconciliationIssueView, 0, len(iRows))
	for _, iss := range iRows {
		issues = append(issues, ReconciliationIssueView{
			ID: iss.ID, InvoiceID: iss.InvoiceID, InvoiceLineID: uuidPtr(iss.InvoiceLineID), IssueCode: iss.IssueCode,
			Severity: iss.Severity, Waivable: iss.Waivable, Status: iss.Status, ExpectedValue: textPtr(iss.ExpectedValue),
			ActualValue: textPtr(iss.ActualValue), Detail: iss.Detail, ResolvedBy: uuidPtr(iss.ResolvedBy),
			ResolutionReason: textPtr(iss.ResolutionReason), ResolvedAt: tsPtr(iss.ResolvedAt),
		})
	}
	return command.Item(inv.ID, inv.Version, SupplierInvoiceDetailView{
		Invoice:     invViewFromGet(inv),
		Lines:       lines,
		Allocations: allocs,
		Issues:      issues,
	})
}

func invViewFromGet(r q.GetSupplierInvoiceByIDRow) SupplierInvoiceView {
	return buildInvView(r.ID, r.Version, r.InvoiceNo, r.NormalizedInvoiceNo, r.SupplierID, r.SupplierName, r.PurchaseOrderID, r.SourceDocumentID, r.InvoiceDate, r.Status, r.Currency, r.SubtotalVnd, r.DiscountVnd, r.NetTotalVnd, r.TaxVnd, r.ShippingVnd, r.TotalVnd, r.BlockingIssueCount, r.PaymentInitiated, r.CreatedBy, r.AcceptedBy, r.AcceptedAt, r.Notes, r.CreatedAt, r.UpdatedAt)
}

func invViewFromList(r q.ListSupplierInvoicesRow) SupplierInvoiceView {
	return buildInvView(r.ID, r.Version, r.InvoiceNo, r.NormalizedInvoiceNo, r.SupplierID, r.SupplierName, r.PurchaseOrderID, r.SourceDocumentID, r.InvoiceDate, r.Status, r.Currency, r.SubtotalVnd, r.DiscountVnd, r.NetTotalVnd, r.TaxVnd, r.ShippingVnd, r.TotalVnd, r.BlockingIssueCount, r.PaymentInitiated, r.CreatedBy, r.AcceptedBy, r.AcceptedAt, r.Notes, r.CreatedAt, r.UpdatedAt)
}

func buildInvView(id string, ver int64, invNo, normNo, supID, supName string, poID, srcDoc pgtype.UUID, invDate pgtype.Date, status, cur string, sub, disc, net, tax, ship, tot int64, blockers int32, payInit bool, createdBy string, accBy pgtype.UUID, accAt pgtype.Timestamptz, notes pgtype.Text, createdAt, updatedAt pgtype.Timestamptz) SupplierInvoiceView {
	return SupplierInvoiceView{
		ID: id, Version: ver, InvoiceNo: invNo, NormalizedInvoiceNo: normNo, SupplierID: supID, SupplierName: supName,
		PurchaseOrderID: uuidPtr(poID), SourceDocumentID: uuidPtr(srcDoc), InvoiceDate: dateStr(invDate), Status: status,
		Currency: cur, SubtotalVnd: strconv.FormatInt(sub, 10), DiscountVnd: strconv.FormatInt(disc, 10),
		NetTotalVnd: strconv.FormatInt(net, 10), TaxVnd: strconv.FormatInt(tax, 10), ShippingVnd: strconv.FormatInt(ship, 10),
		TotalVnd: strconv.FormatInt(tot, 10), BlockingIssueCount: blockers, PaymentInitiated: payInit,
		CreatedBy: createdBy, AcceptedBy: uuidPtr(accBy), AcceptedAt: tsPtr(accAt), Notes: textPtr(notes),
		CreatedAt: tsStr(createdAt), UpdatedAt: tsStr(updatedAt),
	}
}

func parseVND(s string) (money.VndAmount, error) {
	s = strings.TrimSpace(s)
	if !vndPattern.MatchString(s) {
		return 0, command.Problem("INVALID", 422)
	}
	n, err := strconv.ParseInt(s, 10, 64)
	if err != nil || n < 0 {
		return 0, command.Problem("INVALID", 422)
	}
	return money.VndAmount(n), nil
}

func toPGText(s *string) pgtype.Text {
	if s == nil || strings.TrimSpace(*s) == "" {
		return pgtype.Text{}
	}
	return pgtype.Text{String: strings.TrimSpace(*s), Valid: true}
}

func textPtr(t pgtype.Text) *string {
	if !t.Valid {
		return nil
	}
	s := t.String
	return &s
}

func uuidPtr(u pgtype.UUID) *string {
	if !u.Valid {
		return nil
	}
	s := uuid.UUID(u.Bytes).String()
	return &s
}

func uuidVal(u pgtype.UUID) string {
	if !u.Valid {
		return ""
	}
	return uuid.UUID(u.Bytes).String()
}

func pgUUIDFromStr(s string) pgtype.UUID {
	u, err := uuid.Parse(s)
	if err != nil {
		return pgtype.UUID{}
	}
	return pgtype.UUID{Bytes: u, Valid: true}
}

func pgUUIDFromPtr(s *string) pgtype.UUID {
	if s == nil || *s == "" {
		return pgtype.UUID{}
	}
	return pgUUIDFromStr(*s)
}

func dateStr(d pgtype.Date) string {
	if !d.Valid {
		return ""
	}
	return d.Time.UTC().Format(time.DateOnly)
}

func tsPtr(t pgtype.Timestamptz) *string {
	if !t.Valid {
		return nil
	}
	s := t.Time.UTC().Format(time.RFC3339)
	return &s
}

func tsStr(t pgtype.Timestamptz) string {
	if !t.Valid {
		return ""
	}
	return t.Time.UTC().Format(time.RFC3339)
}
