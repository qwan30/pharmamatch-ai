package reporting

import (
	"archive/zip"
	"bytes"
	"encoding/csv"
	"io"
	"strings"
	"testing"
)

func TestExportBuffersPreventSpreadsheetFormulas(t *testing.T) {
	injection := "  =1+1"
	rows := [][]string{{"Supplier", "Warehouse"}, {injection, "Nhà kho & Co"}}
	content, contentType, err := exportFile("CSV", rows)
	if err != nil || contentType != csvType {
		t.Fatalf("CSV render failed: %v", err)
	}
	reader := csv.NewReader(bytes.NewReader(content))
	reader.FieldsPerRecord = -1
	values, err := reader.ReadAll()
	if err != nil || values[0][0] != simulationBanner || values[2][0] != "'"+injection {
		t.Fatalf("incorrect CSV watermark or text escaping: %q, %v", values, err)
	}
	content, contentType, err = exportFile("XLSX", rows)
	if err != nil || contentType != xlsxType {
		t.Fatalf("XLSX render failed: %v", err)
	}
	bundle, err := zip.NewReader(bytes.NewReader(content), int64(len(content)))
	if err != nil {
		t.Fatal(err)
	}
	sheet, err := bundle.Open("xl/worksheets/sheet1.xml")
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = sheet.Close() }()
	xml, err := io.ReadAll(sheet)
	if err != nil {
		t.Fatal(err)
	}
	if text := string(xml); strings.Contains(text, "<f") || !strings.Contains(text, simulationBanner) ||
		!strings.Contains(text, "&#39;  =1+1") || !strings.Contains(text, "Nhà kho &amp; Co") {
		t.Fatalf("XLSX values must be escaped inline strings: %s", text)
	}
}
