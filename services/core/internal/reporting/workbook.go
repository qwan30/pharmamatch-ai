package reporting

import (
	"archive/zip"
	"bytes"
	"encoding/csv"
	"encoding/xml"
	"fmt"

	"pharmamatch/core/internal/platform/spreadsheet"
)

const (
	simulationBanner = "SIMULATION - Synthetic procurement data"
	csvType          = "text/csv; charset=utf-8"
	xlsxType         = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)

func exportFile(format string, rows [][]string) ([]byte, string, error) {
	var file bytes.Buffer
	all := append([][]string{{simulationBanner}}, rows...)
	switch format {
	case "CSV":
		writer := csv.NewWriter(&file)
		for _, row := range all {
			safe := make([]string, len(row))
			for i, text := range row {
				safe[i] = spreadsheet.SafeText(text)
			}
			if err := writer.Write(safe); err != nil {
				return nil, "", err
			}
		}
		writer.Flush()
		return file.Bytes(), csvType, writer.Error()
	case "XLSX":
		if err := writeWorkbook(&file, all); err != nil {
			return nil, "", err
		}
		return file.Bytes(), xlsxType, nil
	default:
		return nil, "", fmt.Errorf("unrecognized report format %q", format)
	}
}

func writeWorkbook(file *bytes.Buffer, rows [][]string) error {
	bundle := zip.NewWriter(file)
	manifest := []struct{ name, content string }{
		{"[Content_Types].xml", `<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`},
		{"_rels/.rels", `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`},
		{"xl/workbook.xml", `<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Procurement" sheetId="1" r:id="rId1"/></sheets></workbook>`},
		{"xl/_rels/workbook.xml.rels", `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`},
	}
	for _, part := range manifest {
		entry, err := bundle.Create(part.name)
		if err != nil {
			return err
		}
		if _, err := fmt.Fprint(entry, xml.Header, part.content); err != nil {
			return err
		}
	}
	entry, err := bundle.Create("xl/worksheets/sheet1.xml")
	if err != nil {
		return err
	}
	var sheet bytes.Buffer
	sheet.WriteString(xml.Header)
	sheet.WriteString(`<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>`)
	for _, row := range rows {
		sheet.WriteString("<row>")
		for _, text := range row {
			sheet.WriteString(`<c t="inlineStr"><is><t xml:space="preserve">`)
			if err := xml.EscapeText(&sheet, []byte(spreadsheet.SafeText(text))); err != nil {
				return err
			}
			sheet.WriteString("</t></is></c>")
		}
		sheet.WriteString("</row>")
	}
	sheet.WriteString("</sheetData></worksheet>")
	if _, err := entry.Write(sheet.Bytes()); err != nil {
		return err
	}
	return bundle.Close()
}
