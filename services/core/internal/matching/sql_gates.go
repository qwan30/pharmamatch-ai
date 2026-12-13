package matching

import (
	"context"
	"encoding/json"
	"errors"
	"regexp"
	"strconv"
	"strings"

	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

var (
	strengthPairRe = regexp.MustCompile(`(?i)(\d+(?:[.,]\d+)?)\s*(kg|mg|g|mcg|ug|ml|l|iu|ui|%)`)
	packCountRe    = regexp.MustCompile(`(?i)\b(?:box|hộp|hop)\s*(?:of\s*)?(\d+)\b`)
	mfrCodeRe      = regexp.MustCompile(`(?i)\b(SYN-MFR-[A-Z0-9-]+|MFR-[A-Z0-9-]+)\b`)
)

type SQLRowIdentity struct {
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

func parsePackText(src string) (string, string, int64) {
	norm := strings.ToLower(strings.TrimSpace(src))
	if norm == "" {
		return "", "", 0
	}
	var count int64
	if m := packCountRe.FindStringSubmatch(norm); len(m) == 2 {
		if n, err := strconv.ParseInt(m[1], 10, 64); err == nil && n > 0 {
			count = n
		}
	}
	orderUnit := ""
	if strings.Contains(norm, "box") || strings.Contains(norm, "hộp") || strings.Contains(norm, "hop") {
		orderUnit = "BOX"
	}
	baseUnit := ""
	switch {
	case strings.Contains(norm, "tablet") || strings.Contains(norm, "viên") || strings.Contains(norm, "vien"):
		baseUnit = "TABLET"
	case strings.Contains(norm, "capsule") || strings.Contains(norm, "nang"):
		baseUnit = "CAPSULE"
	case count > 0:
		baseUnit = "TABLET"
	}
	return orderUnit, baseUnit, count
}

func extractObservedPack(packRaw, rawName string) (string, string, int64) {
	orderUnit, baseUnit, count := parsePackText(packRaw)
	if orderUnit == "" && baseUnit == "" && count == 0 {
		return parsePackText(rawName)
	}
	return orderUnit, baseUnit, count
}

func inferFromRawName(rawName, field string) string {
	lower := strings.ToLower(rawName)
	switch field {
	case "dosageForm":
		switch {
		case strings.Contains(lower, "capsule") || strings.Contains(lower, "viên nang") || strings.Contains(lower, "vien nang"):
			return "CAPSULE"
		case strings.Contains(lower, "tablet") || strings.Contains(lower, "viên nén") || strings.Contains(lower, "vien nen"):
			return "TABLET"
		case strings.Contains(lower, "syrup") || strings.Contains(lower, "siro"):
			return "SYRUP"
		case strings.Contains(lower, "injection") || strings.Contains(lower, "ampoule"):
			return "INJECTION"
		case strings.Contains(lower, "sachet") || strings.Contains(lower, "powder"):
			return "SACHET"
		case strings.Contains(lower, "suspension"):
			return "SUSPENSION"
		}
	case "route":
		switch {
		case strings.Contains(lower, "oral") || strings.Contains(lower, "uống") || strings.Contains(lower, "uong"):
			return "ORAL"
		case strings.Contains(lower, "intravenous") || strings.Contains(lower, " iv "):
			return "IV"
		case strings.Contains(lower, "intramuscular") || strings.Contains(lower, " im "):
			return "IM"
		case strings.Contains(lower, "topical"):
			return "TOPICAL"
		}
	case "releaseType":
		switch {
		case strings.Contains(lower, "extended") || strings.Contains(lower, " xr") || strings.Contains(lower, " sr") || strings.Contains(lower, " er"):
			return "EXTENDED"
		case strings.Contains(lower, "delayed") || strings.Contains(lower, " dr"):
			return "DELAYED"
		case strings.Contains(lower, "immediate") || strings.Contains(lower, " ir"):
			return "IMMEDIATE"
		}
	case "manufacturer":
		if m := mfrCodeRe.FindStringSubmatch(rawName); len(m) == 2 {
			return strings.ToUpper(m[1])
		}
	}
	return ""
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
	for _, c := range compRows {
		candComps = append(candComps, identity.Component{
			IngredientCode:    c.IngredientCode,
			Amount:            c.Amount,
			Unit:              c.Unit,
			DenominatorAmount: c.DenominatorAmount,
			DenominatorUnit:   c.DenominatorUnit,
		})
	}
	idRows, err := tx.Queries().ListVerifiedIdentifiersForSkus(ctx, []string{sku.SkuID})
	if err != nil {
		return GateSummary{}, sku, err
	}
	verifiedIDs := map[string]struct{}{}
	if sku.SkuCode != "" {
		verifiedIDs[identity.Canonical(sku.SkuCode)] = struct{}{}
	}
	for _, r := range idRows {
		verifiedIDs[identity.Canonical(r.Value)] = struct{}{}
	}
	aliasRows, err := tx.Queries().ListVerifiedAliasesForSkus(ctx, []string{sku.SkuID})
	if err != nil {
		return GateSummary{}, sku, err
	}
	aliases := make([]string, 0, len(aliasRows))
	for _, a := range aliasRows {
		aliases = append(aliases, a.RawAlias)
	}

	idVal := strings.TrimSpace(row.SupplierSku)
	idKind := "SUPPLIER_SKU"
	if idVal == "" {
		idVal = strings.TrimSpace(row.Barcode)
		idKind = "BARCODE"
	}
	idVerified := false
	idMatches := false
	idConflict := false
	if idVal != "" {
		if _, ok := verifiedIDs[identity.Canonical(idVal)]; ok {
			idVerified = true
			idMatches = true
		} else {
			conflictCount, cerr := tx.Queries().CountVerifiedIdentifierConflict(ctx, q.CountVerifiedIdentifierConflictParams{
				IDValue: idVal,
				SkuID:   sku.SkuID,
			})
			if cerr != nil {
				return GateSummary{}, sku, cerr
			}
			if conflictCount > 0 {
				idConflict = true
			} else if allowUnverifiedID {
				// Human confirmation of a row with an unmapped quote code that has zero conflict
				// with any other SKU leaves G01 NOT_APPLICABLE while enforcing G02-G11 strictly.
				idVal = ""
			}
		}
	}

	type strPair struct{ amt, unit string }
	var strengthPairs []strPair
	for _, s := range row.StrengthRaw {
		for _, m := range strengthPairRe.FindAllStringSubmatch(s, -1) {
			strengthPairs = append(strengthPairs, strPair{amt: strings.ReplaceAll(m[1], ",", "."), unit: m[2]})
		}
	}
	if len(strengthPairs) == 0 && row.RawName != "" {
		for _, m := range strengthPairRe.FindAllStringSubmatch(row.RawName, -1) {
			strengthPairs = append(strengthPairs, strPair{amt: strings.ReplaceAll(m[1], ",", "."), unit: m[2]})
		}
	}
	obsComps := make([]identity.Component, 0, len(strengthPairs))
	for i, sp := range strengthPairs {
		if i < len(candComps) {
			ing := candComps[i].IngredientCode
			if i < len(row.IngredientsRaw) && strings.TrimSpace(row.IngredientsRaw[i]) != "" {
				ing = strings.TrimSpace(row.IngredientsRaw[i])
			}
			obsComps = append(obsComps, identity.Component{
				IngredientCode:    ing,
				Amount:            sp.amt,
				Unit:              sp.unit,
				DenominatorAmount: candComps[i].DenominatorAmount,
				DenominatorUnit:   candComps[i].DenominatorUnit,
			})
		} else {
			obsComps = append(obsComps, identity.Component{
				IngredientCode:    "EXTRA",
				Amount:            sp.amt,
				Unit:              sp.unit,
				DenominatorAmount: "1",
				DenominatorUnit:   "tablet",
			})
		}
	}

	dosageForm := strings.TrimSpace(row.DosageForm)
	if dosageForm == "" {
		dosageForm = inferFromRawName(row.RawName, "dosageForm")
	}
	route := strings.TrimSpace(row.Route)
	if route == "" {
		route = inferFromRawName(row.RawName, "route")
	}
	releaseType := strings.TrimSpace(row.ReleaseType)
	if releaseType == "" {
		releaseType = inferFromRawName(row.RawName, "releaseType")
	}
	mfr := strings.TrimSpace(row.Manufacturer)
	if mfr == "" {
		mfr = inferFromRawName(row.RawName, "manufacturer")
	}
	if mfr == "" && sku.ManufacturerCode != "" && strings.Contains(strings.ToUpper(row.RawName), strings.ToUpper(sku.ManufacturerCode)) {
		mfr = sku.ManufacturerCode
	}
	packOrder, packBase, packCount := extractObservedPack(row.PackRaw, row.RawName)

	brandVal := strings.TrimSpace(row.Brand)
	if brandVal == "" && strings.TrimSpace(row.RawName) != "" {
		rawCanon := identity.Canonical(row.RawName)
		candCanon := identity.Canonical(sku.Brand)
		if candCanon != "" && strings.Contains(rawCanon, candCanon) {
			brandVal = sku.Brand
		} else {
			brandVal = strings.TrimSpace(row.RawName)
		}
	}

	hasCritical := len(row.PromptInjectionFlags) > 0
	for _, code := range row.Issues {
		switch code {
		case "EVIDENCE_MISSING", "OCR_LOW_QUALITY", "PROMPT_INJECTION_DETECTED", "UNSUPPORTED_FORMULA":
			hasCritical = true
		}
	}

	obs := ObservedIdentity{
		IdentifierKind:            idKind,
		IdentifierValue:           idVal,
		IdentifierVerified:        idVerified,
		IdentifierMatchesSku:      idMatches,
		IdentifierConflict:        idConflict,
		Brand:                     brandVal,
		Components:                obsComps,
		DosageForm:                dosageForm,
		Route:                     route,
		ReleaseType:               releaseType,
		ManufacturerCode:          mfr,
		PackOrderUnit:             packOrder,
		PackBaseUnit:              packBase,
		PackBaseUnitsPerOrderPack: packCount,
		EvidenceSupported:         len(row.EvidenceIds) > 0,
		HasCriticalIssue:          hasCritical,
	}
	cand := CandidateIdentity{
		SkuCode:                   sku.SkuCode,
		Status:                    sku.Status,
		CompleteIdentity:          sku.IdentitySignature != "" && sku.IdentitySignature != "UNKNOWN",
		IndexCurrent:              sku.RevisionActive,
		MappingVerified:           idVerified,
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
