from __future__ import annotations

import hashlib
import os
from typing import Any

from fastapi.testclient import TestClient

from app.main import app
from app.routers import tasks as tasks_router
from pharmamatch.clients.core_internal import QuarantinePayload, StaleFenceError
from pharmamatch.security.workload_auth import mint_workload_token

TEST_SECRET = "w" * 64
TRACE = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
UID1 = "11111111-1111-4111-8111-111111111111"
UID2 = "22222222-2222-4222-8222-222222222222"
UID3 = "33333333-3333-4333-8333-333333333333"


def _auth_headers(scope: str, idem: str = "idem-wp03-1") -> dict[str, str]:
    token = mint_workload_token(
        secret=TEST_SECRET,
        audience="pm-ai",
        scope=scope,
        subject="core",
    )
    return {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": idem,
        "X-Request-Id": "req-wp03-test",
        "traceparent": TRACE,
    }


def _dispatch_body() -> dict[str, Any]:
    return {
        "eventId": UID1,
        "jobId": UID2,
        "tenantId": UID3,
        "stage": "DOCUMENT_SCAN",
        "queue": "scan",
        "generation": 1,
        "schemaVersion": 1,
        "traceparent": TRACE,
    }


def test_dispatch_requires_auth_scope_idempotency_and_forbids_extra(
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PM_WORKLOAD_KEY", TEST_SECRET)
    client = TestClient(app)

    # Missing auth -> 401 Problem
    r_noauth = client.post(
        "/ai/v1/jobs/dispatch",
        json=_dispatch_body(),
        headers={"Idempotency-Key": "idem-1", "X-Request-Id": "req-1"},
    )
    assert r_noauth.status_code == 401
    assert r_noauth.headers["content-type"].startswith("application/problem+json")
    assert r_noauth.json()["code"] == "UNAUTHORIZED"

    # Wrong scope -> 403 Problem
    r_scope = client.post(
        "/ai/v1/jobs/dispatch",
        json=_dispatch_body(),
        headers=_auth_headers("documents.scan"),
    )
    assert r_scope.status_code == 403
    assert r_scope.headers["content-type"].startswith("application/problem+json")
    assert r_scope.json()["code"] == "FORBIDDEN"

    # Missing Idempotency-Key -> 400 Problem
    hdrs = _auth_headers("jobs.dispatch")
    hdrs.pop("Idempotency-Key")
    r_noidem = client.post("/ai/v1/jobs/dispatch", json=_dispatch_body(), headers=hdrs)
    assert r_noidem.status_code == 400
    assert r_noidem.headers["content-type"].startswith("application/problem+json")

    # Extra field -> 422 Problem (extra="forbid")
    bad_body = {**_dispatch_body(), "unexpected": True}
    r_extra = client.post(
        "/ai/v1/jobs/dispatch",
        json=bad_body,
        headers=_auth_headers("jobs.dispatch"),
    )
    assert r_extra.status_code == 422
    assert r_extra.headers["content-type"].startswith("application/problem+json")


def test_dispatch_only_publishes_registered_tasks(monkeypatch: Any) -> None:
    from pharmamatch.workers.celery_app import STAGE_ROUTING, celery_app

    monkeypatch.setenv("PM_WORKLOAD_KEY", TEST_SECRET)
    celery_app.loader.import_default_modules()
    sent: list[str] = []

    def enqueue(**kwargs: Any) -> str:
        sent.append(kwargs["task_name"])
        return kwargs["task_id"]

    monkeypatch.setattr(tasks_router, "enqueue_celery_task", enqueue)
    client = TestClient(app)
    for stage, queue in (
        ("DOCUMENT_PARSE_CHUNK", "ocr"),
        ("DOCUMENT_EXTRACT_CHUNK", "extract"),
        ("DOCUMENT_MATCH_CHUNK", "match"),
        ("DOCUMENT_FINALIZE", "general"),
        ("CATALOG_IMPORT", "index"),
        ("INDEX_BATCH", "index"),
        ("INDEX_PROMOTE", "index"),
        ("REPORT_EXPORT", "general"),
        ("EVAL_SHARD", "eval"),
    ):
        response = client.post(
            "/ai/v1/jobs/dispatch",
            json={**_dispatch_body(), "stage": stage, "queue": queue},
            headers=_auth_headers("jobs.dispatch"),
        )
        assert response.status_code == 422
        assert response.json()["code"] == "UNSUPPORTED_STAGE"
    assert sent == []
    assert len(STAGE_ROUTING) == 4
    for stage, (queue, name) in STAGE_ROUTING.items():
        assert name in celery_app.tasks
        response = client.post(
            "/ai/v1/jobs/dispatch",
            json={**_dispatch_body(), "stage": stage, "queue": queue},
            headers=_auth_headers("jobs.dispatch"),
        )
        assert response.status_code == 202
        assert sent.pop() == name


def test_dispatch_enqueues_celery_task_and_returns_202(monkeypatch: Any) -> None:
    monkeypatch.setenv("PM_WORKLOAD_KEY", TEST_SECRET)
    sent: list[dict[str, Any]] = []

    def fake_enqueue(
        *,
        task_name: str,
        kwargs: dict[str, Any],
        queue: str,
        task_id: str,
        headers: dict[str, str],
    ) -> str:
        sent.append(
            {
                "task_name": task_name,
                "kwargs": kwargs,
                "queue": queue,
                "task_id": task_id,
                "headers": headers,
            }
        )
        return task_id

    monkeypatch.setattr(tasks_router, "enqueue_celery_task", fake_enqueue)
    client = TestClient(app)

    res = client.post(
        "/ai/v1/jobs/dispatch",
        json=_dispatch_body(),
        headers=_auth_headers("jobs.dispatch"),
    )
    assert res.status_code == 202
    assert res.headers["x-request-id"] == "req-wp03-test"
    assert res.headers["etag"] == '"1"'
    payload = res.json()
    assert payload["data"]["accepted"] is True
    assert payload["data"]["jobId"] == UID2
    assert payload["data"]["queue"] == "scan"
    assert payload["data"]["taskId"]
    assert payload["meta"]["request_id"] == "req-wp03-test"
    assert len(sent) == 1
    assert sent[0]["queue"] == "scan"
    assert sent[0]["task_name"] == "pharmamatch.scan.document"
    assert sent[0]["kwargs"]["job_id"] == UID2
    dispatch = "00-" + "a" * 32 + "-" + "b" * 16 + "-01"
    retry = client.post(
        "/ai/v1/jobs/dispatch",
        json=_dispatch_body(),
        headers={**_auth_headers("jobs.dispatch"), "traceparent": dispatch},
    )
    assert retry.status_code == 202
    assert sent[1]["task_id"] == sent[0]["task_id"]
    assert sent[1]["headers"]["origin_traceparent"] == TRACE
    assert sent[1]["headers"]["traceparent"] == dispatch
    assert sent[1]["kwargs"]["traceparent"] == dispatch


def test_scan_endpoint_streams_from_core_and_propagates_stale_fence(
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PM_WORKLOAD_KEY", TEST_SECRET)
    clean_csv = b"sku_code,qty,unit_price_vnd\nSYN-PM-0101,10,95000\n"

    class FakeCoreClient:
        def __init__(self, fail_stale: bool = False) -> None:
            self.fail_stale = fail_stale

        def fetch_quarantine_content(
            self,
            *,
            document_id: str,
            job_id: str,
            fence_token: int,
            worker_id: str,
            max_bytes: int,
            request_id: str,
            traceparent: str,
        ) -> QuarantinePayload:
            if self.fail_stale:
                raise StaleFenceError("lease expired")
            return QuarantinePayload(
                content=clean_csv,
                sha256=hashlib.sha256(clean_csv).hexdigest(),
                filename="quote.csv",
                declared_mime="text/csv",
                exceeded_max_bytes=False,
            )

    monkeypatch.setattr(
        tasks_router, "build_core_client", lambda: FakeCoreClient(False)
    )
    client = TestClient(app)
    scan_body = {
        "documentId": UID1,
        "jobId": UID2,
        "workerId": "worker-scan-1",
        "fenceToken": 3,
        "filename": "quote.csv",
        "declaredMime": "text/csv",
        "maxBytes": 26_214_400,
    }
    res = client.post(
        "/ai/v1/scan", json=scan_body, headers=_auth_headers("documents.scan")
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["documentId"] == UID1
    assert data["verdict"] == "CLEAN"
    assert data["detectedMime"] == "text/csv"
    assert data["serverSha256"] == hashlib.sha256(clean_csv).hexdigest()

    monkeypatch.setattr(tasks_router, "build_core_client", lambda: FakeCoreClient(True))
    res_stale = client.post(
        "/ai/v1/scan",
        json=scan_body,
        headers=_auth_headers("documents.scan", idem="idem-stale"),
    )
    assert res_stale.status_code == 409
    assert res_stale.headers["content-type"].startswith("application/problem+json")
    assert res_stale.json()["code"] == "STALE_FENCE"
    assert os.getenv("PM_WORKLOAD_KEY") == TEST_SECRET
