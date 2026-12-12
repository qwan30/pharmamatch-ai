package auth

import (
	"context"
	"errors"
	"github.com/coreos/go-oidc/v3/oidc"
	"github.com/golang-jwt/jwt/v5"
	"strings"
	"time"
)

type Auth struct {
	verifier *oidc.IDTokenVerifier
	workload []byte
}

func New(issuer, secret string) *Auth {
	keys := oidc.NewRemoteKeySet(context.Background(), issuer+"/protocol/openid-connect/certs")
	return &Auth{oidc.NewVerifier(issuer, keys, &oidc.Config{ClientID: "pm-core", SupportedSigningAlgs: []string{"RS256"}}), []byte(secret)}
}

var errCred = errors.New("invalid credentials")

func bearer(value string) string {
	token, ok := strings.CutPrefix(value, "Bearer ")
	if !ok || len(token) > 16384 {
		return ""
	}
	return token
}
func (a *Auth) User(ctx context.Context, header string) (string, error) {
	token, e := a.verifier.Verify(ctx, bearer(header))
	if e != nil || token.Subject == "" {
		return "", errCred
	}
	var claims struct {
		Type   string `json:"typ"`
		Client string `json:"azp"`
	}
	if token.Claims(&claims) != nil || claims.Type != "Bearer" || (claims.Client != "pm-web" && claims.Client != "pm-integration") {
		return "", errCred
	}
	return token.Subject, nil
}
func (a *Auth) Workload(header string) bool {
	t, e := jwt.Parse(bearer(header), func(_ *jwt.Token) (any, error) { return a.workload, nil }, jwt.WithValidMethods([]string{"HS256"}), jwt.WithIssuer("pm-workload"), jwt.WithAudience("pm-internal"), jwt.WithExpirationRequired(), jwt.WithIssuedAt())
	if e != nil || !t.Valid {
		return false
	}
	c, ok := t.Claims.(jwt.MapClaims)
	if !ok || c["sub"] != "ai" || c["scope"] != "health.read" || c["tenant_id"] != nil || c["actor"] != nil {
		return false
	}
	issued, e := c.GetIssuedAt()
	if e != nil || issued == nil {
		return false
	}
	until, e := c.GetExpirationTime()
	return e == nil && until != nil && until.Sub(issued.Time) <= time.Minute
}
