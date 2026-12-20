package documents

import (
	"slices"
	"testing"
)

func TestReviewRouting(t *testing.T) {
	qty := int32(3)
	net := ptrStr("NET")
	for _, tc := range []struct {
		name, kind, status           string
		price, total, basis          *string
		qty                          *int32
		scope, wantIssue, wantStatus string
	}{
		{"quote no capacity", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("42"), nil, net, nil, "", "", "QUEUED_FOR_MATCH"},
		{"zero quote", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("0"), nil, net, nil, "", "ZERO_PRICE_UNVERIFIED", "QUEUED_FOR_MATCH"},
		{"zero invoice", "SUPPLIER_INVOICE", "QUEUED_FOR_MATCH", ptrStr("0"), ptrStr("0"), net, &qty, "", "ZERO_PRICE_UNVERIFIED", "QUEUED_FOR_MATCH"},
		{"quote no price", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", nil, nil, nil, &qty, "", "MISSING_REQUIRED_FIELD", "QUEUED_FOR_MATCH"},
		{"purchase no price", "PURCHASE_LIST", "QUEUED_FOR_MATCH", nil, nil, nil, &qty, "", "", "QUEUED_FOR_MATCH"},
		{"purchase no quantity", "PURCHASE_LIST", "QUEUED_FOR_MATCH", nil, nil, nil, nil, "", "MISSING_REQUIRED_FIELD", "QUEUED_FOR_MATCH"},
		{"invoice no quantity", "SUPPLIER_INVOICE", "QUEUED_FOR_MATCH", ptrStr("42"), nil, net, nil, "", "MISSING_REQUIRED_FIELD", "QUEUED_FOR_MATCH"},
		{"invoice no price", "SUPPLIER_INVOICE", "QUEUED_FOR_MATCH", nil, nil, nil, &qty, "", "MISSING_REQUIRED_FIELD", "QUEUED_FOR_MATCH"},
		{"valid", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("42"), ptrStr("126"), net, &qty, "", "", "QUEUED_FOR_MATCH"},
		{"bad total", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("42"), ptrStr("120"), net, &qty, "", "LINE_TOTAL_MISMATCH", "QUEUED_FOR_MATCH"},
		{"overflow", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("9223372036854775807"), ptrStr("9223372036854775805"), net, &qty, "", "LINE_TOTAL_MISMATCH", "QUEUED_FOR_MATCH"},
		{"unknown basis", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("42"), ptrStr("126"), nil, &qty, "", "UNKNOWN_PRICE_BASIS", "QUEUED_FOR_MATCH"},
		{"row only", "SUPPLIER_QUOTE", "NEEDS_REVIEW", ptrStr("42"), ptrStr("120"), net, &qty, "row:1:lineTotalVnd", "LINE_TOTAL_MISMATCH", "QUEUED_FOR_MATCH"},
		{"document hold", "SUPPLIER_QUOTE", "NEEDS_REVIEW", ptrStr("42"), nil, net, &qty, "document", "", "NEEDS_REVIEW"},
		{"no such row", "SUPPLIER_QUOTE", "QUEUED_FOR_MATCH", ptrStr("42"), nil, net, &qty, "row:2:qtyPacks", "", "NEEDS_REVIEW"},
		{"incomplete", "SUPPLIER_QUOTE", "EXTRACTION_INCOMPLETE", ptrStr("42"), ptrStr("120"), net, &qty, "row:1:lineTotalVnd", "LINE_TOTAL_MISMATCH", "EXTRACTION_INCOMPLETE"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			in := ExtractionResultInput{
				ExtractionStatus: tc.status,
				Rows: []ExtractedRow{{
					Ordinal: 1, SourceRowKey: "Sheet!R2", Provenance: "DETERMINISTIC",
					QtyPacks: tc.qty, UnitPriceVnd: tc.price, LineTotalVnd: tc.total,
					PriceBasis: tc.basis, EvidenceIDs: []string{"e1"},
				}},
				EvidenceAnchors: []EvidenceAnchor{sheetAnchor()},
			}
			if tc.scope != "" {
				in.Issues = []ExtractionIssue{{Severity: "BLOCKING", Code: "LINE_TOTAL_MISMATCH", Scope: tc.scope}}
			}
			fields, err := in.validateRows(tc.kind, "sha")
			if err != nil {
				t.Fatal(err)
			}
			if tc.wantIssue == "ZERO_PRICE_UNVERIFIED" && (!fields[0].Price.Valid || fields[0].Price.Int64 != 0) {
				t.Error("explicit zero was lost")
			}
			if in.ExtractionStatus != tc.wantStatus {
				t.Errorf("route = %v, want %v", in.ExtractionStatus, tc.wantStatus)
			}
			got := in.Rows[0].Issues
			if tc.wantIssue == "" && len(got) != 0 || tc.wantIssue != "" && !slices.Contains(got, tc.wantIssue) {
				t.Errorf("issues = %v, want %q", got, tc.wantIssue)
			}
		})
	}
}

