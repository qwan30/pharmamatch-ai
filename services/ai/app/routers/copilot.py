from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any, Literal, cast
from uuid import UUID

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.routers.tasks import (
    AI_AUDIENCE,
    IDEMPOTENCY_KEY_RE,
    extract_correlation,
    incoming_parent,
    problem_response,
)
from pharmamatch.clients.core_internal import DEFAULT_CORE_INTERNAL_URL
from pharmamatch.copilot.graph import TOOL_NAMES, run_turn
from pharmamatch.copilot.research_graph import (
    RESEARCH_TOOL_NAMES,
    ResearchArch,
    run_research_turn,
)
from pharmamatch.observability import observe
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.security.workload_auth import WorkloadAuthError, verify_workload_token

router = APIRouter()


class RunCopilotTurnInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turnId: UUID
    message: str = Field(min_length=1, max_length=4000)
    locale: Literal["vi", "en"]
    toolGrant: str = Field(min_length=1, max_length=1800)
    allowedTools: list[str] = Field(max_length=10)
    deadline: AwareDatetime


class AnalysisRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    warehouseId: str | None = None
    weekStartVn: str | None = None
    asOf: str | None = None
    budgetCapVnd: int = Field(default=500_000_000, ge=1, le=500_000_000)
    requestId: str | None = None


class RunResearchCopilotTurnInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turnId: UUID
    message: str = Field(min_length=1, max_length=4000)
    locale: Literal["vi", "en"]
    toolGrant: str = Field(min_length=1, max_length=1800)
    allowedTools: list[str] = Field(max_length=12)
    deadline: AwareDatetime
    architecture: ResearchArch
    maxModelTurns: int = Field(ge=1, le=5)
    analysisRequest: AnalysisRequestInput | None = None


@router.post("/internal/v1/copilot/turn")
async def run_copilot(payload: RunCopilotTurnInput, request: Request) -> JSONResponse:
    correlation, trace, headers = extract_correlation(request)

    def error(status: int, code: str, title: str) -> JSONResponse:
        return problem_response(
            status_code=status,
            code=code,
            title=title,
            request_id=correlation,
            headers=headers,
        )

    try:
        workload = verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="copilot.turn",
        )
    except WorkloadAuthError as exc:
        return error(exc.status_code, exc.code, exc.title)
    if workload.sub != "core":
        return error(403, "FORBIDDEN", "Core workload required")
    if not IDEMPOTENCY_KEY_RE.fullmatch(request.headers.get("idempotency-key", "")):
        return error(428, "IDEMPOTENCY_REQUIRED", "Idempotency key required")
    cfg = AIRuntimeConfig.from_env()
    if missing := cfg.missing_requirements("copilot"):
        return error(
            503,
            "UNAVAILABLE",
            f"Copilot runtime unavailable ({', '.join(missing[:3])})",
        )
    allowed = frozenset(payload.allowedTools)
    if not allowed <= TOOL_NAMES:
        return error(422, "VALIDATION_ERROR", "Unknown tool scope")
    budget = min(45.0, (payload.deadline - datetime.now(UTC)).total_seconds())
    if budget <= 0.0:
        return error(409, "TURN_EXPIRED", "Turn expired")

    base = os.getenv("CORE_INTERNAL_URL") or DEFAULT_CORE_INTERNAL_URL
    async with httpx.AsyncClient(
        base_url=base, timeout=8.0, trust_env=False, follow_redirects=False
    ) as client:

        async def call_tool(
            name: str, args: dict[str, object], index: int
        ) -> dict[str, Any] | None:
            try:
                with observe("tool", turn_trace) as tool_trace:
                    async with client.stream(
                        "POST",
                        "/internal/v1/copilot/tools/" + name,
                        json={"arguments": args},
                        headers={
                            "authorization": f"Bearer {payload.toolGrant}",
                            "traceparent": tool_trace,
                            "idempotency-key": f"{payload.turnId}:{index}",
                        },
                    ) as response:
                        if response.status_code != 200:
                            return None
                        data = bytearray()
                        async for chunk in response.aiter_bytes():
                            data.extend(chunk)
                            if len(data) > 72 * 1024:
                                return None
                parsed: object = json.loads(data)
            except (httpx.HTTPError, ValueError):
                return None
            if not isinstance(parsed, dict):
                return None
            envelope = cast(dict[str, object], parsed).get("data")
            if not isinstance(envelope, dict):
                return None
            result = cast(dict[str, object], envelope).get("data")
            return cast(dict[str, Any], result) if isinstance(result, dict) else None

        try:
            with observe("copilot", incoming_parent(request) or trace) as turn_trace:
                outcome, steps = await run_turn(
                    payload.message, allowed, call_tool, budget
                )
        except TimeoutError:
            return error(504, "TURN_TIMEOUT", "Copilot turn deadline reached")

    return JSONResponse(
        {
            "data": {"outcome": outcome, "steps": steps},
            "meta": {"request_id": correlation, "version": 1},
        },
        headers=headers,
    )


