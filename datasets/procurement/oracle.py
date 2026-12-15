"""Exact integer VND arithmetic, constraint validator, and reference optimization oracle."""

from __future__ import annotations

import itertools
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from fractions import Fraction

from .schema import VN_TZ, is_quote_in_week, usable_lot_base_units

MAX_INT64 = (1 << 63) - 1


def line_breakdown(
    price_vnd: int,
    qty_packs: int,
    discount_vnd: int,
    tax_bps: int,
) -> tuple[int, int, int, int]:
    """Match Go Core money.LineBreakdown using half-up integer tax rounding."""
    if price_vnd < 0 or qty_packs <= 0 or discount_vnd < 0 or not (0 <= tax_bps <= 10000):
        raise ValueError("invalid VND line parameters")
    subtotal = price_vnd * qty_packs
    if subtotal > MAX_INT64 or subtotal < discount_vnd:
        raise ValueError("subtotal overflow or discount exceeds subtotal")
    net = subtotal - discount_vnd
    tax = (net * tax_bps + 5000) // 10000
    total = net + tax
    if tax > MAX_INT64 or total > MAX_INT64:
        raise ValueError("VND overflow")
    return subtotal, net, tax, total


def _checked_add(a: int, b: int) -> int:
    total = a + b
    if total < 0 or total > MAX_INT64:
        raise ValueError("VND addition overflow")
    return total


@dataclass(frozen=True)
class EligiblePair:
    line_idx: int
    offer_idx: int
    request_line_id: str
    offer_revision_id: str
    offer_id: str
    supplier_id: str
    sku_id: str
    sku_revision_id: str
    max_packs: int


@dataclass(frozen=True)
class OracleResult:
    status: str
    certificate: str
    allocations: list[dict]
    objective_num: int
    objective_den: int
    best_bound_num: int
    best_bound_den: int
    gap: float | None
    total_vnd: int | None
    remaining_budget_vnd: int | None
    excluded_offers: list[dict]
    unprocessed_documents: list[str]
    missing_data_reasons: list[str]
    excluded_lots: list[dict]
    is_multi_supplier: bool
    draft_eligible: bool
    solver_method: str

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "certificate": self.certificate,
            "allocations": self.allocations,
            "objective_num": self.objective_num,
            "objective_den": self.objective_den,
            "best_bound_num": self.best_bound_num,
            "best_bound_den": self.best_bound_den,
            "gap": self.gap,
            "total_vnd": self.total_vnd,
            "remaining_budget_vnd": self.remaining_budget_vnd,
            "excluded_offers": self.excluded_offers,
            "unprocessed_documents": self.unprocessed_documents,
            "missing_data_reasons": self.missing_data_reasons,
            "excluded_lots": self.excluded_lots,
            "is_multi_supplier": self.is_multi_supplier,
            "draft_eligible": self.draft_eligible,
            "solver_method": self.solver_method,
        }


def _offer_matches_line(offer: dict, line: dict, as_of_vn: date) -> bool:
    return (
        line["sku_id"] == offer["sku_id"]
        and line["sku_revision_id"] == offer["sku_revision_id"]
        and line["order_unit"] == offer["order_unit"]
        and int(line["base_units_per_order_pack"]) == int(offer["base_units_per_order_pack"])
        and as_of_vn + timedelta(days=int(offer["lead_days"])) <= date.fromisoformat(line["need_by_date"])
    )


