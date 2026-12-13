package invoicing

import (
	"cmp"
	"math/bits"
	"slices"

	q "pharmamatch/core/internal/platform/db/queries"
)

// proration preserves the full VND amount across consecutive partial invoices.
func proration(amount, ordered, already, billed int64) int64 {
	before, _ := multiplyDivide(amount, already, ordered)
	after, _ := multiplyDivide(amount, already+billed, ordered)
	return after - before
}

func multiplyDivide(amount, qty, total int64) (int64, int64) {
	high, low := bits.Mul64(uint64(amount), uint64(qty))
	share, remainder := bits.Div64(high, low, uint64(total))
	return int64(share), int64(remainder)
}

func shippingByLine(amount int64, lines []q.ListPOLinesOrderedRow) map[string]int64 {
	shares := make(map[string]int64, len(lines))
	if len(lines) == 0 || amount == 0 {
		return shares
	}
	var packs int64
	for _, line := range lines {
		packs += int64(line.QtyPacks)
	}
	type remainder struct {
		id     string
		weight int64
	}
	remainders := make([]remainder, 0, len(lines))
	unallocated := amount
	for _, line := range lines {
		qty := int64(line.QtyPacks)
		share, weight := multiplyDivide(amount, qty, packs)
		shares[line.ID] = share
		unallocated -= shares[line.ID]
		remainders = append(remainders, remainder{line.ID, weight})
	}
	slices.SortFunc(remainders, func(a, b remainder) int {
		return cmp.Or(cmp.Compare(b.weight, a.weight), cmp.Compare(a.id, b.id))
	})
	for _, line := range remainders[:unallocated] {
		shares[line.id]++
	}
	return shares
}
