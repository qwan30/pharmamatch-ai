package catalog

import (
	"archive/zip"
	"bytes"
	"encoding/csv"
	"fmt"
	"strings"
	"testing"

	"pharmamatch/core/internal/platform/spreadsheet"
)

const headerV1 = "skuCode,brand,genericName,familyCode,manufacturerCode,dosageForm,route,releaseType,provenance,status,components,pack,identifiers"

func TestCSVImport(t *testing.T) {
	data := "\ufeff" + headerV1 + "\r\n\r\nSYN-1,\"Nhãn, A\",,,,,,,,,[],{},[]\r\nSYN-2\r\n"
	rows, err := readSpreadsheet("sample.CSV", []byte(data))
	if err != nil || len(rows) != 2 || rows[0].number != 3 || rows[0].cells[1] != "Nhãn, A" || rows[1].issue != "INVALID_COLUMN_COUNT" {
		t.Fatalf("preview = %+v, %v", rows, err)
	}
	for _, input := range []string{
		headerV1, headerV1 + "\n\"unclosed", "foo\nrow", headerV1 + "\n\xff", headerV1 + "\n\x00", headerV1 + strings.Repeat("\nSYN-2", 5001),
	} {
		if _, err := readSpreadsheet("sample.csv", []byte(input)); err == nil {
			t.Fatal("accepted invalid CSV")
		}
	}
}

func workbook(t *testing.T, files map[string]string) []byte {
	t.Helper()
	var buf bytes.Buffer
	w := zip.NewWriter(&buf)
	for name, xml := range files {
		entry, err := w.Create(name)
		if err != nil {
			t.Fatal(err)
		}
		if _, err = entry.Write([]byte(xml)); err != nil {
			t.Fatal(err)
		}
	}
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	return buf.Bytes()
}

func TestXLSXImport(t *testing.T) {
	var header strings.Builder
	for n, key := range strings.Split(headerV1, ",") {
		fmt.Fprintf(&header, `<c r="%c1" t="inlineStr"><is><t>%s</t></is></c>`, 'A'+n, key)
	}
	sheet := `<worksheet><sheetData><row r="1">` + header.String() + `</row>
 <row r="3"><c r="A3" t="s"><v>0</v></c><c r="D3" t="inlineStr"><is><t>FAMILY</t></is></c></row>
 <row r="4"><c r="A4"><f>2+2</f><v>4</v></c></row></sheetData></worksheet>`
	files := map[string]string{
		"[Content_Types].xml":      `<Types><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/></Types>`,
		"xl/workbook.xml":          `<workbook><sheets><sheet name="Catalog"/></sheets></workbook>`,
		"xl/worksheets/sheet1.xml": sheet,
		"xl/sharedStrings.xml":     `<sst><si><r><t>SYN</t></r><r><t>-1</t></r></si></sst>`,
	}
	rows, err := readSpreadsheet("catalog.xlsx", workbook(t, files))
	if err != nil || len(rows) != 2 || rows[0].number != 3 || rows[0].cells[0] != "SYN-1" || rows[0].cells[1] != "" || rows[0].cells[3] != "FAMILY" || rows[1].issue != "FORMULA" {
		t.Fatalf("preview = %+v, %v", rows, err)
	}
	for key, text := range map[string]string{
		"xl/vbaProject.bin":                  "binary",
		"xl/externalLinks/externalLink1.xml": "external",
		"xl/worksheets/sheet2.xml":           sheet,
		"xl/_rels/workbook.xml.rels":         `<Relationships><Relationship TargetMode="External"/></Relationships>`,
		"../traversal.xml":                   "file",
		"xl/comments.xml":                    strings.Repeat("x", 1<<20),
	} {
		files[key] = text
		if _, err := readSpreadsheet("sample.xlsx", workbook(t, files)); err == nil {
			t.Errorf("accepted unsafe member %s", key)
		}
		delete(files, key)
	}
}

func TestCSVFormulaProtection(t *testing.T) {
	for _, value := range []string{"=SUM(1,2)", " +1", "-2", "@CMD", "\tword", "\rword", "\nword", "\ufeff=4", " \x01X", "＝1"} {
		var text strings.Builder
		w := csv.NewWriter(&text)
		if err := w.Write([]string{spreadsheet.SafeText(value), spreadsheet.SafeText("Nhãn A"), "12"}); err != nil {
			t.Fatal(err)
		}
		w.Flush()
		data, err := csv.NewReader(strings.NewReader(text.String())).Read()
		if err != nil || data[0] != "'"+value || data[1] != "Nhãn A" || data[2] != "12" {
			t.Errorf("unsafe CSV for %q: %q %v", value, data, err)
		}
	}
}
