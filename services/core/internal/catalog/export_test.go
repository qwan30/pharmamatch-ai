package catalog

import (
	"encoding/csv"
	"encoding/json"
	"strings"
	"testing"
)

func TestCatalogCSV(t *testing.T) {
	sku := SKU{ID: "SYN", Version: 3, Revision: 2, RevisionID: "rev", IdentitySignature: "sample", SKUCode: "SYN-1", Brand: "=SUM(1,2)", GenericName: "+x", Provenance: "@test", Status: "ACTIVE"}
	raw, err := json.Marshal(sku)
	if err != nil {
		t.Fatal(err)
	}
	var b strings.Builder
	writer := csv.NewWriter(&b)
	id, err := writeCSVPage(writer, [][]byte{raw})
	if err != nil || id != "SYN" {
		t.Fatal(err, id)
	}
	writer.Flush()
	rows, err := csv.NewReader(strings.NewReader(b.String())).ReadAll()
	if err != nil || len(rows) != 1 || strings.Join(rows[0][:3], "|") != "SYN-1|'=SUM(1,2)|'+x" || rows[0][8] != "'@test" || strings.Join(rows[0][13:], "|") != "SYN|3|2|rev|sample" {
		t.Fatalf("unexpected CSV %q %v", b.String(), err)
	}
}
