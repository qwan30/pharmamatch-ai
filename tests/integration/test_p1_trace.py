"""Live synthetic trace and usage ledger across Core, workers and tenant boundaries."""

import json
import os
import uuid
from pathlib import Path

from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    api_request,
    load_env,
    oidc_token,
    upload_and_finalize,
    wait_for_document_matches,
    workload_jwt,
)


def trace(token, kind, value, *, tenant=TENANT_A, status=200):
    _, headers, body = api_request(
        "GET",
        f"/api/v1/ai/trace?kind={kind}&id={value}",
        token=token,
        tenant=tenant,
        expected_status=status,
    )
    if status != 200:
        return body["code"]
    assert "no-store" in headers["cache-control"]
    return body["data"]


def test_redacted_document_job_and_request_trace():
    env = load_env()
    admin = oidc_token("admin", env)
    secret = f"Secret-{uuid.uuid4().hex[:10]}"
    raw = f"Name,Qty,Price,Total\n{secret},2,12300,25000\nSecond {secret},1,20000,20000".encode()
    _, _, (_, headers, result) = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"quote-{secret}.csv",
        content_type="text/csv",
        content=raw,
    )
    doc = result["data"]["document"]["id"]
    request = headers["x-request-id"]
    wait_for_document_matches(admin, TENANT_A, doc)
    view = trace(admin, "document", doc)
    assert request in view["requestIds"]
    assert view["entityId"] == doc and view["inputBytes"] == len(raw)
    assert view["rowCount"] == 2 and view["confidenceBps"] is not None
    assert view["rows"][0]["decision"] != "AUTO_MATCHED"
    assert "LINE_TOTAL_MISMATCH" in view["rows"][0]["reasons"]
    assert view["rows"][0]["evidenceCount"] > 0
    assert secret not in json.dumps(view)
    jobs = {j["stage"]: j for j in view["jobs"]}
    assert set(jobs) == {"DOCUMENT_SCAN", "DOCUMENT_EXTRACT", "MATCH_ROWS"}
    for j in jobs.values():
        attempt = j["attempts"][-1]
        assert j["state"] == "SUCCEEDED" and attempt["queueWaitMs"] >= 0
        assert attempt["durationMs"] >= 0 and attempt["generation"] == j["generation"]
    stages = {
        s["stage"]: s for j in jobs.values() for s in j["attempts"][-1]["observations"]
    }
    for name in ("EXTRACTION", "RETRIEVAL", "MATCHING"):
        assert stages[name]["calls"] > 0 and stages[name]["status"] == "SUCCEEDED"
    for name in ("OCR", "EMBEDDING", "RERANKING"):
        assert stages[name]["status"] == "SKIPPED"
    job = jobs["DOCUMENT_EXTRACT"]["id"]
    assert view == trace(admin, "job", job) == trace(admin, "request", request)
    assert view["usage"]["calls"] == 0 and view["usage"]["cacheRateBps"] is None
    south = oidc_token("south", env)
    for kind, key in (("document", doc), ("job", job), ("request", request)):
        assert trace(south, kind, key, tenant=TENANT_B, status=404) == trace(
            south, kind, str(uuid.uuid4()), tenant=TENANT_B, status=404
        )
    trace(oidc_token("buyer", env), "job", job, status=403)
    for kind, value in (("job", "bad"), ("invalid", doc)):
        trace(admin, kind, value, status=400)
    trace(admin, "request", "x&id=x", status=422)
    token = workload_jwt(env, "ai.usage")
    call_id = uuid.uuid4().hex
    for n in (1, 2, 2):
        payload = {
            "tenantId": TENANT_A,
            "documentId": doc,
            "jobId": job,
            "runId": None,
            "callId": call_id,
            "attemptNo": n,
            "attemptCount": n,
            "stage": "DOCUMENT_EXTRACT",
            "provider": "stub",
            "model": "stub-extract-v1",
            "promptVersion": "extract-v1",
            "status": "FAILED" if n == 1 else "SUCCEEDED",
            "inputTokens": 400,
            "outputTokens": 0 if n == 1 else 220,
            "cacheTokens": 100,
            "latencyMs": 8,
            "estimatedCostMicroUsd": 15,
            "fallbackUsed": n == 2,
            "fallbackReason": "PROVIDER_429" if n == 2 else None,
            "repairUsed": False,
            "policyVersion": "provider-policy-v1",
            "errorCode": "PROVIDER_429" if n == 1 else None,
        }
        api_request("POST", "/internal/v1/ai/usage", token=token, body=payload)
    view = trace(admin, "request", request)
    assert view["usage"] == {
        "calls": 2,
        "inputTokens": 800,
        "outputTokens": 220,
        "cacheTokens": 200,
        "cacheRateBps": 2500,
        "estimatedCostMicroUsd": 30,
        "fallbackCalls": 1,
        "repairCalls": 0,
    }
    assert len(view["providerCalls"]) == 2 and any(
        c["errorClass"] == "RATE_LIMIT" for c in view["providerCalls"]
    )
    if output := os.getenv("PM_P1_TRACE_CASE"):
        Path(output).write_text(
            json.dumps(
                {"document": doc, "job": job, "request": request, "secret": secret}
            ),
            encoding="utf8",
        )


def test_ambiguous_request_is_not_a_cross_document_join():
    token = oidc_token("admin", load_env())
    key = str(uuid.uuid4())
    for _ in range(2):
        api_request(
            "POST",
            "/api/v1/documents/upload-url",
            token=token,
            tenant=TENANT_A,
            request_id=key,
            body={
                "filename": f"quote-{uuid.uuid4()}.csv",
                "contentType": "text/csv",
                "sizeBytes": 24,
                "declaredType": "SUPPLIER_QUOTE",
            },
            expected_status=201,
        )
    assert trace(token, "request", key, status=409) == "AMBIGUOUS_REQUEST"
