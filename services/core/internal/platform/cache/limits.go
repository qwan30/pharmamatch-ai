package cache

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"net"
	"net/url"
	"os"
	"strings"
	"time"

	"github.com/redis/go-redis/v9"
)

type Limits struct{ client *redis.Client }

func options(address, ca string) (*redis.Options, error) {
	invalid := errors.New("invalid cache configuration")
	o := &redis.Options{Addr: address}
	if strings.HasPrefix(address, "rediss://") {
		u, err := url.Parse(address)
		if err != nil || u.Hostname() == "" || u.RawQuery != "" || u.Fragment != "" {
			return nil, invalid
		}
		o, err = redis.ParseURL(address)
		if err != nil || o.Password == "" || o.TLSConfig == nil {
			return nil, invalid
		}
		o.TLSConfig.MinVersion = tls.VersionTLS12
		if ca != "" {
			pool := x509.NewCertPool()
			if !pool.AppendCertsFromPEM([]byte(ca)) {
				return nil, invalid
			}
			o.TLSConfig.RootCAs = pool
		}
	} else if host, port, err := net.SplitHostPort(address); err != nil || host == "" || port == "" || ca != "" || strings.ContainsAny(address, "/@?#") {
		return nil, invalid
	}
	o.DialTimeout, o.ReadTimeout, o.MaxRetries = 2*time.Second, 2*time.Second, 1
	return o, nil
}

func New(address string) (*Limits, error) {
	o, err := options(address, os.Getenv("CACHE_CA_PEM"))
	if err != nil {
		return nil, err
	}
	return &Limits{redis.NewClient(o)}, nil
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
