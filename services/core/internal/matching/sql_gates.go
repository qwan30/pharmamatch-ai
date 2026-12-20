package matching

import (
	"context"
	"encoding/json"
	"errors"
	"regexp"
	"strings"

	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

var (
	releaseExtendedRe  = regexp.MustCompile(`(?i)phóng\s+thích\s+kéo\s+dài|giải\s+phóng\s+kéo\s+dài|phong\s+thich\s+keo\s+dai|giai\s+phong\s+keo\s+dai|\b(?:extended|xr|sr|er)\b`)
	releaseDelayedRe   = regexp.MustCompile(`(?i)\b(?:delayed|dr)\b`)
	releaseImmediateRe = regexp.MustCompile(`(?i)\b(?:immediate|ir)\b`)
	routeOralRe        = regexp.MustCompile(`(?i)(?:^|[^\pL\pN_])(?:oral|uống|uong)(?:$|[^\pL\pN_])`)
	routeIVRe          = regexp.MustCompile(`(?i)(?:^|[^\pL\pN_])(?:intravenous|tiêm\s+tĩnh\s+mạch|tiem\s+tinh\s+mach|iv)(?:$|[^\pL\pN_])`)
	routeIMRe          = regexp.MustCompile(`(?i)(?:^|[^\pL\pN_])(?:intramuscular|tiêm\s+bắp|tiem\s+bap|im)(?:$|[^\pL\pN_])`)
	routeTopicalRe     = regexp.MustCompile(`(?i)(?:^|[^\pL\pN_])(?:topical|dùng\s+ngoài|dung\s+ngoai|bôi\s+ngoài|boi\s+ngoai)(?:$|[^\pL\pN_])`)
	dosageFormPatterns = []struct {
		pattern *regexp.Regexp
		form    string
	}{
		{regexp.MustCompile(`(?i)viên\s+sủi|vien\s+sui|effervescent\s+tablet`), "EFFERVESCENT_TABLET"},
		{regexp.MustCompile(`(?i)viên\s+(?:nén\s+)?bao\s+phim|vien\s+(?:nen\s+)?bao\s+phim|film[- ]?coated\s+tablet`), "FILM_COATED_TABLET"},
		{regexp.MustCompile(`(?i)viên\s+nén|vien\s+nen|tablet`), "TABLET"},
		{regexp.MustCompile(`(?i)viên\s+nang|vien\s+nang|capsule`), "CAPSULE"},
		{regexp.MustCompile(`(?i)siro|syrup`), "SYRUP"},
		{regexp.MustCompile(`(?i)ống\s+uống|ong\s+uong|oral\s+ampoule`), "ORAL_AMPOULE"},
		{regexp.MustCompile(`(?i)dung\s+dịch\s+tiêm|dung\s+dich\s+tiem|injection|ampoule`), "INJECTION"},
		{regexp.MustCompile(`(?i)thuốc\s+nhỏ\s+mắt|thuoc\s+nho\s+mat|eye\s+drops`), "EYE_DROPS"},
		{regexp.MustCompile(`(?i)kem\s+bôi|kem\s+boi|cream`), "CREAM"},
		{regexp.MustCompile(`(?i)\bgel\b`), "GEL"},
		{regexp.MustCompile(`(?i)thuốc\s+đặt|thuoc\s+dat|suppository`), "SUPPOSITORY"},
		{regexp.MustCompile(`(?i)(?:^|[^\pL\pN_])(?:gói|goi)(?:$|[^\pL\pN_])|sachet|powder`), "SACHET"},
		{regexp.MustCompile(`(?i)hỗn\s+dịch|hon\s+dich|suspension`), "SUSPENSION"},
	}
)

type SQLRowIdentity struct {
	SupplierID           string
	RawName              string
	SupplierSku          string
	Barcode              string
	Brand                string
	IngredientsRaw       []string
	StrengthRaw          []string
	DosageForm           string
	Route                string
	ReleaseType          string
	Manufacturer         string
	PackRaw              string
	OrderUnit            string
	EvidenceIds          []string
	Issues               []string
	PromptInjectionFlags []string
}

func observedRoute(rawName, structured string) (string, bool) {
	normalized := normalizeRowText(rawName)
	route := identity.Canonical(structured)
	if !identity.Known(route) {
		route = ""
	}
	for _, entry := range []struct {
		pattern *regexp.Regexp
		value   string
	}{{routeOralRe, "ORAL"}, {routeIVRe, "IV"}, {routeIMRe, "IM"}, {routeTopicalRe, "TOPICAL"}} {
		if entry.pattern.MatchString(normalized) {
			if route != "" && route != entry.value {
				return "", true
			}
			route = entry.value
		}
	}
	return route, false
}

func inferFromRawName(rawName, field string) string {
	normalized := normalizeRowText(rawName)
	switch field {
	case "dosageForm":
		for _, entry := range dosageFormPatterns {
			if entry.pattern.MatchString(normalized) {
				return entry.form
			}
		}
	case "releaseType":
		switch {
		case releaseExtendedRe.MatchString(normalized):
			return "EXTENDED"
		case releaseDelayedRe.MatchString(normalized):
			return "DELAYED"
		case releaseImmediateRe.MatchString(normalized):
			return "IMMEDIATE"
		}
	case "manufacturer":
		if m := mfrCodeRe.FindStringSubmatch(normalized); len(m) == 2 {
			return strings.ToUpper(m[1])
		}
	}
	return ""
}

func hasCriticalRowIssue(issues, promptInjectionFlags []string) bool {
	return len(issues) > 0 || len(promptInjectionFlags) > 0
}

func reconcile(raw, structured string) (string, bool) {
	if !identity.Known(structured) {
		return raw, false
	}
	value := identity.Canonical(structured)
	return value, raw != "" && raw != value
}

func (row SQLRowIdentity) observations(ingredientCodes map[string]string) ObservedIdentity {
	text := normalizeRowText(row.RawName)
	dosageForm := row.DosageForm
	formConflict := false
	remaining := text
	for _, entry := range dosageFormPatterns {
		if entry.pattern.MatchString(remaining) {
			var conflict bool
			dosageForm, conflict = reconcile(entry.form, dosageForm)
			formConflict = formConflict || conflict
			remaining = entry.pattern.ReplaceAllString(remaining, " ")
		}
	}
	route, routeConflict := observedRoute(row.RawName, row.Route)
	releaseType, releaseConflict := reconcile(inferFromRawName(row.RawName, "releaseType"), row.ReleaseType)
	mfr := row.Manufacturer
	mfrConflict := false
	for _, code := range mfrCodeRe.FindAllString(text, -1) {
		var conflict bool
		mfr, conflict = reconcile(identity.Canonical(code), mfr)
		mfrConflict = mfrConflict || conflict
	}
	packOrder, packBase, packCount, packConflict := extractObservedPack(row.PackRaw, row.RawName)
	if identity.Canonical(row.OrderUnit) != "PACK" {
		var orderConflict bool
		packOrder, orderConflict = reconcile(packOrder, row.OrderUnit)
		packConflict = packConflict || orderConflict
	}

	rawBrand := observedBrand(text)
	brandVal := strings.TrimSpace(row.Brand)
	if brandVal == "" {
		brandVal = rawBrand
	}

	hasCritical := hasCriticalRowIssue(row.Issues, row.PromptInjectionFlags)

	components, componentConflict := observedComponents(row, ingredientCodes)
	return ObservedIdentity{
		RawBrand:                     rawBrand,
		FormEvidenceConflict:         formConflict,
		ManufacturerEvidenceConflict: mfrConflict,
		ComponentEvidenceConflict:    componentConflict,
		PackEvidenceConflict:         packConflict,
		ReleaseEvidenceConflict:      releaseConflict,
		Brand:                        brandVal,
		Components:                   components,
		DosageForm:                   dosageForm,
		Route:                        route,
		RouteEvidenceConflict:        routeConflict,
		ReleaseType:                  releaseType,
		ManufacturerCode:             mfr,
		PackOrderUnit:                packOrder,
		PackBaseUnit:                 packBase,
		PackBaseUnitsPerOrderPack:    packCount,
		EvidenceSupported:            len(row.EvidenceIds) > 0,
		HasCriticalIssue:             hasCritical,
	}
}

// VerifyRowAgainstSKUFromSQL independently evaluates all 11 deterministic gates (G01-G11)
// using authoritative SQL sku_revisions, components, verified identifiers/aliases, and row_revisions.
func VerifyRowAgainstSKUFromSQL(ctx context.Context, tx *db.TenantTx, row SQLRowIdentity, skuID, expectedRevisionID string, allowUnverifiedID bool) (GateSummary, q.GetCurrentSkuForGateEvalRow, error) {
	sku, err := tx.Queries().GetCurrentSkuForGateEval(ctx, skuID)
	if err != nil {
		return GateSummary{}, q.GetCurrentSkuForGateEvalRow{}, err
	}
	if expectedRevisionID != "" && sku.SkuRevisionID != expectedRevisionID {
		return GateSummary{
			AllPassed:   false,
			HasConflict: true,
			FailedGates: []string{"G10_CONFLICT"},
		}, sku, nil
	}

	compRows, err := tx.Queries().ListSkuComponentsForRevisions(ctx, []string{sku.SkuRevisionID})
	if err != nil {
		return GateSummary{}, sku, err
	}
	candComps := make([]identity.Component, 0, len(compRows))
	ingredientCodes := make(map[string]string)
	for _, c := range compRows {
		for _, name := range c.IngredientNames {
			ingredientCodes[identity.Canonical(normalizeRowText(name))] = c.IngredientCode
		}
		candComps = append(candComps, identity.Component{
			IngredientCode:    c.IngredientCode,
			Amount:            c.Amount,
			Unit:              c.Unit,
			DenominatorAmount: c.DenominatorAmount,
			DenominatorUnit:   c.DenominatorUnit,
		})
	}
	aliasRows, err := tx.Queries().ListVerifiedAliasesForSkus(ctx, []string{sku.SkuID})
	if err != nil {
		return GateSummary{}, sku, err
	}
	aliases := make([]string, 0, len(aliasRows))
	for _, a := range aliasRows {
		aliases = append(aliases, a.RawAlias)
	}

	keys := (matchLookupRow{SupplierSku: row.SupplierSku, Barcode: row.Barcode}).identifiers()
	idVal, idKind := "", "SUPPLIER_SKU"
	idMatches, idConflict := false, false
	if len(keys) != 0 {
		lookup := make([]string, len(keys))
		for i, key := range keys {
			lookup[i] = key.lookupKey()
		}
		hits, err := tx.Queries().LookupMatchExact(ctx, q.LookupMatchExactParams{
			TenantID: tx.ID(), SupplierID: row.SupplierID, Keys: lookup,
		})
		if err != nil {
			return GateSummary{}, sku, err
		}
		byKey := make(map[exactKey][]string, len(keys))
		for _, hit := range hits {
			key := exactKey{hit.Code, hit.Kind}
			byKey[key] = append(byKey[key], hit.SkuID)
		}
		target, conflict := uniqueMatchTarget(keys, byKey)
		idMatches = target == sku.SkuID
		idConflict = conflict || target != "" && !idMatches
		if !allowUnverifiedID || idMatches || idConflict {
			key := keys[0]
			if len(byKey[key]) == 0 && len(keys) == 2 {
				key = keys[1]
			}
			idVal = key.code
			if key.kind == "B" {
				idKind = "BARCODE"
			}
		}
	}

	obs := row.observations(ingredientCodes)
	obs.IdentifierKind = idKind
	obs.IdentifierValue = idVal
	obs.IdentifierVerified = idMatches
	obs.IdentifierMatchesSku = idMatches
	obs.IdentifierConflict = idConflict
	cand := CandidateIdentity{
		SkuCode:                   sku.SkuCode,
		Status:                    sku.Status,
		CompleteIdentity:          sku.IdentitySignature != "" && sku.IdentitySignature != "UNKNOWN",
		IndexCurrent:              sku.RevisionActive,
		MappingVerified:           idMatches,
		Brand:                     sku.Brand,
		VerifiedAliases:           aliases,
		Components:                candComps,
		DosageForm:                sku.DosageForm,
		Route:                     sku.Route,
		ReleaseType:               sku.ReleaseType,
		ManufacturerCode:          sku.ManufacturerCode,
		PackOrderUnit:             sku.OrderUnit,
		PackBaseUnit:              sku.BaseUnit,
		PackBaseUnitsPerOrderPack: sku.BaseUnitsPerOrderPack,
	}
	sum, _ := VerifyAllGates(obs, cand)
	return sum, sku, nil
}

// MatchCandidatesForRow returns the latest match candidates for a specific document row.
func MatchCandidatesForRow(ctx context.Context, tx *db.TenantTx, documentID, rowID string) ([]MatchCandidateView, error) {
	run, err := tx.Queries().GetCurrentMatchRun(ctx, documentID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return []MatchCandidateView{}, nil
		}
		return nil, err
	}
	cands, err := tx.Queries().ListMatchCandidatesByRun(ctx, run.ID)
	if err != nil {
		return nil, err
	}
	out := make([]MatchCandidateView, 0)
	for _, c := range cands {
		if c.RowID != rowID {
			continue
		}
		var gates GateEvaluations
		_ = json.Unmarshal(c.Gates, &gates)
		rej := c.RejectionReasons
		if rej == nil {
			rej = []string{}
		}
		out = append(out, MatchCandidateView{
			SkuID:            c.SkuID,
			SkuRevisionID:    c.SkuRevisionID,
			SkuCode:          c.SkuCode,
			SkuRevisionNo:    c.SkuRevisionNo,
			Brand:            c.Brand,
			ExactMatch:       c.ExactMatch,
			Bm25Rank:         int4Ptr(c.Bm25Rank),
			DenseRank:        int4Ptr(c.DenseRank),
			FuzzyRank:        int4Ptr(c.FuzzyRank),
			RrfScoreBps:      c.RrfScoreBps,
			RerankerScoreBps: c.RerankerScoreBps,
			CalibratedPBps:   int4Ptr(c.CalibratedPBps),
			Gates:            gates,
			EligibleForAuto:  c.EligibleForAuto,
			RejectionReasons: rej,
		})
	}
	return out, nil
}
