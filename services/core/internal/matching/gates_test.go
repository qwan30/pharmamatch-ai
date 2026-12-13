package matching

import (
	"bufio"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

type gateVector struct {
	ID          string            `json:"id"`
	Category    string            `json:"category"`
	Description string            `json:"description"`
	Observed    ObservedIdentity  `json:"observed"`
	Candidate   CandidateIdentity `json:"candidate"`
	Expected    struct {
		G01             string `json:"G01"`
		G02             string `json:"G02"`
		G03             string `json:"G03"`
		G04             string `json:"G04"`
		G05             string `json:"G05"`
		G06             string `json:"G06"`
		G07             string `json:"G07"`
		G08             string `json:"G08"`
		G09             string `json:"G09"`
		G10             string `json:"G10"`
		G11             string `json:"G11"`
		AllPassed       bool   `json:"allPassed"`
		HasConflict     bool   `json:"hasConflict"`
		HasUnknown      bool   `json:"hasUnknown"`
		EligibleForAuto bool   `json:"eligibleForAuto"`
	} `json:"expected"`
}

func TestVerifyAllGatesParity221Vectors(t *testing.T) {
	path := filepath.Join("..", "..", "..", "..", "contracts", "identity-rules", "gate-test-vectors.jsonl")
	f, err := os.Open(path)
	if err != nil {
		t.Fatalf("open vectors: %v", err)
	}
	defer func() { _ = f.Close() }()

	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 64*1024), 1024*1024)
	count := 0
	for sc.Scan() {
		line := sc.Bytes()
		if len(line) == 0 {
			continue
		}
		var v gateVector
		if err := json.Unmarshal(line, &v); err != nil {
			t.Fatalf("unmarshal line %d: %v", count+1, err)
		}
		count++
		got, proof := VerifyAllGates(v.Observed, v.Candidate)
		wantG := GateEvaluations{
			G01: v.Expected.G01, G02: v.Expected.G02, G03: v.Expected.G03, G04: v.Expected.G04,
			G05: v.Expected.G05, G06: v.Expected.G06, G07: v.Expected.G07, G08: v.Expected.G08,
			G09: v.Expected.G09, G10: v.Expected.G10, G11: v.Expected.G11,
		}
		if got.Gates != wantG ||
			got.AllPassed != v.Expected.AllPassed ||
			got.HasConflict != v.Expected.HasConflict ||
			got.HasUnknown != v.Expected.HasUnknown ||
			got.EligibleForAuto != v.Expected.EligibleForAuto ||
			proof.Valid() != v.Expected.AllPassed {
			t.Errorf("%s (%s - %s):\n  got  gates=%+v all=%v conf=%v unk=%v auto=%v proof=%v\n  want gates=%+v all=%v conf=%v unk=%v auto=%v",
				v.ID, v.Category, v.Description,
				got.Gates, got.AllPassed, got.HasConflict, got.HasUnknown, got.EligibleForAuto, proof.Valid(),
				wantG, v.Expected.AllPassed, v.Expected.HasConflict, v.Expected.HasUnknown, v.Expected.EligibleForAuto)
		}
	}
	if err := sc.Err(); err != nil {
		t.Fatalf("scan error: %v", err)
	}
	if count < 200 {
		t.Fatalf("expected >= 200 vectors, got %d", count)
	}
	t.Logf("Verified %d/%d cross-language G01-G11 parity vectors", count, count)
}