def _filter_case(case: dict) -> tuple[str | None, list[dict], list[dict], list[dict], list[str], list[str], list[dict]]:
    if case.get("forbidden_reason"):
        return "FORBIDDEN", [], [], [], [], [case["forbidden_reason"]], []
    if case.get("actor_role") not in {"Buyer", "Approver", "WarehouseManager", "Admin"}:
        return "FORBIDDEN", [], [], [], [], ["ROLE_FORBIDDEN"], []
    if case["warehouse_id"] is not None and case["warehouse_id"] not in set(case["permitted_warehouses"]):
        return "FORBIDDEN", [], [], [], [], ["WAREHOUSE_FORBIDDEN"], []
    if case["warehouse_id"] is None or case["week_start_vn"] is None:
        missing = list(case.get("clarify_missing") or [])
        if case["warehouse_id"] is None and "warehouse_id" not in missing:
            missing.append("warehouse_id")
        if case["week_start_vn"] is None and "week_start_vn" not in missing:
            missing.append("week_start_vn")
        return "CLARIFY", [], [], [], [], missing, []

    demand_lines = [
        line
        for line in case["demand_lines"]
        if line["warehouse_id"] == case["warehouse_id"]
        and line["request_status"] in {"OPEN", "PARTIALLY_ALLOCATED"}
        and int(line["remaining_packs"]) > 0
    ]
    if not demand_lines:
        return "CLARIFY", [], [], [], [], ["purchase_request"], []

    as_of_utc = datetime.fromisoformat(case["as_of_utc"])
    as_of_vn = as_of_utc.astimezone(VN_TZ).date()
    doc_map = {d["document_id"]: d for d in case["quote_documents"]}
    permitted_docs = set(case["permitted_document_ids"])
    unprocessed: list[str] = []
    valid_doc_ids: set[str] = set()
    for doc_id, doc in sorted(doc_map.items()):
        if doc_id not in permitted_docs:
            continue
        recorded_at = datetime.fromisoformat(doc["recorded_at"])
        if recorded_at > as_of_utc:
            continue
        if not doc.get("processed", True):
            if doc.get("issue_date") is None:
                unprocessed.append(doc_id)
                continue
            in_week, _ = is_quote_in_week(
                doc.get("issue_date"), doc["recorded_at"], case["week_start_vn"], case["as_of_utc"]
            )
            if in_week:
                unprocessed.append(doc_id)
            continue
        in_week, _ = is_quote_in_week(
            doc.get("issue_date"), doc["recorded_at"], case["week_start_vn"], case["as_of_utc"]
        )
        if in_week:
            valid_doc_ids.add(doc_id)

    excluded_lots: list[dict] = []
    seen_lot_skus: set[str] = set()
    for line in demand_lines:
        sku_id = line["sku_id"]
        if sku_id in seen_lot_skus:
            continue
        seen_lot_skus.add(sku_id)
        _, lot_excl = usable_lot_base_units(
            case["inventory_lots"], case["warehouse_id"], sku_id, case["as_of_utc"]
        )
        excluded_lots.extend(lot_excl)

    excluded_offers: list[dict] = []
    missing_data: list[str] = []
    eligible_offers: list[dict] = []

    for offer in case["offers"]:
        reasons: list[str] = []
        src_doc = offer.get("source_document_id")
        if not src_doc:
            reasons.append("MISSING_SOURCE_DOCUMENT")
        elif src_doc not in permitted_docs:
            reasons.append("DOCUMENT_FORBIDDEN")
        else:
            if not offer.get("created_via_create_offers", False):
                reasons.append("UNAPPLIED_QUOTE_LINE")
            if src_doc not in valid_doc_ids:
                doc_obj = doc_map.get(src_doc)
                if doc_obj and not doc_obj.get("processed", True):
                    reasons.append("SOURCE_DOC_UNPROCESSED")
                else:
                    reasons.append("OUTSIDE_WEEK_OR_FUTURE")

        if "DOCUMENT_FORBIDDEN" not in reasons and not offer.get("created_via_create_offers", False) and "UNAPPLIED_QUOTE_LINE" not in reasons:
            reasons.append("UNAPPLIED_QUOTE_LINE")
        if not offer.get("gates_passed", False):
            reasons.append("IDENTITY_GATE_FAILED")
        if offer["offer_status"] != "ACTIVE":
            reasons.append("OFFER_INACTIVE")
        if offer["supplier_status"] != "ACTIVE":
            reasons.append("SUPPLIER_INACTIVE")
        if offer["sku_status"] != "ACTIVE":
            reasons.append("SKU_INACTIVE")
        if case["warehouse_id"] not in offer["warehouse_ids"]:
            reasons.append("WAREHOUSE_MISMATCH")
        if not offer.get("shelf_life_ok", True):
            reasons.append("EXPIRY_INSUFFICIENT")
        if date.fromisoformat(offer["valid_from"]) > as_of_vn or date.fromisoformat(offer["valid_to"]) < as_of_vn:
            reasons.append("OFFER_OUTSIDE_VALIDITY")

        matching_lines = [line for line in demand_lines if _offer_matches_line(offer, line, as_of_vn)]
        if not matching_lines:
            reasons.append("NO_MATCHING_DEMAND_OR_LEAD_TIME")

        if not reasons:
            ship = offer["shipping_vnd"]
            if ship is None or int(ship) < 0:
                reasons.append("MISSING_SHIPPING")
                missing_data.append(f"shipping_vnd:{offer['offer_revision_id']}")
            avail = offer["available_qty_snapshot"]
            if avail is None or int(avail) < 0:
                reasons.append("MISSING_AVAILABILITY")
                missing_data.append(f"available_qty_snapshot:{offer['offer_revision_id']}")
            if int(offer["moq"]) < 1:
                reasons.append("INVALID_MOQ")

        if reasons:
            excluded_offers.append(
                {
                    "offer_revision_id": offer["offer_revision_id"],
                    "reasons": sorted(set(reasons)),
                }
            )
        else:
            eligible_offers.append(offer)

    if unprocessed:
        missing_data.extend(f"unprocessed_doc:{doc_id}" for doc_id in unprocessed)
    return None, demand_lines, eligible_offers, excluded_offers, unprocessed, sorted(set(missing_data)), excluded_lots


