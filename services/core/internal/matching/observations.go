package matching

import (
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"

	"golang.org/x/text/unicode/norm"

	"pharmamatch/core/internal/platform/identity"
)

const rowDecimal = `[0-9]+(?:[.,][0-9]+)?`
const measurement = `kg|mcg|[uµμ]g|mg|g|[uµμ]l|ml|cc|l|iu|ui|%`
const dosageUnits = `viên\s+nang|vien\s+nang|tablets?|capsules?|viên|vien`

var (
	strengthPattern   = regexp.MustCompile(`(?i)(-?` + rowDecimal + `)\s*(` + measurement + `)(?:\s*(?:/|per\s+|trên\s+)\s*(` + rowDecimal + `)?\s*(` + measurement + `|` + dosageUnits + `))?`)
	ingredientToken   = regexp.MustCompile(`(?i)\b(amoxicillin|paracetamol|acetaminophen|caffeine|ibuprofen|ing-[a-z0-9-]+|syn-[0-9]+-[a-z]+)\b`)
	ingredientPattern = regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])(amoxicillin|paracetamol|acetaminophen|caffeine|ibuprofen|ing-[a-z0-9-]+|syn-[0-9]+-[a-z]+)\s*:?\s*$`)
	packPattern       = regexp.MustCompile(`(?i)\b(hộp|hop|box|chai|lọ|lo|bottle|tuýp|tuyp|tube|vỉ|vi|blister|h)\s*(?:of\s+|/\s*)?([0-9]{1,9})(?:\s*(?:vỉ|vi|blisters?)?\s*[x×]\s*([0-9]{1,9}))?(?:\s*(` + dosageUnits + `|ml|g|blisters?|vỉ|vi))?`)
)

var incompleteDenominator = regexp.MustCompile(`(?i)^\s*(?:/|per\b|trên\b)`)

var ratioBoundary = regexp.MustCompile(`(?i)\b[0-9]+(?:/[0-9]+)+\b`)

func observedBrand(rawName string) string {
	name := normalizeRowText(rawName)
	stop := len(name)
	if match := ratioBoundary.FindStringIndex(name); match != nil {
		stop = min(stop, match[0])
	}
	for _, entry := range dosageFormPatterns {
		if match := entry.pattern.FindStringIndex(name); match != nil {
			stop = min(stop, match[0])
		}
	}
	if matches := strengthMatches(name); len(matches) > 0 {
		stop = min(stop, matches[0][0])
	}
	if matches := packMatches(name); len(matches) > 0 {
		stop = min(stop, matches[0][0])
	}
	return strings.TrimRight(name[:stop], " :-–(")
}

func normalizeRowText(raw string) string {
	return strings.Join(strings.Fields(norm.NFKC.String(raw)), " ")
}

func wordCharacter(ch rune) bool {
	return unicode.IsLetter(ch) || unicode.IsNumber(ch) || ch == '_'
}

func packNumberFollowedByContinuation(text string, end int) bool {
	if end < 0 || end >= len(text) {
		return false
	}
	ch := text[end]
	return ch >= '0' && ch <= '9' || ch == '.' || ch == ','
}

func packMatches(text string) [][]int {
	var valid [][]int
	for _, m := range packPattern.FindAllStringSubmatchIndex(text, -1) {
		before, _ := utf8.DecodeLastRuneInString(text[:m[0]])
		after, _ := utf8.DecodeRuneInString(text[m[1]:])
		if m[8] >= 0 && wordCharacter(after) {
			unitBoundary := m[5]
			if m[7] >= 0 {
				unitBoundary = m[7]
			}
			m[1] = unitBoundary
			m[8], m[9] = -1, -1
			after, _ = utf8.DecodeRuneInString(text[m[1]:])
		}
		if wordCharacter(before) || wordCharacter(after) ||
			packNumberFollowedByContinuation(text, m[5]) ||
			packNumberFollowedByContinuation(text, m[7]) {
			continue
		}
		if strings.ToLower(text[m[2]:m[3]]) == "h" {
			if m[3] >= len(text) || (text[m[3]] != '/' && (text[m[3]] < '0' || text[m[3]] > '9')) {
				continue
			}
		}
		valid = append(valid, m)
	}
	return valid
}

func dosageUnit(unit string) string {
	switch unit = strings.ToLower(normalizeRowText(unit)); unit {
	case "viên nang", "vien nang", "capsule", "capsules":
		return "capsule"
	case "viên", "vien", "tablet", "tablets":
		return "tablet"
	case "ui":
		return "iu"
	case "cc":
		return "ml"
	default:
		return unit
	}
}

func packFields(text string, m []int) (string, string, int64) {
	order := "BOX"
	switch strings.ToLower(text[m[2]:m[3]]) {
	case "chai", "lọ", "lo", "bottle":
		order = "BOTTLE"
	case "tuýp", "tuyp", "tube":
		order = "TUBE"
	case "vỉ", "vi", "blister":
		order = "BLISTER"
	}
	count, _ := strconv.ParseInt(text[m[4]:m[5]], 10, 64)
	if m[6] >= 0 {
		inner, _ := strconv.ParseInt(text[m[6]:m[7]], 10, 64)
		count *= inner
	}
	unit := strings.ToUpper(dosageUnit(capture(text, m, 4)))
	switch unit {
	case "VỈ", "VI", "BLISTER", "BLISTERS":
		return order, "", 0
	}
	return order, unit, count
}

func extractObservedPack(packRaw, rawName string) (string, string, int64, bool) {
	var order, unit string
	var count int64
	conflict := false
	for _, source := range []string{rawName, packRaw} {
		text := normalizeRowText(source)
		for _, match := range packMatches(text) {
			newOrder, newUnit, newCount := packFields(text, match)
			conflict = conflict ||
				order != "" && newOrder != "" && order != newOrder ||
				unit != "" && newUnit != "" && unit != newUnit ||
				count != 0 && newCount != 0 && count != newCount
			if order == "" {
				order = newOrder
			}
			if unit == "" {
				unit = newUnit
			}
			if count == 0 {
				count = newCount
			}
		}
	}
	return order, unit, count, conflict
}

func capture(text string, match []int, group int) string {
	start, end := match[group*2], match[group*2+1]
	if start < 0 {
		return ""
	}
	return text[start:end]
}

func compileExtraIngredientRegexes(ingredientCodes map[string]string) (*regexp.Regexp, *regexp.Regexp) {
	if len(ingredientCodes) == 0 {
		return nil, nil
	}
	seen := make(map[string]struct{}, len(ingredientCodes))
	terms := make([]string, 0, len(ingredientCodes))
	for raw := range ingredientCodes {
		term := normalizeRowText(raw)
		if !identity.Known(term) {
			continue
		}
		key := identity.Canonical(term)
		if _, ok := seen[key]; ok {
			continue
		}
		seen[key] = struct{}{}
		terms = append(terms, term)
	}
	if len(terms) == 0 {
		return nil, nil
	}
	slices.SortFunc(terms, func(a, b string) int {
		if len(a) != len(b) {
			return len(b) - len(a)
		}
		return strings.Compare(a, b)
	})
	escaped := make([]string, len(terms))
	for i, term := range terms {
		escaped[i] = regexp.QuoteMeta(term)
	}
	joined := strings.Join(escaped, "|")
	tokenRe := regexp.MustCompile(`(?i)(` + joined + `)`)
	suffixRe := regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])(` + joined + `)\s*:?\s*$`)
	return tokenRe, suffixRe
}

