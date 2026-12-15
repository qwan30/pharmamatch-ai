from __future__ import annotations

import os
import secrets
import socket
import threading
import uuid
from typing import Any

import httpx
from celery.exceptions import SoftTimeLimitExceeded  # pyright: ignore[reportMissingTypeStubs]

from pharmamatch.clients.core_internal import (
    CoreInternalClient,
    CoreInternalError,
    CoreInternalProtocol,
    StaleFenceError,
)
from pharmamatch.indexing.qdrant_indexer import run_index_rebuild
from pharmamatch.workers.base import LeaseHeartbeater
from pharmamatch.workers.celery_app import celery_app


def _default_worker_id() -> str:
    configured = os.getenv("PM_WORKER_ID", "").strip()
    if configured:
        return configured[:160]
    return f"worker-index-{socket.gethostname()}-{os.getpid()}"[:160]


def _default_traceparent() -> str:
    return f"00-{secrets.token_hex(16)}-{secrets.token_hex(8)}-01"


def execute_index_rebuild_job(
    *,
    core: CoreInternalProtocol,
    job_id: str,
    worker_id: str | None = None,
    request_id: str | None = None,
    traceparent: str | None = None,
    lease_seconds: int | None = None,
    heartbeat_interval_seconds: float | None = None,
    qdrant_enabled: bool = True,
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

    try:
        claim = core.claim_job(
            job_id=job_id,
            worker_id=resolved_worker,
            queue="index",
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

    tenant_id = str(claim.tenant_id or claim.payload.get("tenantId") or "")
    generation_id = str(claim.entity_id or claim.payload.get("generationId") or "")
    active_trace = claim.traceparent or resolved_trace
    simulate_interrupt = bool(claim.payload.get("simulateInterrupt", False))
    simulate_mismatch = bool(claim.payload.get("simulateCountMismatch", False))

    if not tenant_id or not generation_id:
        try:
            core.fail_job(
                job_id=job_id,
                worker_id=resolved_worker,
                fence_token=claim.fence_token,
                error_code="INVALID_JOB_PAYLOAD",
                error_message="Missing tenantId or generationId on CATALOG_INDEX_REBUILD job",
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
                raise StaleFenceError("Lease lost before index rebuild")
            report = run_index_rebuild(
                core=core,
                tenant_id=tenant_id,
                job_id=job_id,
                generation_id=generation_id,
                worker_id=resolved_worker,
                fence_token=claim.fence_token,
                request_id=resolved_req,
                traceparent=active_trace,
                simulate_interrupt=simulate_interrupt,
                simulate_count_mismatch=simulate_mismatch,
                qdrant_enabled=qdrant_enabled,
                abort_event=abort_event,
            )
            return {"status": "RECORDED", "jobId": job_id, "report": report}
        except StaleFenceError:
            return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
        except (
            SoftTimeLimitExceeded,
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
                    error_code="INDEX_REBUILD_ERROR",
                    error_message=str(exc)[:500] or "Index rebuild error",
                    retryable=True,
                    retry_after_seconds=15,
                    request_id=resolved_req,
                    traceparent=active_trace,
                )
            except StaleFenceError:
                return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
            return {"status": "FAILED_INFRA", "jobId": job_id}


@celery_app.task(
    name="pharmamatch.index.rebuild",
    queue="index",
    autoretry_for=(),
    max_retries=0,
    soft_time_limit=540,
    time_limit=600,
    acks_late=True,
    reject_on_worker_lost=True,
)
def index_rebuild_task(
    *,
    job_id: str,
    tenant_id: str = "",
    stage: str = "CATALOG_INDEX_REBUILD",
    queue: str = "index",
    generation: int = 1,
    event_id: str = "",
    traceparent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    _ = (tenant_id, stage, queue, generation, event_id)
    core = CoreInternalClient()
    return execute_index_rebuild_job(
        core=core,
        job_id=job_id,
        request_id=request_id,
        traceparent=traceparent,
    )