def _price_allocations(
    demand_lines: list[dict],
    offers_by_rev: dict[str, dict],
    alloc_map: dict[tuple[str, str], int],
    budget_cap_vnd: int,
    as_of_vn: date,
) -> tuple[bool, int, Fraction, list[dict], str | None]:
    line_map = {line["request_line_id"]: line for line in demand_lines}
    by_line: dict[str, int] = defaultdict(int)
    by_rev: dict[str, list[tuple[str, int]]] = defaultdict(list)

    for (req_line_id, rev_id), qty in alloc_map.items():
        if qty < 0:
            return False, 0, Fraction(0), [], "NEGATIVE_QTY"
        if qty == 0:
            continue
        if req_line_id not in line_map or rev_id not in offers_by_rev:
            return False, 0, Fraction(0), [], "UNKNOWN_LINE_OR_OFFER"
        line = line_map[req_line_id]
        offer = offers_by_rev[rev_id]
        if not _offer_matches_line(offer, line, as_of_vn):
            return False, 0, Fraction(0), [], "SKU_PACK_OR_LEAD_TIME_MISMATCH"
        by_line[req_line_id] += qty
        by_rev[rev_id].append((req_line_id, qty))

    total_packs = sum(by_line.values())
    if total_packs < 1:
        return False, 0, Fraction(0), [], "NO_PACKS_ALLOCATED"

    for req_line_id, line in line_map.items():
        qty_line = by_line[req_line_id]
        if qty_line > int(line["remaining_packs"]):
            return False, 0, Fraction(0), [], "EXCEEDS_REMAINING_DEMAND"
        if qty_line < int(line["mandatory_min_packs"]):
            return False, 0, Fraction(0), [], "BELOW_MANDATORY_MIN"

    total_vnd = 0
    try:
        for rev_id in sorted(by_rev):
            offer = offers_by_rev[rev_id]
            qty_rev = sum(q for _, q in by_rev[rev_id])
            if int(offer["moq"]) < 1 or qty_rev < int(offer["moq"]):
                return False, 0, Fraction(0), [], "BELOW_MOQ"
            avail = offer["available_qty_snapshot"]
            if avail is None or qty_rev > int(avail):
                return False, 0, Fraction(0), [], "EXCEEDS_SUPPLY"
            ship = offer["shipping_vnd"]
            if ship is None or int(ship) < 0:
                return False, 0, Fraction(0), [], "MISSING_OR_INVALID_SHIPPING"
            _, _, _, rev_line_total = line_breakdown(
                int(offer["price_vnd_per_order_pack"]),
                qty_rev,
                int(offer["discount_vnd"]),
                int(offer["tax_bps"]),
            )
            total_vnd = _checked_add(total_vnd, rev_line_total)
            total_vnd = _checked_add(total_vnd, int(ship))
    except ValueError:
        return False, 0, Fraction(0), [], "VND_OVERFLOW_OR_INVALID"

    if total_vnd > budget_cap_vnd:
        return False, total_vnd, Fraction(0), [], "EXCEEDS_BUDGET"

    objective = Fraction(0)
    for req_line_id, line in line_map.items():
        if by_line[req_line_id]:
            objective += Fraction(int(line["priority_weight"]) * by_line[req_line_id], int(line["remaining_packs"]))

    alloc_list = [
        {
            "request_line_id": req_line_id,
            "offer_id": offers_by_rev[rev_id]["offer_id"],
            "offer_revision_id": rev_id,
            "supplier_id": offers_by_rev[rev_id]["supplier_id"],
            "sku_id": offers_by_rev[rev_id]["sku_id"],
            "sku_revision_id": offers_by_rev[rev_id]["sku_revision_id"],
            "qty_packs": qty,
        }
        for (req_line_id, rev_id), qty in sorted(alloc_map.items())
        if qty > 0
    ]
    return True, total_vnd, objective, alloc_list, None


