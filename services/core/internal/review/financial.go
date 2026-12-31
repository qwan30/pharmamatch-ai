package review

import (
	"context"
	"encoding/json"
	"fmt"
	"slices"
	"strings"

	"pharmamatch/core/internal/documents"
	"pharmamatch/core/internal/matching"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type reviewRun struct {
	id      string
	anchors documents.RowEvidence
	issues  []documents.ExtractionIssue
}

func currentReviewRun(ctx context.Context, tx *db.TenantTx, doc q.GetDocumentForUpdateRow) (reviewRun, error) {
	runs, err := tx.Queries().ListDocumentRuns(ctx, doc.ID)
	if err != nil {
		return reviewRun{}, err
	}
	for _, r := range runs {
		if !r.IsCurrent {
			continue
		}
		var anchors []documents.EvidenceAnchor
		var issues []documents.ExtractionIssue
		var flags []string
		if r.Status != "QUEUED_FOR_MATCH" || json.Unmarshal(r.PromptInjectionFlags, &flags) != nil || len(flags) > 0 || json.Unmarshal(r.Issues, &issues) != nil || json.Unmarshal(r.EvidenceAnchors, &anchors) != nil {
			break
		}
		for _, issue := range issues {
			if issue.Severity == "BLOCKING" && !strings.HasPrefix(issue.Scope, "row:") {
				return reviewRun{}, command.Problem("INVALID_STATE", 409)
			}
		}
		return reviewRun{id: r.ID, anchors: documents.NewRowEvidence(anchors, textVal(doc.Sha256)), issues: issues}, nil
	}
	return reviewRun{}, command.Problem("INVALID_STATE", 409)
}

func lockReviewRow(ctx context.Context, tx *db.TenantTx, task q.LockReviewTaskWithClockRow) (q.GetDocumentForUpdateRow, q.GetExtractedRowByIDRow, reviewRun, error) {
	doc, err := tx.Queries().GetDocumentForUpdate(ctx, task.DocumentID)
	if err != nil {
		return doc, q.GetExtractedRowByIDRow{}, reviewRun{}, err
	}
	row, err := tx.Queries().GetExtractedRowByID(ctx, task.RowID)
	if err != nil {
		return doc, row, reviewRun{}, err
	}
	run, err := currentReviewRun(ctx, tx, doc)
	if err != nil {
		return doc, row, run, err
	}
	if doc.Status != "NEEDS_REVIEW" || row.DocumentID != doc.ID || row.RunID != run.id || task.RowRevisionID != row.RowRevisionID {
		return doc, row, run, command.Problem("INVALID_STATE", 409)
	}
	rows, err := tx.Queries().ListExtractedRowsByRun(ctx, run.id)
	if err != nil {
		return doc, row, run, err
	}
	for _, current := range rows {
		run.anchors.Bind(current.SourceRowKey, current.EvidenceIds)
	}
	return doc, row, run, nil
}

func correctionEvidence(run reviewRun, row q.GetExtractedRowByIDRow, in RowCorrectionInput) ([]string, error) {
	ids := in.EvidenceIDs
	if len(ids) == 0 && in.QtyPacks == nil && in.UnitPriceVnd == nil && in.TaxBps == nil && in.PriceBasis == nil {
		ids = row.EvidenceIds
	}
	if !run.anchors.Supports(row.SourceRowKey, ids) {
		return nil, command.Problem("INVALID", 422)
	}
	for _, id := range ids {
		if !slices.Contains(row.EvidenceIds, id) {
			return nil, command.Problem("INVALID", 422)
		}
	}
	return ids, nil
}

func correctedIssues(kind string, row q.GetExtractedRowByIDRow, original []documents.ExtractionIssue, in RowCorrectionInput, fields documents.FinancialFields) []string {
	prefix := fmt.Sprintf("row:%d:", row.Ordinal)
	canClear := func(code string) bool {
		switch code {
		case "LINE_TOTAL_MISMATCH":
			return fields.Qty.Valid && fields.Price.Valid && fields.Basis.Valid && fields.Basis.String == "NET" && (in.QtyPacks != nil || in.UnitPriceVnd != nil)
		case "ZERO_PRICE_UNVERIFIED":
			return in.UnitPriceVnd != nil && fields.Price.Valid && fields.Price.Int64 > 0
		case "INVALID_QUANTITY":
			return in.QtyPacks != nil
		case "AMBIGUOUS_LOCALE", "INVALID_PRICE", "MISSING_REQUIRED_FIELD":
			supported := false
			for _, issue := range original {
				if issue.Code != code || !strings.HasPrefix(issue.Scope, prefix) {
					continue
				}
				switch strings.TrimPrefix(issue.Scope, prefix) {
				case "qtyPacks":
					supported = supported || in.QtyPacks != nil
					if !fields.Qty.Valid {
						return false
					}
				case "unitPriceVnd":
					supported = supported || in.UnitPriceVnd != nil
					if !fields.Price.Valid {
						return false
					}
				default:
					return false
				}
			}
			return supported
		default:
			return false
		}
	}
	issues := []string{}
	for _, code := range row.Issues {
		if !canClear(code) {
			issues = append(issues, code)
		}
	}
	for _, issue := range fields.Issues(kind, row.Ordinal) {
		if !slices.Contains(issues, issue.Code) {
			issues = append(issues, issue.Code)
		}
	}
	return issues
}

func validApplyRow(kind string, row q.ListCurrentDocumentRowsForApplyRow) bool {
	fields := documents.FinancialFields{Qty: row.QtyPacks, Price: row.UnitPriceVnd, Basis: row.PriceBasis, Total: row.LineTotalVnd}
	return len(row.Issues) == 0 && len(row.PromptInjectionFlags) == 0 && len(row.EvidenceIds) > 0 && len(fields.Issues(kind, row.Ordinal)) == 0
}

func verifyApplyRow(ctx context.Context, tx *db.TenantTx, doc q.GetDocumentForUpdateRow, run reviewRun, row q.ListCurrentDocumentRowsForApplyRow) error {
	if failure := validateApplySKU(row); failure != nil {
		return failure
	}
	if !validApplyRow(doc.DeclaredType, row) || !run.anchors.Supports(row.SourceRowKey, row.EvidenceIds) {
		return command.Problem("HARD_GATE_CONFLICT", 422)
	}
	gates, _, err := matching.VerifyRowAgainstSKUFromSQL(ctx, tx, matching.SQLRowIdentity{
		SupplierID:           doc.SupplierID.String(),
		RawName:              textVal(row.RawName),
		SupplierSku:          textVal(row.SupplierSku),
		Barcode:              textVal(row.Barcode),
		Brand:                textVal(row.Brand),
		IngredientsRaw:       row.IngredientsRaw,
		StrengthRaw:          row.StrengthRaw,
		DosageForm:           textVal(row.DosageForm),
		Route:                textVal(row.Route),
		ReleaseType:          textVal(row.ReleaseType),
		Manufacturer:         textVal(row.Manufacturer),
		PackRaw:              textVal(row.PackRaw),
		OrderUnit:            textVal(row.OrderUnit),
		EvidenceIds:          row.EvidenceIds,
		Issues:               row.Issues,
		PromptInjectionFlags: row.PromptInjectionFlags,
	}, uuidVal(row.SelectedSkuID), uuidVal(row.SelectedSkuRevisionID), row.Decision.String == "MANUAL_MATCHED")
	if err != nil {
		return err
	}
	if !gates.AllPassed {
		return command.Problem("HARD_GATE_CONFLICT", 422)
	}
	return nil
}
