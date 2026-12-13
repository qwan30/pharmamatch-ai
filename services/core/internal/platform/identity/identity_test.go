package identity

import "testing"

func TestExactDecimals(t *testing.T) {
	for s, want := range map[string]string{"1.000": "1", "0000.0001": "0.0001", "1e-9": "", "0": "", "-1": "", "1.123456789": "", "999999999999.99999999": "999999999999.99999999"} {
		if number(s) != want {
			t.Errorf("%s => %q", s, number(s))
		}
	}
}
func TestPackLimits(t *testing.T) {
	for _, n := range []int64{-1, 0, 1, 1000000001, 1 << 62} {
		if Hierarchy(&Pack{"BOX", "UNIT", 100, []Level{{"BOX", n, "UNIT"}}}) {
			t.Error(n)
		}
	}
}
