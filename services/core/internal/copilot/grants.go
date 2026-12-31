package copilot

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"strings"
	"time"

	"github.com/google/uuid"
)

type TurnGrant struct {
	Scope    *ResearchAnalysisRequest `json:"scope,omitempty"`
	TenantID string                   `json:"tenantId"`
	ActorID  string                   `json:"actorId"`
	ThreadID string                   `json:"threadId"`
	TurnID   string                   `json:"turnId"`
	Expires  int64                    `json:"expires"`
	Tools    []string                 `json:"tools"`
}

func signGrant(key []byte, grant TurnGrant) (string, error) {
	wire, err := json.Marshal(grant)
	if err != nil {
		return "", err
	}
	payload := base64.RawURLEncoding.EncodeToString(wire)
	return payload + "." + base64.RawURLEncoding.EncodeToString(grantSignature(key, payload)), nil
}

func VerifyGrant(key []byte, bearer string, now time.Time) (TurnGrant, error) {
	var grant TurnGrant
	invalid := errors.New("invalid copilot turn grant")
	token, ok := strings.CutPrefix(bearer, "Bearer ")
	if !ok || len(token) > 1800 || len(key) < 32 {
		return grant, invalid
	}
	payload, signature, ok := strings.Cut(token, ".")
	if !ok {
		return grant, invalid
	}
	provided, err := base64.RawURLEncoding.DecodeString(signature)
	if err != nil || !hmac.Equal(provided, grantSignature(key, payload)) {
		return grant, invalid
	}
	wire, err := base64.RawURLEncoding.DecodeString(payload)
	if err != nil || json.Unmarshal(wire, &grant) != nil {
		return TurnGrant{}, invalid
	}
	for _, id := range []string{grant.TenantID, grant.ActorID, grant.ThreadID, grant.TurnID} {
		if len(id) != 36 || uuid.Validate(id) != nil {
			return TurnGrant{}, invalid
		}
	}
	if grant.Expires <= now.Unix() || grant.Expires > now.Unix()+45 {
		return TurnGrant{}, invalid
	}
	if len(grant.Tools) > maxGrantTools(grant.Tools) {
		return TurnGrant{}, invalid
	}
	for _, tool := range grant.Tools {
		if _, known := Tool(tool); !known {
			return TurnGrant{}, invalid
		}
	}
	return grant, nil
}

func grantSignature(key []byte, payload string) []byte {
	mac := hmac.New(sha256.New, key)
	mac.Write([]byte("pharmamatch.copilot-turn.v1:" + payload))
	return mac.Sum(nil)
}
