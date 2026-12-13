package catalog

import (
	"bytes"
	"encoding/json"
	"os"
	"testing"
)

func TestPolicyVectors(t *testing.T) {
	b, e := os.ReadFile("../../../../contracts/identity-rules/shared-test-vectors.jsonl")
	if e != nil {
		t.Fatal(e)
	}
	var first string
	for _, line := range bytes.Split(bytes.TrimSpace(b), []byte("\n")) {
		var test struct {
			Name        string
			Input       SKU
			Valid, Same bool
		}
		if err := json.Unmarshal(line, &test); err != nil {
			t.Fatal(err)
		}
		issue := normalize(&test.Input)
		if (issue == "") != test.Valid {
			t.Errorf("%s got %q", test.Name, issue)
		}
		if test.Name == "canonical" {
			first = test.Input.IdentitySignature
		}
		if test.Valid && (test.Input.IdentitySignature == first) != test.Same {
			t.Errorf("%s signature", test.Name)
		}
	}
}
