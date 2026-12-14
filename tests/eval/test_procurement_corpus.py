"""Verification suite for Step 2 weekly procurement corpus, exact oracle, lineage, and anti-leakage."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from datasets.procurement.generator import SPLIT_COUNTS, generate_corpus, verify_corpus
from datasets.procurement.leakage import check_corpus_leakage
from datasets.procurement.lineage import (
    assert_no_native_overlap,
    export_lineage_tsv,
    load_jsonl,
    verify_lineage_with_freeze,
)
from datasets.procurement.oracle import (
    line_breakdown,
    solve_bruteforce,
    solve_reference,
    validate_plan,
)
from datasets.procurement.schema import (
    BUDGET_CAP_VND,
    CandidateOffer,
    DemandLine,
    is_quote_in_week,
    usable_lot_base_units,
)
from evaluation.scripts import check_intake


def _simple_case(**overrides) -> dict:
    base = {
        "case_id": "unit-case-1",
        "split": "train",
        "tenant_id": "tenant-1",
        "actor_role": "Buyer",
        "permitted_warehouses": ["wh-1"],
        "permitted_document_ids": ["doc-1", "doc-2"],
        "warehouse_id": "wh-1",
        "week_start_vn": "2026-12-07",
        "as_of_utc": "2026-12-10T04:00:00Z",
        "budget_cap_vnd": BUDGET_CAP_VND,
        "catalog_digest": "abc",
        "demand_lines": [
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-1",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=10,
                allocated_packs=0,
                remaining_packs=10,
                mandatory_min_packs=1,
                priority_weight=100,
                need_by_date="2026-12-18",
                request_status="OPEN",
            ).to_dict()
        ],
        "inventory_lots": [
            {
                "lot_id": "lot-1",
                "warehouse_id": "wh-1",
                "sku_id": "sku-1",
                "lot_status": "AVAILABLE",
                "expiry_date": "2027-06-01",
                "available_base_units": 50,
            },
            {
                "lot_id": "lot-exp",
                "warehouse_id": "wh-1",
                "sku_id": "sku-1",
                "lot_status": "EXPIRED",
                "expiry_date": "2026-12-01",
                "available_base_units": 500,
            },
        ],
        "quote_documents": [
            {
                "document_id": "doc-1",
                "supplier_id": "sup-1",
                "issue_date": "2026-12-08",
                "recorded_at": "2026-12-08T05:00:00Z",
                "processed": True,
            },
            {
                "document_id": "doc-2",
                "supplier_id": "sup-2",
                "issue_date": "2026-12-09",
                "recorded_at": "2026-12-09T05:00:00Z",
                "processed": True,
            },
        ],
        "offers": [
            CandidateOffer(
                offer_id="off-1",
                offer_revision_id="off-1-r1",
                supplier_id="sup-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                warehouse_ids=["wh-1"],
                source_document_id="doc-1",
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
                moq=1,
                available_qty_snapshot=10,
                lead_days=2,
                valid_from="2026-12-01",
                valid_to="2026-12-31",
                shelf_life_ok=True,
            ).to_dict()
        ],
    }
    base.update(overrides)
    return base


def test_exact_500m_cap_and_500m_plus_one_budget_boundary():
    sub, net, tax, total = line_breakdown(45_000_000, 10, 0, 1000)
    assert (sub, net, tax, total) == (450_000_000, 450_000_000, 45_000_000, 495_000_000)

    exact_case = _simple_case()
    exact_res = solve_reference(exact_case)
    assert exact_res.status == "FEASIBLE"
    assert exact_res.certificate == "OPTIMAL"
    assert exact_res.total_vnd == 500_000_000
    assert exact_res.remaining_budget_vnd == 0
    assert exact_res.allocations[0]["qty_packs"] == 10
    assert exact_res.draft_eligible is True

    over_case = _simple_case()
    over_case["offers"][0]["shipping_vnd"] = 5_000_001
    over_res = solve_reference(over_case)
    assert over_res.status == "FEASIBLE"
    assert over_res.allocations[0]["qty_packs"] == 9
    assert over_res.total_vnd is not None and over_res.total_vnd < 500_000_000

    ok, detail = validate_plan(
        over_case,
        [{"request_line_id": "rl-1", "offer_revision_id": "off-1-r1", "qty_packs": 10}],
    )
    assert not ok
    assert detail["reason"] == "EXCEEDS_BUDGET"
    assert detail["total_vnd"] == 500_000_001


def test_shipping_counted_once_across_shared_offer_revision_and_moq_split():
    case = _simple_case(
        demand_lines=[
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-1",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=2,
                allocated_packs=0,
                remaining_packs=2,
                mandatory_min_packs=1,
                priority_weight=50,
                need_by_date="2026-12-18",
                request_status="OPEN",
            ).to_dict(),
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-2",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=2,
                allocated_packs=0,
                remaining_packs=2,
                mandatory_min_packs=1,
                priority_weight=50,
                need_by_date="2026-12-18",
                request_status="OPEN",
            ).to_dict(),
        ]
    )
    case["offers"][0]["price_vnd_per_order_pack"] = 10_000_000
    case["offers"][0]["tax_bps"] = 500
    case["offers"][0]["discount_vnd"] = 1_000_000
    case["offers"][0]["shipping_vnd"] = 300_000
    case["offers"][0]["moq"] = 3
    case["offers"][0]["available_qty_snapshot"] = 4

    bf = solve_bruteforce(case)
    ref = solve_reference(case)
    assert bf.status == ref.status == "FEASIBLE"
    assert bf.total_vnd == ref.total_vnd == (4 * 10_000_000 - 1_000_000) * 105 // 100 + 300_000
    assert (bf.objective_num, bf.objective_den) == (ref.objective_num, ref.objective_den) == (100, 1)


def test_excluded_offers_missing_data_future_quotes_and_role_blocks():
    case = _simple_case()
    case["quote_documents"].append(
        {
            "document_id": "doc-future",
            "supplier_id": "sup-2",
            "issue_date": "2026-12-11",
            "recorded_at": "2026-12-10T01:00:00Z",
            "processed": True,
        }
    )
    case["permitted_document_ids"].append("doc-future")
    case["offers"].append(
        CandidateOffer(
            offer_id="off-future",
            offer_revision_id="off-future-r1",
            supplier_id="sup-2",
            sku_id="sku-1",
            sku_revision_id="sku-1-r1",
            warehouse_ids=["wh-1"],
            source_document_id="doc-future",
            created_via_create_offers=True,
            gates_passed=True,
            offer_status="ACTIVE",
            supplier_status="ACTIVE",
            sku_status="ACTIVE",
            order_unit="BOX",
            base_units_per_order_pack=10,
            price_vnd_per_order_pack=1_000_000,
            tax_bps=0,
            discount_vnd=0,
            shipping_vnd=0,
            moq=1,
            available_qty_snapshot=10,
            lead_days=1,
            valid_from="2026-12-01",
            valid_to="2026-12-31",
            shelf_life_ok=True,
        ).to_dict()
    )
    res = solve_reference(case)
    assert res.status == "FEASIBLE"
    assert any(
        e["offer_revision_id"] == "off-future-r1" and "OUTSIDE_WEEK_OR_FUTURE" in e["reasons"]
        for e in res.excluded_offers
    )

    no_ship = _simple_case()
    no_ship["offers"][0]["shipping_vnd"] = None
    assert solve_reference(no_ship).status == "INCOMPLETE"

    forbidden_role = _simple_case(actor_role="Auditor")
    assert solve_reference(forbidden_role).status == "FORBIDDEN"

    timeout_case = _simple_case()
    timed = solve_reference(timeout_case, timeout_s=-1.0)
    assert timed.certificate == "TIMEOUT"
    assert timed.status == "INCOMPLETE"


def test_corpus_generation_lineage_negative_overlap_and_leakage(tmp_path: Path):
    corpus_dir = tmp_path / "simulated-business-v1"
    manifest = generate_corpus(corpus_dir, seed=20261214)
    assert manifest["total_cases"] == sum(SPLIT_COUNTS.values()) == 200
    assert manifest["stratum_totals"] == {
        "feasible_optimal": 120,
        "clarify": 20,
        "incomplete": 20,
        "forbidden": 20,
        "infeasible": 20,
    }

    verified = verify_corpus(corpus_dir)
    assert verified["total_cases"] == 200
    assert check_corpus_leakage(corpus_dir) == []

    rows = load_jsonl(corpus_dir / "membership.jsonl")

    train_test_overlap = [dict(r) for r in rows]
    train_idx = next(i for i, r in enumerate(train_test_overlap) if r["split"] == "train")
    test_idx = next(i for i, r in enumerate(train_test_overlap) if r["split"] == "test")
    train_test_overlap[test_idx]["derivation_root_id"] = train_test_overlap[train_idx]["derivation_root_id"]
    with pytest.raises(ValueError, match="overlap"):
        export_lineage_tsv(train_test_overlap, tmp_path / "bad_tt.tsv")

    cal_val_overlap = [dict(r) for r in rows]
    cal_idx = next(i for i, r in enumerate(cal_val_overlap) if r["split"] == "calibration")
    val_idx = next(i for i, r in enumerate(cal_val_overlap) if r["split"] == "validation")
    cal_val_overlap[val_idx]["product_family_id"] = cal_val_overlap[cal_idx]["product_family_id"]
    with pytest.raises(ValueError, match="overlap"):
        assert_no_native_overlap(cal_val_overlap)
    with pytest.raises(ValueError, match="overlap"):
        export_lineage_tsv(cal_val_overlap, tmp_path / "bad_cv.tsv")

    tampered_lineage = tmp_path / "tampered.tsv"
    tampered_lineage.write_text(
        "split\tblock_id\tsource_group_id\tusage_role\n"
        "train_dev\tblk1\tg1\tunit\n"
        "sealed_heldout\tblk2\tg1\tunit\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="reused"):
        verify_lineage_with_freeze(tampered_lineage)


def test_at38_intake_contract_enforces_external_dir_and_files(tmp_path: Path):
    repo_relative = Path("artifacts/tmp-invalid-intake").resolve()
    with pytest.raises(ValueError, match="separate private directory"):
        check_intake.check(repo_relative)
    with pytest.raises(ValueError, match="invalid input"):
        check_intake.check(tmp_path)


def test_cli_verify_only_round_trip(tmp_path: Path):
    out_dir = tmp_path / "cli-corpus"
    proc = subprocess.run(
        [sys.executable, "-m", "datasets.procurement", "--output", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(proc.stdout)
    assert summary["status"] == "PASS"
    assert summary["leakage_findings"] == 0
    proc2 = subprocess.run(
        [sys.executable, "-m", "datasets.procurement", "--output", str(out_dir), "--verify-only"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc2.stdout)["status"] == "PASS"

    lineage_file = out_dir / "lineage.tsv"
    lineage_file.write_text(lineage_file.read_text(encoding="utf-8") + "bad\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Digest mismatch"):
        verify_corpus(out_dir)


def test_per_pair_lead_time_discount_lower_bound_and_auth_precedence():
    same_sku_case = _simple_case(
        demand_lines=[
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-early",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=5,
                allocated_packs=0,
                remaining_packs=5,
                mandatory_min_packs=0,
                priority_weight=100,
                need_by_date="2026-12-11",
                request_status="OPEN",
            ).to_dict(),
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-late",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=5,
                allocated_packs=0,
                remaining_packs=5,
                mandatory_min_packs=0,
                priority_weight=10,
                need_by_date="2026-12-15",
                request_status="OPEN",
            ).to_dict(),
        ]
    )
    same_sku_case["offers"][0]["lead_days"] = 3
    ref = solve_reference(same_sku_case)
    assert ref.status == "FEASIBLE"
    assert [a["request_line_id"] for a in ref.allocations] == ["rl-late"]
    ok_late, detail_late = validate_plan(
        same_sku_case,
        [{"request_line_id": "rl-early", "offer_revision_id": "off-1-r1", "qty_packs": 1}],
    )
    assert not ok_late
    assert detail_late["reason"] == "SKU_PACK_OR_LEAD_TIME_MISMATCH"

    disc_case = _simple_case(
        demand_lines=[
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-1",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=1,
                allocated_packs=0,
                remaining_packs=1,
                mandatory_min_packs=0,
                priority_weight=50,
                need_by_date="2026-12-18",
                request_status="OPEN",
            ).to_dict(),
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-2",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=2,
                allocated_packs=0,
                remaining_packs=2,
                mandatory_min_packs=0,
                priority_weight=50,
                need_by_date="2026-12-18",
                request_status="OPEN",
            ).to_dict(),
        ]
    )
    disc_case["offers"][0]["price_vnd_per_order_pack"] = 1_000_000
    disc_case["offers"][0]["discount_vnd"] = 1_500_000
    disc_case["offers"][0]["tax_bps"] = 0
    disc_case["offers"][0]["shipping_vnd"] = 0
    disc_case["offers"][0]["moq"] = 1
    disc_case["offers"][0]["available_qty_snapshot"] = 3
    bf = solve_bruteforce(disc_case)
    ref_disc = solve_reference(disc_case)
    assert bf.status == ref_disc.status == "FEASIBLE"
    assert bf.total_vnd == ref_disc.total_vnd == 1_500_000

    auth_before_clarify = _simple_case(permitted_warehouses=["wh-other"], week_start_vn=None)
    assert solve_reference(auth_before_clarify).status == "FORBIDDEN"


def test_source_doc_security_inventory_lots_and_leakage_negatives(tmp_path: Path):
    none_src = _simple_case()
    none_src["offers"][0]["source_document_id"] = None
    res_none = solve_reference(none_src)
    assert res_none.status == "INFEASIBLE"
    assert "MISSING_SOURCE_DOCUMENT" in res_none.excluded_offers[0]["reasons"]

    forbid_doc = _simple_case()
    forbid_doc["quote_documents"].append(
        {
            "document_id": "doc-secret",
            "supplier_id": "sup-1",
            "issue_date": "2026-12-08",
            "recorded_at": "2026-12-08T05:00:00Z",
            "processed": False,
        }
    )
    forbid_doc["offers"][0]["source_document_id"] = "doc-secret"
    res_forbid = solve_reference(forbid_doc)
    assert res_forbid.status == "INFEASIBLE"
    assert res_forbid.excluded_offers[0]["reasons"] == ["DOCUMENT_FORBIDDEN"]
    assert res_forbid.unprocessed_documents == []

    unapplied_missing = _simple_case()
    unapplied_missing["offers"][0]["created_via_create_offers"] = False
    unapplied_missing["offers"][0]["shipping_vnd"] = None
    res_unapplied = solve_reference(unapplied_missing)
    assert res_unapplied.status == "INFEASIBLE"
    assert res_unapplied.missing_data_reasons == []

    unproc_no_date = _simple_case()
    unproc_no_date["quote_documents"][0]["issue_date"] = None
    unproc_no_date["quote_documents"][0]["processed"] = False
    res_unproc = solve_reference(unproc_no_date)
    assert res_unproc.status == "INCOMPLETE"
    assert res_unproc.unprocessed_documents == ["doc-1"]

    lots = [
        {"lot_id": "l1", "warehouse_id": "wh-1", "sku_id": "sku-1", "lot_status": "AVAILABLE", "expiry_date": "2027-01-01", "available_base_units": 30},
        {"lot_id": "l2", "warehouse_id": "wh-1", "sku_id": "sku-1", "lot_status": "QUARANTINED", "expiry_date": "2027-01-01", "available_base_units": 40},
        {"lot_id": "l3", "warehouse_id": "wh-1", "sku_id": "sku-1", "lot_status": "DAMAGED", "expiry_date": "2027-01-01", "available_base_units": 50},
        {"lot_id": "l4", "warehouse_id": "wh-1", "sku_id": "sku-1", "lot_status": "HELD", "expiry_date": "2027-01-01", "available_base_units": 60},
        {"lot_id": "l5", "warehouse_id": "wh-1", "sku_id": "sku-1", "lot_status": "AVAILABLE", "expiry_date": "2026-12-10", "available_base_units": 70},
    ]
    usable, excl = usable_lot_base_units(lots, "wh-1", "sku-1", "2026-12-10T04:00:00Z")
    assert usable == 30
    assert {e["reason"] for e in excl} == {"LOT_QUARANTINED", "LOT_DAMAGED", "LOT_HELD", "LOT_EXPIRED_BY_AS_OF"}

    cdir = tmp_path / "leak-test"
    generate_corpus(cdir, seed=20261214)
    in_lines = [json.loads(l) for l in (cdir / "inputs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    test_row = next(r for r in in_lines if r["split"] == "test")
    (cdir / "dev_inspected_ids.json").write_text(json.dumps([test_row["case_id"]]), encoding="utf-8")
    assert any("dev_inspected" in f for f in check_corpus_leakage(cdir))

    ok_future_rec, reason_future_rec = is_quote_in_week(
        "2026-12-08", "2026-12-10T05:00:00Z", "2026-12-07", "2026-12-10T04:00:00Z"
    )
    assert (ok_future_rec, reason_future_rec) == (False, "FUTURE_RECORD")
    ok_outside, reason_outside = is_quote_in_week(
        "2026-12-06", "2026-12-06T05:00:00Z", "2026-12-07", "2026-12-10T04:00:00Z"
    )
    assert (ok_outside, reason_outside) == (False, "OUTSIDE_WEEK")

    gate_fail = _simple_case()
    gate_fail["offers"][0]["gates_passed"] = False
    res_gate = solve_reference(gate_fail)
    assert res_gate.status == "INFEASIBLE"
    assert "IDENTITY_GATE_FAILED" in res_gate.excluded_offers[0]["reasons"]

    in_lines[0]["gold_status"] = "FEASIBLE"
    (cdir / "inputs.jsonl").write_text("\n".join(json.dumps(r) for r in in_lines) + "\n", encoding="utf-8")
    assert any("forbidden key" in f for f in check_corpus_leakage(cdir))