func strengthMatches(text string) [][]int {
	var matches [][]int
	pos := 0
	for pos < len(text) {
		rel := strengthPattern.FindStringSubmatchIndex(text[pos:])
		if rel == nil {
			break
		}
		m := make([]int, len(rel))
		for i, v := range rel {
			if v >= 0 {
				m[i] = pos + v
			} else {
				m[i] = -1
			}
		}
		before, _ := utf8.DecodeLastRuneInString(text[:m[0]])
		if text[m[0]] == '-' && (wordCharacter(before) || before == '.') {
			pos = m[0] + 1
			continue
		}
		if wordCharacter(before) || before == '.' {
			_, width := utf8.DecodeRuneInString(text[m[0]:])
			pos = m[0] + max(width, 1)
			continue
		}
		numEnd := m[5]
		afterNum, _ := utf8.DecodeRuneInString(text[numEnd:])
		if wordCharacter(afterNum) {
			pos = numEnd
			continue
		}
		after, _ := utf8.DecodeRuneInString(text[m[1]:])
		if m[8] >= 0 && wordCharacter(after) {
			m[1] = m[5]
			m[6], m[7], m[8], m[9] = -1, -1, -1, -1
		} else if wordCharacter(after) {
			pos = m[1]
			continue
		}
		matches = append(matches, m)
		pos = m[1]
	}
	return matches
}

func readStrengths(text string, readNames bool) ([]identity.Component, bool) {
	return readStrengthsWithCatalog(text, readNames, nil)
}

