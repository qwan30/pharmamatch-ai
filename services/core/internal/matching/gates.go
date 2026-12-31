package matching

import (
	"math/big"
	"regexp"
	"strings"

	"pharmamatch/core/internal/platform/identity"
)

const (
	VerdictPass          = "PASS"
	VerdictUnknown       = "UNKNOWN"
	VerdictConflict      = "CONFLICT"
	VerdictNotApplicable = "NOT_APPLICABLE"

	PolicyVersionV1 = "policy-v1"
)

var (
	ingredientToken = regexp.MustCompile(`(?i)\b(amoxicillin|paracetamol|acetaminophen|caffeine|ibuprofen|ing-[a-z0-9-]+|syn-[0-9]+-[a-z]+)\b`)
	mfrCodeRe       = regexp.MustCompile(`(?i)\b(SYN-MFR-[A-Z0-9-]+|MFR-[A-Z0-9-]+)\b`)
)

type GateEvaluations struct {
	G01 string `json:"G01"`
	G02 string `json:"G02"`
	G03 string `json:"G03"`
	G04 string `json:"G04"`
	G05 string `json:"G05"`
	G06 string `json:"G06"`
	G07 string `json:"G07"`
	G08 string `json:"G08"`
	G09 string `json:"G09"`
	G10 string `json:"G10"`
	G11 string `json:"G11"`
}

type ObservedIdentity struct {
	RawBrand                     string               `json:"rawBrand"`
	FormEvidenceConflict         bool                 `json:"formEvidenceConflict"`
	ManufacturerEvidenceConflict bool                 `json:"manufacturerEvidenceConflict"`
	ReleaseEvidenceConflict      bool                 `json:"releaseEvidenceConflict"`
	RouteEvidenceConflict        bool                 `json:"routeEvidenceConflict"`
	PackEvidenceConflict         bool                 `json:"packEvidenceConflict"`
	ComponentEvidenceConflict    bool                 `json:"componentEvidenceConflict"`
	IdentifierKind               string               `json:"identifierKind"`
	IdentifierValue              string               `json:"identifierValue"`
	IdentifierVerified           bool                 `json:"identifierVerified"`
	IdentifierMatchesSku         bool                 `json:"identifierMatchesSku"`
	IdentifierConflict           bool                 `json:"identifierConflict"`
	Brand                        string               `json:"brand"`
	GenericOnly                  bool                 `json:"genericOnly"`
	Components                   []identity.Component `json:"components"`
	DosageForm                   string               `json:"dosageForm"`
	Route                        string               `json:"route"`
	ReleaseType                  string               `json:"releaseType"`
	ManufacturerCode             string               `json:"manufacturerCode"`
	PackOrderUnit                string               `json:"packOrderUnit"`
	PackBaseUnit                 string               `json:"packBaseUnit"`
	PackBaseUnitsPerOrderPack    int64                `json:"packBaseUnitsPerOrderPack"`
	EvidenceSupported            bool                 `json:"evidenceSupported"`
	HasCriticalIssue             bool                 `json:"hasCriticalIssue"`
}

type CandidateIdentity struct {
	SkuCode                   string               `json:"skuCode"`
	Brand                     string               `json:"brand"`
	VerifiedAliases           []string             `json:"verifiedAliases"`
	Components                []identity.Component `json:"components"`
	DosageForm                string               `json:"dosageForm"`
	Route                     string               `json:"route"`
	ReleaseType               string               `json:"releaseType"`
	ManufacturerCode          string               `json:"manufacturerCode"`
	PackOrderUnit             string               `json:"packOrderUnit"`
	PackBaseUnit              string               `json:"packBaseUnit"`
	PackBaseUnitsPerOrderPack int64                `json:"packBaseUnitsPerOrderPack"`
	Status                    string               `json:"status"`
	CompleteIdentity          bool                 `json:"completeIdentity"`
	IndexCurrent              bool                 `json:"indexCurrent"`
	MappingVerified           bool                 `json:"mappingVerified"`
}

