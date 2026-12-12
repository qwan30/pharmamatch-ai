package money

import (
	"errors"
	"math/big"
)

type VndAmount int64

func LineTotal(price VndAmount, qty, discount, taxBPS int64) (VndAmount, error) {
	invalid := errors.New("invalid VND calculation")
	if price < 0 || qty <= 0 || discount < 0 || taxBPS < 0 || taxBPS > 10000 {
		return 0, invalid
	}
	net := new(big.Int).Mul(big.NewInt(int64(price)), big.NewInt(qty))
	if !net.IsInt64() || net.Int64() < discount {
		return 0, invalid
	}
	net.Sub(net, big.NewInt(discount))
	tax := new(big.Int).Mul(net, big.NewInt(taxBPS))
	tax.Add(tax, big.NewInt(5000)).Quo(tax, big.NewInt(10000))
	total := net.Add(net, tax)
	if !total.IsInt64() {
		return 0, invalid
	}
	return VndAmount(total.Int64()), nil
}
