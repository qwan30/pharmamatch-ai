package events

import (
	"context"
	"testing"
	"time"
)

func TestHubTenantIsolation(t *testing.T) {
	hub := NewHub(nil)
	ctxA, cancelA := context.WithCancel(context.Background())
	defer cancelA()
	ctxB, cancelB := context.WithCancel(context.Background())
	defer cancelB()

	chA, unsubA := hub.Subscribe(ctxA, "tenant-a")
	defer unsubA()
	chB, unsubB := hub.Subscribe(ctxB, "tenant-b")
	defer unsubB()

	ev := Event{
		ID:            "ev-1",
		Type:          "document.scan.passed.v1",
		TenantID:      "tenant-a",
		AggregateType: "DOCUMENT",
		AggregateID:   "doc-1",
		Version:       2,
		OccurredAt:    time.Now().UTC().Format(time.RFC3339),
	}
	hub.Publish(context.Background(), ev)

	select {
	case got := <-chA:
		if got.ID != ev.ID || got.TenantID != "tenant-a" {
			t.Fatalf("unexpected event for tenant A: %+v", got)
		}
	case <-time.After(time.Second):
		t.Fatalf("timed out waiting for tenant A event")
	}

	select {
	case leaked := <-chB:
		t.Fatalf("cross-tenant leak to tenant B: %+v", leaked)
	case <-time.After(50 * time.Millisecond):
	}
}
