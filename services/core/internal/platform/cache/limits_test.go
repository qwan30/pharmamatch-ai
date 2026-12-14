package cache

import (
	"strings"
	"testing"
)

func TestRedisEndpoints(t *testing.T) {
	for _, addr := range []string{"cache:6379", "rediss://:synthetic@cache.example.test:6378/0"} {
		o, err := options(addr, "")
		if err != nil {
			t.Fatal(err)
		}
		if strings.HasPrefix(addr, "rediss:") {
			if o.TLSConfig == nil || o.TLSConfig.InsecureSkipVerify || o.TLSConfig.ServerName != "cache.example.test" || o.Password != "synthetic" {
				t.Fatal("authenticated TLS required")
			}
		} else if o.TLSConfig != nil || o.Addr != addr {
			t.Fatal("local address changed")
		}
	}
	for _, addr := range []string{"redis://:synthetic@host:6379", "rediss://host:6379", "rediss://:synthetic@host:6379?insecure_skip_verify=true", "bad"} {
		if _, err := options(addr, ""); err == nil || strings.Contains(err.Error(), "synthetic") {
			t.Fatal("unsafe Redis URL or leaked secret")
		}
	}
	if _, err := options("rediss://:synthetic@host:6379", "invalid certificate"); err == nil {
		t.Fatal("invalid CA accepted")
	}
}
