from __future__ import annotations

import os
import re
import secrets
import uuid
from typing import Any

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.schemas import (
    AiIndexRebuildRequest,
    ExtractRequest,
    JobDispatchAck,
    JobDispatchInput,
    MatchRequest,
    ScanReport,
    ScanRequest,
)
from pharmamatch.clients.core_internal import (
    CoreInternalClient,
    CoreInternalError,
    StaleFenceError,
)
from pharmamatch.extraction.pipeline import run_extraction_pipeline
from pharmamatch.indexing.qdrant_indexer import run_index_rebuild
from pharmamatch.matching.engine import match_document_rows
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.security.sandbox_scanner import (
    HARD_MAX_FILE_BYTES,
    SCANNER_VERSION,
    scan_bytes_isolated,
)
from pharmamatch.security.workload_auth import (
    WorkloadAuthError,
    verify_workload_token,
)
from pharmamatch.workers.celery_app import (
    STAGE_ALLOWED_QUEUES,
    STAGE_ROUTING,
    enqueue_task,
)

AI_AUDIENCE = "pm-ai"
REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
TRACEPARENT_RE = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")
IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

router = APIRouter()


def incoming_parent(request: Request) -> str | None:
    trace = request.headers.get("traceparent", "")
    parts = TRACEPARENT_RE.fullmatch(trace)
    return trace if parts and int(parts[1], 16) and int(parts[2], 16) else None


def extract_correlation(request: Request) -> tuple[str, str, dict[str, str]]:
    request_id = request.headers.get("x-request-id", "")
    if not REQUEST_ID_RE.fullmatch(request_id):
        request_id = str(uuid.uuid4())
    trace = incoming_parent(request)
    tid = trace.split("-")[1] if trace else secrets.token_hex(16)
    out_trace = f"00-{tid}-{secrets.token_hex(8)}-01"
    headers = {
        "X-Request-Id": request_id,
        "traceparent": out_trace,
        "Cache-Control": "no-store",
        "ETag": '"1"',
    }
    return request_id, out_trace, headers


def problem_response(
    *,
    status_code: int,
    code: str,
    title: str,
    request_id: str,
    headers: dict[str, str],
) -> JSONResponse:
    slug = code.lower().replace("_", "-")
    return JSONResponse(
        {
            "type": f"urn:pharmamatch:error:{slug}",
            "title": title,
            "status": status_code,
            "code": code,
            "request_id": request_id,
        },
        status_code=status_code,
        headers=headers,
        media_type="application/problem+json",
    )


def _require_idempotency_key(request: Request) -> str | None:
    key = request.headers.get("idempotency-key", "").strip()
    if not IDEMPOTENCY_KEY_RE.fullmatch(key):
        return None
    return key


def enqueue_celery_task(
    *,
    task_name: str,
    kwargs: dict[str, Any],
    queue: str,
    task_id: str,
    headers: dict[str, str],
) -> str:
    return enqueue_task(
        task_name=task_name,
        kwargs=kwargs,
        queue=queue,
        task_id=task_id,
        headers=headers,
    )


def build_core_client() -> Any:
    return CoreInternalClient()


