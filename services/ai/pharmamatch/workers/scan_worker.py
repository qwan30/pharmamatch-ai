from __future__ import annotations

import os
import secrets
import socket
import threading
import uuid
from collections.abc import Callable
from typing import Any

import httpx

from pharmamatch.clients.core_internal import (
    CoreInternalClient,
    CoreInternalError,
    CoreInternalProtocol,
    StaleFenceError,
)
from pharmamatch.security.sandbox_scanner import (
    HARD_MAX_FILE_BYTES,
    SCANNER_VERSION,
    ScanOutcome,
    scan_bytes_isolated,
)
from pharmamatch.workers.base import LeaseHeartbeater
from pharmamatch.workers.celery_app import celery_app

ScannerCallable = Callable[..., ScanOutcome]


def _default_worker_id() -> str:
    configured = os.getenv("PM_WORKER_ID", "").strip()
    if configured:
        return configured[:160]
    return f"worker-scan-{socket.gethostname()}-{os.getpid()}"[:160]


def _default_traceparent() -> str:
    return f"00-{secrets.token_hex(16)}-{secrets.token_hex(8)}-01"


def execute_scan_job(
    *,
    core: CoreInternalProtocol,
    job_id: str,
    worker_id: str | None = None,
    request_id: str | None = None,
    traceparent: str | None = None,
    lease_seconds: int | None = None,
    heartbeat_interval_seconds: float | None = None,
    scan_timeout_seconds: float | None = None,
    scanner_fn: ScannerCallable = scan_bytes_isolated,
) -> dict[str, Any]:
    resolved_worker = worker_id or _default_worker_id()
    resolved_req = request_id or str(uuid.uuid4())
    resolved_trace = traceparent or _default_traceparent()
    resolved_lease = (
        lease_seconds
        if lease_seconds is not None
        else int(os.getenv("PM_JOB_LEASE_SECONDS", "90"))
    )
    resolved_hb = (
        heartbeat_interval_seconds
        if heartbeat_interval_seconds is not None
        else float(os.getenv("PM_HEARTBEAT_INTERVAL_SECONDS", "20"))
    )
    resolved_timeout = (
        scan_timeout_seconds
        if scan_timeout_seconds is not None
        else float(os.getenv("PM_SCAN_TIMEOUT_SECONDS", "60"))
    )

    try:
        claim = core.claim_job(
            job_id=job_id,
            worker_id=resolved_worker,
            queue="scan",
            lease_seconds=resolved_lease,
            request_id=resolved_req,
            traceparent=resolved_trace,
        )
    except StaleFenceError:
        return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}

    if not claim.claimed:
        return {
            "status": "SKIPPED_NOT_CLAIMED",
            "jobId": job_id,
            "reason": claim.reason,
        }

    document_id = str(claim.entity_id or claim.payload.get("documentId") or "")
    input_hash = str(claim.input_hash or "")
    active_trace = claim.traceparent or resolved_trace
    filename = str(claim.payload.get("filename") or "document.bin")
    declared_mime = str(claim.payload.get("declaredMime") or "")
    raw_max_bytes = claim.payload.get("maxBytes")
    max_bytes = (
        min(int(raw_max_bytes), HARD_MAX_FILE_BYTES)
        if isinstance(raw_max_bytes, int) and raw_max_bytes > 0
        else HARD_MAX_FILE_BYTES
    )

    if not document_id or not input_hash:
        try:
            core.fail_job(
                job_id=job_id,
                worker_id=resolved_worker,
                fence_token=claim.fence_token,
                error_code="INVALID_JOB_PAYLOAD",
                error_message="Missing documentId or inputHash on DOCUMENT_SCAN job",
                retryable=False,
                retry_after_seconds=None,
                request_id=resolved_req,
                traceparent=active_trace,
            )
        except StaleFenceError:
            return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
        return {"status": "FAILED_INVALID_PAYLOAD", "jobId": job_id}

    with LeaseHeartbeater(
        core=core,
        job_id=job_id,
        worker_id=resolved_worker,
        fence_token=claim.fence_token,
        lease_seconds=resolved_lease,
        interval_seconds=resolved_hb,
        request_id=resolved_req,
        traceparent=active_trace,
    ) as heartbeater:
        abort_event: threading.Event = heartbeater.abort_event
        try:
            if abort_event.is_set():
                raise StaleFenceError("Lease lost before download")

            quarantine = core.fetch_quarantine_content(
                document_id=document_id,
                job_id=job_id,
                fence_token=claim.fence_token,
                worker_id=resolved_worker,
                max_bytes=max_bytes,
                request_id=resolved_req,
                traceparent=active_trace,
            )
            effective_filename = quarantine.filename or filename
            effective_mime = quarantine.declared_mime or declared_mime

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before sandbox scan")

            if quarantine.exceeded_max_bytes:
                outcome = ScanOutcome(
                    verdict="REJECTED",
                    detected_mime="application/octet-stream",
                    server_sha256=quarantine.sha256,
                    size_bytes=max_bytes + 1,
                    page_count=None,
                    reason_codes=["LIMIT_EXCEEDED", "FILE_TOO_LARGE"],
                    scanner_version=SCANNER_VERSION,
                    retryable=False,
                )
            else:
                outcome = scanner_fn(
                    data=quarantine.content,
                    filename=effective_filename,
                    declared_mime=effective_mime,
                    max_bytes=max_bytes,
                    abort_event=abort_event,
                    timeout_seconds=resolved_timeout,
                )

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before committing scan result")

            recorded = core.record_scan_result(
                document_id=document_id,
                payload={
                    "jobId": job_id,
                    "workerId": resolved_worker,
                    "fenceToken": claim.fence_token,
                    "inputHash": input_hash,
                    "verdict": outcome.verdict,
                    "detectedMime": outcome.detected_mime,
                    "serverSha256": outcome.server_sha256,
                    "sizeBytes": outcome.size_bytes,
                    "pageCount": outcome.page_count,
                    "reasonCodes": outcome.reason_codes,
                    "scannerVersion": outcome.scanner_version,
                    "retryable": outcome.retryable,
                },
                idempotency_key=f"scan:{job_id}:{claim.fence_token}",
                request_id=resolved_req,
                traceparent=active_trace,
            )
            return {
                "status": "RECORDED",
                "jobId": job_id,
                "documentId": document_id,
                "verdict": outcome.verdict,
                "recorded": recorded,
            }
        except StaleFenceError:
            return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
        except (
            CoreInternalError,
            httpx.HTTPError,
            OSError,
            RuntimeError,
            ValueError,
        ) as exc:
            if abort_event.is_set():
                return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
            try:
                core.fail_job(
                    job_id=job_id,
                    worker_id=resolved_worker,
                    fence_token=claim.fence_token,
                    error_code="SCAN_INFRA_ERROR",
                    error_message=str(exc)[:500] or "Scan infrastructure error",
                    retryable=True,
                    retry_after_seconds=15,
                    request_id=resolved_req,
                    traceparent=active_trace,
                )
            except StaleFenceError:
                return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
            return {"status": "FAILED_INFRA", "jobId": job_id}


@celery_app.task(
    name="pharmamatch.scan.document",
    queue="scan",
    autoretry_for=(),
    max_retries=0,
    acks_late=True,
    reject_on_worker_lost=True,
)
def scan_document_task(
    *,
    job_id: str,
    tenant_id: str = "",
    stage: str = "DOCUMENT_SCAN",
    queue: str = "scan",
    generation: int = 1,
    event_id: str = "",
    traceparent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    _ = (tenant_id, stage, queue, generation, event_id)
    core = CoreInternalClient()
    return execute_scan_job(
        core=core,
        job_id=job_id,
        request_id=request_id,
        traceparent=traceparent,
    )
