package money

import (
	"math"
	"testing"
)

func TestMoney(t *testing.T) {
	for _, c := range []struct {
		price                   VndAmount
		quantity, discount, tax int64
		expected                VndAmount
		invalid                 bool
	}{
		{95000, 20, 0, 500, 1995000, false}, {1, 1, 0, 5000, 2, false}, {1, 1, 0, 4999, 1, false}, {3, 3, 4, 1000, 6, false}, {math.MaxInt64, 1, 0, 0, math.MaxInt64, false}, {math.MaxInt64, 2, 0, 0, 0, true}, {math.MaxInt64, 1, 0, 1, 0, true}, {1, 1, 2, 0, 0, true}, {1, 0, 0, 0, 0, true}, {1, 1, 0, -1, 0, true}, {-1, 1, 0, 0, 0, true},
	} {
		got, err := LineTotal(c.price, c.quantity, c.discount, c.tax)
		if (err != nil) != c.invalid || got != c.expected {
			t.Errorf("%+v: %v %v", c, got, err)
		}
	}
}