@router.post("/ai/v1/jobs/dispatch")
def dispatch_job(payload: JobDispatchInput, request: Request) -> JSONResponse:
    request_id, _, headers = extract_correlation(request)
    try:
        verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="jobs.dispatch",
        )
    except WorkloadAuthError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.title,
            request_id=request_id,
            headers=headers,
        )

    if _require_idempotency_key(request) is None:
        return problem_response(
            status_code=400,
            code="BAD_REQUEST",
            title="Valid Idempotency-Key header is required",
            request_id=request_id,
            headers=headers,
        )

    if payload.stage not in STAGE_ROUTING:
        return problem_response(
            status_code=422,
            code="UNSUPPORTED_STAGE",
            title="No worker is registered for this stage",
            request_id=request_id,
            headers=headers,
        )
    _expected_queue, task_name = STAGE_ROUTING[payload.stage]
    allowed_queues = STAGE_ALLOWED_QUEUES[payload.stage]
    if payload.queue not in allowed_queues:
        return problem_response(
            status_code=422,
            code="INVALID_QUEUE",
            title="Queue does not match job stage",
            request_id=request_id,
            headers=headers,
        )

    job_id_str = str(payload.jobId)
    event_id_str = str(payload.eventId)
    tenant_id_str = str(payload.tenantId)
    task_id = f"{job_id_str}:g{payload.generation}:{event_id_str}"[:160]
    dispatch_parent = incoming_parent(request) or payload.traceparent

    try:
        enqueued_id = enqueue_celery_task(
            task_name=task_name,
            kwargs={
                "job_id": job_id_str,
                "tenant_id": tenant_id_str,
                "stage": payload.stage,
                "queue": payload.queue,
                "generation": payload.generation,
                "event_id": event_id_str,
                "traceparent": dispatch_parent,
                "request_id": request_id,
            },
            queue=payload.queue,
            task_id=task_id,
            headers={
                "traceparent": dispatch_parent,
                "origin_traceparent": payload.traceparent,
                "request_id": request_id,
            },
        )
    except (OSError, RuntimeError, ValueError):
        return problem_response(
            status_code=503,
            code="BROKER_UNAVAILABLE",
            title="Broker unavailable",
            request_id=request_id,
            headers=headers,
        )

    ack = JobDispatchAck(
        accepted=True,
        taskId=enqueued_id,
        jobId=job_id_str,
        queue=payload.queue,
    )
    return JSONResponse(
        {
            "data": ack.model_dump(),
            "meta": {"request_id": request_id, "version": 1},
        },
        status_code=202,
        headers=headers,
    )


@router.post("/ai/v1/scan")
def scan_document(payload: ScanRequest, request: Request) -> JSONResponse:
    request_id, out_trace, headers = extract_correlation(request)
    try:
        verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="documents.scan",
        )
    except WorkloadAuthError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.title,
            request_id=request_id,
            headers=headers,
        )

    if _require_idempotency_key(request) is None:
        return problem_response(
            status_code=400,
            code="BAD_REQUEST",
            title="Valid Idempotency-Key header is required",
            request_id=request_id,
            headers=headers,
        )

    document_id_str = str(payload.documentId)
    job_id_str = str(payload.jobId)
    core = build_core_client()
    try:
        quarantine = core.fetch_quarantine_content(
            document_id=document_id_str,
            job_id=job_id_str,
            fence_token=payload.fenceToken,
            worker_id=payload.workerId,
            max_bytes=payload.maxBytes,
            request_id=request_id,
            traceparent=out_trace,
        )
    except StaleFenceError:
        return problem_response(
            status_code=409,
            code="STALE_FENCE",
            title="Job lease expired or fence token is stale",
            request_id=request_id,
            headers=headers,
        )
    except CoreInternalError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.message[:160],
            request_id=request_id,
            headers=headers,
        )
    except (httpx.HTTPError, OSError, RuntimeError, ValueError):
        return problem_response(
            status_code=503,
            code="CORE_UNAVAILABLE",
            title="Core quarantine stream unavailable",
            request_id=request_id,
            headers=headers,
        )

    if quarantine.exceeded_max_bytes:
        report = ScanReport(
            documentId=document_id_str,
            verdict="REJECTED",
            detectedMime="application/octet-stream",
            serverSha256=quarantine.sha256,
            sizeBytes=payload.maxBytes + 1,
            pageCount=None,
            reasonCodes=["LIMIT_EXCEEDED", "FILE_TOO_LARGE"],
            scannerVersion=SCANNER_VERSION,
            retryable=False,
        )
    else:
        outcome = scan_bytes_isolated(
            data=quarantine.content,
            filename=quarantine.filename or payload.filename,
            declared_mime=quarantine.declared_mime or payload.declaredMime,
            max_bytes=payload.maxBytes,
        )
        verdict = outcome.verdict
        if verdict not in ("CLEAN", "REJECTED", "FAILED"):
            verdict = "FAILED"
        report = ScanReport(
            documentId=document_id_str,
            verdict=verdict,  # type: ignore[arg-type]
            detectedMime=outcome.detected_mime,
            serverSha256=outcome.server_sha256,
            sizeBytes=outcome.size_bytes,
            pageCount=outcome.page_count,
            reasonCodes=outcome.reason_codes,
            scannerVersion=outcome.scanner_version,
            retryable=outcome.retryable,
        )

    return JSONResponse(
        {
            "data": report.model_dump(),
            "meta": {"request_id": request_id, "version": 1},
        },
        status_code=200,
        headers=headers,
    )


