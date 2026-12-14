"""Verify the live five minute windows without changing server time or DB state."""

import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.integration.test_wp09_copilot import _draft_fixture, _proposal, _request
from tests.wp03_helpers import TENANT_A, api_request, load_env, oidc_token


def test_at29_at35_expired_proposal_and_report_capability() -> None:
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    _, _, prompt = _draft_fixture(admin, tag)
    path, proposal = _proposal(admin, tag, prompt)
    left = (
        datetime.fromisoformat(proposal["expiresAt"]) - datetime.now(UTC)
    ).total_seconds()
    assert 270 < left <= 305
    assert proposal["state"] == "PENDING_CONFIRMATION"
    job = _request(
        admin, "POST", "exports", body={"format": "CSV"}, expected_status=202
    )
    status = "exports/" + job["id"]
    deadline = time.monotonic() + 45
    while _request(admin, "GET", status)["state"] != "SUCCEEDED":
        assert time.monotonic() < deadline
        time.sleep(1)
    grant = _request(admin, "GET", status + "/download-url")
    download = "/api/v1/reports/download/" + grant["downloadToken"]
    assert (
        api_request(
            "GET", download, token=admin, tenant=TENANT_A, expected_status=None
        )[0]
        == 200
    )
    print(
        "Fresh proposal and report checked. Waiting for both server TTLs.", flush=True
    )
    time.sleep(303)
    renewed = oidc_token("admin", env)
    assert (
        api_request(
            "GET", download, token=renewed, tenant=TENANT_A, expected_status=None
        )[0]
        == 401
    )
    assert _request(renewed, "GET", status)["state"] == "SUCCEEDED"
    _, _, problem = api_request(
        "POST",
        "/api/v1/" + path + "/confirm",
        token=renewed,
        tenant=TENANT_A,
        version=proposal["version"],
        body={"confirm": True},
        expected_status=409,
    )
    assert problem["code"] == "PROPOSAL_STALE"
    expired = _request(renewed, "GET", path)
    assert expired["state"] == "EXPIRED" and not expired.get("purchaseOrderId")
