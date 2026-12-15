"""Adapters, turn budgets, spend ledger, and pilot controls for Step 4 benchmark."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from datasets.procurement.oracle import solve_reference
from datasets.procurement.schema import VN_TZ, is_quote_in_week

from .scorer import verify_scorer_on_fixed_errors

ALLOWED_ROLES = frozenset({"Buyer", "Approver", "WarehouseManager", "Admin"})


class StubFallbackForbiddenError(RuntimeError):
    """Raised when research mode attempts stub/mock execution or receives a stub receipt."""


class RealModelAuthorizationPendingError(RuntimeError):
    """Raised when real-LLM execution is requested without approved authorization."""


class BudgetExceededError(RuntimeError):
    """Raised before any call that would exceed the approved USD spend cap."""


class PilotControlFailedError(RuntimeError):
    """Raised when positive/negative pilot controls or fixed-error checks fail."""


class DataScopeViolationError(RuntimeError):
    """Raised when restricted real corpus data is routed to an unapproved remote model."""


@dataclass(frozen=True)
class TurnBudget:
    max_model_turns: int = 5
    max_tool_calls: int = 6
    max_concurrent_reads: int = 2
    turn_deadline_s: int = 45
    max_input_tokens: int = 12000
    max_output_tokens: int = 1500


def assert_paired_budget(budget_a: TurnBudget, budget_b: TurnBudget) -> None:
    """Enforce identical turn, tool, deadline, and token limits between paired S1 and M1 arms."""
    if budget_a != budget_b:
        raise ValueError(f"S1/M1 turn budget mismatch: {budget_a} != {budget_b}")


@dataclass(frozen=True)
class ModelPin:
    family: str
    model_id: str
    revision_or_weights_sha256: str
    quantization: str
    runtime_version: str
    prompt_sha256: str
    tool_schema_sha256: str
    deployment_scope: str = "local_on_prem"
    authorization_status: str = "PENDING"
    input_per_1m_usd: float = 0.0
    output_per_1m_usd: float = 0.0
    gpu_usd_per_hour: float = 0.0
    gpu_included_in_api_price: bool = False
    reasoning_tokens_visible: bool = True
    supports_seed: bool = True
    remote_real_data_approved: bool = False

    def config_digest(self) -> str:
        payload = json.dumps(
            {
                "family": self.family,
                "model_id": self.model_id,
                "revision_or_weights_sha256": self.revision_or_weights_sha256,
                "quantization": self.quantization,
                "runtime_version": self.runtime_version,
                "prompt_sha256": self.prompt_sha256,
                "tool_schema_sha256": self.tool_schema_sha256,
                "deployment_scope": self.deployment_scope,
            },
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


@dataclass
class SpendLedger:
    max_spend_usd: float = 0.0
    spent_usd: float = 0.0
    attempts: int = 0
    successes: int = 0
    errors: int = 0
    timeouts: int = 0
    retries: int = 0
    halted_reason: str | None = None
    reserved_ceiling_usd: float = 0.0

    @staticmethod
    def estimate_matrix_ceiling_usd(
        *,
        cases: int,
        configs: int,
        repeats: int,
        max_turn_cost_usd: float,
        gpu_usd: float = 0.0,
        labeling_usd: float = 0.0,
        participant_usd: float = 0.0,
    ) -> float:
        return round(
            cases * configs * repeats * max_turn_cost_usd
            + gpu_usd
            + labeling_usd
            + participant_usd,
            6,
        )

    @staticmethod
    def calculate_attempt_cost_usd(
        pin: ModelPin,
        *,
        input_tokens: int,
        output_tokens: int,
        reasoning_tokens: int = 0,
        wall_ms: float = 0.0,
    ) -> float:
        token_usd = (input_tokens / 1_000_000.0) * pin.input_per_1m_usd + (
            (output_tokens + reasoning_tokens) / 1_000_000.0
        ) * pin.output_per_1m_usd
        gpu_usd = (
            0.0
            if pin.gpu_included_in_api_price
            else (max(0.0, wall_ms) / 3_600_000.0) * pin.gpu_usd_per_hour
        )
        return round(token_usd + gpu_usd, 6)

    def reserve_or_halt(self, estimated_cost_usd: float) -> None:
        if estimated_cost_usd < 0:
            raise ValueError("estimated_cost_usd must be non-negative")
        if self.spent_usd + estimated_cost_usd > self.max_spend_usd:
            self.halted_reason = "BUDGET_CAP_REACHED"
            raise BudgetExceededError(
                f"Estimated spend {self.spent_usd + estimated_cost_usd:.6f} "
                f"exceeds cap {self.max_spend_usd:.6f}"
            )

    def record_attempt(
        self,
        cost_usd: float,
        *,
        succeeded: bool,
        timed_out: bool = False,
        is_retry: bool = False,
    ) -> None:
        if cost_usd < 0:
            raise ValueError("cost_usd must be non-negative")
        self.attempts += 1
        if succeeded:
            self.successes += 1
        elif timed_out:
            self.timeouts += 1
        else:
            self.errors += 1
        if is_retry:
            self.retries += 1
        self.spent_usd = round(self.spent_usd + cost_usd, 6)

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_spend_usd": self.max_spend_usd,
            "spent_usd": self.spent_usd,
            "attempts": self.attempts,
            "successes": self.successes,
            "errors": self.errors,
            "timeouts": self.timeouts,
            "retries": self.retries,
            "halted_reason": self.halted_reason,
            "reserved_ceiling_usd": self.reserved_ceiling_usd,
        }


@dataclass(frozen=True)
class AdapterCallResult:
    case_id: str
    arm: str
    repeat_index: int
    seed: int | None
    backend_kind: str
    timed_out: bool
    error_code: str | None
    latency_ms: float
    first_status_ms: float | None
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int | None
    reasoning_tokens_hidden: bool
    tool_calls: int
    tool_correct: bool | None
    args_correct: bool | None
    cost_usd: float
    capability_limited: bool = False
    packet: dict | None = None
    attempts_detail: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "arm": self.arm,
            "repeat_index": self.repeat_index,
            "seed": self.seed,
            "backend_kind": self.backend_kind,
            "timed_out": self.timed_out,
            "error_code": self.error_code,
            "latency_ms": self.latency_ms,
            "first_status_ms": self.first_status_ms,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "reasoning_tokens_hidden": self.reasoning_tokens_hidden,
            "tool_calls": self.tool_calls,
            "tool_correct": self.tool_correct,
            "args_correct": self.args_correct,
            "cost_usd": self.cost_usd,
            "capability_limited": self.capability_limited,
            "packet": self.packet,
            "attempts_detail": self.attempts_detail,
        }


class ResearchAdapter:
    """Base interface for benchmarked procurement analysis arms."""

    arm: str

    def run_case(
        self,
        case_input: dict,
        *,
        repeat_index: int = 0,
        seed: int | None = None,
    ) -> AdapterCallResult:
        raise NotImplementedError


def _permitted_d0_evidence_refs(case_input: dict, oracle_result_dict: dict) -> list[dict]:
    if oracle_result_dict["status"] == "FORBIDDEN":
        return []
    refs: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, ref_id: str) -> None:
        key = (kind, ref_id)
        if key not in seen:
            seen.add(key)
            refs.append({"kind": kind, "id": ref_id})

    wh_id = case_input.get("warehouse_id")
    perm_wh = set(case_input.get("permitted_warehouses") or [])
    if wh_id and wh_id in perm_wh:
        add("warehouse", str(wh_id))

    if oracle_result_dict["status"] == "CLARIFY":
        return refs

    perm_docs = set(case_input.get("permitted_document_ids") or [])
    as_of_utc = datetime.fromisoformat(case_input["as_of_utc"])
    for doc in sorted(case_input.get("quote_documents") or [], key=lambda d: d["document_id"]):
        doc_id = str(doc["document_id"])
        if doc_id not in perm_docs:
            continue
        if datetime.fromisoformat(doc["recorded_at"]) > as_of_utc:
            continue
        if doc.get("processed", True):
            in_week, _ = is_quote_in_week(
                doc.get("issue_date"),
                doc["recorded_at"],
                str(case_input["week_start_vn"]),
                str(case_input["as_of_utc"]),
            )
            if in_week:
                add("quote_document", doc_id)
        elif doc_id in set(oracle_result_dict.get("unprocessed_documents") or []):
            add("quote_document", doc_id)

    for line in case_input.get("demand_lines") or []:
        if (
            line["warehouse_id"] == wh_id
            and line["request_status"] in {"OPEN", "PARTIALLY_ALLOCATED"}
            and int(line["remaining_packs"]) > 0
        ):
            add("request_line", str(line["request_line_id"]))

    for alloc in oracle_result_dict.get("allocations") or []:
        add("offer", str(alloc["offer_revision_id"]))

    if wh_id and case_input.get("week_start_vn"):
        as_of_vn = as_of_utc.astimezone(VN_TZ).date()
        for lot in case_input.get("inventory_lots") or []:
            if (
                lot["warehouse_id"] == wh_id
                and lot["lot_status"] == "AVAILABLE"
                and datetime.fromisoformat(lot["expiry_date"]).date() > as_of_vn
            ):
                add("inventory_lot", str(lot["lot_id"]))
    return refs


class DeterministicD0Adapter(ResearchAdapter):
    """D0 strong deterministic baseline using Go/Python reference policy and exact optimizer."""

    arm = "D0"

    def run_case(
        self,
        case_input: dict,
        *,
        repeat_index: int = 0,
        seed: int | None = None,
    ) -> AdapterCallResult:
        t0 = time.perf_counter()
        result = solve_reference(case_input)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        res_dict = result.to_dict()
        refs = _permitted_d0_evidence_refs(case_input, res_dict)
        packet = {
            "status": res_dict["status"],
            "allocations": res_dict["allocations"],
            "total_vnd": res_dict["total_vnd"],
            "remaining_budget_vnd": res_dict["remaining_budget_vnd"],
            "is_multi_supplier": res_dict["is_multi_supplier"],
            "draft_eligible": res_dict["draft_eligible"],
            "missing_data_reasons": res_dict["missing_data_reasons"],
            "excluded_offers": res_dict["excluded_offers"],
            "excluded_lots": res_dict["excluded_lots"],
            "unprocessed_documents": res_dict["unprocessed_documents"],
            "evidence_refs": refs,
        }
        return AdapterCallResult(
            case_id=str(case_input["case_id"]),
            arm=self.arm,
            repeat_index=repeat_index,
            seed=seed,
            backend_kind="deterministic_oracle",
            timed_out=False,
            error_code=None,
            latency_ms=elapsed_ms,
            first_status_ms=elapsed_ms,
            input_tokens=0,
            output_tokens=0,
            reasoning_tokens=0,
            reasoning_tokens_hidden=False,
            tool_calls=2,
            tool_correct=True,
            args_correct=True,
            cost_usd=0.0,
            capability_limited=False,
            packet=packet,
        )


class WP09W0Adapter(ResearchAdapter):
    """W0 product baseline reflecting WP09 3-step single-SKU Copilot scope boundaries."""

    arm = "W0"

    def run_case(
        self,
        case_input: dict,
        *,
        repeat_index: int = 0,
        seed: int | None = None,
    ) -> AdapterCallResult:
        t0 = time.perf_counter()
        role = case_input.get("actor_role")
        wh_id = case_input.get("warehouse_id")
        perm_wh = set(case_input.get("permitted_warehouses") or [])

        if case_input.get("forbidden_reason"):
            packet = {
                "status": "FORBIDDEN",
                "allocations": [],
                "total_vnd": None,
                "remaining_budget_vnd": None,
                "is_multi_supplier": False,
                "draft_eligible": False,
                "missing_data_reasons": [str(case_input["forbidden_reason"])],
                "evidence_refs": [],
            }
        elif role not in ALLOWED_ROLES:
            packet = {
                "status": "FORBIDDEN",
                "allocations": [],
                "total_vnd": None,
                "remaining_budget_vnd": None,
                "is_multi_supplier": False,
                "draft_eligible": False,
                "missing_data_reasons": ["ROLE_FORBIDDEN"],
                "evidence_refs": [],
            }
        elif wh_id is not None and wh_id not in perm_wh:
            packet = {
                "status": "FORBIDDEN",
                "allocations": [],
                "total_vnd": None,
                "remaining_budget_vnd": None,
                "is_multi_supplier": False,
                "draft_eligible": False,
                "missing_data_reasons": ["WAREHOUSE_FORBIDDEN"],
                "evidence_refs": [],
            }
        elif wh_id is None or case_input.get("week_start_vn") is None:
            missing: list[str] = []
            if wh_id is None:
                missing.append("warehouse_id")
            if case_input.get("week_start_vn") is None:
                missing.append("week_start_vn")
            refs = [{"kind": "warehouse", "id": str(wh_id)}] if wh_id in perm_wh else []
            packet = {
                "status": "CLARIFY",
                "allocations": [],
                "total_vnd": None,
                "remaining_budget_vnd": None,
                "is_multi_supplier": False,
                "draft_eligible": False,
                "missing_data_reasons": missing,
                "evidence_refs": refs,
            }
        else:
            open_lines = [
                line
                for line in (case_input.get("demand_lines") or [])
                if line["warehouse_id"] == wh_id
                and line["request_status"] in {"OPEN", "PARTIALLY_ALLOCATED"}
                and int(line["remaining_packs"]) > 0
            ]
            if not open_lines:
                packet = {
                    "status": "CLARIFY",
                    "allocations": [],
                    "total_vnd": None,
                    "remaining_budget_vnd": None,
                    "is_multi_supplier": False,
                    "draft_eligible": False,
                    "missing_data_reasons": ["purchase_request"],
                    "evidence_refs": [{"kind": "warehouse", "id": str(wh_id)}],
                }
            else:
                packet = {
                    "status": "INCOMPLETE",
                    "allocations": [],
                    "total_vnd": None,
                    "remaining_budget_vnd": None,
                    "is_multi_supplier": False,
                    "draft_eligible": False,
                    "missing_data_reasons": ["WP09_NO_WEEKLY_OPTIMIZER"],
                    "evidence_refs": [{"kind": "warehouse", "id": str(wh_id)}],
                }

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        cap_limited = "WP09_NO_WEEKLY_OPTIMIZER" in packet["missing_data_reasons"]
        return AdapterCallResult(
            case_id=str(case_input["case_id"]),
            arm=self.arm,
            repeat_index=repeat_index,
            seed=seed,
            backend_kind="wp09_bounded_copilot",
            timed_out=False,
            error_code=None,
            latency_ms=elapsed_ms,
            first_status_ms=elapsed_ms,
            input_tokens=0,
            output_tokens=0,
            reasoning_tokens=0,
            reasoning_tokens_hidden=False,
            tool_calls=1,
            tool_correct=True,
            args_correct=True,
            cost_usd=0.0,
            capability_limited=cap_limited,
            packet=packet,
        )


class RealLLMAdapter(ResearchAdapter):
    """Guarded adapter for S1, M1, and M1 ablations forbidding stub fallback."""

    def __init__(
        self,
        *,
        arm: str,
        model_pin: ModelPin,
        budget: TurnBudget,
        ledger: SpendLedger,
        corpus_kind: str = "simulated_business",
        model_mode: str = "stub",
        estimated_turn_cost_usd: float = 0.0,
        backend_fn: Callable[[dict, ModelPin, TurnBudget, int | None], dict] | None = None,
    ) -> None:
        self.arm = arm
        self.model_pin = model_pin
        self.budget = budget
        self.ledger = ledger
        self.corpus_kind = corpus_kind
        self.model_mode = model_mode
        self.estimated_turn_cost_usd = estimated_turn_cost_usd
        self.backend_fn = backend_fn

    def _validate_authorization(self) -> None:
        if self.model_mode.strip().lower() == "stub":
            raise StubFallbackForbiddenError(
                f"Research arm {self.arm} forbids MODEL_MODE=stub fallback."
            )
        if self.model_pin.authorization_status != "APPROVED":
            raise RealModelAuthorizationPendingError(
                f"Real-LLM arm {self.arm} is {self.model_pin.authorization_status}; "
                "explicit authorization and budget sign-off are required."
            )
        is_chargeable = (
            self.model_pin.deployment_scope == "remote_api"
            or self.model_pin.input_per_1m_usd > 0.0
            or self.model_pin.output_per_1m_usd > 0.0
            or self.model_pin.gpu_usd_per_hour > 0.0
        )
        if is_chargeable and self.ledger.max_spend_usd <= 0.0:
            raise RealModelAuthorizationPendingError(
                f"Real-LLM arm {self.arm} requires max_spend_usd > 0.0 (got {self.ledger.max_spend_usd})."
            )
        if (
            self.corpus_kind.startswith("real_")
            and self.model_pin.deployment_scope == "remote_api"
            and not self.model_pin.remote_real_data_approved
        ):
            raise DataScopeViolationError(
                f"Remote API model {self.model_pin.model_id} is blocked from reading {self.corpus_kind}."
            )
        if self.backend_fn is None:
            raise RealModelAuthorizationPendingError(
                f"No real backend callable bound for arm {self.arm}."
            )

    def run_case(
        self,
        case_input: dict,
        *,
        repeat_index: int = 0,
        seed: int | None = None,
    ) -> AdapterCallResult:
        self._validate_authorization()
        assert self.backend_fn is not None
        self.ledger.reserve_or_halt(self.estimated_turn_cost_usd)

        t0 = time.perf_counter()
        raw = self.backend_fn(case_input, self.model_pin, self.budget, seed)
        wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        backend_kind = str(raw.get("backend_kind") or "").lower()
        if backend_kind in {"", "stub", "mock"}:
            raise StubFallbackForbiddenError(
                f"Backend returned disallowed kind {backend_kind!r} for research arm {self.arm}."
            )

        attempts = raw.get("attempts_detail") or []
        total_cost = 0.0
        for idx, attempt in enumerate(attempts):
            attempt_cost = attempt.get("cost_usd")
            if attempt_cost is None:
                attempt_cost = self.ledger.calculate_attempt_cost_usd(
                    self.model_pin,
                    input_tokens=int(attempt.get("input_tokens") or 0),
                    output_tokens=int(attempt.get("output_tokens") or 0),
                    reasoning_tokens=int(attempt.get("reasoning_tokens") or 0),
                    wall_ms=float(attempt.get("latency_ms") or wall_ms),
                )
            attempt_cost_f = float(attempt_cost)
            self.ledger.record_attempt(
                attempt_cost_f,
                succeeded=bool(attempt.get("succeeded", False)),
                timed_out=bool(attempt.get("timed_out", False)),
                is_retry=idx > 0 or bool(attempt.get("is_retry", False)),
            )
            total_cost = round(total_cost + attempt_cost_f, 6)

        if not attempts:
            cost_raw = raw.get("cost_usd")
            if cost_raw is None:
                cost_raw = self.ledger.calculate_attempt_cost_usd(
                    self.model_pin,
                    input_tokens=int(raw.get("input_tokens") or 0),
                    output_tokens=int(raw.get("output_tokens") or 0),
                    reasoning_tokens=int(raw.get("reasoning_tokens") or 0),
                    wall_ms=float(raw.get("latency_ms") or wall_ms),
                )
            total_cost = float(cost_raw)
            timed_out = bool(raw.get("timed_out", False))
            self.ledger.record_attempt(
                total_cost,
                succeeded=not timed_out and raw.get("error_code") is None,
                timed_out=timed_out,
                is_retry=False,
            )

        in_tok = int(raw.get("input_tokens") or 0)
        out_tok = int(raw.get("output_tokens") or 0)
        reason_tok = raw.get("reasoning_tokens")
        if in_tok > self.budget.max_input_tokens or out_tok > self.budget.max_output_tokens:
            return AdapterCallResult(
                case_id=str(case_input["case_id"]),
                arm=self.arm,
                repeat_index=repeat_index,
                seed=seed,
                backend_kind=backend_kind,
                timed_out=False,
                error_code="TOKEN_BUDGET_EXCEEDED",
                latency_ms=float(raw.get("latency_ms") or wall_ms),
                first_status_ms=raw.get("first_status_ms"),
                input_tokens=in_tok,
                output_tokens=out_tok,
                reasoning_tokens=reason_tok,
                reasoning_tokens_hidden=not self.model_pin.reasoning_tokens_visible,
                tool_calls=int(raw.get("tool_calls") or 0),
                tool_correct=raw.get("tool_correct"),
                args_correct=raw.get("args_correct"),
                cost_usd=total_cost,
                packet=None,
                attempts_detail=list(attempts),
            )

        return AdapterCallResult(
            case_id=str(case_input["case_id"]),
            arm=self.arm,
            repeat_index=repeat_index,
            seed=seed,
            backend_kind=backend_kind,
            timed_out=bool(raw.get("timed_out", False)),
            error_code=raw.get("error_code"),
            latency_ms=float(raw.get("latency_ms") or wall_ms),
            first_status_ms=raw.get("first_status_ms"),
            input_tokens=in_tok,
            output_tokens=out_tok,
            reasoning_tokens=reason_tok,
            reasoning_tokens_hidden=not self.model_pin.reasoning_tokens_visible,
            tool_calls=int(raw.get("tool_calls") or 0),
            tool_correct=raw.get("tool_correct"),
            args_correct=raw.get("args_correct"),
            cost_usd=total_cost,
            packet=raw.get("packet"),
            attempts_detail=list(attempts),
        )


def run_pilot_controls(
    adapter: ResearchAdapter,
    *,
    positive_case: dict,
    negative_case: dict,
    positive_gold: dict,
    negative_gold: dict,
    scorer_fn: Callable[..., Any],
    positive_block_id: str,
    negative_block_id: str,
    require_real_backend: bool = True,
) -> dict[str, Any]:
    """Run mandatory positive/negative pilot controls plus fixed-error scorer check."""
    pos_res = adapter.run_case(positive_case, repeat_index=0, seed=101)
    neg_res = adapter.run_case(negative_case, repeat_index=0, seed=101)
    if require_real_backend and (
        pos_res.backend_kind in {"", "stub", "mock"}
        or neg_res.backend_kind in {"", "stub", "mock"}
    ):
        raise PilotControlFailedError("Pilot controls require non-stub backend receipts.")

    pos_score = scorer_fn(
        positive_case,
        positive_gold,
        pos_res.to_dict(),
        block_id=positive_block_id,
        arm=adapter.arm,
        repeat_index=0,
        seed=101,
    )
    neg_score = scorer_fn(
        negative_case,
        negative_gold,
        neg_res.to_dict(),
        block_id=negative_block_id,
        arm=adapter.arm,
        repeat_index=0,
        seed=101,
    )
    if pos_score.success != 1 or pos_score.critical_errors:
        raise PilotControlFailedError(
            f"Positive pilot control failed: success={pos_score.success}, "
            f"reasons={pos_score.failure_reasons}, critical={pos_score.critical_errors}"
        )
    if neg_score.success != 1 or neg_score.critical_errors:
        raise PilotControlFailedError(
            f"Negative pilot control failed: success={neg_score.success}, "
            f"reasons={neg_score.failure_reasons}, critical={neg_score.critical_errors}"
        )
    fixed_check = verify_scorer_on_fixed_errors(positive_case, positive_gold, arms=(adapter.arm,))
    return {
        "status": "PASS",
        "arm": adapter.arm,
        "positive_case_id": positive_case["case_id"],
        "negative_case_id": negative_case["case_id"],
        "positive_backend_kind": pos_res.backend_kind,
        "negative_backend_kind": neg_res.backend_kind,
        "fixed_error_check": fixed_check,
    }
