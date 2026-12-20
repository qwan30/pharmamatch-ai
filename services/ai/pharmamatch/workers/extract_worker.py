from __future__ import annotations

import json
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
from pharmamatch.extraction.pipeline import run_extraction_pipeline
from pharmamatch.observability import observe
from pharmamatch.security.sandbox_scanner import HARD_MAX_FILE_BYTES
from pharmamatch.stage_timings import AttemptTimings, measure
from pharmamatch.workers.base import (
    LeaseHeartbeater,
    default_traceparent,
    default_worker_id,
    lease_settings,
)
from pharmamatch.workers.celery_app import celery_app


def execute_extract_job(
    *,
    core: CoreInternalProtocol,
    job_id: str,
    worker_id: str | None = None,
    request_id: str | None = None,
    traceparent: str | None = None,
    lease_seconds: int | None = None,
    heartbeat_interval_seconds: float | None = None,
) -> dict[str, Any]:
    resolved_worker = worker_id or default_worker_id("extract")
    resolved_req = request_id or str(uuid.uuid4())
    resolved_trace = traceparent or default_traceparent()
    resolved_lease, resolved_hb = lease_settings(
        lease_seconds, heartbeat_interval_seconds
    )

    try:
        claim = core.claim_job(
            job_id=job_id,
            worker_id=resolved_worker,
            queue="extract",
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
    filename = str(claim.payload.get("filename") or "document.bin")
    declared_mime = str(claim.payload.get("declaredMime") or "")
    simulate_fault_raw = claim.payload.get("simulateFault")
    simulate_fault = str(simulate_fault_raw) if simulate_fault_raw else None

    timings = AttemptTimings("OCR", "EXTRACTION")
    if not document_id or not input_hash or not tenant_id:
        try:
            core.fail_job(
                observations=timings.observations(),
                job_id=job_id,
                worker_id=resolved_worker,
                fence_token=claim.fence_token,
                error_code="INVALID_JOB_PAYLOAD",
                error_message="Missing documentId, tenantId, or inputHash on DOCUMENT_EXTRACT job",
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
                max_bytes=HARD_MAX_FILE_BYTES,
                request_id=resolved_req,
                traceparent=active_trace,
            )
            effective_filename = quarantine.filename or filename
            effective_mime = quarantine.declared_mime or declared_mime

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before extraction")

            with (
                timings.collect(),
                observe("extract", traceparent or active_trace) as extraction_trace,
                measure("EXTRACTION") as extraction,
            ):
                output = run_extraction_pipeline(
                    data=quarantine.content,
                    document_id=document_id,
                    run_id=run_id,
                    tenant_id=tenant_id,
                    job_id=job_id,
                    filename=effective_filename,
                    declared_mime=effective_mime,
                    request_id=resolved_req,
                    traceparent=extraction_trace,
                    core=core,
                    simulate_fault=simulate_fault,
                )

                extraction.degraded = (
                    output.extraction_status == "EXTRACTION_INCOMPLETE"
                    or output.fallback_used
                    or output.repair_attempts > 0
                    or timings.degraded("OCR")
                    or not output.rows
                )

            for page in output.pages:
                if abort_event.is_set():
                    raise StaleFenceError("Lease lost during page artifact upload")
                png = output.page_pngs.get(page.page_no)
                if not png:
                    continue
                uploaded = core.upload_document_artifact(
                    document_id=document_id,
                    artifact_name=f"page-{page.page_no}.png",
                    kind="PAGE_PNG",
                    content=png,
                    job_id=job_id,
                    fence_token=claim.fence_token,
                    worker_id=resolved_worker,
                    request_id=resolved_req,
                    traceparent=active_trace,
                )
                page.artifact_key = str(uploaded.get("objectKey") or "") or None
                page.checksum = str(uploaded.get("sha256") or "") or page.checksum

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before DocumentIR artifact upload")

            ir_bytes = json.dumps(
                output.to_ir_json(), ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            core.upload_document_artifact(
                document_id=document_id,
                artifact_name=f"document-ir-{run_id[:8]}.json",
                kind="DOCUMENT_IR",
                content=ir_bytes,
                job_id=job_id,
                fence_token=claim.fence_token,
                worker_id=resolved_worker,
                request_id=resolved_req,
                traceparent=active_trace,
            )

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before extraction commit")

            payload = output.to_internal_result_payload(
                job_id=job_id,
                worker_id=resolved_worker,
                fence_token=claim.fence_token,
                input_hash=input_hash,
            )
            payload["observations"] = timings.observations()
            recorded = core.record_extraction_result(
                document_id=document_id,
                payload=payload,
                idempotency_key=f"extract:{job_id}:{claim.fence_token}",
                request_id=resolved_req,
                traceparent=active_trace,
            )
            return {
                "status": "RECORDED",
                "jobId": job_id,
                "documentId": document_id,
                "runId": run_id,
                "extractionStatus": output.extraction_status,
                "rowCount": len(output.rows),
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
                    else "EXTRACTION_INFRA_ERROR",
                    error_message="Extraction infrastructure error",
                    retryable=True,
                    retry_after_seconds=15,
                    request_id=resolved_req,
                    traceparent=active_trace,
                )
            except StaleFenceError:
                return {"status": "ABORTED_STALE_FENCE", "jobId": job_id}
            return {"status": "FAILED_INFRA", "jobId": job_id}


@celery_app.task(
    name="pharmamatch.extract.document",
    queue="extract",
    autoretry_for=(),
    max_retries=0,
    acks_late=True,
    reject_on_worker_lost=True,
)
def extract_document_task(
    *,
    job_id: str,
    tenant_id: str = "",
    stage: str = "DOCUMENT_EXTRACT",
    queue: str = "extract",
    generation: int = 1,
    event_id: str = "",
    traceparent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    _ = (tenant_id, stage, queue, generation, event_id)
    core = CoreInternalClient()
    return execute_extract_job(
        core=core,
        job_id=job_id,
        request_id=request_id,
        traceparent=traceparent,
    )
