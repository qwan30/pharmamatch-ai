"""Measured processing study against the authenticated Core and tenant store."""

import secrets
import uuid

from tests.wp03_helpers import TENANT_A, TENANT_B, api_request, load_env, oidc_token

PATH = "/api/v1/reports/impact"


def test_processing_study():
    env = load_env()
    admin, buyer, south = (
        oidc_token(name, env) for name in ("admin", "buyer", "south")
    )

    def report(token=admin, tenant=TENANT_A, query=""):
        return api_request("GET", PATH + query, token=token, tenant=tenant)[2]["data"]

    baseline = report()
    other = report(south, TENANT_B)
    observation = {
        "caseId": f"SYN-{secrets.randbelow(1000000):06d}",
        "arm": "AI_ASSISTED",
        "confirmed": True,
        "valid": False,
        "reviewSeconds": 20,
        "procurementSeconds": 30,
        "checkingSeconds": 10,
        "correctionSeconds": 5,
        "elapsedSeconds": 70,
        "aiWaitSeconds": 20,
        "readySeconds": 30,
        "rows": 10,
        "autoMatched": 6,
        "reviewed": 4,
        "knownDiscrepancies": 2,
        "detected": 1,
        "falsePositives": 1,
        "rework": 1,
        "hourlyVnd": 3600,
        "aiVnd": 4,
    }

    def post(body, status=201, token=admin, key=None):
        return api_request(
            "POST",
            PATH,
            tenant=TENANT_A,
            token=token,
            body=body,
            idempotency_key=key,
            expected_status=status,
        )[2]

    post(observation, 403, buyer)
    for invalid in ({"confirmed": False}, {"elapsedSeconds": 60}, {"detected": 3}):
        post(observation | invalid, 422)
    post({k: v for k, v in observation.items() if k != "checkingSeconds"}, 422)
    key = str(uuid.uuid4())
    saved = post(observation, key=key)["data"]
    assert post(observation, key=key)["data"] == saved
    post(observation, 409)
    post(observation | {"valid": True}, 409, key=key)
    assert report()["triplets"] == baseline["triplets"]
    simple = observation | {
        "arm": "MANUAL",
        "aiVnd": 0,
        "aiWaitSeconds": 0,
        "autoMatched": 0,
        "valid": True,
    }
    post(simple | {"rows": 11}, 409)
    post(simple)
    post(simple | {"arm": "TRADITIONAL"})
    after = report()
    assert after["triplets"] == baseline["triplets"] + 1
    assert after["cases"] == baseline["cases"] + 1
    arm = after["matchedArms"][2]
    prev = baseline["matchedArms"][2]
    for name, delta in {
        "attempts": 1,
        "valid": 0,
        "missed": 1,
        "laborVnd": 65,
        "aiVnd": 4,
        "activeSeconds": 65,
        "validElapsedSeconds": 0,
        "readyCount": 1,
        "leadCount": 0,
    }.items():
        assert arm[name] == prev[name] + delta
    assert report(south, TENANT_B)["cases"] == other["cases"]
    assert report(query="?startDate=2000-01-01&endDate=2000-01-02")["cases"] == 0
    audits = api_request(
        "GET",
        "/api/v1/audit-events?action=createImpactObservation",
        token=admin,
        tenant=TENANT_A,
    )[2]["data"]
    assert sum(a["entityId"] == saved["id"] for a in audits) == 1
