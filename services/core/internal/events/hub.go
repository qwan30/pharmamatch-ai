package events

import (
	"context"
	"encoding/json"
	"sync"

	"github.com/redis/go-redis/v9"
)

type Event struct {
	ID            string         `json:"event_id"`
	Type          string         `json:"event_type"`
	TenantID      string         `json:"tenant_id"`
	AggregateType string         `json:"aggregate_type"`
	AggregateID   string         `json:"aggregate_id"`
	Version       int64          `json:"aggregate_version"`
	OccurredAt    string         `json:"occurred_at"`
	Data          map[string]any `json:"data,omitempty"`
}

type Hub struct {
	redis *redis.Client
	mu    sync.RWMutex
	subs  map[string]map[chan Event]struct{}
}

func NewHub(client *redis.Client) *Hub {
	return &Hub{
		redis: client,
		subs:  map[string]map[chan Event]struct{}{},
	}
}

func channelName(tenantID string) string {
	return "pm:events:v1:" + tenantID
}

func (h *Hub) Publish(ctx context.Context, ev Event) {
	if h == nil || ev.TenantID == "" {
		return
	}
	if h.redis != nil {
		if raw, err := json.Marshal(ev); err == nil {
			_ = h.redis.Publish(ctx, channelName(ev.TenantID), raw).Err()
		}
		return
	}
	h.fanout(ev)
}

func (h *Hub) fanout(ev Event) {
	h.mu.RLock()
	defer h.mu.RUnlock()
	for ch := range h.subs[ev.TenantID] {
		select {
		case ch <- ev:
		default:
		}
	}
}

func (h *Hub) Subscribe(ctx context.Context, tenantID string) (<-chan Event, func()) {
	ch := make(chan Event, 32)
	if h.redis != nil {
		ps := h.redis.Subscribe(ctx, channelName(tenantID))
		done := make(chan struct{})
		var once sync.Once
		stop := func() {
			once.Do(func() {
				close(done)
				_ = ps.Close()
			})
		}
		go func() {
			defer close(ch)
			msgs := ps.Channel()
			for {
				select {
				case <-ctx.Done():
					return
				case <-done:
					return
				case msg, ok := <-msgs:
					if !ok {
						return
					}
					var ev Event
					if json.Unmarshal([]byte(msg.Payload), &ev) == nil && ev.TenantID == tenantID {
						select {
						case ch <- ev:
						default:
						}
					}
				}
			}
		}()
		return ch, stop
	}

	h.mu.Lock()
	if h.subs[tenantID] == nil {
		h.subs[tenantID] = map[chan Event]struct{}{}
	}
	h.subs[tenantID][ch] = struct{}{}
	h.mu.Unlock()

	var once sync.Once
	stop := func() {
		once.Do(func() {
			h.mu.Lock()
			if set, ok := h.subs[tenantID]; ok {
				delete(set, ch)
				if len(set) == 0 {
					delete(h.subs, tenantID)
				}
			}
			h.mu.Unlock()
			close(ch)
		})
	}
	return ch, stop
}