type GateSummary struct {
	Gates           GateEvaluations
	AllPassed       bool
	HasConflict     bool
	HasUnknown      bool
	EligibleForAuto bool
	FailedGates     []string
}

type AllGatesPassedProof struct {
	proved bool
}

func (p AllGatesPassedProof) Valid() bool { return p.proved }

func VerifyAllGates(obs ObservedIdentity, cand CandidateIdentity) (GateSummary, AllGatesPassedProof) {
	var g GateEvaluations

	verifiedID := identity.Known(obs.IdentifierValue) &&
		obs.IdentifierVerified &&
		obs.IdentifierMatchesSku &&
		!obs.IdentifierConflict &&
		cand.MappingVerified

	g.G01 = evalG01(obs)
	g.G02 = evalG02(obs, cand, verifiedID)
	g.G03, g.G04 = evalG03G04(obs, cand, verifiedID)
	g.G05 = evalScalar(obs.DosageForm, cand.DosageForm, verifiedID)
	if obs.FormEvidenceConflict {
		g.G05 = VerdictConflict
	}
	g.G06 = evalScalar(obs.Route, cand.Route, verifiedID)
	if obs.RouteEvidenceConflict {
		g.G06 = VerdictConflict
	}
	g.G07 = evalScalar(obs.ReleaseType, cand.ReleaseType, verifiedID)
	if obs.ReleaseEvidenceConflict {
		g.G07 = VerdictConflict
	}
	g.G08 = evalScalar(obs.ManufacturerCode, cand.ManufacturerCode, verifiedID)
	if obs.ManufacturerEvidenceConflict {
		g.G08 = VerdictConflict
	}
	g.G09 = evalG09(obs, cand, verifiedID)
	g.G10 = evalG10(cand)
	g.G11 = evalG11(obs)

	summary := SummarizeGates(g)
	return summary, AllGatesPassedProof{proved: summary.AllPassed}
}

func SummarizeGates(g GateEvaluations) GateSummary {
	entries := []struct {
		code    string
		verdict string
	}{
		{"G01", g.G01}, {"G02", g.G02}, {"G03", g.G03}, {"G04", g.G04},
		{"G05", g.G05}, {"G06", g.G06}, {"G07", g.G07}, {"G08", g.G08},
		{"G09", g.G09}, {"G10", g.G10}, {"G11", g.G11},
	}
	var hasConflict, hasUnknown bool
	failed := []string{}
	for _, e := range entries {
		switch e.verdict {
		case VerdictConflict:
			hasConflict = true
			failed = append(failed, e.code+"_CONFLICT")
		case VerdictUnknown:
			hasUnknown = true
			failed = append(failed, e.code+"_UNKNOWN")
		case VerdictPass, VerdictNotApplicable:
		default:
			hasUnknown = true
			failed = append(failed, e.code+"_UNKNOWN")
		}
	}
	allPassed := !hasConflict && !hasUnknown
	return GateSummary{
		Gates:           g,
		AllPassed:       allPassed,
		HasConflict:     hasConflict,
		HasUnknown:      hasUnknown,
		EligibleForAuto: allPassed,
		FailedGates:     failed,
	}
}

func evalG01(obs ObservedIdentity) string {
	if obs.IdentifierConflict {
		return VerdictConflict
	}
	if !identity.Known(obs.IdentifierValue) {
		return VerdictNotApplicable
	}
	if obs.IdentifierVerified {
		if obs.IdentifierMatchesSku {
			return VerdictPass
		}
		return VerdictConflict
	}
	return VerdictUnknown
}

func evalG02(obs ObservedIdentity, cand CandidateIdentity, verifiedID bool) string {
	if identity.Known(obs.RawBrand) && !brandMatches(obs.RawBrand, cand) {
		label := strings.TrimSpace(ingredientToken.ReplaceAllString(mfrCodeRe.ReplaceAllString(obs.RawBrand, ""), ""))
		if identity.Known(label) && !brandMatches(label, cand) {
			return VerdictConflict
		}
	}
	if obs.GenericOnly || !identity.Known(obs.Brand) {
		if verifiedID {
			return VerdictPass
		}
		return VerdictUnknown
	}
	if brandMatches(obs.Brand, cand) {
		return VerdictPass
	}
	return VerdictConflict
}

