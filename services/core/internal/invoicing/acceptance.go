package invoicing

import (
	"context"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

func validateCurrentAllocations(ctx context.Context, tx *db.TenantTx, inv q.LockSupplierInvoiceRow) error {
	blocked := command.Problem("RECONCILIATION_BLOCKED", 422)
	if !inv.PurchaseOrderID.Valid {
		return blocked
	}
	po, err := tx.Queries().LockPurchaseOrder(ctx, uuidVal(inv.PurchaseOrderID))
	if err != nil {
		return err
	}
	if !po.DispatchedAt.Valid || po.SupplierID != inv.SupplierID ||
		(po.Status != "PARTIALLY_RECEIVED" && po.Status != "RECEIVED") {
		return blocked
	}
	pending, err := tx.Queries().CountPendingReturnsForPO(ctx, po.ID)
	if err != nil {
		return err
	}
	duplicates, err := tx.Queries().CountDuplicateActiveInvoices(ctx, q.CountDuplicateActiveInvoicesParams{
		SupplierID: inv.SupplierID, NormalizedInvoiceNo: inv.NormalizedInvoiceNo, ID: inv.ID,
	})
	if err != nil {
		return err
	}
	if pending > 0 || duplicates > 0 {
		return blocked
	}
	if _, err := tx.Queries().LockPOReceiptLotsForRead(ctx, po.ID); err != nil {
		return err
	}
	capacities, err := tx.Queries().ListEligibleReceiptLinesForPO(ctx, q.ListEligibleReceiptLinesForPOParams{
		PurchaseOrderID: po.ID, ExcludeInvoiceID: inv.ID,
	})
	if err != nil {
		return err
	}
	capacityByReceiptLine := make(map[string]int64, len(capacities))
	poLineByReceipt := make(map[string]string, len(capacities))
	acceptedByPOLine := make(map[string]int64)
	for _, line := range capacities {
		capacityByReceiptLine[line.ReceiptLineID] = int64(line.EligiblePacks) - line.AlreadyAllocatedPacks
		poLineByReceipt[line.ReceiptLineID] = line.PoLineID
		acceptedByPOLine[line.PoLineID] += line.AcceptedAllocatedPacks
	}
	allocations, err := tx.Queries().ListInvoiceAllocationsByInvoice(ctx, inv.ID)
	if err != nil {
		return err
	}
	allocatedByInvoiceLine := make(map[string]int64)
	poLineByInvoiceLine := make(map[string]string)
	for _, allocation := range allocations {
		capacityByReceiptLine[allocation.ReceiptLineID] -= int64(allocation.AllocatedPacks)
		priorLine := poLineByInvoiceLine[allocation.InvoiceLineID]
		if capacityByReceiptLine[allocation.ReceiptLineID] < 0 ||
			poLineByReceipt[allocation.ReceiptLineID] != allocation.PoLineID ||
			priorLine != "" && priorLine != allocation.PoLineID {
			return blocked
		}
		allocatedByInvoiceLine[allocation.InvoiceLineID] += int64(allocation.AllocatedPacks)
		poLineByInvoiceLine[allocation.InvoiceLineID] = allocation.PoLineID
	}
	ordered, err := tx.Queries().ListPOLinesOrdered(ctx, po.CurrentRevisionID)
	if err != nil {
		return err
	}
	poLines := make(map[string]q.ListPOLinesOrderedRow, len(ordered))
	for _, line := range ordered {
		poLines[line.ID] = line
	}
	shippingShares := shippingByLine(po.ShippingVnd, ordered)
	expectedShipping := int64(0)
	lines, err := tx.Queries().ListInvoiceLinesByInvoice(ctx, inv.ID)
	if err != nil {
		return err
	}
	for _, line := range lines {
		pol, found := poLines[poLineByInvoiceLine[line.ID]]
		billed := int64(line.BilledPacks)
		before, qty := acceptedByPOLine[pol.ID], int64(pol.QtyPacks)
		if allocatedByInvoiceLine[line.ID] != billed || !found || before+billed > qty ||
			line.SkuID != pol.SkuID || line.UnitPriceVnd != pol.UnitPriceVnd || line.TaxBps != pol.TaxBps ||
			line.DiscountVnd != proration(pol.DiscountVnd, qty, before, billed) {
			return blocked
		}
		expectedShipping += proration(shippingShares[pol.ID], qty, before, billed)
		acceptedByPOLine[pol.ID] += billed
	}
	if inv.ShippingVnd != expectedShipping {
		return blocked
	}
	return nil
}
