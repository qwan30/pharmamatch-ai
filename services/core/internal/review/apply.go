package review

import (
	"context"
	"errors"
	"fmt"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/invoicing"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/procurement"
)

type DocumentApplyInput struct {
	Reason      string  `json:"reason"`
	ValidFrom   *string `json:"validFrom"`
	ValidTo     *string `json:"validTo"`
	LeadDays    *int32  `json:"leadDays"`
	ShippingVnd *string `json:"shippingVnd"`
	QuoteDate   *string `json:"quoteDate"`
	WarehouseID *string `json:"warehouseId"`
	NeedByDate  *string `json:"needByDate"`
	PoID        *string `json:"poId"`
	InvoiceNo   *string `json:"invoiceNo"`
	InvoiceDate *string `json:"invoiceDate"`
}

type DocumentApplyResultView struct {
	DocumentID               string   `json:"documentId"`
	DocumentStatus           string   `json:"documentStatus"`
	DeclaredType             string   `json:"declaredType"`
	AppliedRowCount          int64    `json:"appliedRowCount"`
	ExcludedRowCount         int64    `json:"excludedRowCount"`
	CreatedOfferIDs          []string `json:"createdOfferIds"`
	UpdatedOfferIDs          []string `json:"updatedOfferIds"`
	AlreadyApplied           bool     `json:"alreadyApplied"`
	CreatedPurchaseRequestID *string  `json:"createdPurchaseRequestId,omitempty"`
	CreatedInvoiceID         *string  `json:"createdInvoiceId,omitempty"`
}