func brandMatches(brand string, cand CandidateIdentity) bool {
	obsBrand := identity.Canonical(brand)
	if identity.Known(cand.Brand) && obsBrand == identity.Canonical(cand.Brand) {
		return true
	}
	for _, alias := range cand.VerifiedAliases {
		if identity.Known(alias) && obsBrand == identity.Canonical(alias) {
			return true
		}
	}
	return false
}

func evalG03G04(obs ObservedIdentity, cand CandidateIdentity, verifiedID bool) (string, string) {
	if obs.ComponentEvidenceConflict {
		return VerdictConflict, VerdictConflict
	}
	if len(cand.Components) == 0 {
		return VerdictUnknown, VerdictUnknown
	}
	if len(obs.Components) == 0 {
		if verifiedID {
			return VerdictPass, VerdictPass
		}
		return VerdictUnknown, VerdictUnknown
	}
	byCode := make(map[string]identity.Component, len(cand.Components))
	for _, component := range cand.Components {
		byCode[identity.Canonical(component.IngredientCode)] = component
	}
	known := make(map[string]identity.Component, len(obs.Components))
	var anonymous []identity.Component
	for _, component := range obs.Components {
		code := identity.Canonical(component.IngredientCode)
		if !identity.Known(code) {
			anonymous = append(anonymous, component)
			continue
		}
		if _, exists := known[code]; exists {
			return VerdictConflict, VerdictConflict
		}
		if _, exists := byCode[code]; !exists {
			return VerdictConflict, VerdictConflict
		}
		known[code] = component
	}
	if len(anonymous) == 0 && len(known) != len(byCode) {
		return VerdictConflict, VerdictConflict
	}
	g03, g04 := VerdictPass, VerdictPass
	if len(anonymous) > 0 {
		g03 = VerdictUnknown
	}
	for code, component := range known {
		verdict := compareStrength(component, byCode[code])
		if verdict == VerdictConflict {
			return g03, verdict
		}
		if verdict == VerdictUnknown && !verifiedID {
			g04 = verdict
		}
	}
	if len(anonymous) == 0 {
		return g03, g04
	}

	remaining := len(byCode) - len(known)
	matched := make(map[string]struct{}, remaining)
	for _, component := range anonymous {
		count, matchedCode := 0, ""
		for code, candidate := range byCode {
			if _, alreadyKnown := known[code]; alreadyKnown && remaining != 0 {
				continue
			}
			if compareStrength(component, candidate) != VerdictConflict {
				count++
				matchedCode = code
			}
		}
		if count == 0 {
			return VerdictUnknown, VerdictConflict
		}
		if _, _, observed := normalizeMeasurement(component.Amount, component.Unit); count == 1 && observed {
			matched[matchedCode] = struct{}{}
		}
	}
	if verifiedID && len(anonymous) == remaining && len(matched) == remaining {
		return VerdictPass, g04
	}
	return VerdictUnknown, VerdictUnknown
}

func compareStrength(obs, cand identity.Component) string {
	numerator := compareMeasurement(obs.Amount, obs.Unit, cand.Amount, cand.Unit)
	denominator := compareMeasurement(obs.DenominatorAmount, obs.DenominatorUnit, cand.DenominatorAmount, cand.DenominatorUnit)
	if numerator == VerdictConflict || denominator == VerdictConflict {
		return VerdictConflict
	}
	if numerator == VerdictUnknown || denominator == VerdictUnknown {
		return VerdictUnknown
	}
	return VerdictPass
}

