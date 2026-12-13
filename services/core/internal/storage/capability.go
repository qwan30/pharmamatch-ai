package storage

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

const (
	OpUpload         = "upload"
	OpDownload       = "download"
	OpReportDownload = "report-download"
)

var (
	ErrInvalidCapability = errors.New("invalid capability token")
	ErrExpiredCapability = errors.New("expired capability token")
	ErrUnsafeObjectKey   = errors.New("unsafe object key")
)

type Capability struct {
	Op          string    `json:"op"`
	TenantID    string    `json:"tid"`
	DocumentID  string    `json:"did"`
	ActorID     string    `json:"aid,omitempty"`
	ObjectKey   string    `json:"key"`
	ContentType string    `json:"ct,omitempty"`
	Filename    string    `json:"fn,omitempty"`
	MaxBytes    int64     `json:"max,omitempty"`
	ExpiresAt   time.Time `json:"-"`
	Exp         int64     `json:"exp"`
}

type Signer struct {
	key []byte
}

func NewSigner(secret []byte) *Signer {
	h := sha256.New()
	h.Write([]byte("pharmamatch-capability-v1:"))
	h.Write(secret)
	return &Signer{key: h.Sum(nil)}
}

func ValidateObjectKey(tenantID, key string) error {
	if key == "" || len(key) > 512 || strings.HasPrefix(key, "/") || strings.Contains(key, "..") || strings.Contains(key, "\\") {
		return ErrUnsafeObjectKey
	}
	for _, r := range key {
		if r < 32 || r == 127 {
			return ErrUnsafeObjectKey
		}
	}
	prefix := "tenants/" + tenantID + "/"
	if !strings.HasPrefix(key, prefix) {
		return ErrUnsafeObjectKey
	}
	return nil
}

func (s *Signer) Sign(c Capability) (string, error) {
	if c.Op != OpUpload && c.Op != OpDownload && c.Op != OpReportDownload {
		return "", ErrInvalidCapability
	}
	if uuid.Validate(c.TenantID) != nil || uuid.Validate(c.DocumentID) != nil {
		return "", ErrInvalidCapability
	}
	if c.Op == OpReportDownload && uuid.Validate(c.ActorID) != nil {
		return "", ErrInvalidCapability
	}
	if err := ValidateObjectKey(c.TenantID, c.ObjectKey); err != nil {
		return "", err
	}
	if c.Op == OpUpload && c.MaxBytes <= 0 {
		return "", ErrInvalidCapability
	}
	if c.ExpiresAt.IsZero() {
		return "", ErrInvalidCapability
	}
	c.Exp = c.ExpiresAt.UTC().Unix()
	payload, err := json.Marshal(c)
	if err != nil {
		return "", err
	}
	encoded := base64.RawURLEncoding.EncodeToString(payload)
	mac := s.mac(encoded)
	return encoded + "." + base64.RawURLEncoding.EncodeToString(mac), nil
}

func (s *Signer) Verify(token, expectedOp string, now time.Time) (Capability, error) {
	var zero Capability
	if len(token) < 16 || len(token) > 2048 {
		return zero, ErrInvalidCapability
	}
	encoded, sigB64, ok := strings.Cut(token, ".")
	if !ok || encoded == "" || sigB64 == "" || strings.Contains(sigB64, ".") {
		return zero, ErrInvalidCapability
	}
	sig, err := base64.RawURLEncoding.DecodeString(sigB64)
	if err != nil || !hmac.Equal(sig, s.mac(encoded)) {
		return zero, ErrInvalidCapability
	}
	raw, err := base64.RawURLEncoding.DecodeString(encoded)
	if err != nil {
		return zero, ErrInvalidCapability
	}
	var c Capability
	if err := json.Unmarshal(raw, &c); err != nil {
		return zero, ErrInvalidCapability
	}
	if c.Op != expectedOp || uuid.Validate(c.TenantID) != nil || uuid.Validate(c.DocumentID) != nil {
		return zero, ErrInvalidCapability
	}
	if c.Op == OpReportDownload && uuid.Validate(c.ActorID) != nil {
		return zero, ErrInvalidCapability
	}
	if err := ValidateObjectKey(c.TenantID, c.ObjectKey); err != nil {
		return zero, err
	}
	c.ExpiresAt = time.Unix(c.Exp, 0).UTC()
	if now.UTC().After(c.ExpiresAt) {
		return zero, ErrExpiredCapability
	}
	return c, nil
}

func (s *Signer) mac(encoded string) []byte {
	h := hmac.New(sha256.New, s.key)
	h.Write([]byte(encoded))
	return h.Sum(nil)
}
