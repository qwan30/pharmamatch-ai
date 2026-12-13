package spreadsheet

import (
	"strings"
	"unicode"
)

// SafeText keeps a text field from being interpreted as a spreadsheet formula.
func SafeText(value string) string {
	for _, ch := range value {
		if unicode.IsControl(ch) || strings.ContainsRune("=+-@＝＋－＠", ch) {
			return "'" + value
		}
		if !unicode.IsSpace(ch) && !unicode.Is(unicode.Cf, ch) {
			break
		}
	}
	return value
}
