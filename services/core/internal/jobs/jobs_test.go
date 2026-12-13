package jobs

import (
	"testing"
	"time"
)

func TestValidateActiveLeaseStrictFencing(t *testing.T) {
	cases := []struct {
		name       string
		state      string
		leaseOwner string
		workerID   string
		fenceToken int64
		wantFence  int64
		leaseValid bool
		wantErr    bool
	}{
		{
			name:       "valid running lease",
			state:      StateRunning,
			leaseOwner: "worker-1",
			workerID:   "worker-1",
			fenceToken: 3,
			wantFence:  3,
			leaseValid: true,
			wantErr:    false,
		},
		{
			name:       "expired lease even before reconciler advances fence",
			state:      StateRunning,
			leaseOwner: "worker-1",
			workerID:   "worker-1",
			fenceToken: 3,
			wantFence:  3,
			leaseValid: false,
			wantErr:    true,
		},
		{
			name:       "stale fence token",
			state:      StateRunning,
			leaseOwner: "worker-1",
			workerID:   "worker-1",
			fenceToken: 4,
			wantFence:  3,
			leaseValid: true,
			wantErr:    true,
		},
		{
			name:       "wrong lease owner",
			state:      StateRunning,
			leaseOwner: "worker-2",
			workerID:   "worker-1",
			fenceToken: 3,
			wantFence:  3,
			leaseValid: true,
			wantErr:    true,
		},
		{
			name:       "cancelled job rejected",
			state:      StateCancelled,
			leaseOwner: "worker-1",
			workerID:   "worker-1",
			fenceToken: 3,
			wantFence:  3,
			leaseValid: true,
			wantErr:    true,
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			err := ValidateActiveLease(tc.state, tc.leaseOwner, tc.workerID, tc.fenceToken, tc.wantFence, tc.leaseValid)
			if tc.wantErr {
				if err == nil || err.Status != 409 || err.Code != "STALE_FENCE" {
					t.Fatalf("expected 409 STALE_FENCE, got %v", err)
				}
				return
			}
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
		})
	}
}

func TestRetryBackoffSchedule(t *testing.T) {
	if got := RetryDelay(1, nil); got < 5*time.Second || got > 7*time.Second {
		t.Fatalf("attempt 1 delay out of bounds: %v", got)
	}
	if got := RetryDelay(2, nil); got < 30*time.Second || got > 36*time.Second {
		t.Fatalf("attempt 2 delay out of bounds: %v", got)
	}
	if got := RetryDelay(3, nil); got < 120*time.Second || got > 144*time.Second {
		t.Fatalf("attempt 3 delay out of bounds: %v", got)
	}
	hint := int32(45)
	if got := RetryDelay(1, &hint); got != 45*time.Second {
		t.Fatalf("expected retryAfterSeconds hint 45s, got %v", got)
	}
}
