package main

import (
	"context"
	"testing"
	"time"

	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/reporting"
)

func TestBusyExportWorkerReleasesRelay(t *testing.T) {
	d := dispatcher{exports: make(chan exportTask, 1)}
	ev := outbox.ClaimedEvent{JobID: "a", Stage: reporting.ExportStage}
	if err := d.dispatch(context.Background(), "t", ev); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	if err := d.dispatch(ctx, "t", ev); err == nil || ctx.Err() != nil {
		t.Fatalf("relay blocked or dropped work: %v", err)
	}
	if got := <-d.exports; got != (exportTask{"t", "a"}) {
		t.Fatalf("wrong export %+v", got)
	}
}
