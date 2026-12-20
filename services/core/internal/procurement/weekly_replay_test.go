package procurement

import (
	"context"
	"encoding/json"
	"io"
	"os"
	"testing"
	"time"
)

// The local paired study starts this test binary with one frozen scope on stdin.
func TestWeeklyReplay(t *testing.T) {
	if os.Getenv("PM_WEEKLY_REPLAY") != "1" {
		t.Skip("paired study only")
	}
	var req WeeklyOptimizeRequest
	decoder := json.NewDecoder(io.LimitReader(os.Stdin, 128*1024))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&req); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	if err := json.NewEncoder(os.Stdout).Encode(OptimizeWeeklyProcurement(ctx, req)); err != nil {
		t.Fatal(err)
	}
}
