package invoicing

import (
	"context"
	"fmt"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"strconv"
	"strings"
)

func Pilot(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	x := tx.Queries()
	inv, err := x.LockPilotInvoice(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	write := req.Operation == "runInvoicePilot"
	if write && inv.Version != req.Version {
		return command.Result{}, command.Stale(inv.Version)
	}
	if !inv.Eligible {
		return command.Result{}, command.Problem("RECONCILIATION_BLOCKED", 422)
	}
	history, err := x.PilotHistory(ctx, q.PilotHistoryParams{InvoiceID: inv.ID, SourceVersion: inv.Version})
	if err != nil {
		return command.Result{}, err
	}
	eventID := fmt.Sprintf("local.invoice.v1/%s/%s/%d", tx.ID(), inv.ID, inv.Version)
	receiptID := ""
	status := "READY"
	if history.Attempts > 0 {
		status = "FAILED"
	}
	if history.Acknowledged > 0 {
		receiptID, err = x.GetPilotReceipt(ctx, q.GetPilotReceiptParams{InvoiceID: inv.ID, SourceVersion: inv.Version, EventID: eventID})
		if err != nil {
			return command.Result{}, err
		}
		status = "ACKNOWLEDGED"
	}
	if write {
		var in struct {
			SimulateFailure *bool
			Reason          string
		}
		if command.Decode(req.Body, &in) != nil || in.SimulateFailure == nil || strings.TrimSpace(in.Reason) == "" || len(in.Reason) > 240 {
			return command.Result{}, command.Problem("INVALID", 422)
		}
		if history.Acknowledged == 0 {
			status = "ACKNOWLEDGED"
			if *in.SimulateFailure {
				status = "FAILED"
			}
			history.Attempts++
			err = x.RecordPilotAttempt(ctx, q.RecordPilotAttemptParams{TenantID: tx.ID(), InvoiceID: inv.ID, SourceVersion: inv.Version, Attempt: int32(history.Attempts), TotalVnd: inv.TotalVnd, ActorID: req.Actor, Status: status, Reason: strings.TrimSpace(in.Reason)})
			if err != nil {
				return command.Result{}, err
			}
			if status == "ACKNOWLEDGED" {
				receiptID, err = x.ImportPilotInvoice(ctx, q.ImportPilotInvoiceParams{
					TenantID: tx.ID(), EventID: eventID, InvoiceID: inv.ID, SourceVersion: inv.Version, Attempt: int32(history.Attempts),
					SupplierID: inv.SupplierID, PurchaseOrderID: inv.Po, InvoiceNo: inv.InvoiceNo, InvoiceDate: inv.InvoiceDate,
					Currency: inv.Currency, NetVnd: inv.NetTotalVnd, TaxVnd: inv.TaxVnd, FreightVnd: inv.ShippingVnd, GrossVnd: inv.TotalVnd,
				})
				if err != nil {
					return command.Result{}, err
				}
			}
		}
	}
	return command.Item(inv.ID, inv.Version, map[string]any{
		"id": inv.ID, "supplierId": inv.SupplierID, "version": inv.Version, "invoiceNo": inv.InvoiceNo,
		"invoiceDate": dateStr(inv.InvoiceDate), "purchaseOrderId": inv.Po, "currency": inv.Currency,
		"netVnd": strconv.FormatInt(inv.NetTotalVnd, 10), "taxVnd": strconv.FormatInt(inv.TaxVnd, 10),
		"shippingVnd": strconv.FormatInt(inv.ShippingVnd, 10), "totalVnd": strconv.FormatInt(inv.TotalVnd, 10),
		"attempts": history.Attempts, "status": status, "eventId": eventID, "receiptId": receiptID,
	})
}
