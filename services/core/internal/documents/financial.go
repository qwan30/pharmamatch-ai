package documents

import (
	"errors"
	"fmt"
	"math"
	"regexp"
	"slices"
	"strings"

	"github.com/jackc/pgx/v5/pgtype"
)

type FinancialFields struct {
	Qty   pgtype.Int4
	Price pgtype.Int8
	Basis pgtype.Text
	Total pgtype.Int8
}

func (f FinancialFields) Issues(kind string, ordinal int32) []ExtractionIssue {
	var issues []ExtractionIssue
	add := func(field, code string) {
		issues = append(issues, ExtractionIssue{
			Scope: fmt.Sprintf("row:%d:%s", ordinal, field),
			Code:  code, Severity: "BLOCKING",
			Message: fmt.Sprintf("Row %d %s: %s", ordinal, field, code),
		})
	}
	if !f.Qty.Valid && (kind != "SUPPLIER_QUOTE" || f.Total.Valid) {
		add("qtyPacks", "MISSING_REQUIRED_FIELD")
	} else if f.Qty.Valid && f.Qty.Int32 < 1 {
		add("qtyPacks", "INVALID_QUANTITY")
	}
	if !f.Price.Valid && (kind != "PURCHASE_LIST" || f.Total.Valid) {
		add("unitPriceVnd", "MISSING_REQUIRED_FIELD")
	} else if f.Price.Valid && f.Price.Int64 < 0 {
		add("unitPriceVnd", "INVALID_PRICE")
	}
	if f.Price.Valid && (!f.Basis.Valid || f.Basis.String != "NET") {
		add("priceBasis", "UNKNOWN_PRICE_BASIS")
	}
	if f.Price.Valid && f.Price.Int64 == 0 && (kind == "SUPPLIER_QUOTE" || kind == "SUPPLIER_INVOICE") {
		add("unitPriceVnd", "ZERO_PRICE_UNVERIFIED")
	}
	if !f.Price.Valid || !f.Qty.Valid || f.Qty.Int32 < 1 || f.Price.Int64 < 0 || !f.Basis.Valid || f.Basis.String != "NET" {
		return issues
	}
	qty := int64(f.Qty.Int32)
	overflow := f.Price.Int64 > math.MaxInt64/qty
	if overflow || f.Total.Valid && qty*f.Price.Int64 != f.Total.Int64 {
		add("lineTotalVnd", "LINE_TOTAL_MISMATCH")
	}
	return issues
}

var (
	sheetCells = regexp.MustCompile(`^[A-Z]+([1-9][0-9]*)(?::[A-Z]+([1-9][0-9]*))?$`)
	pageLine   = regexp.MustCompile(`^(P[1-9][0-9]*)!L[1-9][0-9]*$`)
)

func (a EvidenceAnchor) sourceLocation() string {
	switch a.SourceType {
	case "SHEET":
		if a.SheetName != nil && *a.SheetName != "" && a.CellRef != nil {
			m := sheetCells.FindStringSubmatch(*a.CellRef)
			if m != nil && (m[2] == "" || m[2] == m[1]) {
				return *a.SheetName + "!R" + m[1]
			}
		}
	case "PDF_TEXT", "OCR":
		if a.PageNo != nil && *a.PageNo > 0 {
			return fmt.Sprintf("P%d", *a.PageNo)
		}
	}
	return ""
}

type RowEvidence struct {
	locations map[string]string
	owners    map[string]string
}

func NewRowEvidence(anchors []EvidenceAnchor, sourceSHA string) RowEvidence {
	locations := make(map[string]string, len(anchors))
	for _, anchor := range anchors {
		id := anchor.EvidenceID
		if _, exists := locations[id]; exists || sourceSHA == "" || anchor.ArtifactSHA256 != sourceSHA ||
			strings.TrimSpace(id) == "" || strings.TrimSpace(anchor.RawText) == "" {
			locations[id] = ""
		} else {
			locations[id] = anchor.sourceLocation()
		}
	}
	return RowEvidence{locations: locations, owners: make(map[string]string, len(anchors))}
}

func (e RowEvidence) Bind(key string, ids []string) {
	location := key
	if m := pageLine.FindStringSubmatch(key); m != nil {
		location = m[1]
	}
	for _, id := range ids {
		if _, reused := e.owners[id]; reused || e.locations[id] != location {
			e.owners[id] = ""
		} else {
			e.owners[id] = key
		}
	}
}

func (e RowEvidence) Supports(key string, ids []string) bool {
	for _, id := range ids {
		if key == "" || e.owners[id] != key {
			return false
		}
	}
	return len(ids) > 0
}

func (in *ExtractionResultInput) validateRows(kind, sourceSHA string) ([]FinancialFields, error) {
	fields := make([]FinancialFields, len(in.Rows))
	anchors := NewRowEvidence(in.EvidenceAnchors, sourceSHA)
	for _, r := range in.Rows {
		anchors.Bind(r.SourceRowKey, r.EvidenceIDs)
	}
	byScope := make(map[string]*ExtractedRow, len(in.Rows))
	hold := len(in.PromptInjectionFlags) > 0 || len(in.Rows) == 0 || kind == "UNKNOWN"
	rowHold := false
	for i := range in.Rows {
		r := &in.Rows[i]
		scope := fmt.Sprintf("row:%d", r.Ordinal)
		if byScope[scope] != nil || r.Ordinal < 1 || strings.TrimSpace(r.SourceRowKey) == "" || !validProvenance(r.Provenance) {
			return nil, errors.New("invalid row")
		}
		byScope[scope] = r
		unit, err := ParseOptionalVnd(r.UnitPriceVnd)
		if err != nil {
			return nil, err
		}
		total, err := ParseOptionalVnd(r.LineTotalVnd)
		if err != nil {
			return nil, err
		}
		if r.QtyPacks != nil && *r.QtyPacks < 1 || r.TaxBps != nil && (*r.TaxBps < 0 || *r.TaxBps > 10000) {
			return nil, errors.New("invalid quantity or tax")
		}
		fields[i] = FinancialFields{Qty: toPGInt4(r.QtyPacks), Price: unit, Basis: toPGText(r.PriceBasis), Total: total}
		problems := fields[i].Issues(kind, r.Ordinal)
		if !anchors.Supports(r.SourceRowKey, r.EvidenceIDs) {
			problems = append(problems, ExtractionIssue{Code: "EVIDENCE_MISSING", Severity: "BLOCKING", Scope: scope, Message: "Missing row evidence"})
		}
		for _, issue := range problems {
			if !slices.Contains(r.Issues, issue.Code) {
				in.Issues = append(in.Issues, issue)
			}
		}
		rowHold = rowHold || len(r.Issues) > 0 || len(r.PromptInjectionFlags) > 0
	}
	for _, issue := range in.Issues {
		if issue.Severity != "BLOCKING" {
			continue
		}
		parts := strings.SplitN(issue.Scope, ":", 3)
		if len(parts) < 2 || parts[0] != "row" {
			hold = true
			continue
		}
		r := byScope["row:"+parts[1]]
		if r == nil || issue.Code == "" {
			hold = true
			continue
		}
		if !slices.Contains(r.Issues, issue.Code) {
			r.Issues = append(r.Issues, issue.Code)
		}
		rowHold = true
	}
	if in.ExtractionStatus != "EXTRACTION_INCOMPLETE" {
		if hold {
			in.ExtractionStatus = "NEEDS_REVIEW"
		} else if rowHold {
			in.ExtractionStatus = "QUEUED_FOR_MATCH"
		}
	}
	return fields, nil
}
