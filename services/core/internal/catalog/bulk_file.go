package catalog

import (
	"bytes"
	"encoding/csv"
	"errors"
	"io"
	"path"
	"slices"
	"strings"
	"unicode"
	"unicode/utf8"
)

const maxImportRows = 5000

var catalogColumns = []string{"skuCode", "brand", "genericName", "familyCode", "manufacturerCode", "dosageForm", "route", "releaseType", "provenance", "status", "components", "pack", "identifiers"}
var errSpreadsheet = errors.New("invalid catalog spreadsheet")

type spreadsheetRow struct {
	number int
	cells  []string
	issue  string
}

func readSpreadsheet(filename string, data []byte) ([]spreadsheetRow, error) {
	var rows []spreadsheetRow
	var err error
	switch strings.ToLower(path.Ext(filename)) {
	case ".csv":
		rows, err = readCSV(data)
	case ".xlsx":
		rows, err = readXLSX(data)
	default:
		return nil, errSpreadsheet
	}
	if err != nil || len(rows) < 2 || rows[0].issue != "" || !slices.Equal(rows[0].cells, catalogColumns) {
		return nil, errSpreadsheet
	}
	return rows[1:], nil
}

func readCSV(data []byte) ([]spreadsheetRow, error) {
	if !utf8.Valid(data) || bytes.IndexByte(data, 0) >= 0 {
		return nil, errSpreadsheet
	}
	reader := csv.NewReader(bytes.NewReader(bytes.TrimPrefix(data, []byte("\ufeff"))))
	reader.FieldsPerRecord = -1
	var rows []spreadsheetRow
	for len(rows) <= maxImportRows+1 {
		fields, err := reader.Read()
		if errors.Is(err, io.EOF) {
			return rows, nil
		}
		if err != nil {
			return nil, err
		}
		number, _ := reader.FieldPos(0)
		if number > 1048576 {
			return nil, errSpreadsheet
		}
		row := spreadsheetRow{number: number, cells: fields}
		if len(fields) != len(catalogColumns) {
			row.issue = "INVALID_COLUMN_COUNT"
		}
		rows = append(rows, row)
	}
	return nil, errSpreadsheet
}

func safeCSVText(value string) string {
	for _, ch := range value {
		if unicode.IsControl(ch) || strings.ContainsRune("=+-@＝＋－＠", ch) {
			return "'" + value
		}
		if !unicode.IsSpace(ch) && !unicode.Is(unicode.Cf, ch) {
			break
		}
	}
	return value
}
