from __future__ import annotations

import os
import secrets
import socket
import threading
import uuid
from typing import Any, cast

import httpx

from pharmamatch.clients.core_internal import (
    CoreInternalClient,
    CoreInternalError,
    CoreInternalProtocol,
    StaleFenceError,
)
from pharmamatch.indexing.qdrant_indexer import QdrantRestClient
from pharmamatch.matching.engine import (
    build_dense_vector,
    match_document_rows,
    verified_match,
)
from pharmamatch.observability import observe
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.retrieval_client import RetrievalProviderError, embed_texts
from pharmamatch.workers.base import LeaseHeartbeater
from pharmamatch.workers.celery_app import celery_app


def _default_worker_id() -> str:
    configured = os.getenv("PM_WORKER_ID", "").strip()
    if configured:
        return configured[:160]
    return f"worker-match-{socket.gethostname()}-{os.getpid()}"[:160]


def _default_traceparent() -> str:
    return f"00-{secrets.token_hex(16)}-{secrets.token_hex(8)}-01"


def query_qdrant_ranks(
    *,
    tenant_id: str,
    rows: list[dict[str, Any]],
    simulate_outage: bool,
) -> tuple[dict[str, dict[str, int]], bool]:
    if simulate_outage:
        return {}, True
    if not os.getenv("QDRANT_URL"):
        return {}, False
    cfg = AIRuntimeConfig.from_env()
    qdrant = QdrantRestClient()
    row_queries: list[tuple[str, str]] = []
    for row in rows:
        query_text = " ".join(
            str(x) for x in (row.get("brand") or "", row.get("rawName") or "") if x
        )
        if query_text:
            row_queries.append((str(row["rowId"]), query_text))
    if not row_queries:
        return {}, False

    vectors: dict[str, list[float]] = {}
    try:
        if cfg.is_real:
            if cfg.missing_requirements("match"):
                return {}, True
            embedded = embed_texts(
                cfg=cfg, texts=[q for _, q in row_queries], batch_size=32
            )
            for (rid, _), vec in zip(row_queries, embedded, strict=True):
                vectors[rid] = vec
        else:
            for rid, query_text in row_queries:
                vectors[rid] = build_dense_vector(query_text)
        return qdrant.search_dense_for_tenant(
            tenant_id=tenant_id, vectors=vectors
        ), False
    except (RetrievalProviderError, httpx.HTTPError, OSError, ValueError):
        return {}, True


def execute_match_job(
    *,
    core: CoreInternalProtocol,
    job_id: str,
    worker_id: str | None = None,
    request_id: str | None = None,
    traceparent: str | None = None,
    lease_seconds: int | None = None,
    heartbeat_interval_seconds: float | None = None,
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
    index_gen = (
        str(claim.payload["indexGeneration"])
        if claim.payload.get("indexGeneration")
        else None
    )
    raw_rows = claim.payload.get("rows")
    rows: list[dict[str, Any]] = (
        cast(list[dict[str, Any]], raw_rows) if isinstance(raw_rows, list) else []
    )

    if not document_id or not tenant_id or not input_hash:
        try:
            core.fail_job(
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
                raise StaleFenceError("Lease lost before snapshot fetch")

            snapshot = core.get_catalog_index_snapshot(
                tenant_id=tenant_id,
                request_id=resolved_req,
                traceparent=active_trace,
            )
            if abort_event.is_set():
                raise StaleFenceError("Lease lost before matching")

            with observe("match", traceparent or active_trace) as match_trace:
                with observe("retrieve", match_trace):
                    items: list[dict[str, Any]] = snapshot.get("items") or []
                    pending = [
                        row for row in rows if verified_match(row, items) is None
                    ]
                    qdrant_ranks, qdrant_down = (
                        query_qdrant_ranks(
                            tenant_id=tenant_id,
                            rows=pending,
                            simulate_outage=simulate_outage,
                        )
                        if pending
                        else ({}, False)
                    )
                with observe("decision", match_trace):
                    report = match_document_rows(
                        document_id=document_id,
                        run_id=run_id,
                        tenant_id=tenant_id,
                        policy_version=policy_version,
                        calibrated_auto_enabled=calibrated_flag,
                        rows=rows,
                        snapshot=snapshot,
                        index_generation=index_gen,
                        simulate_qdrant_outage=qdrant_down,
                        qdrant_dense_ranks=qdrant_ranks,
                    )

            if abort_event.is_set():
                raise StaleFenceError("Lease lost before match commit")

            recorded = core.record_match_result(
                document_id=document_id,
                payload={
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
                    error_code="MATCH_INFRA_ERROR",
                    error_message=str(exc)[:500] or "Match infrastructure error",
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