@router.post("/internal/v1/copilot/research/turn")
async def run_research_copilot(
    payload: RunResearchCopilotTurnInput, request: Request
) -> JSONResponse:
    correlation, trace, headers = extract_correlation(request)

    def error(status: int, code: str, title: str) -> JSONResponse:
        return problem_response(
            status_code=status,
            code=code,
            title=title,
            request_id=correlation,
            headers=headers,
        )

    if os.getenv("PM_RESEARCH_COPILOT_ENABLED", "false") != "true":
        return error(403, "RESEARCH_COPILOT_DISABLED", "Research copilot disabled")
    try:
        workload = verify_workload_token(
            authorization=request.headers.get("authorization"),
            secret=os.getenv("PM_WORKLOAD_KEY", ""),
            expected_audience=AI_AUDIENCE,
            required_scope="copilot.turn",
        )
    except WorkloadAuthError as exc:
        return error(exc.status_code, exc.code, exc.title)
    if workload.sub != "core":
        return error(403, "FORBIDDEN", "Core workload required")
    if not IDEMPOTENCY_KEY_RE.fullmatch(request.headers.get("idempotency-key", "")):
        return error(428, "IDEMPOTENCY_REQUIRED", "Idempotency key required")
    if os.getenv("MODEL_MODE", "stub") != "stub":
        return error(503, "UNAVAILABLE", "Local copilot runtime requires stub mode")
    allowed = frozenset(payload.allowedTools)
    if not allowed <= RESEARCH_TOOL_NAMES:
        return error(422, "VALIDATION_ERROR", "Unknown tool scope")
    budget = min(45.0, (payload.deadline - datetime.now(UTC)).total_seconds())
    if budget <= 0.0:
        return error(409, "TURN_EXPIRED", "Turn expired")

    base = os.getenv("CORE_INTERNAL_URL") or DEFAULT_CORE_INTERNAL_URL
    async with httpx.AsyncClient(
        base_url=base, timeout=8.0, trust_env=False, follow_redirects=False
    ) as client:

        async def call_tool(
            name: str, args: dict[str, object], index: int
        ) -> dict[str, Any] | None:
            try:
                with observe("tool", turn_trace) as tool_trace:
                    async with client.stream(
                        "POST",
                        "/internal/v1/copilot/tools/" + name,
                        json={"arguments": args},
                        headers={
                            "authorization": f"Bearer {payload.toolGrant}",
                            "traceparent": tool_trace,
                            "idempotency-key": f"{payload.turnId}:{index}",
                        },
                    ) as response:
                        if response.status_code != 200:
                            return None
                        data = bytearray()
                        async for chunk in response.aiter_bytes():
                            data.extend(chunk)
                            if len(data) > 192 * 1024:
                                return None
                parsed: object = json.loads(data)
            except (httpx.HTTPError, ValueError):
                return None
            if not isinstance(parsed, dict):
                return None
            envelope = cast(dict[str, object], parsed).get("data")
            if not isinstance(envelope, dict):
                return None
            result = cast(dict[str, object], envelope).get("data")
            return cast(dict[str, Any], result) if isinstance(result, dict) else None

        try:
            with observe("copilot", incoming_parent(request) or trace) as turn_trace:
                analysis_dict = (
                    payload.analysisRequest.model_dump()
                    if payload.analysisRequest is not None
                    else None
                )
                result = await run_research_turn(
                    message=payload.message,
                    locale=payload.locale,
                    architecture=payload.architecture,
                    max_model_turns=payload.maxModelTurns,
                    allowed_tools=allowed,
                    call_tool=call_tool,
                    deadline_s=budget,
                    analysis_request=analysis_dict,
                )
        except TimeoutError:
            return error(504, "TURN_TIMEOUT", "Copilot turn deadline reached")

    return JSONResponse(
        {
            "data": result,
            "meta": {"request_id": correlation, "version": 1},
        },
        headers=headers,
    )
