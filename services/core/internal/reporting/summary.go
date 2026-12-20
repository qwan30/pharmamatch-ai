package reporting

import (
	"context"
	"net/url"
	"slices"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type reportWindow struct {
	from, to pgtype.Date
}

func Run(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	if req.Operation == "createImpactObservation" {
		return recordImpact(ctx, tx, req)
	}
	var data []byte
	var err error
	if req.Operation == "listDashboard" {
		data, err = tx.Queries().DashboardSummary(ctx)
	} else {
		window, failure := readWindow(req.Filters, time.Now().UTC())
		if failure != nil {
			return command.Result{}, failure
		}
		switch req.Operation {
		case "listProcurementReport":
			warehouse, supplier, status, failure := procurementFilters(req.Filters)
			if failure != nil {
				return command.Result{}, failure
			}
			data, err = tx.Queries().ProcurementReport(ctx, q.ProcurementReportParams{
				FromDay: window.from, ToDay: window.to, WarehouseID: warehouse, SupplierID: supplier, StatusFilter: status,
			})
		case "listImpactReport":
			return impactReport(ctx, tx, window)
		case "listAIQualityReport":
			data, err = tx.Queries().AIQualityReport(ctx, q.AIQualityReportParams{FromDay: window.from, ToDay: window.to})
		default:
			return command.Result{}, command.Problem("NOT_FOUND", 404)
		}
	}
	if err != nil {
		return command.Result{}, err
	}
	return command.Result{ID: tx.ID(), Version: 1, Data: data}, nil
}

func readWindow(filters url.Values, now time.Time) (reportWindow, *command.Failure) {
	end := now.Truncate(24 * time.Hour)
	var err error
	invalid := command.Problem("INVALID_FILTER", 422)
	if filters.Has("endDate") {
		end, err = time.Parse(time.DateOnly, filters.Get("endDate"))
		if err != nil {
			return reportWindow{}, invalid
		}
	}
	start := end.AddDate(0, 0, -29)
	if filters.Has("startDate") {
		start, err = time.Parse(time.DateOnly, filters.Get("startDate"))
		if err != nil {
			return reportWindow{}, invalid
		}
	}
	if start.Year() < 1970 || end.Year() > 9999 || end.Before(start) || end.Sub(start) > 365*24*time.Hour {
		return reportWindow{}, invalid
	}
	return reportWindow{pgtype.Date{Time: start, Valid: true}, pgtype.Date{Time: end, Valid: true}}, nil
}

func procurementFilters(filters url.Values) (pgtype.UUID, pgtype.UUID, string, *command.Failure) {
	var warehouse, supplier pgtype.UUID
	invalid := command.Problem("INVALID_FILTER", 422)
	for key, id := range map[string]*pgtype.UUID{"warehouseId": &warehouse, "supplierId": &supplier} {
		if filters.Has(key) {
			value := filters.Get(key)
			if uuid.Validate(value) != nil || id.Scan(value) != nil {
				return warehouse, supplier, "", invalid
			}
		}
	}
	status := filters.Get("status")
	if status != "" && !slices.Contains([]string{
		"DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "DISPATCH_PENDING", "DISPATCHED",
		"PARTIALLY_RECEIVED", "RECEIVED", "CLOSED", "CANCELLED",
	}, status) {
		return warehouse, supplier, "", invalid
	}
	return warehouse, supplier, status, nil
}
