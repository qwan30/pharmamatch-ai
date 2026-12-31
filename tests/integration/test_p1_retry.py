"""Exercise operator recovery through the real scan callback and worker."""

from __future__ import annotations

import hashlib
import json
import uuid

from tests.wp03_helpers import (
    TENANT_A,
    api_request,
    compose,
    load_env,
    make_clean_pdf,
    oidc_token,
    resolve_service_name,
    upload_and_finalize,
    wait_for_document_status,
    wait_for_job_state,
    workload_jwt,
)


def _dead_letter(admin, env):
    tag = "p1-" + uuid.uuid4().hex
    raw = make_clean_pdf(tag)
    _, _, finalized = upload_and_finalize(
        admin,
        TENANT_A,
        filename=tag + ".pdf",
        content_type="application/pdf",
        content=raw,
    )
    data = finalized[2]["data"]
    job_id = data["job"]["id"]
    doc_id = data["document"]["id"]
    _, _, claim = api_request(
        "POST",
        f"/internal/v1/jobs/{job_id}/claim",
        token=workload_jwt(env, "jobs.worker"),
        body={"workerId": tag, "queue": "scan", "leaseSeconds": 90},
    )
    claim = claim["data"]
    assert claim["claimed"] and claim["attemptNo"] == 1
    callback = {
        "jobId": job_id,
        "workerId": tag,
        "fenceToken": claim["fenceToken"],
        "inputHash": claim["inputHash"],
        "verdict": "FAILED",
        "detectedMime": "application/pdf",
        "serverSha256": hashlib.sha256(raw).hexdigest(),
        "sizeBytes": len(raw),
        "reasonCodes": ["SCAN_INFRA_FAILED"],
        "scannerVersion": "synthetic-1",
        "retryable": False,
    }
    path = f"/internal/v1/documents/{doc_id}/scan-result"
    _, _, failed = api_request(
        "POST", path, token=workload_jwt(env, "documents.scan"), body=callback
    )
    assert failed["data"]["documentStatus"] == "FAILED"
    detail = wait_for_job_state(admin, TENANT_A, job_id, ("DEAD_LETTER",))
    assert tag not in json.dumps(detail)
    assert detail["attempts"][0]["errorMessage"] is None
    assert detail["job"]["lastErrorMessage"] is None
    return detail["job"], path, callback


def test_dead_letter_retry_and_replacement():
    env = load_env()
    admin = oidc_token("admin", env)
    buyer = oidc_token("buyer", env)
    service = resolve_service_name("worker-scan", "worker_scan", "scan-worker")
    compose("stop", service)
    try:
        job, path, callback = _dead_letter(admin, env)
        job_id = job["id"]
        action = {"reason": "Recover synthetic scan after service restoration"}
        route = f"/api/v1/jobs/{job_id}/retry"
        version = job["version"]
        for actor, expected, v in [(buyer, 403, version), (admin, 409, version - 1)]:
            api_request(
                "POST",
                route,
                token=actor,
                tenant=TENANT_A,
                body=action,
                version=v,
                expected_status=expected,
            )
        key = str(uuid.uuid4())
        results = [
            api_request(
                "POST",
                route,
                token=admin,
                tenant=TENANT_A,
                body=action,
                version=version,
                idempotency_key=key,
                expected_status=202,
            )[2]["data"]
            for _ in range(2)
        ]
        assert results[0] == results[1]
        pending = results[0]
        assert pending["generation"] == job["generation"] + 1
        assert pending["attemptCount"] == 0
        _, _, late = api_request(
            "POST",
            path,
            token=workload_jwt(env, "documents.scan"),
            body=callback,
            expected_status=409,
        )
        assert late["code"] == "STALE_FENCE"
        old, _, _ = _dead_letter(admin, env)
        doc_id = old["entityId"]
        doc = wait_for_document_status(admin, TENANT_A, doc_id, ("FAILED",))["document"]
        _, _, replacement = api_request(
            "POST",
            f"/api/v1/documents/{doc_id}/retry",
            token=admin,
            tenant=TENANT_A,
            body=action,
            version=doc["version"],
            expected_status=202,
        )
        assert replacement["data"]["job"]["id"] != old["id"]
        _, _, superseded = api_request(
            "POST",
            f"/api/v1/jobs/{old['id']}/retry",
            token=admin,
            tenant=TENANT_A,
            body=action,
            version=old["version"],
            expected_status=409,
        )
        assert superseded["code"] == "INVALID_STATE"
    finally:
        compose("up", "-d", service)

    completed = wait_for_job_state(admin, TENANT_A, job_id)
    assert completed["job"]["state"] == "SUCCEEDED"
    assert completed["job"]["attemptCount"] == 1
    assert [(a["attemptNo"], a["outcome"]) for a in completed["attempts"]] == [
        (1, "PERMANENT_FAILURE"),
        (2, "SUCCEEDED"),
    ]
    _, _, trace = api_request(
        "GET",
        f"/api/v1/ai/trace?kind=job&id={job_id}",
        token=admin,
        tenant=TENANT_A,
    )
    assert callback["workerId"] not in json.dumps(trace)
    scan = next(j for j in trace["data"]["jobs"] if j["id"] == job_id)
    attempts = sorted(scan["attempts"], key=lambda a: a["attemptNo"])
    assert [a["generation"] for a in attempts] == [
        job["generation"],
        pending["generation"],
    ]
    assert all(a["queueWaitMs"] >= 0 for a in attempts)
    assert attempts[0]["errorClass"] and attempts[1]["errorClass"] is None
