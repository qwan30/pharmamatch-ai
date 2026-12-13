package catalog

import (
	"archive/zip"
	"bytes"
	"encoding/xml"
	"fmt"
	"io"
	"io/fs"
	"strconv"
	"strings"
)

const maxWorkbookBytes = 16 << 20

type xlsxText struct {
	Plain string   `xml:"t"`
	Runs  []string `xml:"r>t"`
}

func (s xlsxText) text() string { return s.Plain + strings.Join(s.Runs, "") }

type xlsxCell struct {
	Ref     string   `xml:"r,attr"`
	Type    string   `xml:"t,attr"`
	Formula *string  `xml:"f"`
	Value   string   `xml:"v"`
	Inline  xlsxText `xml:"is"`
}

func readXLSX(data []byte) ([]spreadsheetRow, error) {
	archive, err := zip.NewReader(bytes.NewReader(data), int64(len(data)))
	if err != nil || len(archive.File) > 512 {
		return nil, errSpreadsheet
	}
	var sheet []byte
	var shared []string
	var workbook, contentTypes bool
	seen := make(map[string]bool)
	budget := uint64(maxWorkbookBytes)
	for _, member := range archive.File {
		name := strings.ToLower(member.Name)
		if !fs.ValidPath(strings.TrimSuffix(name, "/")) || strings.Contains(name, "\\") || seen[name] || member.Flags&1 != 0 ||
			member.UncompressedSize64 > budget || member.UncompressedSize64 > 200*member.CompressedSize64 ||
			strings.HasSuffix(name, ".bin") || strings.HasPrefix(name, "xl/externallinks/") || strings.HasPrefix(name, "xl/embeddings/") {
			return nil, errSpreadsheet
		}
		seen[name] = true
		budget -= member.UncompressedSize64
		if !strings.HasSuffix(name, ".xml") && !strings.HasSuffix(name, ".rels") {
			continue
		}
		blob, err := readWorkbookXML(member)
		if err != nil {
			return nil, err
		}
		switch {
		case name == "xl/workbook.xml":
			var book struct {
				Sheets []struct{} `xml:"sheets>sheet"`
			}
			if xml.Unmarshal(blob, &book) != nil || len(book.Sheets) != 1 {
				return nil, errSpreadsheet
			}
			workbook = true
		case name == "[content_types].xml" || strings.HasSuffix(name, ".rels"):
			if err := checkWorkbookMetadata(blob); err != nil {
				return nil, err
			}
			contentTypes = contentTypes || name == "[content_types].xml"
		case name == "xl/sharedstrings.xml":
			var stringsTable struct {
				Items []xlsxText `xml:"si"`
			}
			if xml.Unmarshal(blob, &stringsTable) != nil || len(stringsTable.Items) > (maxImportRows+1)*len(catalogColumns) {
				return nil, errSpreadsheet
			}
			for _, item := range stringsTable.Items {
				shared = append(shared, item.text())
			}
		case strings.HasPrefix(name, "xl/worksheets/"):
			if sheet != nil || name != "xl/worksheets/sheet1.xml" {
				return nil, errSpreadsheet
			}
			sheet = blob
		}
	}
	if sheet == nil || !workbook || !contentTypes {
		return nil, errSpreadsheet
	}
	return readSheet(sheet, shared)
}

func readWorkbookXML(member *zip.File) ([]byte, error) {
	reader, err := member.Open()
	if err != nil {
		return nil, err
	}
	data, err := io.ReadAll(io.LimitReader(reader, int64(member.UncompressedSize64)+1))
	closeErr := reader.Close()
	if err != nil || closeErr != nil || uint64(len(data)) != member.UncompressedSize64 {
		return nil, errSpreadsheet
	}
	return data, nil
}

func checkWorkbookMetadata(data []byte) error {
	decoder := xml.NewDecoder(bytes.NewReader(data))
	for {
		token, err := decoder.Token()
		if err == io.EOF {
			return nil
		}
		if err != nil {
			return err
		}
		if element, ok := token.(xml.StartElement); ok {
			for _, a := range element.Attr {
				value := strings.ToLower(strings.TrimSpace(a.Value))
				if a.Name.Local == "TargetMode" && value == "external" || strings.Contains(value, "macroenabled") || strings.Contains(value, "vbaproject") {
					return errSpreadsheet
				}
			}
		}
	}
}

func readSheet(data []byte, shared []string) ([]spreadsheetRow, error) {
	decoder := xml.NewDecoder(bytes.NewReader(data))
	var rows []spreadsheetRow
	var inSheet bool
	previous, budget := 0, maxWorkbookBytes
	for {
		token, err := decoder.Token()
		if err == io.EOF {
			return rows, nil
		}
		if err != nil {
			return nil, err
		}
		if end, ok := token.(xml.EndElement); ok && end.Name.Local == "sheetData" {
			inSheet = false
		}
		start, ok := token.(xml.StartElement)
		if !ok {
			continue
		}
		if start.Name.Local == "sheetData" {
			inSheet = true
		}
		if !inSheet || start.Name.Local != "row" {
			continue
		}
		var record struct {
			Number int        `xml:"r,attr"`
			Cells  []xlsxCell `xml:"c"`
		}
		if err := decoder.DecodeElement(&record, &start); err != nil {
			return nil, err
		}
		if record.Number == 0 {
			record.Number = previous + 1
		}
		if record.Number <= previous || record.Number > 1048576 {
			return nil, errSpreadsheet
		}
		previous = record.Number
		if len(record.Cells) == 0 {
			continue
		}
		if len(rows) > maxImportRows {
			return nil, errSpreadsheet
		}
		row := spreadsheetRow{number: record.Number, cells: make([]string, len(catalogColumns))}
		col := 0
		for _, cell := range record.Cells {
			if cell.Ref != "" {
				position := int(cell.Ref[0]) - 'A'
				if position < col || cell.Ref != fmt.Sprintf("%c%d", cell.Ref[0], record.Number) {
					return nil, errSpreadsheet
				}
				col = position
			}
			if col >= len(row.cells) {
				row.issue = "INVALID_COLUMN_COUNT"
				break
			}
			if cell.Formula != nil {
				row.issue = "FORMULA"
			}
			value := cell.Value
			switch cell.Type {
			case "s":
				index, err := strconv.Atoi(value)
				if err != nil || index < 0 || index >= len(shared) {
					return nil, errSpreadsheet
				}
				value = shared[index]
			case "inlineStr":
				value = cell.Inline.text()
			case "", "str", "n":
			default:
				row.issue = "INVALID_CELL_TYPE"
			}
			budget -= len(value)
			if budget < 0 {
				return nil, errSpreadsheet
			}
			row.cells[col] = value
			col++
		}
		rows = append(rows, row)
	}
}
