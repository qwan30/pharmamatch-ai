package cache

import (
	"context"
	"github.com/redis/go-redis/v9"
	"time"
)

type Limits struct{ client *redis.Client }

func New(address string) *Limits {
	return &Limits{redis.NewClient(&redis.Options{Addr: address, DialTimeout: 2 * time.Second, ReadTimeout: 2 * time.Second, MaxRetries: 1})}
}
func (l *Limits) Close() error                   { return l.client.Close() }
func (l *Limits) Ready(ctx context.Context) bool { return l.client.Ping(ctx).Err() == nil }
func (l *Limits) Client() *redis.Client          { return l.client }

var take = redis.NewScript(`
local n=redis.call('TIME')
local now=tonumber(n[1])*1000000+tonumber(n[2])
local old=redis.call('HMGET',KEYS[1],'at','balance')
local last=tonumber(old[1]) or now
local balance=math.min(30000000,(tonumber(old[2]) or 30000000)+math.max(0,now-last)*2)
if balance<1000000 then return 0 end
redis.call('HSET',KEYS[1],'at',now,'balance',balance-1000000)
redis.call('EXPIRE',KEYS[1],60)
return 1`)

func (l *Limits) Allow(ctx context.Context, user string) (bool, error) {
	n, e := take.Run(ctx, l.client, []string{"pm:limit:v1:user:" + user}).Int()
	return n == 1, e
}
