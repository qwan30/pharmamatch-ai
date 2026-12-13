from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from typing import Any

from pharmamatch.clients.core_internal import CoreInternalProtocol
from pharmamatch.contracts.document_ir import (
    DEFAULT_PROMPT_VERSION,
    DEFAULT_STUB_MODEL_VERSION,
    ExtractionIssueData,
)

PRIMARY_PROVIDER = "stub-primary"
FALLBACK_PROVIDER = "stub-fallback"
PRIMARY_MODEL = DEFAULT_STUB_MODEL_VERSION
FALLBACK_MODEL = "stub-doc-extractor-fallback-v1"
ESTIMATED_FALLBACK_TOKENS = 1200


@dataclass(frozen=True)
class GatewayResult:
    succeeded: bool
    model_version: str
    repair_attempts: int
    fallback_used: bool
    budget_exhausted: bool
    issues: list[ExtractionIssueData]
    warnings: list[str]


def _settle_usage(
    *,
    core: CoreInternalProtocol | None,
    tenant_id: str,
    document_id: str,
    job_id: str | None,
    run_id: str,
    call_id: str,
    attempt_no: int,
    provider: str,
    model: str,
    status: str,
    input_tokens: int,
    output_tokens: int,
    fallback_used: bool,
    repair_used: bool,
    error_code: str | None,
    request_id: str,
    traceparent: str,
) -> None:
    if core is None:
        return
    payload: dict[str, Any] = {
        "tenantId": tenant_id,
        "documentId": document_id,
        "jobId": job_id,
        "runId": run_id,
        "callId": call_id,
        "attemptNo": attempt_no,
        "stage": "DOCUMENT_EXTRACT",
        "provider": provider,
        "model": model,
        "promptVersion": DEFAULT_PROMPT_VERSION,
        "status": status,
        "inputTokens": input_tokens,
        "outputTokens": output_tokens,
        "cacheTokens": 0,
        "latencyMs": 18,
        "estimatedCostMicroUsd": (input_tokens + output_tokens) * 2,
        "fallbackUsed": fallback_used,
        "repairUsed": repair_used,
        "errorCode": error_code,
    }
    core.record_ai_usage(
        payload=payload,
        idempotency_key=f"usage:{call_id}:{attempt_no}"[:128],
        request_id=request_id,
        traceparent=traceparent,
    )


