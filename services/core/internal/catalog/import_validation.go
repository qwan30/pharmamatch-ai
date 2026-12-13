package catalog

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"slices"
	"strings"
	"unicode/utf8"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

type previewRow struct {
	RowNumber int      `json:"rowNumber"`
	Code      string   `json:"code"`
	Status    string   `json:"status"`
	Issues    []string `json:"issues"`
	Snapshot  SKU      `json:"snapshot"`
}

func (row *previewRow) flag(issue string) {
	if issue == "" || slices.Contains(row.Issues, issue) {
		return
	}
	row.Issues = append(row.Issues, issue)
	if issue == "UNCHANGED" || issue == "DRAFT" {
		row.Status = "WARNING"
	} else {
		row.Status = "INVALID"
	}
}

func parseSKU(cells []string) (SKU, string) {
	sku := SKU{
		SKUCode: cells[0], Brand: cells[1], GenericName: cells[2], FamilyCode: cells[3], ManufacturerCode: cells[4],
		DosageForm: cells[5], Route: cells[6], ReleaseType: cells[7], Provenance: cells[8], Status: cells[9],
	}
	if sku.GenericName != "" && !identity.Text(sku.GenericName) {
		return SKU{}, "INVALID_GENERIC_NAME"
	}
	if command.Decode(json.RawMessage(cells[10]), &sku.Components) != nil {
		return SKU{}, "INVALID_COMPONENTS"
	}
	if command.Decode(json.RawMessage(cells[11]), &sku.Pack) != nil {
		return SKU{}, "INVALID_PACK"
	}
	if command.Decode(json.RawMessage(cells[12]), &sku.Identifiers) != nil {
		return SKU{}, "INVALID_IDENTIFIERS"
	}
	if issue := normalize(&sku); issue != "" {
		return SKU{}, issue
	}
	return sku, ""
}

func previewRows(source []spreadsheetRow) []previewRow {
	result := make([]previewRow, len(source))
	seen := make(map[string]int)
	for index, line := range source {
		row := &result[index]
		row.RowNumber = line.number
		row.Status = "VALID"
		row.Issues = []string{}
		if len(line.cells) > 0 && utf8.RuneCountInString(line.cells[0]) <= 160 {
			row.Code = identity.Canonical(line.cells[0])
		}
		if line.issue != "" {
			row.flag(line.issue)
			continue
		}
		sku, issue := parseSKU(line.cells)
		if issue != "" {
			row.flag(issue)
			continue
		}
		row.Snapshot = sku
		check := func(key, code string) {
			if first, ok := seen[key]; ok {
				result[first].flag(code)
				row.flag(code)
			} else {
				seen[key] = index
			}
		}
		check(sku.SKUCode, "DUPLICATE_SKU")
		for _, id := range sku.Identifiers {
			if id.Verified && id.Kind != "INTERNAL_SKU" {
				check(id.Kind+":"+id.Value, "DUPLICATE_IDENTIFIER")
			}
		}
	}
	return result
}

func selectRows(selected []int32, rows []queries.CatalogImportRowsRow, batch queries.GetCatalogImportRow) (string, error) {
	if len(selected) == 0 || len(selected) > len(rows) {
		return "", command.Problem("INVALID_SELECTION", 422)
	}
	eligible := make(map[int32]bool, len(rows))
	for _, row := range rows {
		eligible[row.RowNumber] = row.Status == "VALID" || row.Status == "WARNING"
	}
	for _, number := range selected {
		if !eligible[number] {
			return "", command.Problem("INVALID_SELECTION", 422)
		}
		delete(eligible, number)
	}
	slices.Sort(selected)
	key := strings.Join([]string{batch.Checksum, batch.MappingVersion, fmt.Sprint(selected)}, "/")
	digest := fmt.Sprintf("%x", sha256.Sum256([]byte(key)))
	if batch.SelectionHash != "" && batch.SelectionHash != digest {
		return "", command.Problem("IMPORT_SELECTION_CHANGED", 409)
	}
	return digest, nil
}
