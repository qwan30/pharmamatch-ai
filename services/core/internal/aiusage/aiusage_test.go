package aiusage

import (
	"testing"
	"time"
)

func TestEvaluateBudgetReservation(t *testing.T) {
	allowed, newReserved, remaining, reason := EvaluateReservation(10000, 7000, 3000)
	if !allowed || newReserved != 10000 || remaining != 0 || reason != nil {
		t.Fatalf("expected exact-cap reservation allowed, got allowed=%v reserved=%d rem=%d reason=%v", allowed, newReserved, remaining, reason)
	}
	allowed, newReserved, remaining, reason = EvaluateReservation(10000, 7000, 3001)
	if allowed || newReserved != 7000 || remaining != 3000 || reason == nil || *reason != "DAILY_TOKEN_BUDGET_EXCEEDED" {
		t.Fatalf("expected over-cap reservation denied, got allowed=%v reserved=%d rem=%d reason=%v", allowed, newReserved, remaining, reason)
	}
}

func TestParseBudgetDay(t *testing.T) {
	now := time.Date(2026, 12, 13, 14, 0, 0, 0, time.UTC)
	d, err := ParseBudgetDay("", now)
	if err != nil || d.Format("2006-01-02") != "2026-12-13" {
		t.Fatalf("expected today UTC, got %v err=%v", d, err)
	}
	d, err = ParseBudgetDay("2026-12-10", now)
	if err != nil || d.Format("2006-01-02") != "2026-12-10" {
		t.Fatalf("expected parsed date, got %v err=%v", d, err)
	}
	if _, err := ParseBudgetDay("13/12/2026", now); err == nil {
		t.Fatalf("expected invalid date format to fail")
	}
}
