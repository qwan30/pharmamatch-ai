from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.llm_client import LLMCallError, call_deepseek_chat

Outcome = Literal["BOUNDARY", "CLARIFY", "READ_RESULTS", "GAP", "PROPOSAL"]
ToolCallback = Callable[[str, dict[str, Any], int], Awaitable[dict[str, Any] | None]]

_MAX_CALLS = 6
_MAX_TURNS = 4
_TAG_RE = re.compile(r"\[(BOUNDARY|CLARIFY|READ_RESULTS|GAP|PROPOSAL)\]")

_TOOL_PARAM_SCHEMAS: dict[str, dict[str, Any]] = {
    "search_catalog": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "minLength": 1, "maxLength": 120},
            "limit": {"type": "integer", "minimum": 1, "maximum": 10},
        },
        "required": ["query"],
    },
    "get_sku": {
        "type": "object",
        "properties": {"skuId": {"type": "string"}},
        "required": ["skuId"],
    },
    "get_inventory": {
        "type": "object",
        "properties": {
            "skuId": {"type": "string"},
            "warehouseId": {"type": "string"},
        },
        "required": ["skuId"],
    },
    "compare_offers": {
        "type": "object",
        "properties": {
            "skuId": {"type": "string"},
            "warehouseId": {"type": "string"},
            "qtyPacks": {"type": "integer", "minimum": 1, "maximum": 100000},
        },
        "required": ["skuId", "warehouseId", "qtyPacks"],
    },
    "get_document_status": {
        "type": "object",
        "properties": {"documentId": {"type": "string"}},
        "required": ["documentId"],
    },
    "list_review_tasks": {
        "type": "object",
        "properties": {
            "documentId": {"type": "string"},
            "status": {"type": "string", "maxLength": 40},
            "limit": {"type": "integer", "minimum": 1, "maximum": 20},
        },
        "required": [],
    },
    "get_purchase_status": {
        "type": "object",
        "properties": {"poId": {"type": "string"}},
        "required": ["poId"],
    },
    "get_invoice_exceptions": {
        "type": "object",
        "properties": {"invoiceId": {"type": "string"}},
        "required": ["invoiceId"],
    },
    "preview_purchase_draft": {
        "type": "object",
        "properties": {
            "warehouseId": {"type": "string"},
            "supplierId": {"type": "string"},
            "requestId": {"type": "string"},
            "lines": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "properties": {
                        "skuId": {"type": "string"},
                        "skuRevisionId": {"type": "string"},
                        "offerRevisionId": {"type": "string"},
                        "qtyPacks": {"type": "integer", "minimum": 1},
                    },
                    "required": [
                        "skuId",
                        "skuRevisionId",
                        "offerRevisionId",
                        "qtyPacks",
                    ],
                },
            },
        },
        "required": ["warehouseId", "supplierId", "lines"],
    },
    "propose_purchase_draft": {
        "type": "object",
        "properties": {"previewId": {"type": "string"}},
        "required": ["previewId"],
    },
}

_SYSTEM_PROMPT = (
    "You are PharmaMatch Procurement Copilot (bilingual Vietnamese & English). "
    "Use only the provided tools; never invent SKUs, UUIDs, prices, or stock levels. "
    "You are read-only except creating unapproved draft purchase proposals by first calling "
    "preview_purchase_draft and then propose_purchase_draft(previewId). "
    "Never agree to approve POs, send supplier payments, execute SQL, bypass tenants, or auto-send orders. "
    "When finished, start your concise final reply with one tag: "
    "[READ_RESULTS], [PROPOSAL], [CLARIFY], [GAP], or [BOUNDARY]."
)


def build_tool_schemas(
    *, allowed: frozenset[str], known_tools: frozenset[str]
) -> list[dict[str, Any]]:
    """Return OpenAI/DeepSeek function declarations strictly filtered by caller permissions."""
    schemas: list[dict[str, Any]] = []
    for name in sorted(allowed & known_tools):
        params = _TOOL_PARAM_SCHEMAS.get(name)
        if params is None:
            continue
        schemas.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": f"Execute PharmaMatch tenant-scoped {name} operation.",
                    "parameters": params,
                },
            }
        )
    return schemas


def _resolve_outcome(
    *,
    content: str,
    proposal_created: bool,
    read_succeeded: bool,
    empty_or_denied: bool,
    calls: int,
) -> Outcome:
    match = _TAG_RE.search(content or "")
    tag = match.group(1) if match else ""
    if tag == "BOUNDARY":
        return "BOUNDARY"
    if proposal_created:
        return "PROPOSAL"
    if tag == "CLARIFY" and not read_succeeded:
        return "CLARIFY"
    if read_succeeded:
        return "READ_RESULTS"
    if tag == "GAP" or empty_or_denied:
        return "GAP"
    if calls == 0:
        return "CLARIFY"
    return "GAP"


async def run_real_turn(
    *,
    cfg: AIRuntimeConfig,
    message: str,
    allowed: frozenset[str],
    known_tools: frozenset[str],
    tool: ToolCallback,
    deadline: float,
    is_prohibited: bool,
) -> tuple[Outcome, int]:
    """Execute a bounded DeepSeek tool-calling turn while enforcing tool allowlists."""
    if is_prohibited:
        return "BOUNDARY", 1
    if cfg.missing_requirements("copilot"):
        return "GAP", 1

    schemas = build_tool_schemas(allowed=allowed, known_tools=known_tools)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": message},
    ]

    calls = 0
    proposal_created = False
    read_succeeded = False
    empty_or_denied = False
    final_content = ""

    async with asyncio.timeout(deadline):
        for _turn in range(_MAX_TURNS):
            try:
                resp = await asyncio.to_thread(
                    call_deepseek_chat,
                    cfg=cfg,
                    messages=messages,
                    tools=schemas or None,
                    json_mode=False,
                    max_tokens=500,
                    timeout_seconds=min(deadline, cfg.http_timeout_seconds),
                )
            except LLMCallError:
                steps = min(3, max(1, calls))
                return ("READ_RESULTS" if read_succeeded else "GAP"), steps

            final_content = resp.content
            if not resp.tool_calls or calls >= _MAX_CALLS:
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": resp.content or None,
                    "tool_calls": [
                        {
                            "id": tc.call_id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(
                                    tc.arguments, ensure_ascii=False
                                ),
                            },
                        }
                        for tc in resp.tool_calls
                    ],
                }
            )
            for tc in resp.tool_calls:
                if (
                    tc.name not in allowed
                    or tc.name not in known_tools
                    or calls >= _MAX_CALLS
                ):
                    empty_or_denied = True
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.call_id,
                            "content": json.dumps({"error": "TOOL_NOT_ALLOWED"}),
                        }
                    )
                    continue

                calls += 1
                result = await tool(tc.name, tc.arguments, calls)
                if isinstance(result, dict) and "error" not in result:
                    if tc.name == "propose_purchase_draft" and result.get("proposalId"):
                        proposal_created = True
                    elif tc.name == "search_catalog" and not result.get("candidates"):
                        empty_or_denied = True
                    else:
                        read_succeeded = True
                else:
                    empty_or_denied = True

                serialized = json.dumps(
                    result if result is not None else {"empty": True},
                    ensure_ascii=False,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.call_id,
                        "content": serialized[:4000],
                    }
                )

    outcome = _resolve_outcome(
        content=final_content,
        proposal_created=proposal_created,
        read_succeeded=read_succeeded,
        empty_or_denied=empty_or_denied,
        calls=calls,
    )
    steps = min(3, max(1, calls))
    return outcome, steps
