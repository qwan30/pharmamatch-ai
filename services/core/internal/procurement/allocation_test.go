package procurement

import (
	"testing"

	"github.com/jackc/pgx/v5/pgtype"

	q "pharmamatch/core/internal/platform/db/queries"
)

func TestOrderEditsPreserveSourceAllocation(t *testing.T) {
	id := func(n byte) pgtype.UUID { return pgtype.UUID{Bytes: [16]byte{n}, Valid: true} }
	po := q.LockPurchaseOrderRow{SourcePlanID: id(1), WarehouseID: "wh"}
	saved := []q.ListPOLinesByRevisionRow{{
		SourceRequestLineID: id(2), SkuID: "sku", SkuRevisionID: "rev",
		OfferID: id(3), OfferRevisionID: id(4), OrderUnit: "pack", BaseUnitsPerOrderPack: 10, QtyPacks: 20,
	}}
	line := computedLine{
		reqLineID: id(2), skuID: "sku", skuRevisionID: "rev", offerID: id(3), offerRevID: id(4),
		orderUnit: "pack", baseUnitsPack: 10, qtyPacks: 20,
	}
	lines := []computedLine{line}
	if !preservesAllocation(po, "wh", saved, lines) || preservesAllocation(po, "other", saved, lines) || preservesAllocation(po, "wh", saved, nil) {
		t.Fatal("expected only the original warehouse and line count")
	}
	for name, change := range map[string]func(*computedLine){
		"link":           func(l *computedLine) { l.reqLineID = id(7) },
		"unlink":         func(l *computedLine) { l.reqLineID = pgtype.UUID{} },
		"sku":            func(l *computedLine) { l.skuID = "different" },
		"sku revision":   func(l *computedLine) { l.skuRevisionID = "different" },
		"unit":           func(l *computedLine) { l.orderUnit = "box" },
		"conversion":     func(l *computedLine) { l.baseUnitsPack++ },
		"offer":          func(l *computedLine) { l.offerID = id(5) },
		"offer revision": func(l *computedLine) { l.offerRevID = id(6) },
		"quantity":       func(l *computedLine) { l.qtyPacks++ },
	} {
		updated := line
		change(&updated)
		if preservesAllocation(po, "wh", saved, []computedLine{updated}) {
			t.Errorf("accepted changed %s", name)
		}
	}
	po.SourcePlanID = pgtype.UUID{}
	if preservesAllocation(po, "wh", nil, lines) {
		t.Fatal("accepted a source line without a reservation")
	}
	lines[0].reqLineID = pgtype.UUID{}
	if !preservesAllocation(po, "other", nil, lines) {
		t.Fatal("rejected ordinary unlinked order")
	}
}
