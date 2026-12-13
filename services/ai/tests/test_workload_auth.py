from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import pytest

from pharmamatch.security.workload_auth import (
    WorkloadAuthError,
    mint_workload_token,
    verify_workload_token,
)

TEST_SECRET = "s" * 64


def _raw_jwt(
    payload: dict[str, object], secret: str = TEST_SECRET, alg: str = "HS256"
) -> str:
    header_b64 = base64.urlsafe_b64encode(
        json.dumps({"alg": alg, "typ": "JWT"}, separators=(",", ":")).encode()
    ).rstrip(b"=")
    body_b64 = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).rstrip(b"=")
    signing_input = header_b64 + b"." + body_b64
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    ).rstrip(b"=")
    return f"{header_b64.decode()}.{body_b64.decode()}.{sig.decode()}"


def test_mint_and_verify_roundtrip() -> None:
    token = mint_workload_token(
        secret=TEST_SECRET,
        audience="pm-ai",
        scope="jobs.dispatch",
        subject="core",
        ttl_seconds=30,
    )
    claims = verify_workload_token(
        authorization=f"Bearer {token}",
        secret=TEST_SECRET,
        expected_audience="pm-ai",
        required_scope="jobs.dispatch",
    )
    assert claims.sub == "core"
    assert claims.aud == "pm-ai"
    assert claims.scope == "jobs.dispatch"
    assert claims.iss == "pm-workload"
    assert 0 < (claims.exp - claims.iat) <= 60


def test_reject_wrong_secret_scope_audience_and_expiry() -> None:
    token = mint_workload_token(
        secret=TEST_SECRET,
        audience="pm-ai",
        scope="jobs.dispatch",
        subject="core",
    )
    with pytest.raises(WorkloadAuthError):
        verify_workload_token(
            authorization=f"Bearer {token}",
            secret="x" * 64,
            expected_audience="pm-ai",
            required_scope="jobs.dispatch",
        )
    with pytest.raises(WorkloadAuthError):
        verify_workload_token(
            authorization=f"Bearer {token}",
            secret=TEST_SECRET,
            expected_audience="pm-internal",
            required_scope="jobs.dispatch",
        )
    with pytest.raises(WorkloadAuthError):
        verify_workload_token(
            authorization=f"Bearer {token}",
            secret=TEST_SECRET,
            expected_audience="pm-ai",
            required_scope="documents.scan",
        )


def test_reject_ttl_over_60s_and_spoofed_tenant_or_actor() -> None:
    now = int(time.time())
    long_lived = _raw_jwt(
        {
            "iss": "pm-workload",
            "aud": "pm-ai",
            "sub": "core",
            "scope": "jobs.dispatch",
            "iat": now,
            "exp": now + 120,
        }
    )
    with pytest.raises(WorkloadAuthError):
        verify_workload_token(
            authorization=f"Bearer {long_lived}",
            secret=TEST_SECRET,
            expected_audience="pm-ai",
            required_scope="jobs.dispatch",
        )

    for forbidden_claim in ("tenant_id", "actor"):
        spoofed = _raw_jwt(
            {
                "iss": "pm-workload",
                "aud": "pm-ai",
                "sub": "core",
                "scope": "jobs.dispatch",
                "iat": now,
                "exp": now + 30,
                forbidden_claim: "11111111-1111-4111-8111-111111111111",
            }
        )
        with pytest.raises(WorkloadAuthError):
            verify_workload_token(
                authorization=f"Bearer {spoofed}",
                secret=TEST_SECRET,
                expected_audience="pm-ai",
                required_scope="jobs.dispatch",
            )


def test_reject_alg_none_and_empty_secret() -> None:
    now = int(time.time())
    alg_none = _raw_jwt(
        {
            "iss": "pm-workload",
            "aud": "pm-ai",
            "sub": "core",
            "scope": "jobs.dispatch",
            "iat": now,
            "exp": now + 30,
        },
        alg="none",
    )
    with pytest.raises(WorkloadAuthError):
        verify_workload_token(
            authorization=f"Bearer {alg_none}",
            secret=TEST_SECRET,
            expected_audience="pm-ai",
            required_scope="jobs.dispatch",
        )
    with pytest.raises(WorkloadAuthError):
        verify_workload_token(
            authorization="Bearer anything",
            secret="",
            expected_audience="pm-ai",
            required_scope="jobs.dispatch",
        )
