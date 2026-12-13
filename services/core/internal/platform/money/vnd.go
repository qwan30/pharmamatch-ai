package money

import (
	"errors"
	"math/big"
)

type VndAmount int64

func LineBreakdown(price VndAmount, qty, discount, taxBPS int64) (subtotal, net, tax, total VndAmount, err error) {
	invalid := errors.New("invalid VND calculation")
	if price < 0 || qty <= 0 || discount < 0 || taxBPS < 0 || taxBPS > 10000 {
		return 0, 0, 0, 0, invalid
	}
	sub := new(big.Int).Mul(big.NewInt(int64(price)), big.NewInt(qty))
	if !sub.IsInt64() || sub.Int64() < discount {
		return 0, 0, 0, 0, invalid
	}
	netBig := new(big.Int).Sub(sub, big.NewInt(discount))
	taxBig := new(big.Int).Mul(netBig, big.NewInt(taxBPS))
	taxBig.Add(taxBig, big.NewInt(5000)).Quo(taxBig, big.NewInt(10000))
	totBig := new(big.Int).Add(netBig, taxBig)
	if !taxBig.IsInt64() || !totBig.IsInt64() {
		return 0, 0, 0, 0, invalid
	}
	return VndAmount(sub.Int64()), VndAmount(netBig.Int64()), VndAmount(taxBig.Int64()), VndAmount(totBig.Int64()), nil
}

func CheckedAdd(a, b VndAmount) (VndAmount, error) {
	sum := new(big.Int).Add(big.NewInt(int64(a)), big.NewInt(int64(b)))
	if !sum.IsInt64() || sum.Int64() < 0 {
		return 0, errors.New("invalid VND addition")
	}
	return VndAmount(sum.Int64()), nil
}

func LineTotal(price VndAmount, qty, discount, taxBPS int64) (VndAmount, error) {
	_, _, _, total, err := LineBreakdown(price, qty, discount, taxBPS)
	return total, err
}
