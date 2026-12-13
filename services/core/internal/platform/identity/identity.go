package identity

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"regexp"
	"slices"
	"strings"
	"unicode"
	"unicode/utf8"
)

type Component struct {
	IngredientCode    string `json:"ingredientCode"`
	Amount            string `json:"amount"`
	Unit              string `json:"unit"`
	DenominatorAmount string `json:"denominatorAmount"`
	DenominatorUnit   string `json:"denominatorUnit"`
}
type Level struct {
	Unit  string `json:"unit"`
	Count int64  `json:"count"`
	Child string `json:"child"`
}
type Pack struct {
	OrderUnit             string  `json:"orderUnit"`
	BaseUnit              string  `json:"baseUnit"`
	BaseUnitsPerOrderPack int64   `json:"baseUnitsPerOrderPack"`
	Levels                []Level `json:"levels"`
}
type Identifier struct {
	Kind     string `json:"kind"`
	Value    string `json:"value"`
	Verified bool   `json:"verified"`
}

var code = regexp.MustCompile("^[A-Z0-9][A-Z0-9._/-]{0,79}$")
var decimal = regexp.MustCompile("^[0-9]{1,12}([.][0-9]{1,8})?$")

func Canonical(s string) string { return strings.ToUpper(strings.Join(strings.Fields(s), " ")) }
func Text(s string) bool {
	return strings.TrimSpace(s) != "" && utf8.RuneCountInString(s) <= 160 && strings.IndexFunc(s, unicode.IsControl) < 0
}
func Known(s string) bool {
	return Text(s) && Canonical(s) != "UNKNOWN" && Canonical(s) != "NOT_APPLICABLE"
}
func Code(s string) bool { return Known(s) && code.MatchString(s) }

func number(s string) string {
	if !decimal.MatchString(s) {
		return ""
	}
	a, b, _ := strings.Cut(s, ".")
	a = strings.TrimLeft(a, "0")
	b = strings.TrimRight(b, "0")
	if a == "" && b == "" {
		return ""
	}
	if a == "" {
		a = "0"
	}
	if b != "" {
		return a + "." + b
	}
	return a
}
func Components(c []Component) bool {
	if len(c) > 32 {
		return false
	}
	for i := range c {
		v := &c[i]
		v.IngredientCode = Canonical(v.IngredientCode)
		v.Unit = Canonical(v.Unit)
		v.DenominatorUnit = Canonical(v.DenominatorUnit)
		v.Amount = number(v.Amount)
		v.DenominatorAmount = number(v.DenominatorAmount)
		if !Code(v.IngredientCode) || !Known(v.Unit) || !Known(v.DenominatorUnit) || v.Amount == "" || v.DenominatorAmount == "" {
			return false
		}
	}
	slices.SortFunc(c, func(a, b Component) int { return strings.Compare(a.IngredientCode, b.IngredientCode) })
	for i := 1; i < len(c); i++ {
		if c[i-1].IngredientCode == c[i].IngredientCode {
			return false
		}
	}
	return true
}
func Hierarchy(p *Pack) bool {
	p.OrderUnit = Canonical(p.OrderUnit)
	p.BaseUnit = Canonical(p.BaseUnit)
	if !Code(p.OrderUnit) || !Code(p.BaseUnit) || len(p.Levels) > 12 {
		return false
	}
	unit := p.OrderUnit
	total := int64(1)
	used := map[string]bool{}
	for i := range p.Levels {
		v := &p.Levels[i]
		v.Unit = Canonical(v.Unit)
		v.Child = Canonical(v.Child)
		if used[unit] || v.Unit != unit || unit == p.BaseUnit || !Code(v.Child) || v.Count < 1 || v.Count > 1000000000/total {
			return false
		}
		used[unit] = true
		total *= v.Count
		unit = v.Child
	}
	return unit == p.BaseUnit && total == p.BaseUnitsPerOrderPack
}
func Signature(brand, form, route, release, manufacturer string, c []Component, p Pack) string {
	data, _ := json.Marshal([]any{"v1", "MEDICINAL", Canonical(brand), form, route, release, manufacturer, c, p})
	return fmt.Sprintf("%x", sha256.Sum256(data))
}