func readStrengthsWithCatalog(text string, readNames bool, extraSuffix *regexp.Regexp) ([]identity.Component, bool) {
	text = normalizeRowText(text)
	if readNames {
		for _, match := range slices.Backward(packMatches(text)) {
			text = text[:match[0]] + strings.Repeat(" ", match[1]-match[0]) + text[match[1]:]
		}
	}
	var components []identity.Component
	conflict := false
	end := 0
	for _, match := range strengthMatches(text) {
		var name string
		if readNames {
			prefix := text[end:match[0]]
			if extraSuffix != nil {
				if m := extraSuffix.FindStringSubmatch(prefix); m != nil {
					name = strings.ToUpper(m[1])
				}
			}
			if name == "" {
				if m := ingredientPattern.FindStringSubmatch(prefix); m != nil {
					name = strings.ToUpper(m[1])
				}
			}
		}
		unit := dosageUnit(capture(text, match, 2))
		denomUnit := dosageUnit(capture(text, match, 4))
		denomAmount := strings.ReplaceAll(capture(text, match, 3), ",", ".")
		if denomUnit != "" && denomAmount == "" {
			denomAmount = "1"
		}
		amount := strings.ReplaceAll(capture(text, match, 1), ",", ".")
		_, _, positive := normalizeMeasurement(amount, unit)
		_, _, positiveDenominator := normalizeMeasurement(denomAmount, denomUnit)
		conflict = conflict || !positive || denomUnit != "" && !positiveDenominator ||
			incompleteDenominator.MatchString(text[match[1]:])
		components = append(components, identity.Component{
			IngredientCode: name, Amount: amount,
			Unit: unit, DenominatorAmount: denomAmount, DenominatorUnit: denomUnit,
		})
		end = match[1]
	}
	return components, conflict
}

func observedComponents(row SQLRowIdentity, ingredientCodes map[string]string) ([]identity.Component, bool) {
	canonicalIngredient := func(name string) string {
		name = identity.Canonical(normalizeRowText(name))
		if code, ok := ingredientCodes[name]; ok {
			return identity.Canonical(code)
		}
		return name
	}
	var explicit []identity.Component
	conflict := false
	for _, raw := range row.StrengthRaw {
		components, invalid := readStrengths(raw, false)
		explicit = append(explicit, components...)
		conflict = conflict || invalid
	}
	extraToken, extraSuffix := compileExtraIngredientRegexes(ingredientCodes)
	inline, invalid := readStrengthsWithCatalog(row.RawName, true, extraSuffix)
	conflict = conflict || invalid || len(explicit) > 0 && len(inline) > 0 && len(explicit) != len(inline)
	for i := range inline {
		inline[i].IngredientCode = canonicalIngredient(inline[i].IngredientCode)
	}
	components := inline
	if len(inline) == 0 {
		components = explicit
	}
	if len(explicit) > 0 && len(inline) > 0 && !conflict {
		for i, parsed := range explicit {
			observed := &components[i]
			conflict = mergeMeasurement(&observed.Amount, &observed.Unit, parsed.Amount, parsed.Unit) || conflict
			conflict = mergeMeasurement(&observed.DenominatorAmount, &observed.DenominatorUnit, parsed.DenominatorAmount, parsed.DenominatorUnit) || conflict
		}
	}
	sourceNames := map[string]bool{}
	rawName := normalizeRowText(row.RawName)
	for _, tokenRe := range []*regexp.Regexp{ingredientToken, extraToken} {
		if tokenRe == nil {
			continue
		}
		for _, match := range tokenRe.FindAllStringSubmatchIndex(rawName, -1) {
			before, _ := utf8.DecodeLastRuneInString(rawName[:match[0]])
			after, _ := utf8.DecodeRuneInString(rawName[match[1]:])
			if !wordCharacter(before) && !wordCharacter(after) && before != '-' && after != '-' {
				sourceNames[canonicalIngredient(capture(rawName, match, 1))] = true
			}
		}
	}
	if len(components) == 0 && len(sourceNames) > 0 {
		ordered := make([]string, 0, len(sourceNames))
		for name := range sourceNames {
			ordered = append(ordered, name)
		}
		slices.Sort(ordered)
		for _, name := range ordered {
			components = append(components, identity.Component{IngredientCode: name})
		}
	} else if len(components) == 1 && len(sourceNames) == 1 && components[0].IngredientCode == "" {
		for name := range sourceNames {
			components[0].IngredientCode = name
		}
	}
	for i := range components {
		delete(sourceNames, components[i].IngredientCode)
	}
	conflict = conflict || len(sourceNames) > 0
	if len(row.IngredientsRaw) == 0 {
		return components, conflict
	}
	if len(row.IngredientsRaw) == len(components) {
		for i, raw := range row.IngredientsRaw {
			name := canonicalIngredient(raw)
			field := components[i].IngredientCode
			if field != "" && name != "" && identity.Canonical(field) != identity.Canonical(name) {
				conflict = true
			}
			if field == "" {
				components[i].IngredientCode = name
			}
		}
		return components, conflict
	}
	for _, component := range components {
		conflict = conflict || component.IngredientCode != ""
	}
	for _, name := range row.IngredientsRaw {
		components = append(components, identity.Component{IngredientCode: canonicalIngredient(name)})
	}
	return components, conflict
}

func mergeMeasurement(amount, unit *string, parsedAmount, parsedUnit string) bool {
	_, _, sourceKnown := normalizeMeasurement(*amount, *unit)
	_, _, parsedKnown := normalizeMeasurement(parsedAmount, parsedUnit)
	if !parsedKnown {
		return false
	}
	if !sourceKnown {
		*amount, *unit = parsedAmount, parsedUnit
		return false
	}
	return compareMeasurement(*amount, *unit, parsedAmount, parsedUnit) == VerdictConflict
}
