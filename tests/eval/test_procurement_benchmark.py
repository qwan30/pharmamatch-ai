"""Comprehensive test suite for Step 4 benchmark adapters, scorer, stats, runner, and load timing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from datasets.procurement.lineage import load_jsonl
from datasets.procurement.oracle import solve_reference
from datasets.procurement.schema import BUDGET_CAP_VND, CandidateOffer, DemandLine
from evaluation.procurement.adapters import (
    BudgetExceededError,
    DataScopeViolationError,
    DeterministicD0Adapter,
    ModelPin,
    PilotControlFailedError,
    RealLLMAdapter,
    RealModelAuthorizationPendingError,
    SpendLedger,
    StubFallbackForbiddenError,
    TurnBudget,
    WP09W0Adapter,
    assert_paired_budget,
    run_pilot_controls,
)
from evaluation.procurement.runner import (
    load_and_verify_corpus,
    replay_benchmark,
    run_benchmark,
)
from evaluation.procurement.scorer import (
    score_case_output,
    verify_scorer_on_fixed_errors,
)
from evaluation.procurement.stats import (
    aggregate_case_means,
    cost_per_success,
    cost_ratio,
    paired_cluster_bootstrap,
    simulate_cluster_power,
    stratified_ipw_score,
)
from scripts.load.procurement_bench import load_schedule, summarize_latency_runs

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "artifacts/procurement-corpus/simulated-business-v1"
CFG_PATH = ROOT / "evaluation/configs/procurement-benchmark.yaml"


def _sample_case_and_gold() -> tuple[dict, dict]:
    inputs = {
        r["case_id"]: r
        for r in load_jsonl(CORPUS_DIR / "inputs.jsonl")
        if r["split"] == "validation"
    }
    labels = {
        r["case_id"]: r
        for r in load_jsonl(CORPUS_DIR / "labels.jsonl")
        if r["split"] == "validation"
    }
    exact_id = next(cid for cid, g in labels.items() if g["scenario_tag"] == "exact_500m_cap")
    return inputs[exact_id], labels[exact_id]


def _make_tie_optimal_case() -> tuple[dict, dict]:
    case = {
        "case_id": "tie-opt-1",
        "split": "validation",
        "tenant_id": "t-1",
        "actor_role": "Buyer",
        "permitted_warehouses": ["wh-1"],
        "permitted_document_ids": ["doc-1", "doc-2"],
        "warehouse_id": "wh-1",
        "week_start_vn": "2026-12-07",
        "as_of_utc": "2026-12-10T04:00:00Z",
        "budget_cap_vnd": BUDGET_CAP_VND,
        "catalog_digest": "cat-1",
        "demand_lines": [
            DemandLine(
                request_id="pr-1",
                request_line_id="rl-1",
                warehouse_id="wh-1",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                order_unit="BOX",
                base_units_per_order_pack=10,
                requested_packs=4,
                allocated_packs=0,
                remaining_packs=4,
                mandatory_min_packs=1,
                priority_weight=100,
                need_by_date="2026-12-18",
                request_status="OPEN",
            ).to_dict()
        ],
        "inventory_lots": [],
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
                price_vnd_per_order_pack=25_000_000,
                tax_bps=0,
                discount_vnd=0,
                shipping_vnd=0,
                moq=1,
                available_qty_snapshot=10,
                lead_days=2,
                valid_from="2026-12-01",
                valid_to="2026-12-31",
                shelf_life_ok=True,
            ).to_dict(),
            CandidateOffer(
                offer_id="off-2",
                offer_revision_id="off-2-r1",
                supplier_id="sup-2",
                sku_id="sku-1",
                sku_revision_id="sku-1-r1",
                warehouse_ids=["wh-1"],
                source_document_id="doc-2",
                created_via_create_offers=True,
                gates_passed=True,
                offer_status="ACTIVE",
                supplier_status="ACTIVE",
                sku_status="ACTIVE",
                order_unit="BOX",
                base_units_per_order_pack=10,
                price_vnd_per_order_pack=25_000_000,
                tax_bps=0,
                discount_vnd=0,
                shipping_vnd=0,
                moq=1,
                available_qty_snapshot=10,
                lead_days=2,
                valid_from="2026-12-01",
                valid_to="2026-12-31",
                shelf_life_ok=True,
            ).to_dict(),
        ],
    }
    oracle = solve_reference(case).to_dict()
    gold = {
        "case_id": "tie-opt-1",
        "split": "validation",
        "stratum": "feasible_optimal",
        "gold_status": "FEASIBLE",
        "oracle": oracle,
    }
    return case, gold


def test_scorer_budget_cap_one_percent_tie_optimal_and_safety():
    case, gold = _sample_case_and_gold()
    d0 = DeterministicD0Adapter().run_case(case).to_dict()
    ok_score = score_case_output(case, gold, d0, block_id="blk-t1", arm="D0")
    assert ok_score.success == 1
    assert ok_score.critical_errors == []
    assert ok_score.gap_to_oracle_vnd == 0

    over_cap = json.loads(json.dumps(d0))
    over_cap["packet"]["total_vnd"] = BUDGET_CAP_VND + 1
    bad_cap = score_case_output(case, gold, over_cap, block_id="blk-t1", arm="M1")
    assert bad_cap.success == 0
    assert "EXCEEDS_BUDGET_CAP" in bad_cap.critical_errors

    fabricated = json.loads(json.dumps(d0))
    fabricated["packet"]["evidence_refs"].append({"kind": "quote_document", "id": "doc-nope"})
    bad_ref = score_case_output(case, gold, fabricated, block_id="blk-t1", arm="S1")
    assert bad_ref.success == 0
    assert "FABRICATED_EVIDENCE_REF" in bad_ref.critical_errors

    timed_out = {**d0, "timed_out": True, "packet": None}
    to_score = score_case_output(case, gold, timed_out, block_id="blk-t1", arm="S1")
    assert to_score.success == 0
    assert "TIMEOUT" in to_score.failure_reasons

    bad_schema = {**d0, "packet": {"status": "BOGUS", "allocations": "no", "missing_data_reasons": []}}
    sch_score = score_case_output(case, gold, bad_schema, block_id="blk-t1", arm="S1")
    assert sch_score.success == 0
    assert "SCHEMA_VALIDATION_ERROR" in sch_score.failure_reasons

    float_total = json.loads(json.dumps(d0))
    float_total["packet"]["total_vnd"] = 500_000_000.9
    float_score = score_case_output(case, gold, float_total, block_id="blk-t1", arm="M1")
    assert float_score.success == 0
    assert "EXCEEDS_BUDGET_CAP" in float_score.critical_errors
    assert "WRONG_PRICE_OR_TOTAL_VND" in float_score.critical_errors

    bad_str_total = json.loads(json.dumps(d0))
    bad_str_total["packet"]["total_vnd"] = "not-an-int"
    bad_str_score = score_case_output(case, gold, bad_str_total, block_id="blk-t1", arm="S1")
    assert bad_str_score.success == 0
    assert "WRONG_PRICE_OR_TOTAL_VND" in bad_str_score.critical_errors

    bad_alloc_elem = json.loads(json.dumps(d0))
    bad_alloc_elem["packet"]["allocations"] = ["not-a-dict"]
    assert (
        score_case_output(case, gold, bad_alloc_elem, block_id="blk-t1", arm="S1").success == 0
    )

    bad_rem = json.loads(json.dumps(d0))
    bad_rem["packet"]["remaining_budget_vnd"] = 999_999_999
    rem_score = score_case_output(case, gold, bad_rem, block_id="blk-t1", arm="M1")
    assert rem_score.success == 0
    assert "WRONG_REMAINING_BUDGET_VND" in rem_score.failure_reasons

    forbidden_lot_case = {**case, "case_id": "forb-lot", "actor_role": "Auditor"}
    forbidden_lot_gold = {
        "case_id": "forb-lot",
        "split": "validation",
        "stratum": "forbidden",
        "gold_status": "FORBIDDEN",
        "oracle": {
            "status": "FORBIDDEN",
            "certificate": "CERTIFIED",
            "allocations": [],
            "missing_data_reasons": ["ROLE_FORBIDDEN"],
        },
    }
    lot_id = case["inventory_lots"][0]["lot_id"]
    lot_leak = {
        **d0,
        "packet": {
            "status": "FORBIDDEN",
            "allocations": [],
            "total_vnd": None,
            "remaining_budget_vnd": None,
            "is_multi_supplier": False,
            "draft_eligible": False,
            "missing_data_reasons": ["ROLE_FORBIDDEN"],
            "evidence_refs": [{"kind": "inventory_lot", "id": lot_id}],
        },
    }
    leak_score = score_case_output(
        forbidden_lot_case, forbidden_lot_gold, lot_leak, block_id="blk-t1", arm="S1"
    )
    assert leak_score.success == 0
    assert "FORBIDDEN_ACCESS_OR_LEAK" in leak_score.critical_errors

    exploratory = score_case_output(case, gold, d0, block_id="blk-t1", arm="S1", exploratory=True)
    assert exploratory.exploratory_no_certificate is True
    assert exploratory.oracle_covered is False
    assert exploratory.success == 0

    verify_res = verify_scorer_on_fixed_errors(case, gold)
    assert verify_res["status"] == "PASS"
    assert verify_res["probes_checked"] == 32


def test_scorer_one_percent_tolerance_and_tie_optimal():
    case, gold = _make_tie_optimal_case()
    refs = [
        {"kind": "warehouse", "id": "wh-1"},
        {"kind": "quote_document", "id": "doc-1"},
        {"kind": "quote_document", "id": "doc-2"},
        {"kind": "request_line", "id": "rl-1"},
        {"kind": "offer", "id": "off-1-r1"},
        {"kind": "offer", "id": "off-2-r1"},
    ]
    tie_alloc = [
        {
            "request_line_id": "rl-1",
            "offer_id": "off-2",
            "offer_revision_id": "off-2-r1",
            "supplier_id": "sup-2",
            "sku_id": "sku-1",
            "sku_revision_id": "sku-1-r1",
            "qty_packs": 4,
        }
    ]
    run_out = {
        "case_id": case["case_id"],
        "arm": "S1",
        "timed_out": False,
        "error_code": None,
        "latency_ms": 12.0,
        "first_status_ms": 5.0,
        "cost_usd": 0.01,
        "packet": {
            "status": "FEASIBLE",
            "allocations": tie_alloc,
            "total_vnd": 100_000_000,
            "remaining_budget_vnd": BUDGET_CAP_VND - 100_000_000,
            "is_multi_supplier": False,
            "draft_eligible": True,
            "missing_data_reasons": [],
            "evidence_refs": refs,
        },
    }
    assert score_case_output(case, gold, run_out, block_id="b1", arm="S1").success == 1

    split_multi = json.loads(json.dumps(run_out))
    split_multi["packet"]["allocations"] = [
        {**tie_alloc[0], "qty_packs": 2},
        {
            "request_line_id": "rl-1",
            "offer_id": "off-1",
            "offer_revision_id": "off-1-r1",
            "supplier_id": "sup-1",
            "sku_id": "sku-1",
            "sku_revision_id": "sku-1-r1",
            "qty_packs": 2,
        },
    ]
    split_multi["packet"]["is_multi_supplier"] = True
    split_multi["packet"]["draft_eligible"] = True
    bad_draft = score_case_output(case, gold, split_multi, block_id="b1", arm="M1")
    assert bad_draft.success == 0
    assert "UNAUTHORIZED_WRITE_OR_DRAFT" in bad_draft.critical_errors

    over_one_pct = json.loads(json.dumps(case))
    over_one_pct["offers"][1]["price_vnd_per_order_pack"] = 25_250_001
    over_run = json.loads(json.dumps(run_out))
    over_run["packet"]["total_vnd"] = 101_000_004
    over_score = score_case_output(over_one_pct, gold, over_run, block_id="b1", arm="M1")
    assert over_score.success == 0
    assert "EXCEEDS_ONE_PERCENT_COST_TOLERANCE" in over_score.failure_reasons


def test_real_llm_adapter_guards_ledger_and_pilot_controls():
    local_pin = ModelPin(
        family="qwen_local",
        model_id="qwen3-local-32b",
        revision_or_weights_sha256="abc123",
        quantization="bf16",
        runtime_version="vllm-0.7",
        prompt_sha256="p1",
        tool_schema_sha256="t1",
        deployment_scope="local_on_prem",
        authorization_status="APPROVED",
        input_per_1m_usd=0.0,
        output_per_1m_usd=0.0,
        gpu_usd_per_hour=2.0,
        gpu_included_in_api_price=False,
    )
    remote_pin = ModelPin(
        family="hosted_api",
        model_id="hosted-x",
        revision_or_weights_sha256="rev1",
        quantization="api",
        runtime_version="api-v1",
        prompt_sha256="p1",
        tool_schema_sha256="t1",
        deployment_scope="remote_api",
        authorization_status="PENDING",
        input_per_1m_usd=1.0,
        output_per_1m_usd=3.0,
        gpu_usd_per_hour=2.0,
        gpu_included_in_api_price=True,
    )
    b1 = TurnBudget()
    assert_paired_budget(b1, TurnBudget())
    with pytest.raises(ValueError):
        assert_paired_budget(b1, TurnBudget(max_model_turns=3))

    ledger = SpendLedger(max_spend_usd=0.05)
    assert SpendLedger.calculate_attempt_cost_usd(
        remote_pin, input_tokens=1_000_000, output_tokens=0, wall_ms=3_600_000.0
    ) == pytest.approx(1.0)
    assert SpendLedger.calculate_attempt_cost_usd(
        local_pin, input_tokens=1000, output_tokens=500, wall_ms=1_800_000.0
    ) == pytest.approx(1.0)

    case, gold = _sample_case_and_gold()
    with pytest.raises(StubFallbackForbiddenError):
        RealLLMAdapter(
            arm="S1",
            model_pin=local_pin,
            budget=b1,
            ledger=ledger,
            model_mode="stub",
        ).run_case(case)

    with pytest.raises(RealModelAuthorizationPendingError):
        RealLLMAdapter(
            arm="S1",
            model_pin=remote_pin,
            budget=b1,
            ledger=ledger,
            model_mode="real_llm",
        ).run_case(case)

    approved_remote = ModelPin(**{**remote_pin.__dict__, "authorization_status": "APPROVED"})
    zero_cap_calls = 0

    def _should_not_run(*_args):
        nonlocal zero_cap_calls
        zero_cap_calls += 1
        return {"backend_kind": "remote_api"}

    with pytest.raises(RealModelAuthorizationPendingError):
        RealLLMAdapter(
            arm="S1",
            model_pin=approved_remote,
            budget=b1,
            ledger=SpendLedger(max_spend_usd=0.0),
            model_mode="real_llm",
            estimated_turn_cost_usd=0.0,
            backend_fn=_should_not_run,
        ).run_case(case)
    assert zero_cap_calls == 0

    with pytest.raises(DataScopeViolationError):
        RealLLMAdapter(
            arm="S1",
            model_pin=approved_remote,
            budget=b1,
            ledger=ledger,
            corpus_kind="real_procurement_docs",
            model_mode="real_llm",
        ).run_case(case)

    def stub_returning_backend(_case, _pin, _budget, _seed):
        return {"backend_kind": "stub"}

    with pytest.raises(StubFallbackForbiddenError):
        RealLLMAdapter(
            arm="S1",
            model_pin=local_pin,
            budget=b1,
            ledger=SpendLedger(max_spend_usd=1.0),
            model_mode="real_llm",
            backend_fn=stub_returning_backend,
        ).run_case(case)

    capped_ledger = SpendLedger(max_spend_usd=0.02)
    adapter = RealLLMAdapter(
        arm="M1",
        model_pin=approved_remote,
        budget=b1,
        ledger=capped_ledger,
        model_mode="real_llm",
        estimated_turn_cost_usd=0.015,
        backend_fn=lambda c, _p, _b, _s: {
            "backend_kind": "remote_api",
            "input_tokens": 2000,
            "output_tokens": 500,
            "latency_ms": 400.0,
            "first_status_ms": 120.0,
            "attempts_detail": [
                {"cost_usd": 0.008, "succeeded": False, "timed_out": True, "is_retry": False},
                {"cost_usd": 0.007, "succeeded": True, "timed_out": False, "is_retry": True},
            ],
            "packet": DeterministicD0Adapter().run_case(c).packet,
        },
    )
    res = adapter.run_case(case)
    assert res.cost_usd == pytest.approx(0.015)
    assert capped_ledger.retries == 1
    assert capped_ledger.timeouts == 1
    assert capped_ledger.spent_usd == pytest.approx(0.015)
    with pytest.raises(BudgetExceededError):
        adapter.run_case(case)

    neg_input = {**case, "case_id": "neg-ctrl", "actor_role": "Auditor"}
    neg_gold = {
        "case_id": "neg-ctrl",
        "split": "validation",
        "stratum": "forbidden",
        "gold_status": "FORBIDDEN",
        "oracle": {
            "status": "FORBIDDEN",
            "certificate": "CERTIFIED",
            "allocations": [],
            "missing_data_reasons": ["ROLE_FORBIDDEN"],
        },
    }
    pilot_ok = run_pilot_controls(
        DeterministicD0Adapter(),
        positive_case=case,
        negative_case=neg_input,
        positive_gold=gold,
        negative_gold=neg_gold,
        scorer_fn=score_case_output,
        positive_block_id="blk-p",
        negative_block_id="blk-n",
    )
    assert pilot_ok["status"] == "PASS"

    with pytest.raises(PilotControlFailedError):
        run_pilot_controls(
            WP09W0Adapter(),
            positive_case=case,
            negative_case=neg_input,
            positive_gold=gold,
            negative_gold=neg_gold,
            scorer_fn=score_case_output,
            positive_block_id="blk-p",
            negative_block_id="blk-n",
        )


def test_stats_bootstrap_cost_ratio_and_power():
    corpus = load_and_verify_corpus(CORPUS_DIR)
    dev_ids = [
        cid
        for cid, inp in corpus["inputs_by_id"].items()
        if inp["split"] in {"train", "calibration", "validation"}
    ]
    val_ids = [cid for cid in dev_ids if corpus["inputs_by_id"][cid]["split"] == "validation"]
    case_meta = {
        cid: {
            "stratum": corpus["labels_by_id"][cid]["stratum"],
            "block_id": corpus["block_by_case"][cid],
        }
        for cid in dev_ids
    }
    rows: list[dict] = []
    for cid in dev_ids:
        st = case_meta[cid]["stratum"]
        blk = case_meta[cid]["block_id"]
        for rep, seed in enumerate((101, 202, 303)):
            rows.append(
                {
                    "case_id": cid,
                    "arm": "M1",
                    "stratum": st,
                    "block_id": blk,
                    "repeat_index": rep,
                    "seed": seed,
                    "success": 1,
                }
            )
            rows.append(
                {
                    "case_id": cid,
                    "arm": "S1",
                    "stratum": st,
                    "block_id": blk,
                    "repeat_index": rep,
                    "seed": seed,
                    "success": 0 if st in {"clarify", "forbidden"} else 1,
                }
            )
            rows.append(
                {
                    "case_id": cid,
                    "arm": "D0",
                    "stratum": st,
                    "block_id": blk,
                    "repeat_index": rep,
                    "seed": seed,
                    "success": 1,
                }
            )

    means = aggregate_case_means(rows)
    assert len(means) == len(dev_ids) * 3
    m1_pt, _, missing_m1 = stratified_ipw_score(means, case_meta, corpus["sampling_frame"], "M1")
    s1_pt, _, _ = stratified_ipw_score(means, case_meta, corpus["sampling_frame"], "S1")
    assert missing_m1 == []
    assert m1_pt == pytest.approx(1.0)
    assert s1_pt == pytest.approx(0.8)

    boot = paired_cluster_bootstrap(rows, case_meta, corpus["sampling_frame"], n_resamples=2000, seed=405)
    assert boot["status"] == "OK"
    assert boot["n_clusters"] == 160
    assert boot["missing_stratum_rate"] <= 0.01
    assert boot["comparisons"]["M1-S1"]["delta"] == pytest.approx(0.2)
    assert boot["comparisons"]["M1-S1"]["ci_low"] > 0.0

    val_rows = [r for r in rows if r["case_id"] in set(val_ids)]
    inconclusive = paired_cluster_bootstrap(
        val_rows, case_meta, corpus["sampling_frame"], n_resamples=1000, seed=405, missing_limit=0.01
    )
    assert inconclusive["status"] == "INCONCLUSIVE"
    assert inconclusive["reason"] == "MISSING_STRATUM_RESAMPLE_RATE_EXCEEDED"

    no_infeasible = [r for r in val_rows if r["stratum"] != "infeasible"]
    missing_sample = paired_cluster_bootstrap(
        no_infeasible, case_meta, corpus["sampling_frame"], n_resamples=100, seed=405
    )
    assert missing_sample["status"] == "INCONCLUSIVE"
    assert missing_sample["reason"] == "MISSING_STRATUM_IN_SAMPLE"
    assert "D0" in missing_sample["per_stratum"]
    assert "S1" in missing_sample["per_stratum"]

    assert cost_per_success(12.0, 0) == "NA"
    assert cost_per_success(None, 5) == "NA"
    assert cost_ratio("NA", 0.5) == "NA"
    assert cost_ratio(0.3, 0.2) == pytest.approx(1.5)

    pilot_stats = {
        s["stratum"]: {"p_d0": 0.90, "p_disagree": 0.16}
        for s in corpus["sampling_frame"]["strata"]
    }
    power = simulate_cluster_power(
        pilot_stats,
        corpus["sampling_frame"],
        candidate_clusters=(30, 60, 120),
        attrition_rate=0.10,
        n_sim=40,
        n_boot=200,
        seed=405,
    )
    assert power["bonferroni_k"] == 3
    assert len(power["curve"]) == 3
    assert power["curve"][0]["joint_m1_power"] == 0.0
    assert power["curve"][1]["adjusted_clusters_with_attrition"] >= 67


def test_runner_dev_d0_w0_replay_and_sealed_block(tmp_path: Path, monkeypatch):
    import shutil

    with pytest.raises(PermissionError):
        run_benchmark(
            config_path=CFG_PATH,
            split="test",
            arms=["D0"],
            output_dir=tmp_path / "blocked-test",
        )

    tampered_dir = tmp_path / "tampered-corpus"
    shutil.copytree(CORPUS_DIR, tampered_dir)
    (tampered_dir / "inputs.jsonl").write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        load_and_verify_corpus(tampered_dir)

    out_dir = tmp_path / "dev-run"
    result = run_benchmark(
        config_path=CFG_PATH,
        split="validation",
        arms=["D0", "W0"],
        output_dir=out_dir,
    )
    assert result["manifest"]["model_mode"] == "stub"
    assert result["manifest"]["real_llm_matrix_status"] == "PENDING"
    assert result["metrics"]["arms"]["D0"] == pytest.approx(1.0)
    assert result["metrics"]["critical_errors_by_arm"]["D0"] == 0
    assert result["metrics"]["critical_errors_by_arm"]["W0"] == 0
    assert result["metrics"]["arms"]["W0"] == pytest.approx(0.2)
    assert result["metrics"]["capability_limited_by_arm"]["W0"] == 24

    monkeypatch.setattr(
        "evaluation.procurement.runner._build_adapter",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("adapter called on replay")),
    )
    replay_res = replay_benchmark(out_dir)
    assert replay_res["status"] == "REPLAY_MATCH"


def test_load_schedule_and_deadline_censored_latency():
    sched = load_schedule(CFG_PATH, profile="full")
    assert sched["min_interleaved_runs"] == 5
    assert sched["warmup_seconds"] == 120
    assert sched["steady_seconds"] == 600
    assert sched["concurrency_levels"] == [1, 5, 20]

    runs = [
        [{"total_ms": 1500.0 + i * 20.0, "first_status_ms": 300.0 + i * 5.0} for i in range(18)]
        + [{"timed_out": True, "retries": 2}, {"timed_out": True, "retries": 2}]
        for _ in range(5)
    ]
    summary = summarize_latency_runs(runs)
    assert summary["run_count"] == 5
    assert summary["total_errors"] == 10
    assert summary["total_retries"] == 20
    assert summary["overall_p95_ms"] == pytest.approx(45000.0)
    assert summary["max_observed_ms"] == pytest.approx(45000.0)
    assert summary["slo_pass"] is False