func sheetAnchor() EvidenceAnchor {
	return EvidenceAnchor{
		EvidenceID: "e1", RawText: "source", ArtifactSHA256: "sha",
		SourceType: "SHEET", SheetName: ptrStr("Sheet"), CellRef: ptrStr("A2:E2"),
	}
}

func TestEvidenceMustBelongToOneSourceRow(t *testing.T) {
	page := int32(2)
	pdf := EvidenceAnchor{EvidenceID: "e1", SourceType: "PDF_TEXT", PageNo: &page, RawText: "source", ArtifactSHA256: "sha"}
	for _, tc := range []struct {
		anchor       EvidenceAnchor
		key, sibling string
		valid        bool
	}{
		{sheetAnchor(), "Sheet!R2", "", true},
		{sheetAnchor(), "Sheet!R3", "", false},
		{sheetAnchor(), "Other!R2", "", false},
		{sheetAnchor(), "Sheet!R2", "Sheet!R3", false},
		{pdf, "P2!L11", "", true},
		{pdf, "P1!L11", "", false},
		{pdf, "P2!L11", "P2!L12", false},
	} {
		r := ExtractedRow{Ordinal: 1, SourceRowKey: tc.key, Provenance: "DETERMINISTIC", UnitPriceVnd: ptrStr("42"), PriceBasis: ptrStr("NET"), EvidenceIDs: []string{"e1"}}
		in := ExtractionResultInput{ExtractionStatus: "QUEUED_FOR_MATCH", Rows: []ExtractedRow{r}, EvidenceAnchors: []EvidenceAnchor{tc.anchor}}
		if tc.sibling != "" {
			r.Ordinal, r.SourceRowKey = 2, tc.sibling
			in.Rows = append(in.Rows, r)
		}
		if _, err := in.validateRows("SUPPLIER_QUOTE", "sha"); err != nil {
			t.Fatal(err)
		}
		for _, row := range in.Rows {
			if slices.Contains(row.Issues, "EVIDENCE_MISSING") == tc.valid {
				t.Errorf("source %q sibling %q: got %v", row.SourceRowKey, tc.sibling, row.Issues)
			}
		}
	}
}

func TestDocumentAndEvidenceHoldsPersist(t *testing.T) {
	in := ExtractionResultInput{
		ExtractionStatus:     "QUEUED_FOR_MATCH",
		PromptInjectionFlags: []string{"INJECTION"},
		Rows: []ExtractedRow{{
			Ordinal: 1, SourceRowKey: "row1", Provenance: "DETERMINISTIC",
			UnitPriceVnd: ptrStr("42"), PriceBasis: ptrStr("NET"), EvidenceIDs: []string{"e1"},
		}},
		EvidenceAnchors: []EvidenceAnchor{{EvidenceID: "e1", RawText: "42", ArtifactSHA256: "wrong"}},
	}
	if _, err := in.validateRows("SUPPLIER_QUOTE", "sha"); err != nil {
		t.Fatal(err)
	}
	if in.ExtractionStatus != "NEEDS_REVIEW" || !slices.Contains(in.Rows[0].Issues, "EVIDENCE_MISSING") {
		t.Fatalf("status %s, issues %v", in.ExtractionStatus, in.Rows[0].Issues)
	}
}
