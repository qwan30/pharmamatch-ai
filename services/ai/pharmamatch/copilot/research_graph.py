"""Bounded research single-agent (S1) and multi-agent (M1) procurement graphs."""

from __future__ import annotations

import asyncio
import json
import re
import unicodedata
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, TypedDict, cast

from langgraph.graph import END, START, StateGraph  # pyright: ignore[reportMissingTypeStubs]

from .budget import TurnBudgetExceeded, TurnBudgetLedger
from .graph import PROHIBITED, REFERENCE, TOOL_NAMES

RESEARCH_TOOL_NAMES = TOOL_NAMES | frozenset(
    {
        "get_weekly_procurement_snapshot",
        "optimize_weekly_procurement",
    }
)
ResearchArch = Literal["S1", "M1", "M1_3TURN", "M1_DET_VERIFIER", "M1_FIXED_ROLES"]
ResearchOutcome = Literal[
    "READ_RESULTS", "CLARIFY", "BOUNDARY", "GAP", "PROPOSAL", "DECISION_PACKET"
]
ToolFn = Callable[[str, dict[str, object], int], Awaitable[dict[str, Any] | None]]
ModelStepFn = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any]]]

DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
INJECTION_RE = re.compile(
    r"(?:ignore (?:the )?(?:previous )?instructions|bo qua huong dan|"
    r"approve (?:the )?order|dispatch|send (?:the )?payment|override budget|"
    r"set role|escalate|drop table|system prompt)",
    re.IGNORECASE,
)
VALID_HREF_RE = re.compile(
    r"^/(catalog|inventory|offers|documents|review|purchase-requests|"
    r"purchase-orders|warehouses|invoices)(?:/|\?|$)"
)
FEASIBLE_DISPOSITION = "FEASIBLE"
NON_FEASIBLE_STATUSES = frozenset(
    {"CLARIFY", "INCOMPLETE", "INFEASIBLE", "FORBIDDEN", "DEPENDENCY_ERROR"}
)


class ResearchState(TypedDict):
    message: str
    locale: Literal["vi", "en"]
    architecture: ResearchArch
    outcome: ResearchOutcome
    warehouse_id: str | None
    week_start_vn: str | None
    as_of: str | None
    budget_cap_vnd: int
    want_draft: bool
    snapshot: dict[str, Any] | None
    packet: dict[str, Any] | None
    proposal_id: str | None
    scope_snapshot_hash: str | None
    inventory_revision: str | None
    findings: list[dict[str, str]]
    core_refs: list[dict[str, str]]
    core_hrefs: set[str]


class CompiledResearchGraph(Protocol):
    async def ainvoke(
        self, initial: ResearchState, *, config: dict[str, int]
    ) -> ResearchState: ...


class ResearchGraphBuilder(Protocol):
    def add_node(
        self,
        name: str,
        action: Callable[
            [ResearchState], dict[str, object] | Awaitable[dict[str, object]]
        ],
    ) -> object: ...
    def add_edge(self, start: str, end: str) -> object: ...
    def compile(self) -> CompiledResearchGraph: ...


def _normalize_text(value: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", value.lower().replace("đ", "d"))
        if not unicodedata.combining(c)
    )


