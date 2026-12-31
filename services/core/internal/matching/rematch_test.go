package matching

import (
	"slices"
	"testing"

	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

func TestVerifiedIDCannotOverrideRowEvidence(t *testing.T) {
	cand := CandidateIdentity{
		MappingVerified: true, Status: "ACTIVE", CompleteIdentity: true, IndexCurrent: true,
		Brand: "Example", DosageForm: "TABLET", ManufacturerCode: "SYN-MFR-01", PackOrderUnit: "BOX",
		VerifiedAliases: []string{"Trade Name"},
		Components:      []identity.Component{{IngredientCode: "ING-A", Amount: "500", Unit: "mg"}},
	}
	for _, tt := range []struct{ raw, order, issue, reason string }{
		{"Example tablet", "PACK", "", ""},
		{"Trade Name tablet", "", "", ""},
		{"Example tablet SYN-MFR-01 SYN-MFR-01", "", "", ""},
		{"OtherBrand tablet", "", "", "G02_CONFLICT"},
		{"ExampleOther tablet", "", "", "G02_CONFLICT"},
		{"Example tablet capsule", "", "", "G05_CONFLICT"},
		{"Example tablet SYN-MFR-01 SYN-MFR-02", "", "", "G08_CONFLICT"},
		{"Example capsule", "BOX", "", "G05_CONFLICT"},
		{"Example tablet SYN-MFR-02", "", "", "G08_CONFLICT"},
		{"Example tablet", "BOTTLE", "", "G09_CONFLICT"},
		{"Example tablet", "", "AMBIGUOUS_LOCALE", "G11_UNKNOWN"},
		{"Example tablet", "", "LINE_TOTAL_MISMATCH", "G11_UNKNOWN"},
		{"Example tablet", "", "INVALID_QUANTITY", "G11_UNKNOWN"},
		{"Example tablet", "", "UNRECOGNIZED_ISSUE", "G11_UNKNOWN"},
	} {
		row := SQLRowIdentity{RawName: tt.raw, DosageForm: "tablet", Brand: "Example",
			Manufacturer: "SYN-MFR-01", OrderUnit: tt.order, EvidenceIds: []string{"ev-2"}}
		if tt.issue != "" {
			row.Issues = []string{tt.issue}
		}
		obs := row.observations(nil)
		obs.IdentifierValue, obs.IdentifierVerified, obs.IdentifierMatchesSku = "verified", true, true
		summary, proof := VerifyAllGates(obs, cand)
		if proof.Valid() != (tt.reason == "") || (tt.reason != "" && !slices.Equal(summary.FailedGates, []string{tt.reason})) {
			t.Errorf("row %+v: failed gates %v, proof %v", tt, summary.FailedGates, proof.Valid())
		}
	}
}

func TestCompoundDosageFormsAndIngredients(t *testing.T) {
	for _, tt := range []struct{ raw, form string }{
		{"Budget Med 123 ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01", "TABLET"},
		{"Budget Med 123 film-coated tablet", "FILM_COATED_TABLET"},
		{"Budget Med 123 viên nén bao phim", "FILM_COATED_TABLET"},
		{"Budget Med 123 oral ampoule", "ORAL_AMPOULE"},
	} {
		row := SQLRowIdentity{RawName: tt.raw, Brand: "Budget Med 123", DosageForm: tt.form}
		sum, _ := VerifyAllGates(row.observations(nil), CandidateIdentity{Brand: row.Brand, DosageForm: tt.form})
		if sum.Gates.G02 != VerdictPass || sum.Gates.G05 != VerdictPass {
			t.Errorf("%q: %+v", tt.raw, sum.Gates)
		}
	}
}

func TestRematchProtectsHumanWorkOnSameRevision(t *testing.T) {
	for _, tt := range []struct {
		decision    string
		lease, keep bool
	}{
		{"EXCLUDED", false, true}, {"MANUAL_MATCHED", false, true}, {"NEEDS_REVIEW", true, true},
		{"NEEDS_REVIEW", false, false}, {"AUTO_MATCHED", false, false},
	} {
		previous := q.LockMatchReviewTasksRow{RowID: "r1", RowRevisionID: "rev", Decision: tt.decision, LeaseActive: tt.lease, DecisionReason: "old"}
		incoming := RowMatchResultView{RowID: "r1", RowRevisionID: "rev", Decision: "AUTO_MATCHED", DecisionReason: "new"}
		got, keep := preserveReview(incoming, previous)
		if keep != tt.keep || keep && (got.Decision != tt.decision || got.DecisionReason != "old") {
			t.Errorf("bad rematch %+v for %+v", got, tt)
		}
		incoming.RowRevisionID = "rev2"
		if _, keep = preserveReview(incoming, previous); keep {
			t.Errorf("carried forward stale %+v", tt)
		}
	}
}

func TestCallbackRequiresQueuedRevisions(t *testing.T) {
	payload := []byte(`{"rows":[{"rowId":"r1","rowRevisionId":"a"},{"rowId":"r2","rowRevisionId":"b"}]}`)
	a := q.ListExtractedRowsByRunRow{ID: "r1", RowRevisionID: "a"}
	b := q.ListExtractedRowsByRunRow{ID: "r2", RowRevisionID: "b"}
	if !currentMatchInput("NEEDS_REVIEW", "run", "run", payload, []q.ListExtractedRowsByRunRow{a, b}) {
		t.Fatal("rejected current batch")
	}
	for _, tt := range []struct {
		status, run string
		rows        []q.ListExtractedRowsByRunRow
	}{
		{"APPLIED", "run", []q.ListExtractedRowsByRunRow{a, b}},
		{"READY", "new-run", []q.ListExtractedRowsByRunRow{a, b}},
		{"QUEUED_FOR_MATCH", "run", []q.ListExtractedRowsByRunRow{b, a}},
		{"NEEDS_REVIEW", "run", []q.ListExtractedRowsByRunRow{a, {ID: "r2", RowRevisionID: "c"}}},
	} {
		if currentMatchInput(tt.status, "run", tt.run, payload, tt.rows) {
			t.Errorf("accepted stale snapshot %+v", tt)
		}
	}
}
