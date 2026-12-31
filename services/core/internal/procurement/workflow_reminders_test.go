package procurement

import (
	"testing"
	"time"
)

func TestBuildWorkflowRemindersEscalatesOverdue(t *testing.T) {
	now := time.Date(2026, 12, 29, 0, 0, 0, 0, time.UTC)
	due := now.Add(-time.Hour)
	got := BuildWorkflowReminders(now, []WorkflowReminderInput{{ID: "po-1", Kind: "purchase_order", Status: "SUBMITTED", DueAt: &due}})
	if len(got) != 1 || got[0].Severity != "urgent" {
		t.Fatalf("unexpected reminders: %+v", got)
	}
}

func TestBuildWorkflowRemindersIncludesPartiallyAllocatedDemand(t *testing.T) {
	now := time.Date(2026, 12, 29, 0, 0, 0, 0, time.UTC)
	got := BuildWorkflowReminders(now, []WorkflowReminderInput{{
		ID: "request-line-1", Kind: "purchase_request", Status: "PARTIALLY_ALLOCATED", UpdatedAt: now,
	}})
	if len(got) != 1 || got[0].Severity != "action" || got[0].Message != "Purchase request has remaining demand" {
		t.Fatalf("expected partially allocated demand reminder, got %+v", got)
	}
}