@router.post("/ai/v1/extract")
def extract_document(payload: ExtractRequest, request: Request) -> JSONResponse:
    request_id, out_trace, headers = extract_correlation(request)
    try:
        verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="documents.extract",
        )
    except WorkloadAuthError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.title,
            request_id=request_id,
            headers=headers,
        )

    if _require_idempotency_key(request) is None:
        return problem_response(
            status_code=400,
            code="BAD_REQUEST",
            title="Valid Idempotency-Key header is required",
            request_id=request_id,
            headers=headers,
        )

    cfg = AIRuntimeConfig.from_env()
    if missing := cfg.missing_requirements("extract"):
        return problem_response(
            status_code=503,
            code="UNAVAILABLE",
            title=f"Extraction runtime unavailable ({', '.join(missing[:3])})",
            request_id=request_id,
            headers=headers,
        )
    document_id_str = str(payload.documentId)
    job_id_str = str(payload.jobId)
    run_id_str = str(payload.runId)
    tenant_id_str = str(payload.tenantId)
    core = build_core_client()
    try:
        quarantine = core.fetch_quarantine_content(
            document_id=document_id_str,
            job_id=job_id_str,
            fence_token=payload.fenceToken,
            worker_id=payload.workerId,
            max_bytes=HARD_MAX_FILE_BYTES,
            request_id=request_id,
            traceparent=out_trace,
        )
    except StaleFenceError:
        return problem_response(
            status_code=409,
            code="STALE_FENCE",
            title="Job lease expired or fence token is stale",
            request_id=request_id,
            headers=headers,
        )
    except CoreInternalError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.message[:160],
            request_id=request_id,
            headers=headers,
        )
    except (httpx.HTTPError, OSError, RuntimeError, ValueError):
        return problem_response(
            status_code=503,
            code="CORE_UNAVAILABLE",
            title="Core quarantine stream unavailable",
            request_id=request_id,
            headers=headers,
        )

    output = run_extraction_pipeline(
        data=quarantine.content,
        document_id=document_id_str,
        run_id=run_id_str,
        tenant_id=tenant_id_str,
        job_id=job_id_str,
        filename=quarantine.filename or payload.filename,
        declared_mime=quarantine.declared_mime or payload.declaredMime,
        request_id=request_id,
        traceparent=out_trace,
        core=core,
        simulate_fault=payload.simulateFault,
    )
    return JSONResponse(
        {
            "data": output.to_extract_report_dict(),
            "meta": {"request_id": request_id, "version": 1},
        },
        status_code=200,
        headers=headers,
    )


