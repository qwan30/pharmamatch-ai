from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any, cast

WORKLOAD_ISSUER = "pm-workload"
MAX_WORKLOAD_TTL_SECONDS = 60
CLOCK_SKEW_SECONDS = 5
ALLOWED_SUBJECTS = frozenset({"ai", "core", "dispatcher", "worker"})


class WorkloadAuthError(Exception):
    def __init__(self, status_code: int, code: str, title: str) -> None:
        super().__init__(title)
        self.status_code = status_code
        self.code = code
        self.title = title


@dataclass(frozen=True)
class WorkloadClaims:
    iss: str
    aud: str
    sub: str
    scope: str
    iat: int
    exp: int


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


def mint_workload_token(
    *,
    secret: str,
    audience: str,
    scope: str,
    subject: str = "ai",
    ttl_seconds: int = 45,
) -> str:
    if not secret:
        raise ValueError("PM_WORKLOAD_KEY is required")
    if not (1 <= ttl_seconds <= MAX_WORKLOAD_TTL_SECONDS):
        raise ValueError("ttl_seconds must be between 1 and 60")
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": WORKLOAD_ISSUER,
        "aud": audience,
        "sub": subject,
        "scope": scope,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    header_b64 = _b64url_encode(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def verify_workload_token(
    *,
    authorization: str | None,
    secret: str,
    expected_audience: str,
    required_scope: str,
    now_ts: int | None = None,
) -> WorkloadClaims:
    if not secret:
        raise WorkloadAuthError(503, "UNAVAILABLE", "Workload key not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Missing bearer token")
    token = authorization[len("Bearer ") :].strip()
    if not token or len(token) > 16384:
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Invalid bearer token")

    parts = token.split(".")
    if len(parts) != 3:
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Malformed JWT")
    header_b64, payload_b64, sig_b64 = parts

    try:
        header_raw = json.loads(_b64url_decode(header_b64))
        payload_raw = json.loads(_b64url_decode(payload_b64))
        provided_sig = _b64url_decode(sig_b64)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Malformed JWT encoding") from exc

    if not isinstance(header_raw, dict) or not isinstance(payload_raw, dict):
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Malformed JWT structure")

    header_dict = cast(dict[str, Any], header_raw)
    payload_dict = cast(dict[str, Any], payload_raw)

    if header_dict.get("alg") != "HS256":
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Unsupported JWT algorithm")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        secret.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Invalid JWT signature")

    iss = payload_dict.get("iss")
    aud = payload_dict.get("aud")
    sub = payload_dict.get("sub")
    scope = payload_dict.get("scope")
    iat = payload_dict.get("iat")
    exp = payload_dict.get("exp")

    if "tenant_id" in payload_dict or "actor" in payload_dict:
        raise WorkloadAuthError(403, "FORBIDDEN", "Forbidden workload identity claim")

    if (
        not isinstance(iss, str)
        or iss != WORKLOAD_ISSUER
        or not isinstance(sub, str)
        or sub not in ALLOWED_SUBJECTS
        or not isinstance(scope, str)
        or not isinstance(iat, int)
        or isinstance(iat, bool)
        or not isinstance(exp, int)
        or isinstance(exp, bool)
    ):
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Invalid workload claims")

    aud_ok = False
    if isinstance(aud, str):
        aud_ok = aud == expected_audience
    elif isinstance(aud, list):
        aud_ok = expected_audience in aud
    if not aud_ok:
        raise WorkloadAuthError(403, "FORBIDDEN", "Invalid workload audience")

    current = int(time.time()) if now_ts is None else now_ts
    if exp <= current or iat > current + CLOCK_SKEW_SECONDS:
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Expired or future token")
    if (exp - iat) <= 0 or (exp - iat) > MAX_WORKLOAD_TTL_SECONDS:
        raise WorkloadAuthError(401, "UNAUTHORIZED", "Token TTL exceeds 60s limit")

    if scope != required_scope:
        raise WorkloadAuthError(403, "FORBIDDEN", "Insufficient workload scope")

    return WorkloadClaims(
        iss=iss,
        aud=expected_audience,
        sub=sub,
        scope=scope,
        iat=iat,
        exp=exp,
    )