def run_bounded_fallback(
    *,
    core: CoreInternalProtocol | None,
    tenant_id: str,
    document_id: str,
    job_id: str | None,
    run_id: str,
    allowed_evidence_ids: set[str],
    request_id: str,
    traceparent: str,
    simulate_fault: str | None = None,
) -> GatewayResult:
    fault = (
        simulate_fault.strip().upper()
        if simulate_fault and os.getenv("MODEL_MODE", "stub") == "stub"
        else None
    )
    call_id = f"extract-{run_id[:8]}-{uuid.uuid4().hex[:8]}"
    estimated = ESTIMATED_FALLBACK_TOKENS
    if fault == "BUDGET_EXHAUSTED":
        estimated = 10_000_000

    if core is not None:
        reservation = core.reserve_ai_budget(
            tenant_id=tenant_id,
            job_id=job_id,
            call_id=call_id,
            provider=PRIMARY_PROVIDER,
            model=PRIMARY_MODEL,
            estimated_tokens=estimated,
            request_id=request_id,
            traceparent=traceparent,
        )
        if not reservation.allowed:
            return GatewayResult(
                succeeded=False,
                model_version=PRIMARY_MODEL,
                repair_attempts=0,
                fallback_used=False,
                budget_exhausted=True,
                issues=[
                    ExtractionIssueData(
                        code="AI_BUDGET_EXHAUSTED",
                        severity="BLOCKING",
                        scope="document",
                        message="Tenant daily AI token budget exhausted; routed to human review",
                    )
                ],
                warnings=["AI_BUDGET_EXHAUSTED"],
            )
    elif fault == "BUDGET_EXHAUSTED":
        return GatewayResult(
            succeeded=False,
            model_version=PRIMARY_MODEL,
            repair_attempts=0,
            fallback_used=False,
            budget_exhausted=True,
            issues=[
                ExtractionIssueData(
                    code="AI_BUDGET_EXHAUSTED",
                    severity="BLOCKING",
                    scope="document",
                    message="Tenant daily AI token budget exhausted; routed to human review",
                )
            ],
            warnings=["AI_BUDGET_EXHAUSTED"],
        )

    if fault == "PROVIDER_429":
        _settle_usage(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            call_id=call_id,
            attempt_no=1,
            provider=PRIMARY_PROVIDER,
            model=PRIMARY_MODEL,
            status="FAILED",
            input_tokens=400,
            output_tokens=0,
            fallback_used=False,
            repair_used=False,
            error_code="PROVIDER_429",
            request_id=request_id,
            traceparent=traceparent,
        )
        _settle_usage(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            call_id=call_id,
            attempt_no=2,
            provider=FALLBACK_PROVIDER,
            model=FALLBACK_MODEL,
            status="SUCCEEDED",
            input_tokens=400,
            output_tokens=220,
            fallback_used=True,
            repair_used=False,
            error_code=None,
            request_id=request_id,
            traceparent=traceparent,
        )
        return GatewayResult(
            succeeded=True,
            model_version=FALLBACK_MODEL,
            repair_attempts=0,
            fallback_used=True,
            budget_exhausted=False,
            issues=[],
            warnings=["PROVIDER_429_FALLBACK_USED"],
        )

    if fault in ("TIMEOUT", "PROVIDER_TIMEOUT", "PROVIDER_429_BOTH"):
        err_code = (
            "NETWORK_TIMEOUT"
            if fault in ("TIMEOUT", "PROVIDER_TIMEOUT")
            else "PROVIDER_429"
        )
        _settle_usage(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            call_id=call_id,
            attempt_no=1,
            provider=PRIMARY_PROVIDER,
            model=PRIMARY_MODEL,
            status="FAILED",
            input_tokens=400,
            output_tokens=0,
            fallback_used=False,
            repair_used=False,
            error_code=err_code,
            request_id=request_id,
            traceparent=traceparent,
        )
        _settle_usage(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            call_id=call_id,
            attempt_no=2,
            provider=FALLBACK_PROVIDER,
            model=FALLBACK_MODEL,
            status="FAILED",
            input_tokens=400,
            output_tokens=0,
            fallback_used=True,
            repair_used=False,
            error_code=err_code,
            request_id=request_id,
            traceparent=traceparent,
        )
        return GatewayResult(
            succeeded=False,
            model_version=FALLBACK_MODEL,
            repair_attempts=0,
            fallback_used=True,
            budget_exhausted=False,
            issues=[
                ExtractionIssueData(
                    code=err_code,
                    severity="BLOCKING",
                    scope="document",
                    message=f"Bounded primary+fallback provider attempts failed ({err_code})",
                )
            ],
            warnings=[err_code],
        )

    if fault == "SCHEMA_INVALID":
        _settle_usage(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            call_id=call_id,
            attempt_no=1,
            provider=PRIMARY_PROVIDER,
            model=PRIMARY_MODEL,
            status="FAILED",
            input_tokens=380,
            output_tokens=110,
            fallback_used=False,
            repair_used=False,
            error_code="MODEL_SCHEMA_INVALID",
            request_id=request_id,
            traceparent=traceparent,
        )
        _settle_usage(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            call_id=call_id,
            attempt_no=2,
            provider=PRIMARY_PROVIDER,
            model=PRIMARY_MODEL,
            status="SUCCEEDED",
            input_tokens=420,
            output_tokens=190,
            fallback_used=False,
            repair_used=True,
            error_code=None,
            request_id=request_id,
            traceparent=traceparent,
        )
        return GatewayResult(
            succeeded=True,
            model_version=PRIMARY_MODEL,
            repair_attempts=1,
            fallback_used=False,
            budget_exhausted=False,
            issues=[],
            warnings=["MODEL_SCHEMA_REPAIRED"],
        )

    if fault == "SCHEMA_INVALID_UNRECOVERABLE":
        for attempt_no, provider, model, fb, rep in (
            (1, PRIMARY_PROVIDER, PRIMARY_MODEL, False, False),
            (2, PRIMARY_PROVIDER, PRIMARY_MODEL, False, True),
            (3, FALLBACK_PROVIDER, FALLBACK_MODEL, True, False),
        ):
            _settle_usage(
                core=core,
                tenant_id=tenant_id,
                document_id=document_id,
                job_id=job_id,
                run_id=run_id,
                call_id=call_id,
                attempt_no=attempt_no,
                provider=provider,
                model=model,
                status="FAILED",
                input_tokens=380,
                output_tokens=90,
                fallback_used=fb,
                repair_used=rep,
                error_code="MODEL_SCHEMA_INVALID",
                request_id=request_id,
                traceparent=traceparent,
            )
        return GatewayResult(
            succeeded=False,
            model_version=FALLBACK_MODEL,
            repair_attempts=1,
            fallback_used=True,
            budget_exhausted=False,
            issues=[
                ExtractionIssueData(
                    code="MODEL_SCHEMA_INVALID",
                    severity="BLOCKING",
                    scope="document",
                    message="Bounded 1-repair + 1-fallback schema validation failed",
                )
            ],
            warnings=["MODEL_SCHEMA_INVALID"],
        )

    _ = allowed_evidence_ids
    _settle_usage(
        core=core,
        tenant_id=tenant_id,
        document_id=document_id,
        job_id=job_id,
        run_id=run_id,
        call_id=call_id,
        attempt_no=1,
        provider=PRIMARY_PROVIDER,
        model=PRIMARY_MODEL,
        status="SUCCEEDED",
        input_tokens=350,
        output_tokens=180,
        fallback_used=False,
        repair_used=False,
        error_code=None,
        request_id=request_id,
        traceparent=traceparent,
    )
    return GatewayResult(
        succeeded=True,
        model_version=PRIMARY_MODEL,
        repair_attempts=0,
        fallback_used=False,
        budget_exhausted=False,
        issues=[],
        warnings=[],
    )
