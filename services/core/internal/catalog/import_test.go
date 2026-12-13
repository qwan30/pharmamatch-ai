package catalog

import (
	"errors"
	"strings"
	"testing"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db/queries"
)

func TestImportPreview(t *testing.T) {
	makeRow := func(n int, code, identifier string) spreadsheetRow {
		return spreadsheetRow{number: n, cells: []string{code, "Synthetic", "Example", "SYN", "MFR", "TABLET", "ORAL", "IMMEDIATE", "demo", "ACTIVE",
			`[{"ingredientCode":"A","amount":"1","unit":"mg","denominatorAmount":"1","denominatorUnit":"tablet"}]`,
			`{"orderUnit":"BOX","baseUnit":"TABLET","baseUnitsPerOrderPack":12,"levels":[{"unit":"BOX","count":12,"child":"TABLET"}]}`,
			`[{"kind":"SYN","value":"` + identifier + `","verified":true}]`}}
	}
	bad := makeRow(7, "BAD", "6")
	bad.cells[10] = `[{"bypass":true}]`
	unknown := makeRow(8, "UNKNOWN-ROUTE", "7")
	unknown.cells[6] = "UNKNOWN"
	rows := previewRows([]spreadsheetRow{
		makeRow(2, "A", "1"), makeRow(3, " a ", "2"), makeRow(4, "B", "3"), makeRow(5, "C", "3"), makeRow(6, "D", "4"),
		bad, unknown, {number: 9, issue: "FORMULA", cells: []string{"E"}},
	})
	for i, issue := range []string{"DUPLICATE_SKU", "DUPLICATE_SKU", "DUPLICATE_IDENTIFIER", "DUPLICATE_IDENTIFIER", "", "INVALID_COMPONENTS", "MISSING_IDENTITY", "FORMULA"} {
		if strings.Join(rows[i].Issues, ",") != issue || (rows[i].Status == "VALID") != (issue == "") {
			t.Fatalf("row %d: %+v", i+2, rows[i])
		}
	}
}

func TestImportSelection(t *testing.T) {
	batch := queries.GetCatalogImportRow{Checksum: "abc", MappingVersion: "v1", Status: "PREVIEW"}
	rows := []queries.CatalogImportRowsRow{{RowNumber: 2, Status: "VALID"}, {RowNumber: 3, Status: "INVALID"}, {RowNumber: 4, Status: "WARNING"}}
	for _, selection := range [][]int32{nil, {2, 2}, {3}, {42}} {
		_, err := selectRows(selection, rows, batch)
		var failure *command.Failure
		if !errors.As(err, &failure) || failure.Status != 422 {
			t.Fatalf("invalid selection %v: %v", selection, err)
		}
	}
	digest, err := selectRows([]int32{4, 2}, rows, batch)
	if err != nil || len(digest) != 64 {
		t.Fatal(digest, err)
	}
	batch.Status = "PARTIALLY_COMMITTED"
	batch.SelectionHash = digest
	if _, err := selectRows([]int32{2, 4}, rows, batch); err != nil {
		t.Fatal(err)
	}
	var failure *command.Failure
	if _, err := selectRows([]int32{4}, rows, batch); !errors.As(err, &failure) || failure.Status != 409 {
		t.Fatal("selection changed during resume", err)
	}
	batch.Checksum = "changed"
	if _, err := selectRows([]int32{2, 4}, rows, batch); err == nil {
		t.Fatal("file digest not bound to selected rows")
	}
	batch.Checksum = "abc"
	batch.MappingVersion = "v2"
	if _, err := selectRows([]int32{2, 4}, rows, batch); err == nil {
		t.Fatal("mapping version not bound to selected rows")
	}
}
