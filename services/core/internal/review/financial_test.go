package review

import (
	"slices"
	"testing"

	"github.com/jackc/pgx/v5/pgtype"
	"pharmamatch/core/internal/documents"
	q "pharmamatch/core/internal/platform/db/queries"
)

func TestCorrectionPreservesUnrelatedIssues(t *testing.T) {
	fields := documents.FinancialFields{Qty: pgtype.Int4{Int32: 3, Valid: true}, Price: pgtype.Int8{Int64: 42, Valid: true}, Basis: pgtype.Text{String: "NET", Valid: true}, Total: pgtype.Int8{Int64: 126, Valid: true}}
	row := q.GetExtractedRowByIDRow{Ordinal: 1, Issues: []string{"AMBIGUOUS_COLUMNS", "LINE_TOTAL_MISMATCH", "PROMPT_INJECTION_DETECTED", "UNSUPPORTED_TOTAL"}}
	if got := correctedIssues("SUPPLIER_QUOTE", row, nil, RowCorrectionInput{}, fields); !slices.Equal(got, row.Issues) {
		t.Errorf("nonfinancial edit cleared issues: %v", got)
	}
	in := RowCorrectionInput{QtyPacks: &fields.Qty.Int32}
	if got := correctedIssues("SUPPLIER_QUOTE", row, nil, in, fields); !slices.Equal(got, []string{"AMBIGUOUS_COLUMNS", "PROMPT_INJECTION_DETECTED", "UNSUPPORTED_TOTAL"}) {
		t.Errorf("wrong holds after reconciliation: %v", got)
	}
	fields.Total.Int64++
	if got := correctedIssues("SUPPLIER_QUOTE", row, nil, in, fields); !slices.Contains(got, "LINE_TOTAL_MISMATCH") {
		t.Errorf("lost mismatch: %v", got)
	}
}

func TestCorrectionCannotRepairUnsupportedTotal(t *testing.T) {
	fields := documents.FinancialFields{Price: pgtype.Int8{Int64: 42, Valid: true}, Basis: pgtype.Text{String: "NET", Valid: true}}
	row := q.GetExtractedRowByIDRow{Ordinal: 1, Issues: []string{"AMBIGUOUS_LOCALE"}}
	price := "42"
	for _, scope := range []string{"row:1:unitPriceVnd", "row:1:lineTotalVnd", "row:2:unitPriceVnd"} {
		issues := []documents.ExtractionIssue{{Code: "AMBIGUOUS_LOCALE", Scope: scope, Severity: "BLOCKING"}}
		got := correctedIssues("SUPPLIER_QUOTE", row, issues, RowCorrectionInput{UnitPriceVnd: &price}, fields)
		if (len(got) == 0) != (scope == "row:1:unitPriceVnd") {
			t.Errorf("scope %s, got %v", scope, got)
		}
	}
}

func TestApplyRechecksRow(t *testing.T) {
	row := q.ListCurrentDocumentRowsForApplyRow{EvidenceIds: []string{"e1"}, PriceBasis: pgtype.Text{String: "NET", Valid: true}, UnitPriceVnd: pgtype.Int8{Valid: true}}
	if validApplyRow("SUPPLIER_QUOTE", row) {
		t.Fatal("unverified zero price accepted")
	}
	row.UnitPriceVnd.Int64 = 42
	if !validApplyRow("SUPPLIER_QUOTE", row) {
		t.Fatal("explicit price with unknown capacity should be valid")
	}
	if validApplyRow("SUPPLIER_INVOICE", row) || validApplyRow("PURCHASE_LIST", row) {
		t.Fatal("missing quantity accepted")
	}
	row.Issues = []string{"AMBIGUOUS_LOCALE"}
	if validApplyRow("SUPPLIER_QUOTE", row) {
		t.Fatal("unresolved issue accepted")
	}
	row.Issues = nil
	row.UnitPriceVnd.Valid = false
	if validApplyRow("SUPPLIER_QUOTE", row) {
		t.Fatal("missing price accepted")
	}
	row.QtyPacks = pgtype.Int4{Int32: 1, Valid: true}
	row.UnitPriceVnd.Valid = true
	row.LineTotalVnd = pgtype.Int8{Int64: 12, Valid: true}
	if validApplyRow("SUPPLIER_QUOTE", row) {
		t.Fatal("mismatch accepted")
	}
}

func TestZeroPriceCorrectionRequiresPositivePriceAndRowEvidence(t *testing.T) {
	row := q.GetExtractedRowByIDRow{Ordinal: 1, SourceRowKey: "P1!L2", EvidenceIds: []string{"e1"}, Issues: []string{"ZERO_PRICE_UNVERIFIED"}}
	page := int32(1)
	run := reviewRun{anchors: documents.NewRowEvidence([]documents.EvidenceAnchor{
		{EvidenceID: "e1", SourceType: "OCR", PageNo: &page, RawText: "42", ArtifactSHA256: "sha"},
		{EvidenceID: "other", SourceType: "OCR", PageNo: &page, RawText: "24", ArtifactSHA256: "sha"},
	}, "sha")}
	run.anchors.Bind(row.SourceRowKey, row.EvidenceIds)
	run.anchors.Bind("P1!L3", []string{"other"})
	price := "42"
	in := RowCorrectionInput{UnitPriceVnd: &price}
	for _, ids := range [][]string{nil, {"other"}, {"e1", "other"}, {"unknown"}} {
		in.EvidenceIDs = ids
		if _, err := correctionEvidence(run, row, in); err == nil {
			t.Errorf("accepted evidence %v", ids)
		}
	}
	in.EvidenceIDs = row.EvidenceIds
	if _, err := correctionEvidence(run, row, in); err != nil {
		t.Fatal(err)
	}
	fields := documents.FinancialFields{Price: pgtype.Int8{Valid: true}, Basis: pgtype.Text{Valid: true, String: "NET"}}
	if got := correctedIssues("SUPPLIER_QUOTE", row, nil, in, fields); !slices.Contains(got, "ZERO_PRICE_UNVERIFIED") {
		t.Fatal("zero input lost hold")
	}
	fields.Price.Int64 = 42
	if got := correctedIssues("SUPPLIER_QUOTE", row, nil, in, fields); len(got) != 0 {
		t.Errorf("positive correction left issues %v", got)
	}
}
