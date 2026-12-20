from __future__ import annotations

import hashlib
import threading
import time
from typing import Any

from pharmamatch.clients.core_internal import (
    BudgetReservation,
    ClaimedJob,
    QuarantinePayload,
    StaleFenceError,
)
from pharmamatch.security.sandbox_scanner import ScanOutcome
from pharmamatch.workers.celery_app import celery_app
from pharmamatch.workers.scan_worker import execute_scan_job

DOC_ID = "11111111-1111-4111-8111-111111111111"
JOB_ID = "22222222-2222-4222-8222-222222222222"
TENANT_ID = "33333333-3333-4333-8333-333333333333"
TRACE = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"


class StubCoreClient:
    def __init__(
        self,
        *,
        claimed: bool = True,
        stale_on_heartbeat: bool = False,
        stale_on_scan_result: bool = False,
        content: bytes = b"sku_code,qty\nSYN-PM-0101,5\n",
    ) -> None:
        self.claimed = claimed
        self.stale_on_heartbeat = stale_on_heartbeat
        self.stale_on_scan_result = stale_on_scan_result
        self.content = content
        self.heartbeats: int = 0
        self.scan_results: list[dict[str, Any]] = []
        self.failures: list[dict[str, Any]] = []

    def claim_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        queue: str,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> ClaimedJob:
        return ClaimedJob(
            claimed=self.claimed,
            reason=None if self.claimed else "ALREADY_RUNNING",
            job_id=job_id,
            tenant_id=TENANT_ID,
            entity_type="DOCUMENT",
            entity_id=DOC_ID,
            run_id=None,
            stage="DOCUMENT_SCAN",
            queue=queue,
            generation=1,
            fence_token=7 if self.claimed else 0,
            attempt_no=1 if self.claimed else 0,
            lease_until="2026-12-13T12:00:00Z",
            input_hash="h" * 64,
            traceparent=traceparent,
            payload={
                "documentId": DOC_ID,
                "filename": "quote.csv",
                "declaredMime": "text/csv",
                "maxBytes": 26_214_400,
            },
        )

    def heartbeat_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        self.heartbeats += 1
        if self.stale_on_heartbeat:
            raise StaleFenceError("409 STALE_FENCE")
        return {"jobId": job_id, "fenceToken": fence_token, "state": "RUNNING"}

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
        return QuarantinePayload(
            content=self.content,
            sha256=hashlib.sha256(self.content).hexdigest(),
            filename="quote.csv",
            declared_mime="text/csv",
            exceeded_max_bytes=False,
        )

    def record_scan_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        if self.stale_on_scan_result:
            raise StaleFenceError("409 STALE_FENCE")
        self.scan_results.append(payload)
        return {
            "documentId": document_id,
            "documentStatus": "QUEUED" if payload["verdict"] == "CLEAN" else "REJECTED",
            "jobId": payload["jobId"],
            "jobState": "SUCCEEDED",
            "scanResultId": "44444444-4444-4444-8444-444444444444",
            "verdict": payload["verdict"],
        }

    def fail_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        error_code: str,
        error_message: str,
        retryable: bool,
        retry_after_seconds: int | None,
        observations: list[dict[str, object]] | None = None,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        self.failures.append(
            {
                "job_id": job_id,
                "fence_token": fence_token,
                "error_code": error_code,
                "retryable": retryable,
            }
        )
        return {"jobId": job_id, "state": "RETRY_WAIT"}

    def upload_document_artifact(
        self,
        *,
        document_id: str,
        artifact_name: str,
        kind: str,
        content: bytes,
        job_id: str,
        fence_token: int,
        worker_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def reserve_ai_budget(
        self,
        *,
        tenant_id: str,
        job_id: str | None,
        call_id: str,
        provider: str,
        model: str,
        estimated_tokens: int,
        request_id: str,
        traceparent: str,
    ) -> BudgetReservation:
        return BudgetReservation(
            allowed=True,
            reason=None,
            day="2026-12-13",
            daily_token_cap=50000,
            reserved_tokens=estimated_tokens,
            remaining_tokens=40000,
            reservation_id=None,
        )

    def record_ai_usage(
        self,
        *,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def record_extraction_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def get_catalog_index_snapshot(
        self,
        *,
        tenant_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def record_match_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def promote_catalog_index_generation(
        self,
        *,
        generation_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}


def test_celery_configuration_matches_spec() -> None:
    assert celery_app.conf.task_acks_late is True
    assert celery_app.conf.worker_prefetch_multiplier == 1
    assert celery_app.conf.result_backend is None
    assert celery_app.conf.broker_transport_options["visibility_timeout"] == 600
    assert celery_app.conf.task_reject_on_worker_lost is True


def test_scan_worker_happy_path_claims_scans_and_records_result() -> None:
    core = StubCoreClient()
    outcome = execute_scan_job(
        core=core,
        job_id=JOB_ID,
        worker_id="worker-scan-test",
        request_id="req-1",
        traceparent=TRACE,
        heartbeat_interval_seconds=60.0,
    )
    assert outcome["status"] == "RECORDED"
    assert len(core.scan_results) == 1
    assert core.scan_results[0]["verdict"] == "CLEAN"
    assert core.scan_results[0]["fenceToken"] == 7
    assert core.failures == []


def test_scan_worker_aborts_immediately_on_heartbeat_stale_fence() -> None:
    core = StubCoreClient(stale_on_heartbeat=True)
    aborted_in_scanner = False

    def slow_scanner(
        *,
        data: bytes,
        filename: str,
        declared_mime: str,
        max_bytes: int,
        abort_event: threading.Event | None = None,
        timeout_seconds: float = 60.0,
    ) -> ScanOutcome:
        nonlocal aborted_in_scanner
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if abort_event is not None and abort_event.is_set():
                aborted_in_scanner = True
                raise StaleFenceError("aborted by heartbeat")
            time.sleep(0.02)
        raise AssertionError("expected abort_event to fire on 409 STALE_FENCE")

    outcome = execute_scan_job(
        core=core,
        job_id=JOB_ID,
        worker_id="worker-scan-stale",
        request_id="req-stale",
        traceparent=TRACE,
        heartbeat_interval_seconds=0.05,
        scanner_fn=slow_scanner,
    )
    assert outcome["status"] == "ABORTED_STALE_FENCE"
    assert aborted_in_scanner is True
    assert core.heartbeats >= 1
    assert core.scan_results == []
    assert core.failures == []


def test_scan_worker_stale_fence_on_scan_result_is_safe_noop() -> None:
    core = StubCoreClient(stale_on_scan_result=True)
    outcome = execute_scan_job(
        core=core,
        job_id=JOB_ID,
        worker_id="worker-scan-late",
        request_id="req-late",
        traceparent=TRACE,
        heartbeat_interval_seconds=60.0,
    )
    assert outcome["status"] == "ABORTED_STALE_FENCE"
    assert core.scan_results == []
    assert core.failures == []


def test_scan_worker_unclaimed_job_exits_without_side_effects() -> None:
    core = StubCoreClient(claimed=False)
    outcome = execute_scan_job(
        core=core,
        job_id=JOB_ID,
        worker_id="worker-scan-dup",
        request_id="req-dup",
        traceparent=TRACE,
        heartbeat_interval_seconds=60.0,
    )
    assert outcome["status"] == "SKIPPED_NOT_CLAIMED"
    assert core.scan_results == []
    assert core.failures == []
