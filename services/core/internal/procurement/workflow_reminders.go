package procurement

import "time"

type WorkflowReminderInput struct {
	ID        string
	Kind      string
	Status    string
	DueAt     *time.Time
	UpdatedAt time.Time
}

type WorkflowReminder struct {
	ID       string     `json:"id"`
	Kind     string     `json:"kind"`
	Severity string     `json:"severity"`
	Message  string     `json:"message"`
	DueAt    *time.Time `json:"dueAt,omitempty"`
}

// BuildWorkflowReminders turns persisted workflow state into actionable reminders.
// It has no side effects and never mutates business state.
func BuildWorkflowReminders(now time.Time, items []WorkflowReminderInput) []WorkflowReminder {
	out := make([]WorkflowReminder, 0, len(items))
	for _, item := range items {
		message := ""
		var severity string
		switch item.Status {
		case "SUBMITTED":
			severity, message = "action", "Purchase order is awaiting approval"
		case "OPEN", "IN_PROGRESS", "ESCALATED":
			severity, message = "action", "Review task requires attention"
		case "PARTIALLY_ALLOCATED":
			severity, message = "action", "Purchase request has remaining demand"
		case "EXCEPTION", "CORRECTION_REQUIRED":
			severity, message = "urgent", "Invoice exception requires resolution"
		default:
			continue
		}
		if item.DueAt != nil && item.DueAt.Before(now) {
			severity = "urgent"
			message += " and is overdue"
		}
		out = append(out, WorkflowReminder{ID: item.ID, Kind: item.Kind, Severity: severity, Message: message, DueAt: item.DueAt})
	}
	return out
}