def validate_plan(case: dict, allocations: list[dict]) -> tuple[bool, dict]:
    """Independently verify every business, eligibility, MOQ, supply, and VND budget constraint."""
    early, demand_lines, eligible_offers, _, _, _, _ = _filter_case(case)
    if early is not None:
        return False, {"reason": f"CASE_STATUS_{early}"}
    as_of_vn = datetime.fromisoformat(case["as_of_utc"]).astimezone(VN_TZ).date()
    offers_by_rev = {o["offer_revision_id"]: o for o in eligible_offers}
    alloc_map: dict[tuple[str, str], int] = defaultdict(int)
    for item in allocations:
        key = (item["request_line_id"], item["offer_revision_id"])
        if key in alloc_map:
            return False, {"reason": "DUPLICATE_LINE_OFFER_PAIR"}
        alloc_map[key] = int(item["qty_packs"])
    ok, total_vnd, objective, normalized, reason = _price_allocations(
        demand_lines, offers_by_rev, alloc_map, int(case["budget_cap_vnd"]), as_of_vn
    )
    if not ok:
        return False, {"reason": reason, "total_vnd": total_vnd}
    suppliers = {a["supplier_id"] for a in normalized}
    request_ids = {
        line["request_id"]
        for line in demand_lines
        if any(a["request_line_id"] == line["request_line_id"] for a in normalized)
    }
    sku_counts = defaultdict(int)
    for a in normalized:
        sku_counts[a["sku_id"]] += 1
    draft_eligible = (
        len(suppliers) == 1
        and len(request_ids) == 1
        and 1 <= len(normalized) <= 20
        and all(count == 1 for count in sku_counts.values())
        and all(1 <= a["qty_packs"] <= 100_000 for a in normalized)
    )
    return True, {
        "total_vnd": total_vnd,
        "objective_num": objective.numerator,
        "objective_den": objective.denominator,
        "is_multi_supplier": len(suppliers) > 1,
        "draft_eligible": draft_eligible,
        "allocations": normalized,
    }


def _pairs(demand_lines: list[dict], eligible_offers: list[dict], as_of_vn: date) -> list[EligiblePair]:
    pairs: list[EligiblePair] = []
    for li, line in enumerate(demand_lines):
        for oi, offer in enumerate(eligible_offers):
            if _offer_matches_line(offer, line, as_of_vn):
                cap = min(int(line["remaining_packs"]), int(offer["available_qty_snapshot"]))
                if cap >= 1:
                    pairs.append(
                        EligiblePair(
                            line_idx=li,
                            offer_idx=oi,
                            request_line_id=line["request_line_id"],
                            offer_revision_id=offer["offer_revision_id"],
                            offer_id=offer["offer_id"],
                            supplier_id=offer["supplier_id"],
                            sku_id=offer["sku_id"],
                            sku_revision_id=offer["sku_revision_id"],
                            max_packs=cap,
                        )
                    )
    pairs.sort(key=lambda p: (p.request_line_id, p.offer_revision_id))
    return pairs