@router.post("/ai/v1/match")
def match_rows_endpoint(payload: MatchRequest, request: Request) -> JSONResponse:
    request_id, out_trace, headers = extract_correlation(request)
    try:
        verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="documents.match",
        )
    except WorkloadAuthError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.title,
            request_id=request_id,
            headers=headers,
        )

    if _require_idempotency_key(request) is None:
        return problem_response(
            status_code=400,
            code="BAD_REQUEST",
            title="Valid Idempotency-Key header is required",
            request_id=request_id,
            headers=headers,
        )

    cfg = AIRuntimeConfig.from_env()
    if missing := cfg.missing_requirements("match"):
        return problem_response(
            status_code=503,
            code="UNAVAILABLE",
            title=f"Matching runtime unavailable ({', '.join(missing[:3])})",
            request_id=request_id,
            headers=headers,
        )

    core = build_core_client()
    try:
        snapshot = core.get_catalog_index_snapshot(
            tenant_id=str(payload.tenantId),
            request_id=request_id,
            traceparent=out_trace,
        )
    except StaleFenceError:
        return problem_response(
            status_code=409,
            code="STALE_FENCE",
            title="Job lease expired or fence token is stale",
            request_id=request_id,
            headers=headers,
        )
    except CoreInternalError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.message[:160],
            request_id=request_id,
            headers=headers,
        )
    except (httpx.HTTPError, OSError, RuntimeError, ValueError):
        return problem_response(
            status_code=503,
            code="CORE_UNAVAILABLE",
            title="Catalog snapshot unavailable",
            request_id=request_id,
            headers=headers,
        )

    report = match_document_rows(
        document_id=str(payload.documentId),
        run_id=str(payload.runId),
        tenant_id=str(payload.tenantId),
        policy_version=payload.policyVersion,
        calibrated_auto_enabled=payload.calibratedAutoEnabled,
        rows=[],
        snapshot=snapshot,
        simulate_qdrant_outage=payload.simulateQdrantOutage,
    )
    return JSONResponse(
        {
            "data": report,
            "meta": {"request_id": request_id, "version": 1},
        },
        status_code=200,
        headers=headers,
    )


@router.post("/ai/v1/index/rebuild")
def rebuild_index_endpoint(
    payload: AiIndexRebuildRequest, request: Request
) -> JSONResponse:
    request_id, out_trace, headers = extract_correlation(request)
    try:
        verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="catalog.index",
        )
    except WorkloadAuthError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.title,
            request_id=request_id,
            headers=headers,
        )

    if _require_idempotency_key(request) is None:
        return problem_response(
            status_code=400,
            code="BAD_REQUEST",
            title="Valid Idempotency-Key header is required",
            request_id=request_id,
            headers=headers,
        )

    cfg = AIRuntimeConfig.from_env()
    if missing := cfg.missing_requirements("match"):
        return problem_response(
            status_code=503,
            code="UNAVAILABLE",
            title=f"Index runtime unavailable ({', '.join(missing[:3])})",
            request_id=request_id,
            headers=headers,
        )

    core = build_core_client()
    try:
        report = run_index_rebuild(
            core=core,
            tenant_id=str(payload.tenantId),
            job_id=str(payload.jobId),
            generation_id=str(payload.generationId),
            worker_id=payload.workerId,
            fence_token=payload.fenceToken,
            request_id=request_id,
            traceparent=out_trace,
            simulate_interrupt=payload.simulateInterrupt,
            simulate_count_mismatch=payload.simulateCountMismatch,
            qdrant_enabled=bool(os.getenv("QDRANT_URL")),
        )
    except StaleFenceError:
        return problem_response(
            status_code=409,
            code="STALE_FENCE",
            title="Job lease expired or fence token is stale",
            request_id=request_id,
            headers=headers,
        )
    except CoreInternalError as exc:
        return problem_response(
            status_code=exc.status_code,
            code=exc.code,
            title=exc.message[:160],
            request_id=request_id,
            headers=headers,
        )
    except (httpx.HTTPError, OSError, RuntimeError, ValueError):
        return problem_response(
            status_code=503,
            code="INDEX_UNAVAILABLE",
            title="Index rebuild infrastructure unavailable",
            request_id=request_id,
            headers=headers,
        )

    return JSONResponse(
        {
            "data": report,
            "meta": {"request_id": request_id, "version": 1},
        },
        status_code=200,
        headers=headers,
    )
