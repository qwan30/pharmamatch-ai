package matching

import (
	"math/big"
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
	IdentifierKind            string               `json:"identifierKind"`
	IdentifierValue           string               `json:"identifierValue"`
	IdentifierVerified        bool                 `json:"identifierVerified"`
	IdentifierMatchesSku      bool                 `json:"identifierMatchesSku"`
	IdentifierConflict        bool                 `json:"identifierConflict"`
	Brand                     string               `json:"brand"`
	GenericOnly               bool                 `json:"genericOnly"`
	Components                []identity.Component `json:"components"`
	DosageForm                string               `json:"dosageForm"`
	Route                     string               `json:"route"`
	ReleaseType               string               `json:"releaseType"`
	ManufacturerCode          string               `json:"manufacturerCode"`
	PackOrderUnit             string               `json:"packOrderUnit"`
	PackBaseUnit              string               `json:"packBaseUnit"`
	PackBaseUnitsPerOrderPack int64                `json:"packBaseUnitsPerOrderPack"`
	EvidenceSupported         bool                 `json:"evidenceSupported"`
	HasCriticalIssue          bool                 `json:"hasCriticalIssue"`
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

	verifiedID := strings.TrimSpace(obs.IdentifierValue) != "" &&
		obs.IdentifierVerified &&
		obs.IdentifierMatchesSku &&
		!obs.IdentifierConflict &&
		cand.MappingVerified

	g.G01 = evalG01(obs)
	g.G02 = evalG02(obs, cand, verifiedID)
	g.G03, g.G04 = evalG03G04(obs, cand, verifiedID)
	g.G05 = evalScalar(obs.DosageForm, cand.DosageForm, verifiedID)
	g.G06 = evalScalar(obs.Route, cand.Route, verifiedID)
	g.G07 = evalScalar(obs.ReleaseType, cand.ReleaseType, verifiedID)
	g.G08 = evalScalar(obs.ManufacturerCode, cand.ManufacturerCode, verifiedID)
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
	if strings.TrimSpace(obs.IdentifierValue) == "" {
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
	if obs.GenericOnly || !identity.Known(obs.Brand) {
		if verifiedID {
			return VerdictPass
		}
		return VerdictUnknown
	}
	obsBrand := identity.Canonical(obs.Brand)
	if identity.Known(cand.Brand) && obsBrand == identity.Canonical(cand.Brand) {
		return VerdictPass
	}
	for _, alias := range cand.VerifiedAliases {
		if identity.Known(alias) && obsBrand == identity.Canonical(alias) {
			return VerdictPass
		}
	}
	return VerdictConflict
}

func evalG03G04(obs ObservedIdentity, cand CandidateIdentity, verifiedID bool) (string, string) {
	if len(obs.Components) == 0 {
		if verifiedID {
			return VerdictPass, VerdictPass
		}
		return VerdictUnknown, VerdictUnknown
	}
	if len(cand.Components) == 0 {
		return VerdictUnknown, VerdictUnknown
	}
	obsMap := make(map[string]identity.Component, len(obs.Components))
	for _, c := range obs.Components {
		code := identity.Canonical(c.IngredientCode)
		if !identity.Known(code) {
			if verifiedID {
				return VerdictPass, VerdictPass
			}
			return VerdictUnknown, VerdictUnknown
		}
		obsMap[code] = c
	}
	candMap := make(map[string]identity.Component, len(cand.Components))
	for _, c := range cand.Components {
		code := identity.Canonical(c.IngredientCode)
		candMap[code] = c
	}
	if len(obsMap) != len(candMap) {
		return VerdictConflict, VerdictConflict
	}
	for code := range obsMap {
		if _, ok := candMap[code]; !ok {
			return VerdictConflict, VerdictConflict
		}
	}
	g04 := VerdictPass
	for code, oc := range obsMap {
		cc := candMap[code]
		cmp := compareStrength(oc, cc)
		if cmp == VerdictConflict {
			return VerdictPass, VerdictConflict
		}
		if cmp == VerdictUnknown {
			if !verifiedID {
				g04 = VerdictUnknown
			}
		}
	}
	return VerdictPass, g04
}

func compareStrength(obs, cand identity.Component) string {
	if !identity.Known(obs.Amount) || !identity.Known(obs.Unit) || !identity.Known(obs.DenominatorAmount) || !identity.Known(obs.DenominatorUnit) {
		return VerdictUnknown
	}
	if !identity.Known(cand.Amount) || !identity.Known(cand.Unit) || !identity.Known(cand.DenominatorAmount) || !identity.Known(cand.DenominatorUnit) {
		return VerdictUnknown
	}
	obsNum, obsNumDim, ok1 := normalizeMeasurement(obs.Amount, obs.Unit)
	candNum, candNumDim, ok2 := normalizeMeasurement(cand.Amount, cand.Unit)
	if !ok1 || !ok2 {
		return VerdictUnknown
	}
	if obsNumDim != candNumDim {
		return VerdictConflict
	}
	obsDen, obsDenDim, ok3 := normalizeMeasurement(obs.DenominatorAmount, obs.DenominatorUnit)
	candDen, candDenDim, ok4 := normalizeMeasurement(cand.DenominatorAmount, cand.DenominatorUnit)
	if !ok3 || !ok4 {
		return VerdictUnknown
	}
	if obsDenDim != candDenDim {
		return VerdictConflict
	}
	if obsDen.Sign() == 0 || candDen.Sign() == 0 {
		return VerdictUnknown
	}
	obsRatio := new(big.Rat).Quo(obsNum, obsDen)
	candRatio := new(big.Rat).Quo(candNum, candDen)
	if obsRatio.Cmp(candRatio) == 0 {
		return VerdictPass
	}
	return VerdictConflict
}

func normalizeMeasurement(amountStr, unitStr string) (*big.Rat, string, bool) {
	r, ok := new(big.Rat).SetString(strings.TrimSpace(amountStr))
	if !ok || r.Sign() <= 0 {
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
	case "ML":
		return r, "VOLUME", true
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
