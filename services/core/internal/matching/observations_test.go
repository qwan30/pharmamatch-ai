package matching

import (
	"testing"

	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

func TestFuzzyTermFallsBackToRawDocumentName(t *testing.T) {
	for _, tt := range []struct {
		row  matchLookupRow
		want string
	}{
		{matchLookupRow{Brand: " PanaDol ", RawName: "500mg Panadol"}, "panadol"},
		{matchLookupRow{RawName: "Panadol 500mg"}, "panadol"},
		{matchLookupRow{Brand: "-", RawName: "５００mg Panadol"}, "500mg panadol"},
		{matchLookupRow{RawName: "--"}, ""},
	} {
		if got := tt.row.fuzzyTerm(); got != tt.want {
			t.Errorf("fuzzy term for %+v = %q, want %q", tt.row, got, tt.want)
		}
	}
}

func TestDocumentComponentEvidence(t *testing.T) {
	for _, tt := range []struct {
		name, explicit, g03, g04 string
	}{
		{"Paracetamol 500mg/1 viên", "0.5g/tablet", VerdictPass, VerdictPass},
		{"Acetaminophen 500mg/tablet", "", VerdictPass, VerdictPass},
		{"Paracetamol 500mg", "", VerdictPass, VerdictUnknown},
		{"Amoxicillin: 500mg/5ml", "", VerdictConflict, VerdictConflict},
		{"Example 500mg/tablet (Amoxicillin)", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Example 500mg/5cc", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Example 500mg per 5 cc", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Example 500mg/0ml", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Example 500mg/0 tablet", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Example 500mg/tablet (Ibuprofen)", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Example -500mg/tablet", "500mg/tablet", VerdictConflict, VerdictConflict},
		{"Paracetamol 500mg/1 viên", "500mg/5ml", VerdictConflict, VerdictConflict},
		{"Unknown drug 500mg/5ml", "500mg", VerdictUnknown, VerdictConflict},
	} {
		t.Run(tt.name+tt.explicit, func(t *testing.T) {
			row := SQLRowIdentity{RawName: tt.name, StrengthRaw: []string{tt.explicit}}
			components, conflict := observedComponents(row, map[string]string{
				"PARACETAMOL": "ING-A", "ACETAMINOPHEN": "ING-A",
			})
			g03, g04 := evalG03G04(ObservedIdentity{Components: components, ComponentEvidenceConflict: conflict},
				CandidateIdentity{Components: []identity.Component{{
					IngredientCode: "ING-A", Amount: "500", Unit: "mg", DenominatorAmount: "1", DenominatorUnit: "tablet",
				}}}, false)
			if g03 != tt.g03 || g04 != tt.g04 {
				t.Fatalf("G03/G04 = %s/%s, want %s/%s", g03, g04, tt.g03, tt.g04)
			}
		})
	}
}

func TestInferFromRawNameWordBoundariesAndDosageOrder(t *testing.T) {
	for _, tt := range []struct {
		raw, field, want string
	}{
		{"Tobramycin Eye Drops 5ml", "releaseType", ""},
		{"Erythromycin 500mg", "releaseType", ""},
		{"Irbesartan 150mg", "releaseType", ""},
		{"Example XR 500mg", "releaseType", "EXTENDED"},
		{"Example DR 500mg", "releaseType", "DELAYED"},
		{"Example IR 500mg", "releaseType", "IMMEDIATE"},
		{"Paracetamol viên nén bao phim 500mg", "dosageForm", "FILM_COATED_TABLET"},
		{"Paracetamol viên sủi 500mg", "dosageForm", "EFFERVESCENT_TABLET"},
		{"Tobramycin thuốc nhỏ mắt 5ml", "dosageForm", "EYE_DROPS"},
		{"Canxi ống uống 10ml", "dosageForm", "ORAL_AMPOULE"},
	} {
		if got := inferFromRawName(tt.raw, tt.field); got != tt.want {
			t.Errorf("inferFromRawName(%q, %q) = %q, want %q", tt.raw, tt.field, got, tt.want)
		}
	}
}

func TestShorthandPackRequiresDelimiterAndPreservesStrength(t *testing.T) {
	for _, text := range []string{"Vitamin H 100 mg", "Example H of 100"} {
		order, unit, count, conflict := extractObservedPack("", text)
		if order != "" || unit != "" || count != 0 || conflict {
			t.Fatalf("extractObservedPack(%q) = %q/%q/%d/%t, want empty", text, order, unit, count, conflict)
		}
	}
	comps, conflict := readStrengths("Vitamin H 100 mg", true)
	if conflict || len(comps) != 1 || comps[0].Amount != "100" || comps[0].Unit != "mg" {
		t.Fatalf("readStrengths(\"Vitamin H 100 mg\") = %+v, conflict=%t", comps, conflict)
	}
}

func TestSeparatedIngredientAndStrengthEvidence(t *testing.T) {
	aliases := map[string]string{"PARACETAMOL": "ING-A"}
	cand := CandidateIdentity{Components: []identity.Component{{
		IngredientCode: "ING-A", Amount: "500", Unit: "mg", DenominatorAmount: "1", DenominatorUnit: "tablet",
	}}}
	for _, tt := range []struct {
		name     string
		row      SQLRowIdentity
		wantG03  string
		wantG04  string
		wantConf bool
	}{
		{
			"name_plus_structured",
			SQLRowIdentity{RawName: "Paracetamol Extra", StrengthRaw: []string{"500mg/tablet"}, IngredientsRaw: []string{"ING-A"}},
			VerdictPass, VerdictPass, false,
		},
		{
			"name_without_strength",
			SQLRowIdentity{RawName: "Paracetamol Extra"},
			VerdictPass, VerdictUnknown, false,
		},
		{
			"conflicting_name_and_ingredients_raw",
			SQLRowIdentity{RawName: "Amoxicillin Extra", StrengthRaw: []string{"500mg/tablet"}, IngredientsRaw: []string{"ING-A"}},
			VerdictConflict, VerdictConflict, true,
		},
	} {
		t.Run(tt.name, func(t *testing.T) {
			comps, conflict := observedComponents(tt.row, aliases)
			if conflict != tt.wantConf {
				t.Fatalf("conflict = %t, want %t (comps=%+v)", conflict, tt.wantConf, comps)
			}
			g03, g04 := evalG03G04(ObservedIdentity{Components: comps, ComponentEvidenceConflict: conflict}, cand, false)
			if g03 != tt.wantG03 || g04 != tt.wantG04 {
				t.Fatalf("G03/G04 = %s/%s, want %s/%s", g03, g04, tt.wantG03, tt.wantG04)
			}
		})
	}
}

func TestObservedPackAndIdentifierConflicts(t *testing.T) {
	_, _, _, conflict := extractObservedPack("H100", "Example 500mg/tablet H50")
	if !conflict {
		t.Fatal("raw/structured pack discrepancy was discarded")
	}
	if got := inferFromRawName("Example viên nén phóng thích kéo dài 500mg/tablet", "releaseType"); got != "EXTENDED" {
		t.Fatalf("release type = %q", got)
	}
	keys := (matchLookupRow{SupplierSku: "code", Barcode: "123"}).identifiers()
	if len(keys) != 2 {
		t.Fatalf("identifier lookup discarded source evidence: %v", keys)
	}
	exact := map[exactKey][]string{keys[0]: {"sku1"}, keys[1]: {"sku2"}}
	if target, conflict := uniqueMatchTarget(keys, exact); target != "" || !conflict {
		t.Fatalf("conflicting supplier code/barcode resolved to %q; conflict = %t", target, conflict)
	}
}

func TestVietnamesePackObservation(t *testing.T) {
	for _, tt := range []struct {
		text, order, unit string
		count             int64
	}{
		{"Hộp 10 vỉ x 10 viên", "BOX", "TABLET", 100},
		{"Hộp 3 vỉ x 10 viên nang", "BOX", "CAPSULE", 30},
		{"H100", "BOX", "", 100},
		{"H/10x10", "BOX", "", 100},
		{"Chai 60ml", "BOTTLE", "ML", 60},
		{"Tuýp 15g", "TUBE", "G", 15},
		{"Lọ 30 viên", "BOTTLE", "TABLET", 30},
	} {
		t.Run(tt.text, func(t *testing.T) {
			order, unit, count, conflict := extractObservedPack("", "Example 500mg "+tt.text)
			if order != tt.order || unit != tt.unit || count != tt.count || conflict {
				t.Fatalf("pack = %s/%s/%d, want %s/%s/%d", order, unit, count, tt.order, tt.unit, tt.count)
			}
		})
	}
}

func TestRouteWordBoundariesAvoidVietnameseSubstringFalsePositives(t *testing.T) {
	for _, tt := range []struct {
		raw, want string
	}{
		{"Duong huyet 500mg", ""},
		{"Thuong ton 500mg", ""},
		{"Luong tim mach 500mg", ""},
		{"Ivermectin 3mg", ""},
		{"Thuốc uống Paracetamol 500mg", "ORAL"},
		{"Paracetamol uong 500mg", "ORAL"},
		{"Paracetamol IV 500mg", "IV"},
		{"Diclofenac IM 75mg", "IM"},
		{"Hydrocortisone dùng ngoài", "TOPICAL"},
	} {
		if got, conflict := observedRoute(tt.raw, ""); conflict || got != tt.want {
			t.Errorf("observedRoute(%q) = %q, conflict %t, want %q", tt.raw, got, conflict, tt.want)
		}
	}
}

func TestRouteConflictOverridesVerifiedIdentifier(t *testing.T) {
	for _, tt := range []struct{ raw, structured, want string }{
		{"Example ORAL / IV", "", VerdictConflict},
		{"Example IV", "ORAL", VerdictConflict},
		{"Example ORAL uống", "oral", VerdictPass},
	} {
		route, conflict := observedRoute(tt.raw, tt.structured)
		summary, _ := VerifyAllGates(ObservedIdentity{
			Route: route, RouteEvidenceConflict: conflict,
			IdentifierValue: "verified", IdentifierVerified: true, IdentifierMatchesSku: true,
		}, CandidateIdentity{Route: "ORAL", MappingVerified: true})
		if summary.Gates.G06 != tt.want {
			t.Errorf("%q with route %q got %s, want %s", tt.raw, tt.structured, summary.Gates.G06, tt.want)
		}
	}
}

func TestDynamicCatalogIngredientNamesInGoObservations(t *testing.T) {
	aliases := map[string]string{
		"METFORMIN":  "ING-MET",
		"GLUCOPHAGE": "ING-MET",
	}
	cand := CandidateIdentity{Components: []identity.Component{{
		IngredientCode: "ING-MET", Amount: "500", Unit: "mg", DenominatorAmount: "1", DenominatorUnit: "tablet",
	}}}
	for _, row := range []SQLRowIdentity{
		{RawName: "Glucophage 500mg/tablet"},
		{RawName: "Glucophage Extra", StrengthRaw: []string{"500mg/tablet"}},
	} {
		comps, conflict := observedComponents(row, aliases)
		if conflict {
			t.Fatalf("unexpected conflict for %+v", row)
		}
		g03, g04 := evalG03G04(ObservedIdentity{Components: comps, ComponentEvidenceConflict: conflict}, cand, false)
		if g03 != VerdictPass || g04 != VerdictPass {
			t.Fatalf("%q => G03/G04 = %s/%s, want PASS/PASS (comps=%+v)", row.RawName, g03, g04, comps)
		}
	}
}

func TestPackTrailingPeriodMatchesPython(t *testing.T) {
	order, unit, count, conflict := extractObservedPack("", "Example Hộp 100 viên.")
	if order != "BOX" || unit != "TABLET" || count != 100 || conflict {
		t.Fatalf("got %s/%s/%d conflict=%t", order, unit, count, conflict)
	}
	order, unit, count, _ = extractObservedPack("", "Example Hộp 100.5")
	if order != "" || unit != "" || count != 0 {
		t.Fatalf("expected decimal not parsed as pack, got %s/%s/%d", order, unit, count)
	}
}

func TestReviewRound1GoParityFixes(t *testing.T) {
	candML := CandidateIdentity{Components: []identity.Component{{
		IngredientCode: "ING-X", Amount: "5", Unit: "ml", DenominatorAmount: "1", DenominatorUnit: "tablet",
	}}}
	ccComps, ccConflict := observedComponents(SQLRowIdentity{
		RawName:        "Dung dich 5 cc/1 viên",
		IngredientsRaw: []string{"ING-X"},
	}, nil)
	if ccConflict {
		t.Fatalf("unexpected component conflict for 5 cc: %+v", ccComps)
	}
	if g03, g04 := evalG03G04(ObservedIdentity{Components: ccComps}, candML, false); g03 != VerdictPass || g04 != VerdictPass {
		t.Fatalf("5 cc vs 5 ml => %s/%s, want PASS/PASS", g03, g04)
	}

	for _, tt := range []struct {
		raw, want string
	}{
		{"Panadol vien nen", "Panadol"},
		{"Efferalgan effervescent tablet", "Efferalgan"},
		{"Mega500mg", "Mega500mg"},
	} {
		if got := observedBrand(tt.raw); got != tt.want {
			t.Errorf("observedBrand(%q) = %q, want %q", tt.raw, got, tt.want)
		}
	}

	dashComps, dashConflict := readStrengths("Paracetamol-500mg", true)
	if dashConflict || len(dashComps) != 1 || dashComps[0].Amount != "500" || dashComps[0].Unit != "mg" {
		t.Fatalf("readStrengths(Paracetamol-500mg) = %+v, conflict=%t", dashComps, dashConflict)
	}
	for _, rejected := range []string{"Drug .5mg", "Mega500mg"} {
		if got, _ := readStrengths(rejected, true); len(got) != 0 {
			t.Fatalf("readStrengths(%q) = %+v, want empty", rejected, got)
		}
	}

	order, unit, count, conflict := extractObservedPack("", "Hop 100 vienXYZ")
	if order != "BOX" || unit != "" || count != 100 || conflict {
		t.Fatalf("extractObservedPack(Hop 100 vienXYZ) = %s/%s/%d conflict=%t", order, unit, count, conflict)
	}

	if got := evalG01(ObservedIdentity{IdentifierValue: "UNKNOWN"}); got != VerdictNotApplicable {
		t.Fatalf("evalG01(UNKNOWN) = %s, want NOT_APPLICABLE", got)
	}
	if got := evalG01(ObservedIdentity{IdentifierValue: "", IdentifierConflict: true}); got != VerdictConflict {
		t.Fatalf("evalG01(empty+conflict) = %s, want CONFLICT", got)
	}

	rowRev := q.ListExtractedRowsByRunRow{PromptInjectionFlags: []string{"INJECTION_ROLE_OVERRIDE"}}
	gSum, proof := VerifyAllGates(
		ObservedIdentity{HasCriticalIssue: hasCriticalRowIssue(nil, rowRev.PromptInjectionFlags), EvidenceSupported: true},
		CandidateIdentity{Status: "ACTIVE", CompleteIdentity: true, IndexCurrent: true},
	)
	if gSum.Gates.G11 != VerdictUnknown || proof.Valid() {
		t.Fatalf("expected G11 UNKNOWN on critical issue flag, got %s valid=%t", gSum.Gates.G11, proof.Valid())
	}
}