func applyDocument(ctx context.Context, tx *db.TenantTx, req command.Request, traceparent string) (command.Result, []events.Event, error) {
	var in DocumentApplyInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, nil, err
	}
	in.Reason = strings.TrimSpace(in.Reason)
	if in.Reason == "" || utf8.RuneCountInString(in.Reason) > 500 {
		return command.Result{}, nil, command.Problem("INVALID", 422)
	}

	doc, err := tx.Queries().GetDocumentForUpdate(ctx, req.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if doc.Version != req.Version {
		return command.Result{}, nil, command.Stale(doc.Version)
	}

	// Idempotent zero-duplicate replay on an already-APPLIED document.
	if doc.Status == "APPLIED" {
		existingOffers, oerr := tx.Queries().ListOfferIDsAppliedFromDocument(ctx, pgUUIDFromStr(doc.ID))
		if oerr != nil {
			return command.Result{}, nil, oerr
		}
		if existingOffers == nil {
			existingOffers = []string{}
		}
		rows, rerr := tx.Queries().ListCurrentDocumentRowsForApply(ctx, doc.ID)
		if rerr != nil {
			return command.Result{}, nil, rerr
		}
		var appliedCount, excludedCount int64
		for _, r := range rows {
			if (r.Decision.String == "AUTO_MATCHED" || r.Decision.String == "MANUAL_MATCHED") && r.SelectedSkuID.Valid {
				appliedCount++
			} else if r.Decision.String == "EXCLUDED" || r.Disposition == "EXCLUDED" {
				excludedCount++
			}
		}
		var existingPRID, existingInvID *string
		if doc.DeclaredType == "PURCHASE_LIST" {
			if prRow, perr := tx.Queries().GetPurchaseRequestBySourceDocument(ctx, pgUUIDFromStr(doc.ID)); perr == nil {
				pid := prRow.ID
				existingPRID = &pid
			}
		}
		if doc.DeclaredType == "SUPPLIER_INVOICE" {
			if invRow, ierr := tx.Queries().GetSupplierInvoiceBySourceDocument(ctx, pgUUIDFromStr(doc.ID)); ierr == nil {
				iid := invRow.ID
				existingInvID = &iid
			}
		}
		res, ierr := command.Item(doc.ID, doc.Version, DocumentApplyResultView{
			DocumentID:               doc.ID,
			DocumentStatus:           doc.Status,
			DeclaredType:             doc.DeclaredType,
			AppliedRowCount:          appliedCount,
			ExcludedRowCount:         excludedCount,
			CreatedOfferIDs:          existingOffers,
			UpdatedOfferIDs:          []string{},
			AlreadyApplied:           true,
			CreatedPurchaseRequestID: existingPRID,
			CreatedInvoiceID:         existingInvID,
		})
		return res, nil, ierr
	}

	if doc.Status != "READY" && doc.Status != "NEEDS_REVIEW" {
		return command.Result{}, nil, command.Problem("INVALID_STATE", 409)
	}

	unresolved, err := tx.Queries().CountUnresolvedReviewTasksForDocument(ctx, doc.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	if unresolved > 0 {
		return command.Result{}, nil, command.Problem("UNRESOLVED_REVIEW_TASKS", 422)
	}

	rows, err := tx.Queries().ListCurrentDocumentRowsForApply(ctx, doc.ID)
	if err != nil {
		return command.Result{}, nil, err
	}
	var matchedRows []q.ListCurrentDocumentRowsForApplyRow
	var excludedCount int64
	for _, r := range rows {
		if (r.Decision.String == "AUTO_MATCHED" || r.Decision.String == "MANUAL_MATCHED") && r.SelectedSkuID.Valid && r.SelectedSkuRevisionID.Valid {
			matchedRows = append(matchedRows, r)
		} else if r.Decision.String == "EXCLUDED" || r.Disposition == "EXCLUDED" {
			excludedCount++
		}
	}
	if len(matchedRows) == 0 {
		return command.Result{}, nil, command.Problem("ALL_ROWS_EXCLUDED", 422)
	}

	createdOfferIDs := []string{}
	updatedOfferIDs := []string{}
	var createdPurchaseRequestID, createdInvoiceID *string

	if doc.DeclaredType == "SUPPLIER_QUOTE" {
		if !doc.SupplierID.Valid {
			return command.Result{}, nil, command.Problem("SUPPLIER_REQUIRED", 422)
		}
		supplierID := uuidVal(doc.SupplierID)
		sup, serr := tx.Queries().GetSupplierLeadDays(ctx, supplierID)
		if serr != nil {
			return command.Result{}, nil, serr
		}
		if sup.Status != "ACTIVE" {
			return command.Result{}, nil, command.Problem("SUPPLIER_INACTIVE", 409)
		}

		validFrom := time.Now().UTC().Truncate(24 * time.Hour)
		if in.ValidFrom != nil && strings.TrimSpace(*in.ValidFrom) != "" {
			parsed, perr := time.Parse(time.DateOnly, strings.TrimSpace(*in.ValidFrom))
			if perr != nil {
				return command.Result{}, nil, command.Problem("INVALID", 422)
			}
			validFrom = parsed
		}
		validTo := validFrom.AddDate(0, 0, 30)
		if in.ValidTo != nil && strings.TrimSpace(*in.ValidTo) != "" {
			parsed, perr := time.Parse(time.DateOnly, strings.TrimSpace(*in.ValidTo))
			if perr != nil || parsed.Before(validFrom) {
				return command.Result{}, nil, command.Problem("INVALID", 422)
			}
			validTo = parsed
		}
		leadDays := sup.LeadDays
		if in.LeadDays != nil {
			if *in.LeadDays < 0 || *in.LeadDays > 365 {
				return command.Result{}, nil, command.Problem("INVALID", 422)
			}
			leadDays = *in.LeadDays
		}
		var shippingVnd pgtype.Int8
		if in.ShippingVnd != nil && strings.TrimSpace(*in.ShippingVnd) != "" {
			parsedShipping, serr := strconv.ParseInt(strings.TrimSpace(*in.ShippingVnd), 10, 64)
			if serr != nil || parsedShipping < 0 {
				return command.Result{}, nil, command.Problem("INVALID", 422)
			}
			shippingVnd = pgtype.Int8{Int64: parsedShipping, Valid: true}
		}
		if in.QuoteDate != nil && strings.TrimSpace(*in.QuoteDate) != "" {
			quoteDateStr := strings.TrimSpace(*in.QuoteDate)
			if _, qerr := time.Parse(time.DateOnly, quoteDateStr); qerr != nil {
				return command.Result{}, nil, command.Problem("INVALID", 422)
			}
			runs, rerr := tx.Queries().ListDocumentRuns(ctx, doc.ID)
			if rerr != nil {
				return command.Result{}, nil, rerr
			}
			for _, run := range runs {
				if !run.IsCurrent {
					continue
				}
				hdrs, herr := tx.Queries().ListDocumentHeadersByRun(ctx, run.ID)
				if herr != nil {
					return command.Result{}, nil, herr
				}
				hdrParams := q.InsertDocumentHeaderParams{
					TenantID:      tx.ID(),
					DocumentID:    doc.ID,
					RunID:         run.ID,
					RevisionNo:    1,
					DocumentType:  doc.DeclaredType,
					IssueDate:     pgtype.Text{String: quoteDateStr, Valid: true},
					EvidenceIds:   []string{},
					Provenance:    "USER_VERIFIED",
					ConfidenceBps: 10000,
				}
				if len(hdrs) > 0 {
					latest := hdrs[0]
					hdrParams.RevisionNo = latest.RevisionNo + 1
					hdrParams.DocumentType = latest.DocumentType
					hdrParams.SupplierName = latest.SupplierName
					hdrParams.ReferenceNo = latest.ReferenceNo
					hdrParams.ValidUntil = latest.ValidUntil
					hdrParams.Currency = latest.Currency
					hdrParams.NetTotalVnd = latest.NetTotalVnd
					hdrParams.TaxTotalVnd = latest.TaxTotalVnd
					hdrParams.GrossTotalVnd = latest.GrossTotalVnd
					if latest.EvidenceIds != nil {
						hdrParams.EvidenceIds = latest.EvidenceIds
					}
				}
				if _, ierr := tx.Queries().InsertDocumentHeader(ctx, hdrParams); ierr != nil {
					return command.Result{}, nil, ierr
				}
				break
			}
		}

		for _, row := range matchedRows {
			skuID := uuidVal(row.SelectedSkuID)
			sku, skerr := tx.Queries().GetCurrentSkuForGateEval(ctx, skuID)
			if skerr != nil {
				return command.Result{}, nil, skerr
			}
			if sku.Status != "ACTIVE" {
				return command.Result{}, nil, command.Problem("SKU_INACTIVE", 409)
			}
			offerKey := strings.TrimSpace(textVal(row.SupplierSku))
			if offerKey == "" {
				offerKey = sku.SkuCode
			}
			if len(offerKey) > 160 {
				offerKey = offerKey[:160]
			}
			priceVnd := int64(0)
			if row.UnitPriceVnd.Valid && row.UnitPriceVnd.Int64 >= 0 {
				priceVnd = row.UnitPriceVnd.Int64
			}
			taxBps := int32(0)
			if row.TaxBps.Valid && row.TaxBps.Int32 >= 0 && row.TaxBps.Int32 <= 10000 {
				taxBps = row.TaxBps.Int32
			}
			source := fmt.Sprintf("document:%s:row:%s", doc.ID, row.RowID)
			if len(source) > 160 {
				source = source[:160]
			}

			revID := uuid.NewString()
			existing, ferr := tx.Queries().FindSupplierOfferByKey(ctx, q.FindSupplierOfferByKeyParams{
				SupplierID: supplierID,
				Upper:      offerKey,
			})
			switch {
			case ferr == nil && existing.SkuID == sku.SkuID:
				nextVer := existing.Version + 1
				if _, uerr := tx.Queries().UpdateOffer(ctx, q.UpdateOfferParams{
					CurrentRevisionID: revID,
					Status:            "ACTIVE",
					ID:                existing.ID,
					Version:           existing.Version,
				}); uerr != nil {
					return command.Result{}, nil, uerr
				}
				if aerr := tx.Queries().AddOfferRevisionWithProvenance(ctx, q.AddOfferRevisionWithProvenanceParams{
					ID:                    revID,
					TenantID:              tx.ID(),
					OfferID:               existing.ID,
					RevisionNo:            nextVer,
					SkuID:                 sku.SkuID,
					SkuRevisionID:         sku.SkuRevisionID,
					OrderUnit:             sku.OrderUnit,
					BaseUnitsPerOrderPack: sku.BaseUnitsPerOrderPack,
					PriceVndPerOrderPack:  priceVnd,
					TaxBps:                taxBps,
					DiscountVnd:           0,
					ShippingVnd:           shippingVnd,
					Moq:                   1,
					AvailableQtySnapshot:  row.QtyPacks,
					ValidFrom:             pgtype.Date{Time: validFrom, Valid: true},
					ValidTo:               pgtype.Date{Time: validTo, Valid: true},
					LeadDays:              leadDays,
					Source:                source,
					CreatedBy:             req.Actor,
					SourceDocumentID:      pgUUIDFromStr(doc.ID),
					SourceRowID:           pgUUIDFromStr(row.RowID),
				}); aerr != nil {
					return command.Result{}, nil, aerr
				}
				updatedOfferIDs = append(updatedOfferIDs, existing.ID)
			case errors.Is(ferr, pgx.ErrNoRows) || ferr == nil:
				if ferr == nil {
					offerKey = fmt.Sprintf("%s-%s", offerKey, sku.SkuCode)
					if len(offerKey) > 160 {
						offerKey = offerKey[:160]
					}
				}
				offerID, aerr := tx.Queries().AddOffer(ctx, q.AddOfferParams{
					TenantID:          tx.ID(),
					SupplierID:        supplierID,
					SkuID:             sku.SkuID,
					OfferKey:          offerKey,
					CurrentRevisionID: revID,
					Status:            "ACTIVE",
					CreatedBy:         req.Actor,
				})
				if aerr != nil {
					return command.Result{}, nil, aerr
				}
				if rerr := tx.Queries().AddOfferRevisionWithProvenance(ctx, q.AddOfferRevisionWithProvenanceParams{
					ID:                    revID,
					TenantID:              tx.ID(),
					OfferID:               offerID,
					RevisionNo:            1,
					SkuID:                 sku.SkuID,
					SkuRevisionID:         sku.SkuRevisionID,
					OrderUnit:             sku.OrderUnit,
					BaseUnitsPerOrderPack: sku.BaseUnitsPerOrderPack,
					PriceVndPerOrderPack:  priceVnd,
					TaxBps:                taxBps,
					DiscountVnd:           0,
					ShippingVnd:           shippingVnd,
					Moq:                   1,
					AvailableQtySnapshot:  row.QtyPacks,
					ValidFrom:             pgtype.Date{Time: validFrom, Valid: true},
					ValidTo:               pgtype.Date{Time: validTo, Valid: true},
					LeadDays:              leadDays,
					Source:                source,
					CreatedBy:             req.Actor,
					SourceDocumentID:      pgUUIDFromStr(doc.ID),
					SourceRowID:           pgUUIDFromStr(row.RowID),
				}); rerr != nil {
					return command.Result{}, nil, rerr
				}
				createdOfferIDs = append(createdOfferIDs, offerID)
			default:
				return command.Result{}, nil, ferr
			}
		}
	}

	if doc.DeclaredType == "PURCHASE_LIST" {
		prLines := make([]procurement.DocumentPRLine, 0, len(matchedRows))
		for _, row := range matchedRows {
			skuID := uuidVal(row.SelectedSkuID)
			sku, skerr := tx.Queries().GetCurrentSkuForGateEval(ctx, skuID)
			if skerr != nil {
				return command.Result{}, nil, skerr
			}
			if sku.Status != "ACTIVE" {
				return command.Result{}, nil, command.Problem("SKU_INACTIVE", 409)
			}
			qty := int32(1)
			if row.QtyPacks.Valid && row.QtyPacks.Int32 > 0 {
				qty = row.QtyPacks.Int32
			}
			prLines = append(prLines, procurement.DocumentPRLine{
				SkuID:          sku.SkuID,
				SkuRevisionID:  sku.SkuRevisionID,
				OrderUnit:      sku.OrderUnit,
				BaseUnitsPack:  sku.BaseUnitsPerOrderPack,
				RequestedPacks: qty,
				SourceRowID:    row.RowID,
			})
		}
		prID, prerr := procurement.CreatePurchaseRequestFromDocument(ctx, tx, req.Actor, doc.ID, doc.Filename, in.WarehouseID, in.NeedByDate, prLines)
		if prerr != nil {
			return command.Result{}, nil, prerr
		}
		createdPurchaseRequestID = &prID
	}

	if doc.DeclaredType == "SUPPLIER_INVOICE" {
		if !doc.SupplierID.Valid {
			return command.Result{}, nil, command.Problem("SUPPLIER_REQUIRED", 422)
		}
		invLines := make([]invoicing.DocumentInvoiceLine, 0, len(matchedRows))
		for _, row := range matchedRows {
			qty := int32(1)
			if row.QtyPacks.Valid && row.QtyPacks.Int32 > 0 {
				qty = row.QtyPacks.Int32
			}
			price := int64(0)
			if row.UnitPriceVnd.Valid && row.UnitPriceVnd.Int64 >= 0 {
				price = row.UnitPriceVnd.Int64
			}
			taxBps := int32(0)
			if row.TaxBps.Valid && row.TaxBps.Int32 >= 0 && row.TaxBps.Int32 <= 10000 {
				taxBps = row.TaxBps.Int32
			}
			invLines = append(invLines, invoicing.DocumentInvoiceLine{
				SkuID:        uuidVal(row.SelectedSkuID),
				BilledPacks:  qty,
				UnitPriceVnd: price,
				TaxBps:       taxBps,
			})
		}
		invID, ierr := invoicing.CreateSupplierInvoiceFromDocument(ctx, tx, req.Actor, doc.ID, uuidVal(doc.SupplierID), in.PoID, in.InvoiceNo, in.InvoiceDate, invLines)
		if ierr != nil {
			return command.Result{}, nil, ierr
		}
		createdInvoiceID = &invID
	}

	updDoc, err := tx.Queries().UpdateDocumentStatus(ctx, q.UpdateDocumentStatusParams{
		Status:          "APPLIED",
		RejectionReason: pgtype.Text{},
		RetentionState:  "ACTIVE",
		ID:              doc.ID,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "document.applied.v1", "DOCUMENT", updDoc.ID, updDoc.Version, nil, nil, tp, map[string]any{
		"document_id":        updDoc.ID,
		"declared_type":      doc.DeclaredType,
		"applied_row_count":  int64(len(matchedRows)),
		"excluded_row_count": excludedCount,
	})
	if err != nil {
		return command.Result{}, nil, err
	}

	res, err := command.Item(updDoc.ID, updDoc.Version, DocumentApplyResultView{
		DocumentID:               updDoc.ID,
		DocumentStatus:           updDoc.Status,
		DeclaredType:             doc.DeclaredType,
		AppliedRowCount:          int64(len(matchedRows)),
		ExcludedRowCount:         excludedCount,
		CreatedOfferIDs:          createdOfferIDs,
		UpdatedOfferIDs:          updatedOfferIDs,
		AlreadyApplied:           false,
		CreatedPurchaseRequestID: createdPurchaseRequestID,
		CreatedInvoiceID:         createdInvoiceID,
	})
	return res, []events.Event{outbox.ToSSEEvent(obRow)}, err
}