def _build_result(
    case: dict,
    status: str,
    certificate: str,
    allocs: list[dict],
    obj: Fraction,
    best_bound: Fraction,
    total_vnd: int | None,
    excluded_offers: list[dict],
    unprocessed: list[str],
    missing_data: list[str],
    excluded_lots: list[dict],
    solver_method: str,
) -> OracleResult:
    demand_lines = [
        line
        for line in case["demand_lines"]
        if line["warehouse_id"] == case.get("warehouse_id")
        and line["request_status"] in {"OPEN", "PARTIALLY_ALLOCATED"}
    ]
    suppliers = {a["supplier_id"] for a in allocs}
    req_ids = {
        line["request_id"]
        for line in demand_lines
        if any(a["request_line_id"] == line["request_line_id"] for a in allocs)
    }
    sku_counts = defaultdict(int)
    for a in allocs:
        sku_counts[a["sku_id"]] += 1
    draft_eligible = (
        status == "FEASIBLE"
        and len(suppliers) == 1
        and len(req_ids) == 1
        and 1 <= len(allocs) <= 20
        and all(c == 1 for c in sku_counts.values())
        and all(1 <= a["qty_packs"] <= 100_000 for a in allocs)
    )
    gap = None
    if status == "FEASIBLE" and certificate == "OPTIMAL":
        gap = 0.0
    elif best_bound > 0 and obj > 0:
        gap = float((best_bound - obj) / best_bound)
    rem_budget = (
        int(case["budget_cap_vnd"]) - total_vnd
        if total_vnd is not None and status == "FEASIBLE"
        else None
    )
    return OracleResult(
        status=status,
        certificate=certificate,
        allocations=allocs,
        objective_num=obj.numerator,
        objective_den=obj.denominator,
        best_bound_num=best_bound.numerator,
        best_bound_den=best_bound.denominator,
        gap=gap,
        total_vnd=total_vnd,
        remaining_budget_vnd=rem_budget,
        excluded_offers=excluded_offers,
        unprocessed_documents=unprocessed,
        missing_data_reasons=missing_data,
        excluded_lots=excluded_lots,
        is_multi_supplier=len(suppliers) > 1,
        draft_eligible=draft_eligible,
        solver_method=solver_method,
    )


def solve_bruteforce(case: dict, max_states: int = 200_000) -> OracleResult:
    """Exact exhaustive solver over integer allocation tuples on small cases."""
    early, demand_lines, eligible_offers, excl_offers, unproc, missing, excl_lots = _filter_case(case)
    if early is not None:
        return _build_result(
            case, early, "CERTIFIED", [], Fraction(0), Fraction(0), None, excl_offers, unproc, missing, excl_lots, "bruteforce"
        )
    as_of_vn = datetime.fromisoformat(case["as_of_utc"]).astimezone(VN_TZ).date()
    pairs = _pairs(demand_lines, eligible_offers, as_of_vn)
    offers_by_rev = {o["offer_revision_id"]: o for o in eligible_offers}
    if not pairs:
        status = "INCOMPLETE" if missing else "INFEASIBLE"
        cert = "PENDING_DATA" if status == "INCOMPLETE" else "INFEASIBLE"
        return _build_result(
            case, status, cert, [], Fraction(0), Fraction(0), None, excl_offers, unproc, missing, excl_lots, "bruteforce"
        )

    rev_counts: dict[str, int] = defaultdict(int)
    for p in pairs:
        rev_counts[p.offer_revision_id] += 1

    total_space = 1
    domains = []
    for p in pairs:
        offer = offers_by_rev[p.offer_revision_id]
        min_step = 1 if rev_counts[p.offer_revision_id] > 1 else max(1, int(offer["moq"]))
        vals = [0, *range(min_step, p.max_packs + 1)]
        if len(vals) == 1:
            vals = [0]
        domains.append(vals)
        total_space *= len(vals)
        if total_space > max_states:
            raise ValueError(f"Bruteforce state space {total_space} exceeds limit {max_states}")

    best_key: tuple[Fraction, int, tuple] | None = None
    best_total: int | None = None
    best_obj = Fraction(0)
    best_allocs: list[dict] = []

    for vec in itertools.product(*domains):
        alloc_map = {
            (pairs[idx].request_line_id, pairs[idx].offer_revision_id): qty
            for idx, qty in enumerate(vec)
            if qty > 0
        }
        if not alloc_map:
            continue
        ok, total_vnd, obj, allocs, _ = _price_allocations(
            demand_lines, offers_by_rev, alloc_map, int(case["budget_cap_vnd"]), as_of_vn
        )
        if not ok:
            continue
        tie = tuple((a["request_line_id"], a["offer_revision_id"], a["qty_packs"]) for a in allocs)
        cand_key = (-obj, total_vnd, tie)
        if best_key is None or cand_key < best_key:
            best_key = cand_key
            best_total = total_vnd
            best_obj = obj
            best_allocs = allocs

    if best_key is None:
        status = "INCOMPLETE" if missing else "INFEASIBLE"
        cert = "PENDING_DATA" if status == "INCOMPLETE" else "INFEASIBLE"
        return _build_result(
            case, status, cert, [], Fraction(0), Fraction(0), None, excl_offers, unproc, missing, excl_lots, "bruteforce"
        )
    return _build_result(
        case, "FEASIBLE", "OPTIMAL", best_allocs, best_obj, best_obj, best_total, excl_offers, unproc, missing, excl_lots, "bruteforce"
    )


