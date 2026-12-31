from __future__ import annotations

import threading
import uuid
from typing import Any, cast

import httpx
from celery.exceptions import SoftTimeLimitExceeded  # pyright: ignore[reportMissingTypeStubs]

from pharmamatch.clients.core_internal import (
    CoreInternalClient,
    CoreInternalError,
    MatchCoreProtocol,
    StaleFenceError,
)
from pharmamatch.matching.engine import match_document_rows
from pharmamatch.matching.retrieval import MatchLookup, retrieve_match_rows
from pharmamatch.observability import observe
from pharmamatch.stage_timings import AttemptTimings, measure
from pharmamatch.workers.base import (
    LeaseHeartbeater,
    default_traceparent,
    default_worker_id,
    lease_settings,
)
from pharmamatch.workers.celery_app import celery_app


def execute_match_job(
    *,
    core: MatchCoreProtocol,
    job_id: str,
    worker_id: str | None = None,
    request_id: str | None = None,
    traceparent: str | None = None,
    lease_seconds: int | None = None,
    heartbeat_interval_seconds: float | None = None,
) -> dict[str, Any]:
    resolved_worker = worker_id or default_worker_id("match")
    resolved_req = request_id or str(uuid.uuid4())
    resolved_trace = traceparent or default_traceparent()
    resolved_lease, resolved_hb = lease_settings(
        lease_seconds, heartbeat_interval_seconds
    )

    try:
        claim = core.claim_job(
            job_id=job_id,
            worker_id=resolved_worker,
            queue="match",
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
    tenant_id = str(claim.tenant_id or claim.payload.get("tenantId") or "")
    run_id = str(claim.run_id or claim.payload.get("runId") or uuid.uuid4())
    input_hash = str(claim.input_hash or "")
    active_trace = claim.traceparent or resolved_trace
    policy_version = str(claim.payload.get("policyVersion") or "policy-v1")
    calibrated_flag = bool(claim.payload.get("calibratedAutoEnabled", False))
    simulate_outage = bool(claim.payload.get("simulateQdrantOutage", False))
    raw_rows = claim.payload.get("rows")
    rows: list[dict[str, Any]] = (
        cast(list[dict[str, Any]], raw_rows) if isinstance(raw_rows, list) else []
    )

    timings = AttemptTimings("EMBEDDING", "RETRIEVAL", "RERANKING", "MATCHING")
    if not document_id or not tenant_id or not input_hash:
        try:
            core.fail_job(
                observations=timings.observations(),
                job_id=job_id,
                worker_id=resolved_worker,
                fence_token=claim.fence_token,
                error_code="INVALID_JOB_PAYLOAD",
                error_message="Missing documentId, tenantId, or inputHash on MATCH_ROWS job",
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
                raise StaleFenceError("Lease lost before match retrieval")

            with (
                timings.collect(),
                observe("match", traceparent or active_trace) as match_trace,
            ):
                with observe("retrieve", match_trace):
                    retrieved, degraded, index_generation = retrieve_match_rows(
                        MatchLookup(
                            core,
                            job_id,
                            resolved_worker,
                            claim.fence_token,
                            resolved_req,
                            active_trace,
                        ),
                        tenant_id=tenant_id,
                        rows=rows,
                        simulate_outage=simulate_outage,
                    )
                with observe("decision", match_trace), measure("MATCHING") as matching:
                    report = match_document_rows(
                        document_id=document_id,
                        run_id=run_id,
                        tenant_id=tenant_id,
                        policy_version=policy_version,
                        calibrated_auto_enabled=calibrated_flag,
                        rows=rows,
                        snapshot={},
                        index_generation=index_generation,
                        simulate_qdrant_outage=degraded,
                        retrieved_rows=retrieved,
                    )
                    matching.degraded = report["retrievalDegraded"] or timings.degraded(
                        "RERANKING"
                    )

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before match commit")

            recorded = core.record_match_result(
                document_id=document_id,
                payload={
                    "observations": timings.observations(),
                    "jobId": job_id,
                    "runId": run_id,
                    "workerId": resolved_worker,
                    "fenceToken": claim.fence_token,
                    "inputHash": input_hash,
                    "policyVersion": report["policyVersion"],
                    "indexGeneration": report["indexGeneration"],
                    "retrievalDegraded": report["retrievalDegraded"],
                    "modelVersion": report["modelVersion"],
                    "rows": report["rows"],
                },
                idempotency_key=f"match:{job_id}:{claim.fence_token}",
                request_id=resolved_req,
                traceparent=active_trace,
            )
            return {
                "status": "RECORDED",
                "jobId": job_id,
                "documentId": document_id,
                "recorded": recorded,
            }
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
                    observations=timings.observations(),
                    job_id=job_id,
                    worker_id=resolved_worker,
                    fence_token=claim.fence_token,
                    error_code="TIMEOUT"
                    if isinstance(
                        exc,
                        (SoftTimeLimitExceeded, httpx.TimeoutException, TimeoutError),
                    )
                    else "MATCH_INFRA_ERROR",
                    error_message="Match infrastructure error",
                    retryable=True,
                    retry_after_seconds=15,
                    request_id=resolved_req,
                    traceparent=active_trace,
                )
            except StaleFenceError:
                return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
            return {"status": "FAILED_INFRA", "jobId": job_id}


@celery_app.task(
    name="pharmamatch.match.document",
    queue="match",
    autoretry_for=(),
    max_retries=0,
    soft_time_limit=150,
    time_limit=180,
    acks_late=True,
    reject_on_worker_lost=True,
)
def match_document_task(
    *,
    job_id: str,
    tenant_id: str = "",
    stage: str = "MATCH_ROWS",
    queue: str = "match",
    generation: int = 1,
    event_id: str = "",
    traceparent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    _ = (tenant_id, stage, queue, generation, event_id)
    core = CoreInternalClient()
    return execute_match_job(
        core=core,
        job_id=job_id,
        request_id=request_id,
        traceparent=traceparent,
    )