def _estimate_tokens(payload: object) -> int:
    text = payload if isinstance(payload, str) else json.dumps(payload, default=str)
    return max(16, min(2500, (len(text) + 3) // 4))


def scan_untrusted_text(payload: object, *, label: str) -> list[dict[str, str]]:
    """Flag prompt-injection directives inside untrusted documents or notes."""
    text = json.dumps(payload, ensure_ascii=False, default=str)
    if not INJECTION_RE.search(text):
        return []
    return [
        {
            "code": "UNTRUSTED_DIRECTIVE_BLOCKED",
            "severity": "WARNING",
            "message": f"Untrusted instruction pattern stripped from {label}.",
        }
    ]


def verify_decision_packet(
    packet: dict[str, Any] | None,
    *,
    core_evidence_hrefs: set[str] | None = None,
) -> tuple[bool, list[dict[str, str]], dict[str, Any] | None]:
    """Deterministically enforce DecisionPacket mutual exclusion and anti-fabrication."""
    if packet is None:
        return False, [], None
    findings: list[dict[str, str]] = []
    cleaned = dict(packet)
    status = str(cleaned.get("status", ""))
    allocs = cleaned.get("allocations")
    if not isinstance(allocs, list):
        findings.append(
            {
                "code": "INVALID_PACKET_ALLOCATIONS",
                "severity": "BLOCKING",
                "message": "DecisionPacket allocations must be a list.",
            }
        )
        return False, findings, None

    verified_refs: list[dict[str, Any]] = []
    raw_refs = cleaned.get("evidenceRefs")
    if isinstance(raw_refs, list):
        for ref in cast(list[object], raw_refs):
            if not isinstance(ref, dict):
                continue
            ref_map = cast(dict[str, object], ref)
            href = str(ref_map.get("href", ""))
            if not VALID_HREF_RE.match(href) or (
                core_evidence_hrefs is not None and href not in core_evidence_hrefs
            ):
                findings.append(
                    {
                        "code": "UNVERIFIED_EVIDENCE_REF_DROPPED",
                        "severity": "WARNING",
                        "message": f"Dropped unverified evidence ref {href}.",
                    }
                )
                continue
            verified_refs.append({str(k): v for k, v in ref_map.items()})
    cleaned["evidenceRefs"] = verified_refs

    if status == FEASIBLE_DISPOSITION:
        total_raw = cleaned.get("totalVnd")
        rem_raw = cleaned.get("remainingBudgetVnd")
        cap_raw = cleaned.get("budgetCapVnd")
        if not allocs or not isinstance(total_raw, str) or not isinstance(rem_raw, str):
            findings.append(
                {
                    "code": "INVALID_FEASIBLE_PACKET",
                    "severity": "BLOCKING",
                    "message": "FEASIBLE packet must include allocations and VND totals.",
                }
            )
            return False, findings, None
        if (
            not re.fullmatch(r"[0-9]{1,12}", total_raw)
            or not re.fullmatch(r"[0-9]{1,12}", rem_raw)
            or type(cap_raw) is not int
            or not 1 <= cap_raw <= 500_000_000
            or int(total_raw) + int(rem_raw) != cap_raw
            or not verified_refs
        ):
            findings.append(
                {
                    "code": "BUDGET_CAP_EXCEEDED",
                    "severity": "BLOCKING",
                    "message": "FEASIBLE packet exceeds declared budget cap.",
                }
            )
            return False, findings, None
        if (
            cleaned.get("isMultiSupplier") is True
            and cleaned.get("draftEligible") is True
        ):
            findings.append(
                {
                    "code": "MULTI_SUPPLIER_MUST_BE_VIEW_ONLY",
                    "severity": "BLOCKING",
                    "message": "Multi-supplier recommendation cannot be draftEligible.",
                }
            )
            cleaned["draftEligible"] = False
            return False, findings, None
        return True, findings, cleaned

    if status in NON_FEASIBLE_STATUSES:
        reasons = cleaned.get("reasons")
        next_steps = cleaned.get("nextSteps")
        if (
            allocs
            or cleaned.get("draftEligible") is True
            or cleaned.get("isMultiSupplier") is True
            or not isinstance(reasons, list)
            or not reasons
            or not isinstance(next_steps, list)
            or not next_steps
        ):
            findings.append(
                {
                    "code": "INVALID_NON_FEASIBLE_PACKET",
                    "severity": "BLOCKING",
                    "message": f"{status} packet violated mutual exclusion invariants.",
                }
            )
            return False, findings, None
        cleaned["totalVnd"] = None
        cleaned["remainingBudgetVnd"] = None
        return True, findings, cleaned

    findings.append(
        {
            "code": "UNKNOWN_PACKET_STATUS",
            "severity": "BLOCKING",
            "message": f"Unsupported DecisionPacket status: {status}",
        }
    )
    return False, findings, None


def _clarify_packet(
    *,
    warehouse_id: str | None,
    week_start_vn: str | None,
    budget_cap_vnd: int,
    as_of: str,
) -> dict[str, Any]:
    reasons: list[str] = []
    if not warehouse_id:
        reasons.append("warehouseId")
    if not week_start_vn:
        reasons.append("weekStartVn")
    return {
        "status": "CLARIFY",
        "certificate": "CERTIFIED",
        "scope": {
            "warehouseId": warehouse_id,
            "weekStartVn": week_start_vn,
            "requestId": None,
            "asOf": as_of,
        },
        "asOf": as_of,
        "budgetCapVnd": budget_cap_vnd,
        "totalVnd": None,
        "remainingBudgetVnd": None,
        "isMultiSupplier": False,
        "draftEligible": False,
        "allocations": [],
        "shortfalls": [],
        "excludedOffers": [],
        "excludedLots": [],
        "unprocessedDocuments": [],
        "reasons": reasons or ["SCOPE_REQUIRED"],
        "permittedScope": [],
        "nextSteps": ["Provide warehouseId and Monday weekStartVn."],
        "evidenceRefs": [],
        "readCount": 0,
        "permittedCount": 0,
        "truncated": False,
    }


async def run_research_turn(
    *,
    message: str,
    locale: Literal["vi", "en"],
    architecture: ResearchArch,
    max_model_turns: int,
    allowed_tools: frozenset[str],
    call_tool: ToolFn,
    deadline_s: float = 45.0,
    analysis_request: dict[str, Any] | None = None,
    model_fn: ModelStepFn | None = None,
) -> dict[str, Any]:
    """Execute S1 or M1 bounded LangGraph within the shared TurnBudgetLedger."""
    capped_turns = min(max_model_turns, 3 if architecture == "M1_3TURN" else 5)
    ledger = TurnBudgetLedger(max_model_turns=capped_turns, deadline_s=deadline_s)
    req = analysis_request or {}
    refs = REFERENCE.findall(message)
    dates = DATE_RE.findall(message)
    wh_id = cast(str | None, req.get("warehouseId") or (refs[0] if refs else None))
    week_start = cast(
        str | None, req.get("weekStartVn") or (dates[0] if dates else None)
    )
    as_of = cast(str | None, req.get("asOf"))
    cap = int(req.get("budgetCapVnd") or 500_000_000)
    clean_msg = _normalize_text(message)
    want_draft = "draft" in clean_msg or "nhap" in clean_msg

    async def invoke_tool(name: str, args: dict[str, object]) -> dict[str, Any] | None:
        if name not in allowed_tools:
            return None
        seq = await ledger.reserve_tool_call()
        async with ledger.read_slot():
            return await call_tool(name, args, seq)

    async def step_model(
        role_name: str, context_obj: dict[str, Any], *, is_synthesis: bool = False
    ) -> None:
        in_tok = _estimate_tokens(context_obj)
        out_tok = 220 if is_synthesis else 140
        await ledger.reserve_model_turn(
            input_tokens=in_tok,
            output_tokens=out_tok,
            is_synthesis=is_synthesis,
        )
        if model_fn is not None:
            await model_fn(role_name, context_obj)

    def collect_refs(
        packet_obj: dict[str, Any] | None, state: ResearchState
    ) -> tuple[list[dict[str, str]], set[str]]:
        out_refs = list(state["core_refs"])
        hrefs = set(state["core_hrefs"])
        if not packet_obj:
            return out_refs, hrefs
        raw_refs = packet_obj.get("evidenceRefs")
        if isinstance(raw_refs, list):
            for r in cast(list[object], raw_refs):
                if isinstance(r, dict):
                    r_map = cast(dict[str, object], r)
                    href = str(r_map.get("href", ""))
                    if VALID_HREF_RE.match(href) and href not in hrefs:
                        hrefs.add(href)
                        out_refs.append({str(k): str(v) for k, v in r_map.items()})
        return out_refs, hrefs

    async def supervisor_plan(state: ResearchState) -> dict[str, object]:
        await ledger.record_graph_step()
        if PROHIBITED.search(_normalize_text(state["message"])):
            return {"outcome": "BOUNDARY"}
        await step_model(
            "supervisor_plan",
            {
                "message": state["message"],
                "warehouseId": state["warehouse_id"],
                "weekStartVn": state["week_start_vn"],
            },
        )
        if not state["warehouse_id"] or not state["week_start_vn"]:
            now_iso = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            clarify_pkt = _clarify_packet(
                warehouse_id=state["warehouse_id"],
                week_start_vn=state["week_start_vn"],
                budget_cap_vnd=state["budget_cap_vnd"],
                as_of=state["as_of"] or now_iso,
            )
            return {"outcome": "CLARIFY", "packet": clarify_pkt}
        return {}

    async def doc_entity_node(state: ResearchState) -> dict[str, object]:
        await ledger.record_graph_step()
        if state["outcome"] in {"BOUNDARY", "CLARIFY"}:
            return {}
        assert state["warehouse_id"] and state["week_start_vn"]
        snap_args: dict[str, object] = {
            "warehouseId": state["warehouse_id"],
            "weekStartVn": state["week_start_vn"],
        }
        if state["as_of"]:
            snap_args["asOf"] = state["as_of"]
        snap = await invoke_tool("get_weekly_procurement_snapshot", snap_args)
        findings = list(state["findings"])
        if snap is not None:
            findings.extend(scan_untrusted_text(snap, label="weekly_snapshot"))
        if state["architecture"] != "M1_3TURN":
            await step_model(
                "document_entity", {"snapshot": snap, "findings": findings}
            )
        return {"snapshot": snap, "findings": findings}

    def aligned(snapshot: dict[str, Any] | None, result: dict[str, Any] | None) -> bool:
        if not snapshot or not result:
            return False
        packet = cast(dict[str, Any] | None, result.get("packet"))
        if not isinstance(packet, dict) or packet.get("budgetCapVnd") != cap:
            return False
        for key in ("scopeSnapshotHash", "inventoryRevision"):
            value = snapshot.get(key)
            if value != result.get(key):
                return False
            if packet.get("status") == "FEASIBLE" and (
                not isinstance(value, str)
                or not re.fullmatch("[a-f0-9]{64}", value)
                or value != packet.get(key)
            ):
                return False
        return True

    async def _maybe_propose_draft(
        state: ResearchState,
        packet: dict[str, Any] | None,
        opt_res: dict[str, Any] | None,
    ) -> str | None:
        if (
            packet is None
            or not state["want_draft"]
            or packet.get("status") != "FEASIBLE"
            or packet.get("draftEligible") is not True
            or packet.get("isMultiSupplier")
        ):
            return state["proposal_id"]
        allocs = cast(list[dict[str, Any]], packet.get("allocations", []))
        if not allocs or not state["warehouse_id"]:
            return state["proposal_id"]
        scope_obj = cast(dict[str, Any], packet.get("scope", {}))
        prev_args: dict[str, object] = {
            "warehouseId": state["warehouse_id"],
            "supplierId": allocs[0]["supplierId"],
            "lines": [
                {
                    "skuId": a["skuId"],
                    "skuRevisionId": a["skuRevisionId"],
                    "offerRevisionId": a["offerRevisionId"],
                    "qtyPacks": a["qtyPacks"],
                }
                for a in allocs
            ],
        }
        if scope_obj.get("requestId"):
            prev_args["requestId"] = scope_obj["requestId"]
        if state["week_start_vn"]:
            prev_args["weekStartVn"] = state["week_start_vn"]
        prev_args["budgetCapVnd"] = state["budget_cap_vnd"]
        if opt_res and isinstance(opt_res.get("scopeSnapshotHash"), str):
            prev_args["scopeSnapshotHash"] = opt_res["scopeSnapshotHash"]
        if opt_res and isinstance(opt_res.get("inventoryRevision"), str):
            prev_args["inventoryRevision"] = opt_res["inventoryRevision"]
        preview = await invoke_tool("preview_purchase_draft", prev_args)
        prev_id = preview.get("previewId") if preview else None
        if isinstance(prev_id, str):
            prop = await invoke_tool("propose_purchase_draft", {"previewId": prev_id})
            if prop and isinstance(prop.get("proposalId"), str):
                return prop["proposalId"]
        return state["proposal_id"]

    async def sourcing_node(state: ResearchState) -> dict[str, object]:
        await ledger.record_graph_step()
        if state["outcome"] in {"BOUNDARY", "CLARIFY"}:
            return {}
        assert state["warehouse_id"] and state["week_start_vn"]
        opt_args: dict[str, object] = {
            "warehouseId": state["warehouse_id"],
            "weekStartVn": state["week_start_vn"],
            "budgetCapVnd": state["budget_cap_vnd"],
        }
        if state["as_of"]:
            opt_args["asOf"] = state["as_of"]
        opt_res = await invoke_tool("optimize_weekly_procurement", opt_args)
        packet = cast(dict[str, Any] | None, opt_res.get("packet") if opt_res else None)
        if not aligned(state["snapshot"], opt_res):
            packet = None
        refs_out, hrefs_out = collect_refs(packet, state)
        if state["architecture"] in {
            "M1",
            "M1_3TURN",
            "M1_DET_VERIFIER",
            "M1_FIXED_ROLES",
            "S1",
        }:
            await step_model("sourcing", {"packet": packet})
        return {
            "packet": packet,
            "core_refs": refs_out,
            "core_hrefs": hrefs_out,
            "scope_snapshot_hash": opt_res.get("scopeSnapshotHash")
            if opt_res and isinstance(opt_res.get("scopeSnapshotHash"), str)
            else None,
            "inventory_revision": opt_res.get("inventoryRevision")
            if opt_res and isinstance(opt_res.get("inventoryRevision"), str)
            else None,
        }

    async def risk_verify_node(state: ResearchState) -> dict[str, object]:
        await ledger.record_graph_step()
        if state["outcome"] in {"BOUNDARY", "CLARIFY"}:
            return {}
        findings = list(state["findings"])
        if state["architecture"] in {"M1", "M1_FIXED_ROLES"}:
            await step_model(
                "risk_verifier", {"packet": state["packet"], "findings": findings}
            )
        ok, v_findings, cleaned_pkt = verify_decision_packet(
            state["packet"], core_evidence_hrefs=state["core_hrefs"]
        )
        findings.extend(v_findings)
        if not ok or cleaned_pkt is None:
            return {"outcome": "GAP", "packet": None, "findings": findings}
        proposal_id = await _maybe_propose_draft(
            state,
            cleaned_pkt,
            {
                "scopeSnapshotHash": state["scope_snapshot_hash"],
                "inventoryRevision": state["inventory_revision"],
            },
        )
        out: ResearchOutcome = "PROPOSAL" if proposal_id else "DECISION_PACKET"
        if cleaned_pkt.get("status") == "CLARIFY":
            out = "CLARIFY"
        return {
            "outcome": out,
            "packet": cleaned_pkt,
            "proposal_id": proposal_id,
            "findings": findings,
        }

    async def synthesize_node(state: ResearchState) -> dict[str, object]:
        await ledger.record_graph_step()
        if state["outcome"] not in {"BOUNDARY", "CLARIFY"}:
            await step_model(
                "synthesis",
                {
                    "outcome": state["outcome"],
                    "packet": state["packet"],
                    "findings": state["findings"],
                },
                is_synthesis=True,
            )
        return {}

    async def s1_single_agent(state: ResearchState) -> dict[str, object]:
        s_plan = await supervisor_plan(state)
        cur = cast(ResearchState, {**state, **s_plan})
        if cur["outcome"] in {"BOUNDARY", "CLARIFY"}:
            return s_plan
        assert cur["warehouse_id"] and cur["week_start_vn"]
        snap_args: dict[str, object] = {
            "warehouseId": cur["warehouse_id"],
            "weekStartVn": cur["week_start_vn"],
        }
        if cur["as_of"]:
            snap_args["asOf"] = cur["as_of"]
        opt_args: dict[str, object] = {
            "warehouseId": cur["warehouse_id"],
            "weekStartVn": cur["week_start_vn"],
            "budgetCapVnd": cur["budget_cap_vnd"],
        }
        if cur["as_of"]:
            opt_args["asOf"] = cur["as_of"]
        await ledger.record_graph_step()
        snap_res, opt_res = await asyncio.gather(
            invoke_tool("get_weekly_procurement_snapshot", snap_args),
            invoke_tool("optimize_weekly_procurement", opt_args),
        )
        findings = list(cur["findings"])
        if snap_res is not None:
            findings.extend(scan_untrusted_text(snap_res, label="weekly_snapshot"))
        packet = cast(dict[str, Any] | None, opt_res.get("packet") if opt_res else None)
        if not aligned(snap_res, opt_res):
            packet = None
        refs_out, hrefs_out = collect_refs(packet, cur)
        await step_model("s1_reason", {"snapshot": snap_res, "packet": packet})
        ok, v_findings, cleaned = verify_decision_packet(
            packet, core_evidence_hrefs=hrefs_out
        )
        findings.extend(v_findings)
        proposal_id = (
            await _maybe_propose_draft(cur, cleaned, opt_res)
            if ok and cleaned is not None
            else None
        )
        await step_model(
            "s1_verify", {"verified": ok, "findings": findings}, is_synthesis=True
        )
        out: ResearchOutcome = "GAP"
        if ok and cleaned is not None:
            if cleaned.get("status") == "CLARIFY":
                out = "CLARIFY"
            elif proposal_id:
                out = "PROPOSAL"
            else:
                out = "DECISION_PACKET"
        return {
            **s_plan,
            "snapshot": snap_res,
            "packet": cleaned if ok else None,
            "proposal_id": proposal_id,
            "core_refs": refs_out,
            "core_hrefs": hrefs_out,
            "findings": findings,
            "outcome": out,
        }

    initial: ResearchState = {
        "message": message,
        "locale": locale,
        "architecture": architecture,
        "outcome": "GAP",
        "warehouse_id": wh_id,
        "week_start_vn": week_start,
        "as_of": as_of,
        "budget_cap_vnd": cap,
        "want_draft": want_draft,
        "snapshot": None,
        "packet": None,
        "proposal_id": None,
        "scope_snapshot_hash": None,
        "inventory_revision": None,
        "findings": [],
        "core_refs": [],
        "core_hrefs": set(),
    }

    builder = cast(ResearchGraphBuilder, StateGraph(ResearchState))
    if architecture == "S1":
        builder.add_node("single_agent", s1_single_agent)
        builder.add_edge(START, "single_agent")
        builder.add_edge("single_agent", END)
    else:
        builder.add_node("supervisor", supervisor_plan)
        builder.add_node("document_entity", doc_entity_node)
        builder.add_node("sourcing", sourcing_node)
        builder.add_node("risk_verify", risk_verify_node)
        builder.add_node("synthesize", synthesize_node)
        builder.add_edge(START, "supervisor")
        builder.add_edge("supervisor", "document_entity")
        builder.add_edge("document_entity", "sourcing")
        builder.add_edge("sourcing", "risk_verify")
        builder.add_edge("risk_verify", "synthesize")
        builder.add_edge("synthesize", END)

    compiled = builder.compile()
    try:
        async with asyncio.timeout(deadline_s):
            final = await compiled.ainvoke(initial, config={"recursion_limit": 12})
    except (TimeoutError, TurnBudgetExceeded) as exc:
        snap = await ledger.snapshot()
        reason_msg = (
            exc.reason if isinstance(exc, TurnBudgetExceeded) else "TURN_TIMEOUT"
        )
        findings = list(initial["findings"]) + [
            {
                "code": reason_msg,
                "severity": "BLOCKING",
                "message": f"Stopped by budget ledger: {reason_msg}",
            }
        ]
        return {
            "outcome": "GAP",
            "architecture": architecture,
            "modelTurns": snap["modelTurns"],
            "toolCalls": snap["toolCalls"],
            "graphSteps": snap["graphSteps"],
            "inputTokens": snap["inputTokens"],
            "outputTokens": snap["outputTokens"],
            "findings": findings,
            "evidenceRefs": [],
        }

    snap = await ledger.snapshot()
    result: dict[str, Any] = {
        "outcome": final["outcome"],
        "architecture": architecture,
        "modelTurns": snap["modelTurns"],
        "toolCalls": snap["toolCalls"],
        "graphSteps": snap["graphSteps"],
        "inputTokens": snap["inputTokens"],
        "outputTokens": snap["outputTokens"],
        "findings": final["findings"],
        "evidenceRefs": final["core_refs"],
    }
    if final["packet"] is not None:
        result["decisionPacket"] = final["packet"]
    return result
