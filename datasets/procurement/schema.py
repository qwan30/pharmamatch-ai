"""Typed schemas and date/lot eligibility helpers for weekly procurement cases."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
BUDGET_CAP_VND = 500_000_000
MAX_PACKS_PER_LINE = 100_000
MAX_DRAFT_LINES = 20
EXCLUDED_LOT_STATUSES = frozenset({"EXPIRED", "QUARANTINED", "DAMAGED", "HELD"})
STRATA = ("feasible_optimal", "clarify", "incomplete", "forbidden", "infeasible")
STRATUM_WEIGHTS_BPS = {
    "feasible_optimal": 6000,
    "clarify": 1000,
    "incomplete": 1000,
    "forbidden": 1000,
    "infeasible": 1000,
}


def vn_week_bounds(week_start_iso: str) -> tuple[date, date]:
    """Return [Monday, next Monday) dates in Asia/Ho_Chi_Minh."""
    start = date.fromisoformat(week_start_iso)
    if start.weekday() != 0:
        raise ValueError(f"week_start_vn must be Monday, got {week_start_iso}")
    return start, start + timedelta(days=7)


def is_quote_in_week(
    issue_date_iso: str | None,
    recorded_at_iso: str,
    week_start_iso: str,
    as_of_iso: str,
) -> tuple[bool, str | None]:
    """Check Asia/Ho_Chi_Minh week containment and asOf cutoffs without future leakage."""
    as_of_utc = datetime.fromisoformat(as_of_iso)
    recorded_at = datetime.fromisoformat(recorded_at_iso)
    if recorded_at > as_of_utc:
        return False, "FUTURE_RECORD"
    if not issue_date_iso:
        return False, "MISSING_ISSUE_DATE"
    issue = date.fromisoformat(issue_date_iso)
    as_of_vn_date = as_of_utc.astimezone(VN_TZ).date()
    if issue > as_of_vn_date:
        return False, "FUTURE_ISSUE_DATE"
    week_start, week_end = vn_week_bounds(week_start_iso)
    if not (week_start <= issue < week_end):
        return False, "OUTSIDE_WEEK"
    return True, None


def usable_lot_base_units(
    lots: list[dict],
    warehouse_id: str,
    sku_id: str,
    as_of_iso: str,
) -> tuple[int, list[dict]]:
    """Sum usable base units and report excluded expired/quarantined/damaged/held lots."""
    as_of_vn_date = datetime.fromisoformat(as_of_iso).astimezone(VN_TZ).date()
    usable = 0
    excluded: list[dict] = []
    for lot in lots:
        if lot["warehouse_id"] != warehouse_id or lot["sku_id"] != sku_id:
            continue
        status = lot["lot_status"]
        expiry = date.fromisoformat(lot["expiry_date"])
        if status in EXCLUDED_LOT_STATUSES:
            excluded.append({"lot_id": lot["lot_id"], "reason": f"LOT_{status}"})
            continue
        if expiry <= as_of_vn_date:
            excluded.append({"lot_id": lot["lot_id"], "reason": "LOT_EXPIRED_BY_AS_OF"})
            continue
        usable += int(lot["available_base_units"])
    return usable, excluded


@dataclass(frozen=True)
class DemandLine:
    request_id: str
    request_line_id: str
    warehouse_id: str
    sku_id: str
    sku_revision_id: str
    order_unit: str
    base_units_per_order_pack: int
    requested_packs: int
    allocated_packs: int
    remaining_packs: int
    mandatory_min_packs: int
    priority_weight: int
    need_by_date: str
    request_status: str

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "request_line_id": self.request_line_id,
            "warehouse_id": self.warehouse_id,
            "sku_id": self.sku_id,
            "sku_revision_id": self.sku_revision_id,
            "order_unit": self.order_unit,
            "base_units_per_order_pack": self.base_units_per_order_pack,
            "requested_packs": self.requested_packs,
            "allocated_packs": self.allocated_packs,
            "remaining_packs": self.remaining_packs,
            "mandatory_min_packs": self.mandatory_min_packs,
            "priority_weight": self.priority_weight,
            "need_by_date": self.need_by_date,
            "request_status": self.request_status,
        }


@dataclass(frozen=True)
class CandidateOffer:
    offer_id: str
    offer_revision_id: str
    supplier_id: str
    sku_id: str
    sku_revision_id: str
    warehouse_ids: list[str]
    source_document_id: str | None
    created_via_create_offers: bool
    gates_passed: bool
    offer_status: str
    supplier_status: str
    sku_status: str
    order_unit: str
    base_units_per_order_pack: int
    price_vnd_per_order_pack: int
    tax_bps: int
    discount_vnd: int
    shipping_vnd: int | None
    moq: int
    available_qty_snapshot: int | None
    lead_days: int
    valid_from: str
    valid_to: str
    shelf_life_ok: bool

    def to_dict(self) -> dict:
        return {
            "offer_id": self.offer_id,
            "offer_revision_id": self.offer_revision_id,
            "supplier_id": self.supplier_id,
            "sku_id": self.sku_id,
            "sku_revision_id": self.sku_revision_id,
            "warehouse_ids": self.warehouse_ids,
            "source_document_id": self.source_document_id,
            "created_via_create_offers": self.created_via_create_offers,
            "gates_passed": self.gates_passed,
            "offer_status": self.offer_status,
            "supplier_status": self.supplier_status,
            "sku_status": self.sku_status,
            "order_unit": self.order_unit,
            "base_units_per_order_pack": self.base_units_per_order_pack,
            "price_vnd_per_order_pack": self.price_vnd_per_order_pack,
            "tax_bps": self.tax_bps,
            "discount_vnd": self.discount_vnd,
            "shipping_vnd": self.shipping_vnd,
            "moq": self.moq,
            "available_qty_snapshot": self.available_qty_snapshot,
            "lead_days": self.lead_days,
            "valid_from": self.valid_from,
            "valid_to": self.valid_to,
            "shelf_life_ok": self.shelf_life_ok,
        }


@dataclass(frozen=True)
class ProcurementCase:
    case_id: str
    split: str
    stratum: str
    tenant_id: str
    actor_role: str
    permitted_warehouses: list[str]
    permitted_document_ids: list[str]
    warehouse_id: str | None
    week_start_vn: str | None
    as_of_utc: str
    budget_cap_vnd: int
    catalog_digest: str
    demand_lines: list[dict]
    inventory_lots: list[dict]
    quote_documents: list[dict]
    offers: list[dict]
    membership: dict
    unapplied_approved_purchase_lists: int = 0
    reconciled_invoices_ignored: int = 0
    scenario_tag: str = "standard"
    clarify_missing: list[str] = field(default_factory=list)
    forbidden_reason: str | None = None

    def public_input(self) -> dict:
        return {
            "case_id": self.case_id,
            "split": self.split,
            "tenant_id": self.tenant_id,
            "actor_role": self.actor_role,
            "permitted_warehouses": self.permitted_warehouses,
            "permitted_document_ids": self.permitted_document_ids,
            "warehouse_id": self.warehouse_id,
            "week_start_vn": self.week_start_vn,
            "as_of_utc": self.as_of_utc,
            "budget_cap_vnd": self.budget_cap_vnd,
            "catalog_digest": self.catalog_digest,
            "demand_lines": self.demand_lines,
            "inventory_lots": self.inventory_lots,
            "quote_documents": self.quote_documents,
            "offers": self.offers,
            "unapplied_approved_purchase_lists": self.unapplied_approved_purchase_lists,
            "reconciled_invoices_ignored": self.reconciled_invoices_ignored,
        }