func compareMeasurement(amount1, unit1, amount2, unit2 string) string {
	left, leftDimension, leftKnown := normalizeMeasurement(amount1, unit1)
	right, rightDimension, rightKnown := normalizeMeasurement(amount2, unit2)
	if !leftKnown || !rightKnown {
		return VerdictUnknown
	}
	if leftDimension != rightDimension || left.Cmp(right) != 0 {
		return VerdictConflict
	}
	return VerdictPass
}

func normalizeMeasurement(amountStr, unitStr string) (*big.Rat, string, bool) {
	r, ok := new(big.Rat).SetString(strings.TrimSpace(amountStr))
	if !ok || r.Sign() <= 0 || !identity.Known(unitStr) {
		return nil, "", false
	}
	u := identity.Canonical(unitStr)
	switch u {
	case "KG":
		return new(big.Rat).Mul(r, big.NewRat(1000000, 1)), "MASS", true
	case "G":
		return new(big.Rat).Mul(r, big.NewRat(1000, 1)), "MASS", true
	case "MG":
		return r, "MASS", true
	case "MCG", "UG", "ΜG", "µG":
		return new(big.Rat).Mul(r, big.NewRat(1, 1000)), "MASS", true
	case "L":
		return new(big.Rat).Mul(r, big.NewRat(1000, 1)), "VOLUME", true
	case "ML", "CC":
		return r, "VOLUME", true
	case "UL", "ΜL", "µL":
		return new(big.Rat).Mul(r, big.NewRat(1, 1000)), "VOLUME", true
	default:
		return r, "UNIT:" + u, true
	}
}

func evalScalar(obs, cand string, verifiedID bool) string {
	if !identity.Known(obs) {
		if verifiedID {
			return VerdictPass
		}
		return VerdictUnknown
	}
	if !identity.Known(cand) {
		return VerdictUnknown
	}
	if identity.Canonical(obs) == identity.Canonical(cand) {
		return VerdictPass
	}
	return VerdictConflict
}

func evalG09(obs ObservedIdentity, cand CandidateIdentity, verifiedID bool) string {
	if obs.PackEvidenceConflict {
		return VerdictConflict
	}
	obsOrderKnown := identity.Known(obs.PackOrderUnit)
	obsBaseKnown := identity.Known(obs.PackBaseUnit)
	obsCountKnown := obs.PackBaseUnitsPerOrderPack > 0

	if !obsOrderKnown && !obsBaseKnown && !obsCountKnown {
		if verifiedID {
			return VerdictPass
		}
		return VerdictUnknown
	}
	if obsOrderKnown && identity.Known(cand.PackOrderUnit) && identity.Canonical(obs.PackOrderUnit) != identity.Canonical(cand.PackOrderUnit) {
		return VerdictConflict
	}
	if obsBaseKnown && identity.Known(cand.PackBaseUnit) && identity.Canonical(obs.PackBaseUnit) != identity.Canonical(cand.PackBaseUnit) {
		return VerdictConflict
	}
	if obsCountKnown && cand.PackBaseUnitsPerOrderPack > 0 && obs.PackBaseUnitsPerOrderPack != cand.PackBaseUnitsPerOrderPack {
		return VerdictConflict
	}
	if (obsOrderKnown && !identity.Known(cand.PackOrderUnit)) ||
		(obsBaseKnown && !identity.Known(cand.PackBaseUnit)) ||
		(obsCountKnown && cand.PackBaseUnitsPerOrderPack <= 0) {
		return VerdictUnknown
	}
	if obsOrderKnown && obsBaseKnown && obsCountKnown {
		return VerdictPass
	}
	if verifiedID {
		return VerdictPass
	}
	return VerdictUnknown
}

func evalG10(cand CandidateIdentity) string {
	if identity.Canonical(cand.Status) != "ACTIVE" {
		return VerdictConflict
	}
	if !cand.CompleteIdentity || !cand.IndexCurrent {
		return VerdictUnknown
	}
	return VerdictPass
}

func evalG11(obs ObservedIdentity) string {
	if !obs.EvidenceSupported || obs.HasCriticalIssue {
		return VerdictUnknown
	}
	return VerdictPass
}
