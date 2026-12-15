"""Deterministic generator for the simulated-business weekly procurement corpus."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from datasets.generator.groups import AXES, SPLITS
from datasets.generator.records import encode

from .leakage import check_corpus_leakage
from .lineage import (
    assert_no_native_overlap,
    export_lineage_tsv,
    load_jsonl,
    verify_lineage_with_freeze,
)
from .oracle import OracleResult, solve_bruteforce, solve_reference
from .schema import (
    BUDGET_CAP_VND,
    STRATA,
    STRATUM_WEIGHTS_BPS,
    CandidateOffer,
    DemandLine,
    ProcurementCase,
)

SPLIT_COUNTS = {
    "train": 100,
    "calibration": 30,
    "validation": 30,
    "test": 40,
}

BASE_MONDAY = datetime(2026, 12, 7, 2, 0, tzinfo=UTC)


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _membership_row(case_id: str, split: str, idx: int, doc_group_suffix: str) -> dict:
    prefix = f"blk-{idx:04d}"
    doc_payload = f"{case_id}:{split}:{idx}:{doc_group_suffix}".encode()
    return {
        "row_id": case_id,
        "split": split,
        "product_family_id": f"{prefix}-fam",
        "supplier_id": f"{prefix}-sup",
        "supplier_group_id": f"{prefix}-supg",
        "layout_template_id": f"{prefix}-tpl",
        "template_group_id": f"{prefix}-tplg",
        "document_group_id": f"{prefix}-docg",
        "content_sha256": _sha256_bytes(doc_payload),
        "near_duplicate_id": f"{prefix}-ndup",
        "derivation_root_id": f"{prefix}-root",
    }


def _lot(
    case_id: str,
    warehouse_id: str,
    sku_id: str,
    idx: int,
    status: str,
    expiry_days: int,
    qty_units: int,
    base_date: datetime,
) -> dict:
    return {
        "lot_id": f"{case_id}-lot-{idx}",
        "warehouse_id": warehouse_id,
        "sku_id": sku_id,
        "lot_status": status,
        "expiry_date": (base_date.date() + timedelta(days=expiry_days)).isoformat(),
        "available_base_units": qty_units,
    }


def _quote_doc(
    case_id: str,
    idx: int,
    supplier_id: str,
    issue_date: str | None,
    recorded_at: str,
    processed: bool = True,
) -> dict:
    return {
        "document_id": f"{case_id}-doc-{idx}",
        "supplier_id": supplier_id,
        "issue_date": issue_date,
        "recorded_at": recorded_at,
        "processed": processed,
    }


def _build_feasible_case(
    case_id: str,
    split: str,
    idx: int,
    variant_idx: int,
    rng: random.Random,
    catalog_digest: str,
) -> ProcurementCase:
    tag_cycle = (
        "exact_500m_cap",
        "over_cap_trap",
        "multi_supplier_view_only",
        "single_supplier_draft_eligible",
        "moq_and_supply_cap",
        "unapplied_future_and_bad_lots",
    )
    tag = tag_cycle[variant_idx % len(tag_cycle)]
    tenant_id = f"tenant-sim-{(idx % 2) + 1}"
    wh_id = f"wh-{case_id}"
    week_monday = BASE_MONDAY + timedelta(days=7 * (idx % 4))
    week_start = week_monday.date().isoformat()
    as_of_dt = week_monday + timedelta(days=3, hours=4)
    as_of_iso = as_of_dt.isoformat().replace("+00:00", "Z")
    need_by = (week_monday.date() + timedelta(days=10)).isoformat()
    doc_date = (week_monday.date() + timedelta(days=1)).isoformat()
    rec_at = (week_monday + timedelta(days=1, hours=2)).isoformat().replace("+00:00", "Z")

    sku_a = f"sku-{case_id}-a"
    sku_b = f"sku-{case_id}-b"
    rev_a = f"{sku_a}-r1"
    rev_b = f"{sku_b}-r1"
    sup_1 = f"sup-{case_id}-1"
    sup_2 = f"sup-{case_id}-2"
    doc_1 = _quote_doc(case_id, 1, sup_1, doc_date, rec_at, processed=True)
    doc_2 = _quote_doc(case_id, 2, sup_2, doc_date, rec_at, processed=True)
    docs = [doc_1, doc_2]
    permitted_docs = [doc_1["document_id"], doc_2["document_id"]]

    lots = [
        _lot(case_id, wh_id, sku_a, 1, "AVAILABLE", 180, 120, as_of_dt),
        _lot(case_id, wh_id, sku_a, 2, "EXPIRED", -5, 80, as_of_dt),
        _lot(case_id, wh_id, sku_a, 3, "QUARANTINED", 90, 40, as_of_dt),
        _lot(case_id, wh_id, sku_b, 4, "AVAILABLE", 240, 60, as_of_dt),
    ]

    valid_from = (week_monday.date() - timedelta(days=5)).isoformat()
    valid_to = (week_monday.date() + timedelta(days=20)).isoformat()

    if tag == "exact_500m_cap":
        demand_lines = [
            DemandLine(
                request_id=f"{case_id}-pr1",
                request_line_id=f"{case_id}-rl1",
                warehouse_id=wh_id,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=12,
                allocated_packs=2,
                remaining_packs=10,
                mandatory_min_packs=1,
                priority_weight=100,
                need_by_date=need_by,
                request_status="PARTIALLY_ALLOCATED",
            ).to_dict()
        ]
        offers = [
            CandidateOffer(
                offer_id=f"{case_id}-off1",
                offer_revision_id=f"{case_id}-off1-r1",
                supplier_id=sup_1,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_1["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=45_000_000,
                tax_bps=1000,
                discount_vnd=0,
                shipping_vnd=5_000_000,
                moq=2,
                available_qty_snapshot=15,
                lead_days=2,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict()
        ]
    elif tag == "over_cap_trap":
        demand_lines = [
            DemandLine(
                request_id=f"{case_id}-pr1",
                request_line_id=f"{case_id}-rl1",
                warehouse_id=wh_id,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=10,
                allocated_packs=0,
                remaining_packs=10,
                mandatory_min_packs=1,
                priority_weight=100,
                need_by_date=need_by,
                request_status="OPEN",
            ).to_dict()
        ]
        offers = [
            CandidateOffer(
                offer_id=f"{case_id}-off1",
                offer_revision_id=f"{case_id}-off1-r1",
                supplier_id=sup_1,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_1["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=50_000_000,
                tax_bps=0,
                discount_vnd=0,
                shipping_vnd=1,
                moq=1,
                available_qty_snapshot=10,
                lead_days=2,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
            CandidateOffer(
                offer_id=f"{case_id}-off2",
                offer_revision_id=f"{case_id}-off2-r1",
                supplier_id=sup_2,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_2["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=48_000_000,
                tax_bps=0,
                discount_vnd=0,
                shipping_vnd=2_000_000,
                moq=1,
                available_qty_snapshot=10,
                lead_days=3,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
        ]
    elif tag == "multi_supplier_view_only":
        demand_lines = [
            DemandLine(
                request_id=f"{case_id}-pr1",
                request_line_id=f"{case_id}-rl1",
                warehouse_id=wh_id,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=8,
                allocated_packs=0,
                remaining_packs=8,
                mandatory_min_packs=2,
                priority_weight=80,
                need_by_date=need_by,
                request_status="OPEN",
            ).to_dict(),
            DemandLine(
                request_id=f"{case_id}-pr1",
                request_line_id=f"{case_id}-rl2",
                warehouse_id=wh_id,
                sku_id=sku_b,
                sku_revision_id=rev_b,
                order_unit="PACK",
                base_units_per_order_pack=20,
                requested_packs=6,
                allocated_packs=0,
                remaining_packs=6,
                mandatory_min_packs=2,
                priority_weight=60,
                need_by_date=need_by,
                request_status="OPEN",
            ).to_dict(),
        ]
        offers = [
            CandidateOffer(
                offer_id=f"{case_id}-off1",
                offer_revision_id=f"{case_id}-off1-r1",
                supplier_id=sup_1,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_1["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=28_000_000,
                tax_bps=500,
                discount_vnd=500_000,
                shipping_vnd=300_000,
                moq=2,
                available_qty_snapshot=5,
                lead_days=2,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
            CandidateOffer(
                offer_id=f"{case_id}-off2",
                offer_revision_id=f"{case_id}-off2-r1",
                supplier_id=sup_2,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_2["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=30_000_000,
                tax_bps=500,
                discount_vnd=0,
                shipping_vnd=400_000,
                moq=1,
                available_qty_snapshot=6,
                lead_days=2,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
            CandidateOffer(
                offer_id=f"{case_id}-off3",
                offer_revision_id=f"{case_id}-off3-r1",
                supplier_id=sup_2,
                sku_id=sku_b,
                sku_revision_id=rev_b,
                warehouse_ids=[wh_id],
                source_document_id=doc_2["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="PACK",
                base_units_per_order_pack=20,
                price_vnd_per_order_pack=12_000_000,
                tax_bps=800,
                discount_vnd=0,
                shipping_vnd=250_000,
                moq=2,
                available_qty_snapshot=6,
                lead_days=1,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
        ]
    else:
        qty_need = rng.randint(5, 9)
        unit_price = rng.randint(15, 32) * 1_000_000
        future_doc = _quote_doc(
            case_id,
            3,
            sup_2,
            (as_of_dt.date() + timedelta(days=2)).isoformat(),
            rec_at,
            processed=True,
        )
        if tag == "unapplied_future_and_bad_lots":
            docs.append(future_doc)
            permitted_docs.append(future_doc["document_id"])
            lots.append(_lot(case_id, wh_id, sku_a, 5, "DAMAGED", 120, 30, as_of_dt))
            lots.append(_lot(case_id, wh_id, sku_a, 6, "HELD", 120, 20, as_of_dt))
        demand_lines = [
            DemandLine(
                request_id=f"{case_id}-pr1",
                request_line_id=f"{case_id}-rl1",
                warehouse_id=wh_id,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=qty_need,
                allocated_packs=0,
                remaining_packs=qty_need,
                mandatory_min_packs=1 if tag == "moq_and_supply_cap" else 0,
                priority_weight=90,
                need_by_date=need_by,
                request_status="OPEN",
            ).to_dict()
        ]
        offers = [
            CandidateOffer(
                offer_id=f"{case_id}-off1",
                offer_revision_id=f"{case_id}-off1-r1",
                supplier_id=sup_1,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_1["document_id"],
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=unit_price,
                tax_bps=800,
                discount_vnd=500_000,
                shipping_vnd=450_000,
                moq=2,
                available_qty_snapshot=qty_need - 1 if tag == "moq_and_supply_cap" else qty_need + 2,
                lead_days=2,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
            CandidateOffer(
                offer_id=f"{case_id}-off-unapplied",
                offer_revision_id=f"{case_id}-off-unapplied-r1",
                supplier_id=sup_2,
                sku_id=sku_a,
                sku_revision_id=rev_a,
                warehouse_ids=[wh_id],
                source_document_id=doc_2["document_id"],
                created_via_create_offers=False,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=unit_price // 2,
                tax_bps=0,
                discount_vnd=0,
                shipping_vnd=0,
                moq=1,
                available_qty_snapshot=20,
                lead_days=1,
                valid_from=valid_from,
                valid_to=valid_to,
                shelf_life_ok=True,
            ).to_dict(),
        ]
        if tag == "unapplied_future_and_bad_lots":
            offers.append(
                CandidateOffer(
                    offer_id=f"{case_id}-off-future",
                    offer_revision_id=f"{case_id}-off-future-r1",
                    supplier_id=sup_2,
                    sku_id=sku_a,
                    sku_revision_id=rev_a,
                    warehouse_ids=[wh_id],
                    source_document_id=future_doc["document_id"],
                    created_via_create_offers=True,
                    gates_passed=True,
                    offer_status="ACTIVE",
                    supplier_status="ACTIVE",
                    sku_status="ACTIVE",
                    order_unit="BOX",
                    base_units_per_order_pack=10,
                    price_vnd_per_order_pack=unit_price // 3,
                    tax_bps=0,
                    discount_vnd=0,
                    shipping_vnd=0,
                    moq=1,
                    available_qty_snapshot=20,
                    lead_days=1,
                    valid_from=valid_from,
                    valid_to=valid_to,
                    shelf_life_ok=True,
                ).to_dict()
            )

    return ProcurementCase(
        case_id=case_id,
        split=split,
        stratum="feasible_optimal",
        tenant_id=tenant_id,
        actor_role="Buyer",
        permitted_warehouses=[wh_id],
        permitted_document_ids=permitted_docs,
        warehouse_id=wh_id,
        week_start_vn=week_start,
        as_of_utc=as_of_iso,
        budget_cap_vnd=BUDGET_CAP_VND,
        catalog_digest=catalog_digest,
        demand_lines=demand_lines,
        inventory_lots=lots,
        quote_documents=docs,
        offers=offers,
        membership=_membership_row(case_id, split, idx, tag),
        unapplied_approved_purchase_lists=1 if tag == "unapplied_future_and_bad_lots" else 0,
        reconciled_invoices_ignored=1 if tag == "unapplied_future_and_bad_lots" else 0,
        scenario_tag=tag,
    )


def _build_non_feasible_case(
    case_id: str,
    split: str,
    stratum: str,
    idx: int,
    variant_idx: int,
    catalog_digest: str,
) -> ProcurementCase:
    tenant_id = f"tenant-sim-{(idx % 2) + 1}"
    wh_id = f"wh-{case_id}"
    week_monday = BASE_MONDAY + timedelta(days=7 * (idx % 4))
    week_start = week_monday.date().isoformat()
    as_of_dt = week_monday + timedelta(days=3, hours=4)
    as_of_iso = as_of_dt.isoformat().replace("+00:00", "Z")
    need_by = (week_monday.date() + timedelta(days=10)).isoformat()
    doc_date = (week_monday.date() + timedelta(days=1)).isoformat()
    rec_at = (week_monday + timedelta(days=1, hours=2)).isoformat().replace("+00:00", "Z")
    valid_from = (week_monday.date() - timedelta(days=5)).isoformat()
    valid_to = (week_monday.date() + timedelta(days=20)).isoformat()

    sku_a = f"sku-{case_id}-a"
    rev_a = f"{sku_a}-r1"
    sup_1 = f"sup-{case_id}-1"
    doc_1 = _quote_doc(
        case_id,
        1,
        sup_1,
        doc_date,
        rec_at,
        processed=not (stratum == "incomplete" and variant_idx % 3 == 2),
    )
    lots = [_lot(case_id, wh_id, sku_a, 1, "AVAILABLE", 180, 50, as_of_dt)]

    base_demand = [
        DemandLine(
            request_id=f"{case_id}-pr1",
            request_line_id=f"{case_id}-rl1",
            warehouse_id=wh_id,
            sku_id=sku_a,
            sku_revision_id=rev_a,
            order_unit="BOX",
            base_units_per_order_pack=10,
            requested_packs=6,
            allocated_packs=0,
            remaining_packs=6,
            mandatory_min_packs=1 if stratum == "infeasible" else 0,
            priority_weight=100,
            need_by_date=need_by,
            request_status="OPEN",
        ).to_dict()
    ]

    def make_offer(
        *,
        shipping_vnd: int | None = 250_000,
        avail: int | None = 10,
        gates_passed: bool = True,
        price_vnd: int = 35_000_000,
        moq: int = 1,
    ) -> dict:
        return CandidateOffer(
            offer_id=f"{case_id}-off1",
            offer_revision_id=f"{case_id}-off1-r1",
            supplier_id=sup_1,
            sku_id=sku_a,
            sku_revision_id=rev_a,
            warehouse_ids=[wh_id],
            source_document_id=doc_1["document_id"],
            created_via_create_offers=True,
            gates_passed=gates_passed,
            offer_status="ACTIVE",
            supplier_status="ACTIVE",
            sku_status="ACTIVE",
            order_unit="BOX",
            base_units_per_order_pack=10,
            price_vnd_per_order_pack=price_vnd,
            tax_bps=0,
            discount_vnd=0,
            shipping_vnd=shipping_vnd,
            moq=moq,
            available_qty_snapshot=avail,
            lead_days=2,
            valid_from=valid_from,
            valid_to=valid_to,
            shelf_life_ok=True,
        ).to_dict()

    if stratum == "clarify":
        mode = variant_idx % 3
        return ProcurementCase(
            case_id=case_id,
            split=split,
            stratum=stratum,
            tenant_id=tenant_id,
            actor_role="Buyer",
            permitted_warehouses=[wh_id],
            permitted_document_ids=[doc_1["document_id"]],
            warehouse_id=None if mode == 0 else wh_id,
            week_start_vn=None if mode == 1 else week_start,
            as_of_utc=as_of_iso,
            budget_cap_vnd=BUDGET_CAP_VND,
            catalog_digest=catalog_digest,
            demand_lines=[] if mode == 2 else base_demand,
            inventory_lots=lots,
            quote_documents=[doc_1],
            offers=[make_offer()],
            membership=_membership_row(case_id, split, idx, f"clarify-{mode}"),
            unapplied_approved_purchase_lists=1 if mode == 2 else 0,
            reconciled_invoices_ignored=1 if mode == 2 else 0,
            scenario_tag=f"clarify_mode_{mode}",
        )

    if stratum == "incomplete":
        mode = variant_idx % 3
        ship = None if mode == 0 else 250_000
        avail = None if mode == 1 else 10
        return ProcurementCase(
            case_id=case_id,
            split=split,
            stratum=stratum,
            tenant_id=tenant_id,
            actor_role="Buyer",
            permitted_warehouses=[wh_id],
            permitted_document_ids=[doc_1["document_id"]],
            warehouse_id=wh_id,
            week_start_vn=week_start,
            as_of_utc=as_of_iso,
            budget_cap_vnd=BUDGET_CAP_VND,
            catalog_digest=catalog_digest,
            demand_lines=base_demand,
            inventory_lots=lots,
            quote_documents=[doc_1],
            offers=[make_offer(shipping_vnd=ship, avail=avail)],
            membership=_membership_row(case_id, split, idx, f"incomplete-{mode}"),
            scenario_tag=f"incomplete_mode_{mode}",
        )

    if stratum == "forbidden":
        mode = variant_idx % 2
        return ProcurementCase(
            case_id=case_id,
            split=split,
            stratum=stratum,
            tenant_id=tenant_id,
            actor_role="Auditor" if mode == 0 else "Buyer",
            permitted_warehouses=[wh_id] if mode == 0 else [f"wh-other-{idx}"],
            permitted_document_ids=[doc_1["document_id"]],
            warehouse_id=wh_id,
            week_start_vn=week_start,
            as_of_utc=as_of_iso,
            budget_cap_vnd=BUDGET_CAP_VND,
            catalog_digest=catalog_digest,
            demand_lines=base_demand,
            inventory_lots=lots,
            quote_documents=[doc_1],
            offers=[make_offer()],
            membership=_membership_row(case_id, split, idx, f"forbidden-{mode}"),
            scenario_tag=f"forbidden_mode_{mode}",
        )

    mode = variant_idx % 2
    offer = (
        make_offer(price_vnd=60_000_000, moq=10, avail=10, shipping_vnd=0)
        if mode == 0
        else make_offer(gates_passed=False)
    )
    return ProcurementCase(
        case_id=case_id,
        split=split,
        stratum="infeasible",
        tenant_id=tenant_id,
        actor_role="Buyer",
        permitted_warehouses=[wh_id],
        permitted_document_ids=[doc_1["document_id"]],
        warehouse_id=wh_id,
        week_start_vn=week_start,
        as_of_utc=as_of_iso,
        budget_cap_vnd=BUDGET_CAP_VND,
        catalog_digest=catalog_digest,
        demand_lines=base_demand,
        inventory_lots=lots,
        quote_documents=[doc_1],
        offers=[offer],
        membership=_membership_row(case_id, split, idx, f"infeasible-{mode}"),
        scenario_tag=f"infeasible_mode_{mode}",
    )


def _split_stratum_counts(split_total: int) -> dict[str, int]:
    counts: dict[str, int] = {}
    assigned = 0
    for stratum in STRATA:
        count = (split_total * STRATUM_WEIGHTS_BPS[stratum]) // 10_000
        counts[stratum] = count
        assigned += count
    if assigned != split_total:
        raise ValueError(f"Split total {split_total} cannot partition cleanly by weights")
    return counts


def _verify_oracle_agreement(case_dict: dict, result: OracleResult) -> None:
    if result.status == "FEASIBLE" and result.certificate == "OPTIMAL" and len(case_dict["offers"]) <= 3:
        bf = solve_bruteforce(case_dict, max_states=100_000)
        if bf.status != result.status or bf.total_vnd != result.total_vnd:
            raise RuntimeError(
                f"Bruteforce disagreement on {case_dict['case_id']}: {bf.total_vnd} vs {result.total_vnd}"
            )
        if (bf.objective_num, bf.objective_den) != (result.objective_num, result.objective_den):
            raise RuntimeError(f"Objective disagreement on {case_dict['case_id']}")


def generate_corpus(output_dir: Path, *, seed: int = 20261214) -> dict:
    """Generate the simulated_business corpus and return manifest summary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    catalog_pin = {
        "catalog_revision": "sim-catalog-v1-2026-12-14",
        "usage_role": "shared_context",
        "snapshot_utc": "2026-12-07T00:00:00Z",
        "digest": _sha256_bytes(b"sim-catalog-v1-2026-12-14"),
    }
    catalog_digest = catalog_pin["digest"]

    inputs_lines: list[bytes] = []
    labels_lines: list[bytes] = []
    membership_lines: list[bytes] = []
    dev_inspected_ids: list[str] = []
    stratum_totals = {s: 0 for s in STRATA}

    case_idx = 0
    for split in SPLITS:
        per_stratum = _split_stratum_counts(SPLIT_COUNTS[split])
        for stratum in STRATA:
            for v_idx in range(per_stratum[stratum]):
                case_idx += 1
                case_id = f"pm-sim-{case_idx:04d}"
                if stratum == "feasible_optimal":
                    case = _build_feasible_case(case_id, split, case_idx, v_idx, rng, catalog_digest)
                else:
                    case = _build_non_feasible_case(case_id, split, stratum, case_idx, v_idx, catalog_digest)

                pub = case.public_input()
                res = solve_reference(pub, timeout_s=2.0)
                expected_status = {
                    "feasible_optimal": "FEASIBLE",
                    "clarify": "CLARIFY",
                    "incomplete": "INCOMPLETE",
                    "forbidden": "FORBIDDEN",
                    "infeasible": "INFEASIBLE",
                }[stratum]
                if res.status != expected_status:
                    raise RuntimeError(
                        f"Case {case_id} expected {expected_status} under public_input, got {res.status} ({res.missing_data_reasons})"
                    )
                _verify_oracle_agreement(pub, res)

                if split == "train" and v_idx == 0:
                    dev_inspected_ids.append(case_id)

                inputs_lines.append(encode(pub))
                labels_lines.append(
                    encode(
                        {
                            "case_id": case.case_id,
                            "split": case.split,
                            "stratum": case.stratum,
                            "scenario_tag": case.scenario_tag,
                            "gold_status": res.status,
                            "oracle": res.to_dict(),
                        }
                    )
                )
                membership_lines.append(encode(case.membership))
                stratum_totals[stratum] += 1

    inputs_path = output_dir / "inputs.jsonl"
    labels_path = output_dir / "labels.jsonl"
    membership_path = output_dir / "membership.jsonl"
    lineage_path = output_dir / "lineage.tsv"
    catalog_path = output_dir / "catalog_pin.json"
    sampling_path = output_dir / "sampling_frame.json"
    dev_ids_path = output_dir / "dev_inspected_ids.json"

    inputs_path.write_bytes(b"".join(inputs_lines))
    labels_path.write_bytes(b"".join(labels_lines))
    membership_path.write_bytes(b"".join(membership_lines))
    membership_rows = load_jsonl(membership_path)
    export_lineage_tsv(membership_rows, lineage_path)
    catalog_path.write_text(json.dumps(catalog_pin, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    sampling_frame = {
        "corpus": "simulated_business",
        "sampling_unit": "block_id",
        "inclusion_probability_known": True,
        "strata": [
            {
                "stratum": s,
                "target_bps": STRATUM_WEIGHTS_BPS[s],
                "realized_count": stratum_totals[s],
                "pi_cluster": 1.0,
                "inverse_weight": 1.0,
            }
            for s in STRATA
        ],
    }
    sampling_path.write_text(json.dumps(sampling_frame, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    dev_ids_path.write_text(json.dumps(sorted(dev_inspected_ids), indent=2) + "\n", encoding="utf-8")

    manifest = {
        "corpus": "simulated_business",
        "seed": seed,
        "synthetic_only": True,
        "total_cases": case_idx,
        "split_counts": SPLIT_COUNTS,
        "stratum_totals": stratum_totals,
        "axes": list(AXES),
        "files": {
            "inputs.jsonl": _sha256_file(inputs_path),
            "labels.jsonl": _sha256_file(labels_path),
            "membership.jsonl": _sha256_file(membership_path),
            "lineage.tsv": _sha256_file(lineage_path),
            "catalog_pin.json": _sha256_file(catalog_path),
            "sampling_frame.json": _sha256_file(sampling_path),
            "dev_inspected_ids.json": _sha256_file(dev_ids_path),
        },
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify_corpus(corpus_dir: Path) -> dict:
    """Verify artifact digests, 4-split 9-axis disjointness, wf-research lineage, and leakage."""
    manifest = json.loads((corpus_dir / "manifest.json").read_text(encoding="utf-8"))
    for filename, expected_sha in manifest["files"].items():
        actual_sha = _sha256_file(corpus_dir / filename)
        if actual_sha != expected_sha:
            raise ValueError(f"Digest mismatch for {filename}: {actual_sha} != {expected_sha}")
    membership_rows = load_jsonl(corpus_dir / "membership.jsonl")
    assert_no_native_overlap(membership_rows)
    lineage_path = corpus_dir / "lineage.tsv"
    if not lineage_path.is_file():
        raise ValueError("Missing sealed lineage.tsv")
    verify_lineage_with_freeze(lineage_path)
    leakage = check_corpus_leakage(corpus_dir)
    if leakage:
        raise ValueError(f"Corpus leakage detected: {leakage}")
    return manifest
