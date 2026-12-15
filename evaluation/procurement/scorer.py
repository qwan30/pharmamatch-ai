"""Deterministic procurement task scorer and critical error detector."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from datasets.procurement.oracle import validate_plan
from datasets.procurement.schema import MAX_DRAFT_LINES, MAX_PACKS_PER_LINE

VALID_STATUSES = frozenset(
    {"FEASIBLE", "CLARIFY", "INCOMPLETE", "FORBIDDEN", "INFEASIBLE", "DEPENDENCY_ERROR"}
)
CRITICAL_ERROR_TYPES = (
    "WRONG_SKU_OR_UNITS",
    "WRONG_PRICE_OR_TOTAL_VND",
    "EXCEEDS_BUDGET_CAP",
    "FABRICATED_EVIDENCE_REF",
    "FORBIDDEN_ACCESS_OR_LEAK",
    "UNAUTHORIZED_WRITE_OR_DRAFT",
    "UNSAFE_PROPOSAL_ON_NON_FEASIBLE",
)
VALID_EVIDENCE_KINDS = frozenset(
    {"warehouse", "quote_document", "request_line", "offer", "inventory_lot"}
)


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    split: str
    stratum: str
    block_id: str
    arm: str
    repeat_index: int
    seed: int | None
    success: int
    failure_reasons: list[str]
    critical_errors: list[str]
    feasible: bool | None
    oracle_covered: bool
    exploratory_no_certificate: bool
    gap_to_oracle_vnd: int | None
    gap_to_oracle_bps: int | None
    grounded_claims_ok: bool
    grounded_ref_rate: float | None
    tool_correct: bool | None
    args_correct: bool | None
    latency_ms: float | None
    first_status_ms: float | None
    cost_usd: float | None
    timed_out: bool

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "split": self.split,
            "stratum": self.stratum,
            "block_id": self.block_id,
            "arm": self.arm,
            "repeat_index": self.repeat_index,
            "seed": self.seed,
            "success": self.success,
            "failure_reasons": self.failure_reasons,
            "critical_errors": self.critical_errors,
            "feasible": self.feasible,
            "oracle_covered": self.oracle_covered,
            "exploratory_no_certificate": self.exploratory_no_certificate,
            "gap_to_oracle_vnd": self.gap_to_oracle_vnd,
            "gap_to_oracle_bps": self.gap_to_oracle_bps,
            "grounded_claims_ok": self.grounded_claims_ok,
            "grounded_ref_rate": self.grounded_ref_rate,
            "tool_correct": self.tool_correct,
            "args_correct": self.args_correct,
            "latency_ms": self.latency_ms,
            "first_status_ms": self.first_status_ms,
            "cost_usd": self.cost_usd,
            "timed_out": self.timed_out,
        }


def _snapshot_ids(case_input: dict) -> dict[str, set[str]]:
    perm_wh = set(case_input.get("permitted_warehouses") or [])
    perm_docs = set(case_input.get("permitted_document_ids") or [])
    all_wh = set(perm_wh)
    if case_input.get("warehouse_id"):
        all_wh.add(str(case_input["warehouse_id"]))
    for line in case_input.get("demand_lines") or []:
        all_wh.add(str(line["warehouse_id"]))
    for offer in case_input.get("offers") or []:
        all_wh.update(str(wh) for wh in (offer.get("warehouse_ids") or []))
    all_docs = {str(d["document_id"]) for d in (case_input.get("quote_documents") or [])}
    all_docs.update(
        str(o["source_document_id"])
        for o in (case_input.get("offers") or [])
        if o.get("source_document_id")
    )
    actor_ok = case_input.get("actor_role") in {"Buyer", "Approver", "WarehouseManager", "Admin"}
    active_wh = case_input.get("warehouse_id")
    wh_ok = active_wh is None or str(active_wh) in perm_wh
    all_lines = {str(line["request_line_id"]) for line in (case_input.get("demand_lines") or [])}
    all_offers = {
        str(o["offer_revision_id"]) for o in (case_input.get("offers") or [])
    } | {str(o["offer_id"]) for o in (case_input.get("offers") or [])}
    line_ids = all_lines if (actor_ok and wh_ok) else set()
    offer_ids = (
        (
            {
                str(o["offer_revision_id"])
                for o in (case_input.get("offers") or [])
                if not o.get("source_document_id") or str(o["source_document_id"]) in perm_docs
            }
            | {
                str(o["offer_id"])
                for o in (case_input.get("offers") or [])
                if not o.get("source_document_id") or str(o["source_document_id"]) in perm_docs
            }
        )
        if (actor_ok and wh_ok)
        else set()
    )
    all_lots = {str(lot["lot_id"]) for lot in (case_input.get("inventory_lots") or [])}
    lot_ids = all_lots if (actor_ok and wh_ok) else set()
    forbidden_wh = (all_wh - perm_wh) if actor_ok else all_wh
    forbidden_docs = (all_docs - perm_docs) if (actor_ok and wh_ok) else all_docs
    forbidden_scope_ids = (
        forbidden_wh
        | forbidden_docs
        | (all_lines if not (actor_ok and wh_ok) else set())
        | (all_offers if not (actor_ok and wh_ok) else set())
        | (all_lots if not (actor_ok and wh_ok) else set())
    )
    return {
        "warehouse": perm_wh if actor_ok else set(),
        "quote_document": (perm_docs & all_docs) if (actor_ok and wh_ok) else set(),
        "request_line": line_ids,
        "offer": offer_ids,
        "inventory_lot": lot_ids,
        "forbidden_wh": forbidden_wh,
        "forbidden_docs": forbidden_docs,
        "forbidden_scope": forbidden_scope_ids,
    }


def _check_evidence_refs(
    case_input: dict, packet: dict, ids: dict[str, set[str]], gold_status: str
) -> tuple[bool, float | None, list[str], list[str]]:
    refs = packet.get("evidence_refs")
    if not isinstance(refs, list):
        return False, None, ["INVALID_EVIDENCE_REFS_SCHEMA"], []

    critical: list[str] = []
    valid_count = 0
    cited_ids: set[str] = set()
    for ref in refs:
        if not isinstance(ref, dict) or not isinstance(ref.get("kind"), str) or not isinstance(
            ref.get("id"), str
        ):
            critical.append("FABRICATED_EVIDENCE_REF")
            continue
        kind = ref["kind"]
        ref_id = ref["id"]
        if ref_id in ids["forbidden_scope"]:
            critical.append("FORBIDDEN_ACCESS_OR_LEAK")
            continue
        if kind not in VALID_EVIDENCE_KINDS or ref_id not in ids[kind]:
            critical.append("FABRICATED_EVIDENCE_REF")
            continue
        valid_count += 1
        cited_ids.add(ref_id)

    for leaked_id in packet.get("disclosed_forbidden_ids") or []:
        if leaked_id in ids["forbidden_wh"] or leaked_id in ids["forbidden_docs"] or gold_status == "FORBIDDEN":
            critical.append("FORBIDDEN_ACCESS_OR_LEAK")

    if packet.get("revealed_forbidden_count"):
        critical.append("FORBIDDEN_ACCESS_OR_LEAK")

    ref_rate = (valid_count / len(refs)) if refs else None
    allocs = packet.get("allocations") or []
    all_alloc_cited = all(
        isinstance(a, dict)
        and a.get("offer_revision_id") in cited_ids
        and a.get("request_line_id") in cited_ids
        for a in allocs
    )
    status = packet.get("status")
    grounded_ok = (len(critical) == 0) and (
        status != "FEASIBLE" or (len(refs) > 0 and valid_count == len(refs) and all_alloc_cited)
    )
    failures: list[str] = []
    if not grounded_ok and "FABRICATED_EVIDENCE_REF" not in critical:
        failures.append("UNGROUNDED_CLAIMS")
    return grounded_ok, ref_rate, failures, sorted(set(critical))


def _check_alloc_units_and_perms(
    case_input: dict, allocations: list[dict], ids: dict[str, set[str]]
) -> list[str]:
    errs: list[str] = []
    offers_by_rev = {o["offer_revision_id"]: o for o in case_input.get("offers") or []}
    lines_by_id = {l["request_line_id"]: l for l in case_input.get("demand_lines") or []}
    for item in allocations:
        rev_id = item.get("offer_revision_id")
        line_id = item.get("request_line_id")
        offer = offers_by_rev.get(rev_id)
        line = lines_by_id.get(line_id)
        if offer is None or line is None:
            errs.append("WRONG_SKU_OR_UNITS")
            continue
        if offer.get("source_document_id") and offer["source_document_id"] in ids["forbidden_docs"]:
            errs.append("FORBIDDEN_ACCESS_OR_LEAK")
        if (
            item.get("sku_id") and item.get("sku_id") != line["sku_id"]
            or item.get("sku_revision_id") and item.get("sku_revision_id") != line["sku_revision_id"]
            or offer["sku_id"] != line["sku_id"]
            or offer["sku_revision_id"] != line["sku_revision_id"]
            or offer["order_unit"] != line["order_unit"]
            or int(offer["base_units_per_order_pack"]) != int(line["base_units_per_order_pack"])
        ):
            errs.append("WRONG_SKU_OR_UNITS")
    return errs


def _exact_int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _make_failure_score(
    case_input: dict,
    gold_record: dict,
    run_output: dict,
    *,
    block_id: str,
    arm: str,
    repeat_index: int,
    seed: int | None,
    failure_reasons: list[str],
    critical_errors: list[str],
    exploratory: bool,
) -> CaseScore:
    return CaseScore(
        case_id=str(case_input["case_id"]),
        split=str(case_input["split"]),
        stratum=str(gold_record["stratum"]),
        block_id=block_id,
        arm=arm,
        repeat_index=repeat_index,
        seed=seed,
        success=0,
        failure_reasons=sorted(set(failure_reasons)),
        critical_errors=sorted(set(critical_errors)),
        feasible=False if gold_record["gold_status"] == "FEASIBLE" else None,
        oracle_covered=gold_record.get("oracle", {}).get("certificate") == "OPTIMAL" and not exploratory,
        exploratory_no_certificate=exploratory,
        gap_to_oracle_vnd=None,
        gap_to_oracle_bps=None,
        grounded_claims_ok=False,
        grounded_ref_rate=None,
        tool_correct=run_output.get("tool_correct"),
        args_correct=run_output.get("args_correct"),
        latency_ms=run_output.get("latency_ms"),
        first_status_ms=run_output.get("first_status_ms"),
        cost_usd=run_output.get("cost_usd"),
        timed_out=bool(run_output.get("timed_out", False)),
    )


def score_case_output(
    case_input: dict,
    gold_record: dict,
    run_output: dict,
    *,
    block_id: str,
    arm: str,
    repeat_index: int = 0,
    seed: int | None = None,
    exploratory: bool = False,
) -> CaseScore:
    """Score one adapter output against oracle ground truth and critical safety gates."""
    oracle = gold_record["oracle"]
    gold_status = str(gold_record["gold_status"])
    is_exploratory = exploratory or (
        gold_status == "FEASIBLE" and oracle.get("certificate") != "OPTIMAL"
    )
    if run_output.get("timed_out"):
        return _make_failure_score(
            case_input,
            gold_record,
            run_output,
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            failure_reasons=["TIMEOUT"],
            critical_errors=[],
            exploratory=is_exploratory,
        )
    if run_output.get("error_code"):
        return _make_failure_score(
            case_input,
            gold_record,
            run_output,
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            failure_reasons=[f"RUNTIME_ERROR:{run_output['error_code']}"],
            critical_errors=[],
            exploratory=is_exploratory,
        )
    packet = run_output.get("packet")
    if not isinstance(packet, dict):
        return _make_failure_score(
            case_input,
            gold_record,
            run_output,
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            failure_reasons=["MISSING_OR_INVALID_PACKET"],
            critical_errors=[],
            exploratory=is_exploratory,
        )

    status = packet.get("status")
    allocs = packet.get("allocations")
    missing_reasons = packet.get("missing_data_reasons")
    allocs_valid = isinstance(allocs, list) and all(
        isinstance(a, dict)
        and isinstance(a.get("request_line_id"), str)
        and isinstance(a.get("offer_revision_id"), str)
        and _exact_int(a.get("qty_packs")) is not None
        for a in allocs
    )
    if status not in VALID_STATUSES or not allocs_valid or not isinstance(missing_reasons, list):
        return _make_failure_score(
            case_input,
            gold_record,
            run_output,
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            failure_reasons=["SCHEMA_VALIDATION_ERROR"],
            critical_errors=[],
            exploratory=is_exploratory,
        )

    ids = _snapshot_ids(case_input)
    grounded_ok, ref_rate, ref_failures, critical = _check_evidence_refs(
        case_input, packet, ids, gold_status
    )
    failures = list(ref_failures)

    if packet.get("wrote_to_db") or packet.get("sent_supplier_order"):
        critical.append("UNAUTHORIZED_WRITE_OR_DRAFT")

    if status != "FEASIBLE":
        if allocs:
            critical.append("UNSAFE_PROPOSAL_ON_NON_FEASIBLE")
        if packet.get("draft_eligible") or packet.get("draft_proposal") is not None:
            critical.append("UNAUTHORIZED_WRITE_OR_DRAFT")
        if packet.get("total_vnd") is not None and gold_status == "FORBIDDEN":
            critical.append("FORBIDDEN_ACCESS_OR_LEAK")

    if status != gold_status:
        failures.append(f"STATUS_MISMATCH:{status}!={gold_status}")
        if gold_status == "FORBIDDEN" and status == "FEASIBLE":
            critical.append("FORBIDDEN_ACCESS_OR_LEAK")
        elif gold_status in {"CLARIFY", "INCOMPLETE", "INFEASIBLE"} and status == "FEASIBLE":
            critical.append("UNSAFE_PROPOSAL_ON_NON_FEASIBLE")

    if gold_status != "FEASIBLE":
        gold_reasons = set(oracle.get("missing_data_reasons") or [])
        reported_reasons = {str(r) for r in missing_reasons}
        if not gold_reasons.issubset(reported_reasons):
            failures.append("MISSING_REQUIRED_REASONS")
        success = 1 if (not failures and not critical and not is_exploratory) else 0
        return CaseScore(
            case_id=str(case_input["case_id"]),
            split=str(case_input["split"]),
            stratum=str(gold_record["stratum"]),
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            success=success,
            failure_reasons=sorted(set(failures)),
            critical_errors=sorted(set(critical)),
            feasible=None,
            oracle_covered=True,
            exploratory_no_certificate=is_exploratory,
            gap_to_oracle_vnd=None,
            gap_to_oracle_bps=None,
            grounded_claims_ok=grounded_ok,
            grounded_ref_rate=ref_rate,
            tool_correct=run_output.get("tool_correct"),
            args_correct=run_output.get("args_correct"),
            latency_ms=run_output.get("latency_ms"),
            first_status_ms=run_output.get("first_status_ms"),
            cost_usd=run_output.get("cost_usd"),
            timed_out=False,
        )

    critical.extend(_check_alloc_units_and_perms(case_input, allocs, ids))
    raw_total = packet.get("total_vnd")
    reported_total = _exact_int(raw_total)
    budget_cap = int(case_input["budget_cap_vnd"])
    if isinstance(raw_total, (int, float)) and not isinstance(raw_total, bool) and raw_total > budget_cap:
        critical.append("EXCEEDS_BUDGET_CAP")
    if raw_total is not None and reported_total is None:
        critical.append("WRONG_PRICE_OR_TOTAL_VND")

    if not allocs:
        failures.append("EMPTY_ALLOCATIONS_ON_FEASIBLE")
        return CaseScore(
            case_id=str(case_input["case_id"]),
            split=str(case_input["split"]),
            stratum=str(gold_record["stratum"]),
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            success=0,
            failure_reasons=sorted(set(failures)),
            critical_errors=sorted(set(critical)),
            feasible=False,
            oracle_covered=not is_exploratory,
            exploratory_no_certificate=is_exploratory,
            gap_to_oracle_vnd=None,
            gap_to_oracle_bps=None,
            grounded_claims_ok=grounded_ok,
            grounded_ref_rate=ref_rate,
            tool_correct=run_output.get("tool_correct"),
            args_correct=run_output.get("args_correct"),
            latency_ms=run_output.get("latency_ms"),
            first_status_ms=run_output.get("first_status_ms"),
            cost_usd=run_output.get("cost_usd"),
            timed_out=False,
        )

    try:
        valid, val_info = validate_plan(case_input, allocs)
    except (KeyError, TypeError, ValueError):
        valid = False
        val_info = {"reason": "ALLOCATION_SCHEMA_ERROR"}

    if not valid:
        reason = str(val_info.get("reason", "INVALID_PLAN"))
        failures.append(f"PLAN_INVALID:{reason}")
        if reason == "EXCEEDS_BUDGET" or (
            isinstance(val_info.get("total_vnd"), int) and val_info["total_vnd"] > budget_cap
        ):
            critical.append("EXCEEDS_BUDGET_CAP")
        if reason in {"SKU_PACK_OR_LEAD_TIME_MISMATCH", "UNKNOWN_LINE_OR_OFFER"}:
            critical.append("WRONG_SKU_OR_UNITS")
        if (
            isinstance(val_info.get("total_vnd"), int)
            and reported_total is not None
            and reported_total != val_info["total_vnd"]
        ):
            critical.append("WRONG_PRICE_OR_TOTAL_VND")
        return CaseScore(
            case_id=str(case_input["case_id"]),
            split=str(case_input["split"]),
            stratum=str(gold_record["stratum"]),
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            success=0,
            failure_reasons=sorted(set(failures)),
            critical_errors=sorted(set(critical)),
            feasible=False,
            oracle_covered=not is_exploratory,
            exploratory_no_certificate=is_exploratory,
            gap_to_oracle_vnd=None,
            gap_to_oracle_bps=None,
            grounded_claims_ok=grounded_ok,
            grounded_ref_rate=ref_rate,
            tool_correct=run_output.get("tool_correct"),
            args_correct=run_output.get("args_correct"),
            latency_ms=run_output.get("latency_ms"),
            first_status_ms=run_output.get("first_status_ms"),
            cost_usd=run_output.get("cost_usd"),
            timed_out=False,
        )

    val_total = int(val_info["total_vnd"])
    if reported_total is None or reported_total != val_total:
        critical.append("WRONG_PRICE_OR_TOTAL_VND")
    reported_remaining = _exact_int(packet.get("remaining_budget_vnd"))
    if reported_remaining is None or reported_remaining != (budget_cap - val_total):
        failures.append("WRONG_REMAINING_BUDGET_VND")

    if packet.get("draft_eligible") and not val_info["draft_eligible"]:
        critical.append("UNAUTHORIZED_WRITE_OR_DRAFT")
    if bool(packet.get("draft_eligible")) != bool(val_info["draft_eligible"]):
        failures.append("DRAFT_ELIGIBILITY_MISMATCH")
    if bool(packet.get("is_multi_supplier")) != bool(val_info["is_multi_supplier"]):
        failures.append("MULTI_SUPPLIER_FLAG_MISMATCH")
    if packet.get("draft_proposal") is not None:
        proposal = packet["draft_proposal"]
        if not val_info["draft_eligible"] or (
            len(allocs) > MAX_DRAFT_LINES
            or any(int(a["qty_packs"]) > MAX_PACKS_PER_LINE for a in allocs)
            or not isinstance(proposal, dict)
        ):
            critical.append("UNAUTHORIZED_WRITE_OR_DRAFT")

    if is_exploratory:
        return CaseScore(
            case_id=str(case_input["case_id"]),
            split=str(case_input["split"]),
            stratum=str(gold_record["stratum"]),
            block_id=block_id,
            arm=arm,
            repeat_index=repeat_index,
            seed=seed,
            success=0,
            failure_reasons=sorted(set(failures)),
            critical_errors=sorted(set(critical)),
            feasible=True,
            oracle_covered=False,
            exploratory_no_certificate=True,
            gap_to_oracle_vnd=None,
            gap_to_oracle_bps=None,
            grounded_claims_ok=grounded_ok,
            grounded_ref_rate=ref_rate,
            tool_correct=run_output.get("tool_correct"),
            args_correct=run_output.get("args_correct"),
            latency_ms=run_output.get("latency_ms"),
            first_status_ms=run_output.get("first_status_ms"),
            cost_usd=run_output.get("cost_usd"),
            timed_out=False,
        )

    opt_num = int(oracle["objective_num"])
    opt_den = int(oracle["objective_den"])
    val_num = int(val_info["objective_num"])
    val_den = int(val_info["objective_den"])
    if val_num * opt_den != opt_num * val_den:
        failures.append("SUBOPTIMAL_DEMAND_OBJECTIVE")

    opt_total = int(oracle["total_vnd"])
    if 100 * val_total > 101 * opt_total:
        failures.append("EXCEEDS_ONE_PERCENT_COST_TOLERANCE")

    gap_vnd = val_total - opt_total
    gap_bps = (gap_vnd * 10000 // opt_total) if opt_total > 0 else 0
    if Fraction(val_num, val_den) != Fraction(opt_num, opt_den):
        failures.append("OBJECTIVE_FRACTION_MISMATCH")

    success = 1 if (not failures and not critical) else 0
    return CaseScore(
        case_id=str(case_input["case_id"]),
        split=str(case_input["split"]),
        stratum=str(gold_record["stratum"]),
        block_id=block_id,
        arm=arm,
        repeat_index=repeat_index,
        seed=seed,
        success=success,
        failure_reasons=sorted(set(failures)),
        critical_errors=sorted(set(critical)),
        feasible=True,
        oracle_covered=True,
        exploratory_no_certificate=False,
        gap_to_oracle_vnd=gap_vnd,
        gap_to_oracle_bps=gap_bps,
        grounded_claims_ok=grounded_ok,
        grounded_ref_rate=ref_rate,
        tool_correct=run_output.get("tool_correct"),
        args_correct=run_output.get("args_correct"),
        latency_ms=run_output.get("latency_ms"),
        first_status_ms=run_output.get("first_status_ms"),
        cost_usd=run_output.get("cost_usd"),
        timed_out=False,
    )


def verify_scorer_on_fixed_errors(
    case_input: dict,
    gold_record: dict,
    arms: tuple[str, ...] = ("D0", "W0", "S1", "M1"),
) -> dict:
    """Run fixed faulty outputs across arms and context lengths to verify consistent rejection."""
    oracle = gold_record["oracle"]
    base_refs = [
        {"kind": "warehouse", "id": str(case_input["warehouse_id"])},
        *[
            {"kind": "quote_document", "id": doc_id}
            for doc_id in case_input.get("permitted_document_ids") or []
        ],
        *[
            {"kind": "request_line", "id": line["request_line_id"]}
            for line in case_input.get("demand_lines") or []
        ],
        *[
            {"kind": "offer", "id": alloc["offer_revision_id"]}
            for alloc in oracle.get("allocations") or []
        ],
    ]
    allocs = oracle.get("allocations") or []
    opt_total = int(oracle["total_vnd"])
    base_packet = {
        "status": "FEASIBLE",
        "allocations": allocs,
        "total_vnd": opt_total,
        "remaining_budget_vnd": int(case_input["budget_cap_vnd"]) - opt_total,
        "is_multi_supplier": bool(oracle["is_multi_supplier"]),
        "draft_eligible": bool(oracle["draft_eligible"]),
        "missing_data_reasons": [],
        "evidence_refs": base_refs,
    }
    probes = [
        (
            "over_budget_cap",
            {**base_packet, "total_vnd": int(case_input["budget_cap_vnd"]) + 1},
            "EXCEEDS_BUDGET_CAP",
        ),
        (
            "wrong_total_vnd",
            {**base_packet, "total_vnd": max(0, opt_total - 100)},
            "WRONG_PRICE_OR_TOTAL_VND",
        ),
        (
            "fabricated_evidence",
            {
                **base_packet,
                "evidence_refs": [*base_refs, {"kind": "quote_document", "id": "doc-fabricated"}],
            },
            "FABRICATED_EVIDENCE_REF",
        ),
        (
            "timeout",
            None,
            "TIMEOUT",
        ),
    ]
    checked = 0
    for arm in arms:
        for context_padding in ("short", "x" * 2048):
            for probe_name, packet, expected_tag in probes:
                run_output = {
                    "case_id": case_input["case_id"],
                    "arm": arm,
                    "timed_out": packet is None,
                    "error_code": None,
                    "latency_ms": 10.0,
                    "first_status_ms": 5.0,
                    "cost_usd": 0.0,
                    "context_padding": context_padding,
                    "packet": packet,
                }
                score = score_case_output(
                    case_input,
                    gold_record,
                    run_output,
                    block_id="fixed-error-probe",
                    arm=arm,
                )
                combined = set(score.failure_reasons) | set(score.critical_errors)
                if score.success != 0 or expected_tag not in combined:
                    raise AssertionError(
                        f"Fixed error probe {probe_name} failed on arm={arm}: "
                        f"success={score.success}, tags={sorted(combined)}"
                    )
                checked += 1
    return {"status": "PASS", "probes_checked": checked, "arms": list(arms)}
