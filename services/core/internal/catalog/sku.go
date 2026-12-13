package catalog

import (
	"pharmamatch/core/internal/platform/identity"
	"strings"
)

type SKU struct {
	ID                string                `json:"id"`
	Version           int64                 `json:"version"`
	Revision          int64                 `json:"revision"`
	RevisionID        string                `json:"revisionId"`
	IdentitySignature string                `json:"identitySignature"`
	SKUCode           string                `json:"skuCode"`
	Brand             string                `json:"brand"`
	GenericName       string                `json:"genericName"`
	FamilyCode        string                `json:"familyCode"`
	ManufacturerCode  string                `json:"manufacturerCode"`
	DosageForm        string                `json:"dosageForm"`
	Route             string                `json:"route"`
	ReleaseType       string                `json:"releaseType"`
	Provenance        string                `json:"provenance"`
	Status            string                `json:"status"`
	Components        []identity.Component  `json:"components"`
	Pack              identity.Pack         `json:"pack"`
	Identifiers       []identity.Identifier `json:"identifiers"`
	Quality           []string              `json:"quality"`
}

func normalize(s *SKU) string {
	s.SKUCode = identity.Canonical(s.SKUCode)
	s.Brand = strings.TrimSpace(s.Brand)
	s.FamilyCode = identity.Canonical(s.FamilyCode)
	if s.FamilyCode == "" {
		s.FamilyCode = s.SKUCode
	}
	s.ManufacturerCode = identity.Canonical(s.ManufacturerCode)
	s.DosageForm = identity.Canonical(s.DosageForm)
	s.Route = identity.Canonical(s.Route)
	s.ReleaseType = identity.Canonical(s.ReleaseType)
	if !identity.Code(s.SKUCode) || !identity.Code(s.FamilyCode) || !identity.Text(s.Brand) || !identity.Known(s.Provenance) ||
		(s.Status != "ACTIVE" && s.Status != "DRAFT") || s.Components == nil || s.Identifiers == nil || s.Pack.Levels == nil || len(s.Identifiers) > 32 {
		return "INVALID_SKU"
	}
	for _, v := range []string{s.GenericName, s.ManufacturerCode, s.DosageForm, s.Route, s.ReleaseType} {
		if v != "" && !identity.Text(v) {
			return "INVALID_SKU"
		}
	}
	if !identity.Components(s.Components) {
		return "INVALID_COMPONENT"
	}
	if s.Status == "DRAFT" && (s.Pack.BaseUnitsPerOrderPack == 0 || s.Pack.OrderUnit == "UNKNOWN" && s.Pack.BaseUnit == "UNKNOWN" && s.Pack.BaseUnitsPerOrderPack == 1) && len(s.Pack.Levels) == 0 {
		s.Pack = identity.Pack{OrderUnit: "UNKNOWN", BaseUnit: "UNKNOWN", BaseUnitsPerOrderPack: 1, Levels: []identity.Level{}}
	} else if !identity.Hierarchy(&s.Pack) {
		return "INVALID_PACK"
	}
	seen := map[string]bool{}
	for i := range s.Identifiers {
		it := &s.Identifiers[i]
		it.Kind = identity.Canonical(it.Kind)
		it.Value = identity.Canonical(it.Value)
		key := it.Kind + "|" + it.Value
		if !identity.Code(it.Kind) || !identity.Known(it.Value) || seen[key] || it.Kind == "INTERNAL_SKU" && it.Value != s.SKUCode {
			return "INVALID_IDENTIFIER"
		}
		seen[key] = true
	}
	s.Quality = []string{}
	s.IdentitySignature = ""
	if s.Status == "DRAFT" {
		s.Quality = append(s.Quality, "MISSING_IDENTITY")
		return ""
	}
	if !identity.Known(s.Brand) || !identity.Known(s.DosageForm) || !identity.Known(s.Route) || !identity.Known(s.ReleaseType) || !identity.Code(s.ManufacturerCode) || len(s.Components) == 0 {
		return "MISSING_IDENTITY"
	}
	s.IdentitySignature = identity.Signature(s.Brand, s.DosageForm, s.Route, s.ReleaseType, s.ManufacturerCode, s.Components, s.Pack)
	return ""
}
