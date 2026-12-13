package catalog

import (
	"encoding/csv"
	"encoding/json"
	"strconv"

	"pharmamatch/core/internal/platform/spreadsheet"
)

func writeCSVPage(writer *csv.Writer, rows [][]byte) (string, error) {
	var after string
	for _, raw := range rows {
		var s SKU
		if err := json.Unmarshal(raw, &s); err != nil {
			return "", err
		}
		fields := []string{
			s.SKUCode, s.Brand, s.GenericName, s.FamilyCode, s.ManufacturerCode, s.DosageForm, s.Route, s.ReleaseType, s.Provenance, s.Status,
		}
		for _, value := range []any{s.Components, s.Pack, s.Identifiers} {
			data, err := json.Marshal(value)
			if err != nil {
				return "", err
			}
			fields = append(fields, string(data))
		}
		fields = append(fields, s.ID, strconv.FormatInt(s.Version, 10), strconv.FormatInt(s.Revision, 10), s.RevisionID, s.IdentitySignature)
		for index, text := range fields {
			fields[index] = spreadsheet.SafeText(text)
		}
		if err := writer.Write(fields); err != nil {
			return "", err
		}
		after = s.ID
	}
	return after, nil
}