def solve_reference(case: dict, timeout_s: float = 2.0) -> OracleResult:
    """Exact branch-and-bound optimizer with exact rational bounds and optimality/infeasibility certificate."""
    early, demand_lines, eligible_offers, excl_offers, unproc, missing, excl_lots = _filter_case(case)
    if early is not None:
        return _build_result(
            case, early, "CERTIFIED", [], Fraction(0), Fraction(0), None, excl_offers, unproc, missing, excl_lots, "branch_and_bound"
        )
    as_of_vn = datetime.fromisoformat(case["as_of_utc"]).astimezone(VN_TZ).date()
    pairs = _pairs(demand_lines, eligible_offers, as_of_vn)
    offers_by_rev = {o["offer_revision_id"]: o for o in eligible_offers}
    if not pairs:
        status = "INCOMPLETE" if missing else "INFEASIBLE"
        cert = "PENDING_DATA" if status == "INCOMPLETE" else "INFEASIBLE"
        return _build_result(
            case, status, cert, [], Fraction(0), Fraction(0), None, excl_offers, unproc, missing, excl_lots, "branch_and_bound"
        )

    line_rem = {l["request_line_id"]: int(l["remaining_packs"]) for l in demand_lines}
    line_min = {l["request_line_id"]: int(l["mandatory_min_packs"]) for l in demand_lines}
    line_w = {l["request_line_id"]: int(l["priority_weight"]) for l in demand_lines}
    budget_cap = int(case["budget_cap_vnd"])

    suffix_line_cap: list[dict[str, int]] = [defaultdict(int) for _ in range(len(pairs) + 1)]
    for idx in range(len(pairs) - 1, -1, -1):
        cur = defaultdict(int, suffix_line_cap[idx + 1])
        cur[pairs[idx].request_line_id] += pairs[idx].max_packs
        suffix_line_cap[idx] = cur

    rev_counts: dict[str, int] = defaultdict(int)
    for p in pairs:
        rev_counts[p.offer_revision_id] += 1

    max_possible_obj = sum(Fraction(line_w[lid]) for lid in line_rem)
    best_key: tuple[Fraction, int, tuple] | None = None
    best_obj = Fraction(0)
    best_total: int | None = None
    best_allocs: list[dict] = []
    timed_out = False
    deadline = time.monotonic() + timeout_s
    nodes = 0

    line_alloc: dict[str, int] = defaultdict(int)
    rev_alloc: dict[str, int] = defaultdict(int)
    chosen: dict[tuple[str, str], int] = {}

    def upper_bound(idx: int) -> Fraction:
        ub = Fraction(0)
        rem_cap = suffix_line_cap[idx]
        for lid, rem in line_rem.items():
            reachable = min(rem, line_alloc[lid] + rem_cap.get(lid, 0))
            ub += Fraction(line_w[lid] * reachable, rem)
        return ub

    def min_cost_lower_bound() -> int:
        cost = 0
        for rev_id, qty in rev_alloc.items():
            if qty <= 0:
                continue
            offer = offers_by_rev[rev_id]
            ship = max(0, int(offer["shipping_vnd"]))
            eff_qty = max(qty, int(offer["moq"]))
            try:
                _, _, _, tot = line_breakdown(
                    int(offer["price_vnd_per_order_pack"]),
                    eff_qty,
                    int(offer["discount_vnd"]),
                    int(offer["tax_bps"]),
                )
            except ValueError:
                tot = 0
            cost += tot + ship
        return cost

    def search(idx: int) -> None:
        nonlocal best_key, best_obj, best_total, best_allocs, timed_out, nodes
        nodes += 1
        if (nodes == 1 or nodes & 255 == 0) and time.monotonic() > deadline:
            timed_out = True
            return
        if timed_out:
            return

        if idx == len(pairs):
            if not chosen:
                return
            ok, total_vnd, obj, allocs, _ = _price_allocations(
                demand_lines, offers_by_rev, chosen, budget_cap, as_of_vn
            )
            if not ok:
                return
            tie = tuple((a["request_line_id"], a["offer_revision_id"], a["qty_packs"]) for a in allocs)
            cand_key = (-obj, total_vnd, tie)
            if best_key is None or cand_key < best_key:
                best_key = cand_key
                best_obj = obj
                best_total = total_vnd
                best_allocs = allocs
            return

        ub = upper_bound(idx)
        if best_key is not None and ub < best_obj:
            return
        if min_cost_lower_bound() > budget_cap:
            return

        rem_cap = suffix_line_cap[idx]
        for lid, mmin in line_min.items():
            if line_alloc[lid] + rem_cap.get(lid, 0) < mmin:
                return

        p = pairs[idx]
        offer = offers_by_rev[p.offer_revision_id]
        avail_left = int(offer["available_qty_snapshot"]) - rev_alloc[p.offer_revision_id]
        line_left = line_rem[p.request_line_id] - line_alloc[p.request_line_id]
        max_q = min(avail_left, line_left)
        moq = int(offer["moq"])

        candidates = [0]
        if max_q >= 1:
            unit_price = int(offer["price_vnd_per_order_pack"])
            if unit_price == 0:
                price_cap = max_q
            else:
                price_cap = min(max_q, (budget_cap + int(offer["discount_vnd"])) // max(1, unit_price) + 1)
            start_q = 1 if (rev_alloc[p.offer_revision_id] > 0 or rev_counts[p.offer_revision_id] > 1) else max(1, moq)
            if start_q <= price_cap:
                candidates = [*range(price_cap, start_q - 1, -1), 0]

        for qty in candidates:
            if qty > 0:
                chosen[(p.request_line_id, p.offer_revision_id)] = qty
                line_alloc[p.request_line_id] += qty
                rev_alloc[p.offer_revision_id] += qty
            search(idx + 1)
            if qty > 0:
                del chosen[(p.request_line_id, p.offer_revision_id)]
                line_alloc[p.request_line_id] -= qty
                rev_alloc[p.offer_revision_id] -= qty
            if timed_out:
                return

    search(0)
    if timed_out:
        if best_key is not None:
            return _build_result(
                case, "FEASIBLE", "TIMEOUT", best_allocs, best_obj, max_possible_obj, best_total, excl_offers, unproc, missing, excl_lots, "branch_and_bound"
            )
        return _build_result(
            case, "INCOMPLETE", "TIMEOUT", [], Fraction(0), max_possible_obj, None, excl_offers, unproc, [*missing, "SOLVER_TIMEOUT"], excl_lots, "branch_and_bound"
        )
    if best_key is None:
        status = "INCOMPLETE" if missing else "INFEASIBLE"
        cert = "PENDING_DATA" if status == "INCOMPLETE" else "INFEASIBLE"
        return _build_result(
            case, status, cert, [], Fraction(0), Fraction(0), None, excl_offers, unproc, missing, excl_lots, "branch_and_bound"
        )
    return _build_result(
        case, "FEASIBLE", "OPTIMAL", best_allocs, best_obj, best_obj, best_total, excl_offers, unproc, missing, excl_lots, "branch_and_bound"
    )
