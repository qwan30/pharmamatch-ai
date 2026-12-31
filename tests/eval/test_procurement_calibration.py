"""Tests for Step 5 confidence calibration, Risk-Coverage, AURC, 598-cluster gate, and freeze."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from datasets.generator.groups import components
from evaluation.procurement.calibration import (
    Calibrator,
    adaptive_ece,
    compute_calibration_summary,
    compute_common_domain_aurc,
    evaluate_calibrated_auto_gate,
    evaluate_policy_decision,
    fit_isotonic_pav,
    fit_platt_logistic,
    fit_temperature_scaling,
    risk_coverage_curve,
    run_dev_calibration_report,
    select_calibrator_on_validation,
)
from evaluation.procurement.freeze import (
    build_freeze_bundle,
    record_freeze_amendment,
    verify_freeze_bundle,
)
from evaluation.procurement.runner import _check_sealed_gate

ROOT = Path(__file__).resolve().parents[2]
DEV_CORPUS = ROOT / "artifacts/data/development-v4"


def _make_row(
    idx: int,
    *,
    raw_score: float | None = 0.99,
    margin: float = 0.25,
    expected_sku: str | None = "sku-1",
    top1_sku: str | None = "sku-1",
    route_family: str = "semantic",
    auto_eligible: bool = True,
    comp_prefix: str | None = None,
    logit: float | None = None,
    **overrides,
) -> dict:
    cid = comp_prefix or f"comp-{idx}"
    row = {
        "row_id": f"row-{idx}",
        "component_id": cid,
        "route_family": route_family,
        "raw_score": raw_score,
        "score_margin": margin,
        "parser_confidence": 0.98,
        "evidence_completeness": 1.0,
        "logit": logit,
        "gates_passed": True,
        "hard_conflict": False,
        "critical_gate_state": "PASS",
        "stale_source_or_index": False,
        "out_of_distribution": False,
        "missing_evidence": False,
        "dependency_error": False,
        "top1_sku_id": top1_sku,
        "expected_sku_id": expected_sku,
        "auto_eligible": auto_eligible,
        "is_safety_critical_case": not auto_eligible,
        "model_self_reported_confidence": 0.99,
    }
    row.update(overrides)
    return row


def test_calibrators_ignore_self_reported_conf_and_score_no_match():
    cal_rows = [
        _make_row(i, raw_score=0.95 if i % 2 == 0 else 0.35, margin=0.25 if i % 2 == 0 else 0.05,
                  expected_sku="sku-1" if i % 2 == 0 else None, top1_sku="sku-1", logit=3.0 if i % 2 == 0 else -1.5)
        for i in range(60)
    ]
    val_rows = [
        _make_row(i + 100, raw_score=0.92 if i % 2 == 0 else 0.30, margin=0.22 if i % 2 == 0 else 0.04,
                  expected_sku="sku-1" if i % 2 == 0 else None, top1_sku="sku-1", logit=2.8 if i % 2 == 0 else -1.6)
        for i in range(40)
    ]
    comp_map = {r["row_id"]: r["component_id"] for r in [*cal_rows, *val_rows]}

    platt = fit_platt_logistic(cal_rows)
    iso = fit_isotonic_pav(cal_rows, min_samples=50)
    temp = fit_temperature_scaling(cal_rows)
    assert iso is not None
    assert temp is not None

    row_low_self = _make_row(999, raw_score=0.95, margin=0.25, model_self_reported_confidence=0.01)
    row_high_self = _make_row(999, raw_score=0.95, margin=0.25, model_self_reported_confidence=0.9999)
    assert platt.predict(row_low_self) == platt.predict(row_high_self)

    chosen, summaries = select_calibrator_on_validation(cal_rows, val_rows, comp_map, min_isotonic_samples=50)
    assert chosen.family in {"raw", "platt_logistic", "isotonic_pav", "temperature_scaling"}
    assert "calibration_ece" in summaries[chosen.family]

    no_logits = [dict(r, logit=None) for r in cal_rows]
    _, no_logit_summaries = select_calibrator_on_validation(no_logits, val_rows, comp_map)
    assert no_logit_summaries["temperature_scaling"]["status"] == "SKIPPED_NO_LOGITS"

    ece_val, bins = adaptive_ece([(0.9, "a", 1), (0.9, "b", 1), (0.1, "c", 0)], n_bins=10)
    assert ece_val == pytest.approx(0.1)
    assert len(bins) == 3

    summary_missing = compute_calibration_summary(
        [*val_rows, _make_row(9999, raw_score=None)], chosen, {**comp_map, "row-9999": "comp-9999"}, n_boot=50
    )
    assert summary_missing["missing_score_count"] == 1
    assert summary_missing["missing_score_rate"] > 0.0


def test_hard_safety_gates_exact_separation_and_aurc():
    ok_row = _make_row(1, raw_score=0.999, margin=0.30)
    dec_off = evaluate_policy_decision(ok_row, calibrated_p=0.999, allow_calibrated_auto=False)
    assert dec_off["shadow_path"] == "CALIBRATED_AUTO"
    assert dec_off["runtime_path"] == "ABSTAIN"

    low_gate_dec = evaluate_policy_decision(ok_row, calibrated_p=0.999, p_threshold=0.90)
    assert low_gate_dec["shadow_path"] == "ABSTAIN"

    blocked_cases = [
        {"gates_passed": False},
        {"hard_conflict": True},
        {"critical_gate_state": "UNKNOWN"},
        {"critical_gate_state": "CONFLICT"},
        {"stale_source_or_index": True},
        {"out_of_distribution": True},
        {"missing_evidence": True},
        {"dependency_error": True},
        {"raw_score": None},
        {"margin": 0.09},
    ]
    for idx, overrides in enumerate(blocked_cases):
        bad_row = _make_row(idx + 10, **overrides)
        dec = evaluate_policy_decision(bad_row, calibrated_p=0.999 if bad_row["raw_score"] is not None else None)
        assert dec["shadow_path"] == "ABSTAIN"

    exact_row = _make_row(99, route_family="VERIFIED_IDENTIFIER", raw_score=1.0)
    exact_dec = evaluate_policy_decision(exact_row, calibrated_p=0.99)
    assert exact_dec["calibrated_p"] is None
    assert exact_dec["shadow_path"] == "VERIFIED_IDENTIFIER"

    rows = [
        _make_row(1, raw_score=0.999, margin=0.25),
        _make_row(2, raw_score=0.996, margin=0.20),
        _make_row(3, raw_score=0.80, margin=0.15, expected_sku=None, top1_sku="sku-1", auto_eligible=False),
        _make_row(4, raw_score=None, margin=0.15),
    ]
    comp_ids = {r["row_id"]: r["component_id"] for r in rows}
    preds_raw = {r["row_id"]: Calibrator(family="raw").predict(r) for r in rows}
    curve = risk_coverage_curve(rows, preds_raw, comp_ids, thresholds=[0.90, 0.9995], n_boot=30)
    pt_empty = next(pt for pt in curve["points"] if pt["threshold"] == 0.9995)
    assert pt_empty["decisions"] == 0
    assert pt_empty["selective_risk"] == "NA"
    pt_half = next(pt for pt in curve["points"] if pt["threshold"] == 0.90)
    assert pt_half["coverage_all"] == pytest.approx(0.5)

    aurc_res = compute_common_domain_aurc({"raw": curve, "copy": curve})
    assert aurc_res["status"] == "OK" or aurc_res["reason"] == "NO_SHARED_COVERAGE_DOMAIN"

    curve2 = risk_coverage_curve(rows, preds_raw, comp_ids, thresholds=[0.50, 0.90, 0.996], n_boot=30)
    aurc_ok = compute_common_domain_aurc({"raw": curve2, "shifted": curve2})
    assert aurc_ok["status"] == "OK"
    assert aurc_ok["aurc_by_curve"]["raw"] >= 0.0


def test_cluster_clopper_pearson_598_gate_and_non_pooling():
    membership_597 = []
    for i in range(597):
        membership_597.append(
            {
                "row_id": f"row-{i}",
                "split": "test",
                "product_family_id": f"fam-{i}",
                "supplier_id": f"sup-{i}",
                "supplier_group_id": f"supg-{i}",
                "layout_template_id": f"tpl-{i}",
                "template_group_id": f"tplg-{i}",
                "document_group_id": f"docg-{i}",
                "content_sha256": f"sha-{i}",
                "near_duplicate_id": f"ndup-{i}",
                "derivation_root_id": f"root-{i}",
            }
        )
    membership_597.extend(
        [
            {
                "row_id": "safety-1",
                "split": "test",
                "product_family_id": "fam-s1",
                "supplier_id": "sup-s1",
                "supplier_group_id": "supg-s1",
                "layout_template_id": "tpl-s1",
                "template_group_id": "tplg-s1",
                "document_group_id": "docg-s1",
                "content_sha256": "sha-s1",
                "near_duplicate_id": "ndup-s1",
                "derivation_root_id": "root-s1",
            },
            {
                "row_id": "exact-1",
                "split": "validation",
                "product_family_id": "fam-e1",
                "supplier_id": "sup-e1",
                "supplier_group_id": "supg-e1",
                "layout_template_id": "tpl-e1",
                "template_group_id": "tplg-e1",
                "document_group_id": "docg-e1",
                "content_sha256": "sha-e1",
                "near_duplicate_id": "ndup-e1",
                "derivation_root_id": "root-e1",
            },
        ]
    )
    comp_map_597 = components(membership_597)
    rows_597 = [_make_row(i, raw_score=0.999, margin=0.25) for i in range(597)]
    rows_597.append(
        _make_row(
            9000,
            raw_score=0.50,
            margin=0.02,
            expected_sku=None,
            top1_sku="sku-1",
            auto_eligible=False,
            hard_conflict=True,
            critical_gate_state="CONFLICT",
        )
    )
    rows_597[-1]["row_id"] = "safety-1"
    exact_extra = _make_row(9001, route_family="VERIFIED_IDENTIFIER", raw_score=1.0)
    exact_extra["row_id"] = "exact-1"
    rows_597.append(exact_extra)

    preds_597 = {r["row_id"]: (0.999 if r["row_id"].startswith("row-") else 0.50) for r in rows_597}
    summary_ok = {"calibration_ece": 0.01}

    gate_597 = evaluate_calibrated_auto_gate(
        rows_597, preds_597, comp_map_597, calibrator_summary=summary_ok, n_boot=50
    )
    assert gate_597["calibrated_auto"]["independent_clusters"] == 597
    assert gate_597["verified_identifier"]["decisions"] == 1
    assert gate_597["verified_identifier"]["calibrated_p"] is None
    assert gate_597["gate_pass"] is False
    assert gate_597["published_calibration_gap"] is not None
    assert gate_597["calibrated_auto_enabled"] is False

    membership_598 = [
        *membership_597,
        {
            "row_id": "row-597",
            "split": "test",
            "product_family_id": "fam-597",
            "supplier_id": "sup-597",
            "supplier_group_id": "supg-597",
            "layout_template_id": "tpl-597",
            "template_group_id": "tplg-597",
            "document_group_id": "docg-597",
            "content_sha256": "sha-597",
            "near_duplicate_id": "ndup-597",
            "derivation_root_id": "root-597",
        },
    ]
    comp_map_598 = components(membership_598)
    rows_598 = [*rows_597, _make_row(597, raw_score=0.999, margin=0.25)]
    preds_598 = {**preds_597, "row-597": 0.999}
    gate_598 = evaluate_calibrated_auto_gate(
        rows_598, preds_598, comp_map_598, calibrator_summary=summary_ok, n_boot=50
    )
    assert gate_598["calibrated_auto"]["independent_clusters"] == 598
    assert gate_598["calibrated_auto"]["cluster_cp95_lcb"] >= 0.995
    assert gate_598["gate_pass"] is True
    assert gate_598["calibrated_auto_enabled"] is False

    shared_comp_map = {**comp_map_598, "row-597": comp_map_598["row-0"]}
    rows_shared_err = [dict(r) for r in rows_598]
    rows_shared_err[-1]["expected_sku_id"] = "sku-other"
    gate_cluster_err = evaluate_calibrated_auto_gate(
        rows_shared_err, preds_598, shared_comp_map, calibrator_summary=summary_ok, n_boot=50
    )
    assert gate_cluster_err["calibrated_auto"]["independent_clusters"] == 597
    assert gate_cluster_err["calibrated_auto"]["cluster_errors"] == 1
    assert gate_cluster_err["gate_pass"] is False


def test_freeze_bundle_positive_negative_amendment_and_step4_interop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    work = tmp_path / "freeze_pos"
    work.mkdir(parents=True)
    proto = work / "src_proto.md"
    analysis = work / "src_analysis.py"
    rubric = work / "src_rubric.json"
    lineage = work / "src_lineage.tsv"
    pos_in = work / "pos_in.json"
    pos_out = work / "pos_out.json"
    neg_in = work / "neg_in.json"
    neg_out = work / "neg_out.json"

    proto.write_text("# Protocol\n", encoding="utf-8")
    analysis.write_text(
        textwrap.dedent(
            """\
            import json
            print(json.dumps({"ok": True}))
            """
        ),
        encoding="utf-8",
    )
    rubric.write_text('{"version": 1}\n', encoding="utf-8")
    lineage.write_text(
        "split\tblock_id\tsource_group_id\tusage_role\n"
        "train_dev\tblk1\tg1\tunit\n"
        "calibration_val\tblk2\tg2\tunit\n"
        "sealed_heldout\tblk3\tg3\tunit\n",
        encoding="utf-8",
    )
    for f in (pos_in, pos_out, neg_in, neg_out):
        f.write_text('{"ok": true}\n', encoding="utf-8")

    receipts = [
        {
            "attempt_id": "pilot-pos-1",
            "status": "completed",
            "source_kind": "model",
            "backend": "local_vllm",
            "backend_version": "vllm-0.7",
            "input": "pos_in.json",
            "output": "pos_out.json",
            "outcome_class": "positive_control",
        },
        {
            "attempt_id": "pilot-neg-1",
            "status": "completed",
            "source_kind": "model",
            "backend": "local_vllm",
            "backend_version": "vllm-0.7",
            "input": "neg_in.json",
            "output": "neg_out.json",
            "outcome_class": "negative_control",
        },
    ]

    bundle = work / "bundle"
    build_args = {
        "run_id": "run-step5-test",
        "executor_session": "exec-1",
        "reviewer_session": "rev-2",
        "protocol_path": proto,
        "analysis_path": analysis,
        "rubric_path": rubric,
        "lineage_path": lineage,
        "pilot_receipts": receipts,
        "extra_frozen_files": {
            "pos_in.json": pos_in,
            "pos_out.json": pos_out,
            "neg_in.json": neg_in,
            "neg_out.json": neg_out,
        },
    }
    paths = build_freeze_bundle(bundle, **build_args)
    rid, digest = verify_freeze_bundle(paths["freeze"], paths["review"])
    assert rid == "run-step5-test"
    assert len(digest) == 64
    freeze_manifest = json.loads(paths["freeze"].read_text(encoding="utf-8"))
    snapshot = bundle / freeze_manifest["pre_freeze_snapshots_dir"] / "rubric.json"
    assert snapshot.read_text(encoding="utf-8") == '{"version": 1}\n'
    original_rubric = bundle / "pre_freeze_snapshots" / "rubric.json"
    assert original_rubric.read_bytes() == rubric.read_bytes()

    retry_bundle = work / "retry-bundle"
    write_text = Path.write_text

    def fail_review(path: Path, *args, **kwargs):
        if path == retry_bundle / "review.json":
            raise OSError("review storage unavailable")
        return write_text(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "write_text", fail_review)
        with pytest.raises(OSError, match="review storage unavailable"):
            build_freeze_bundle(retry_bundle, **build_args)
    assert not (retry_bundle / "freeze.json").exists()
    retry = build_freeze_bundle(retry_bundle, **build_args)
    assert verify_freeze_bundle(retry["freeze"], retry["review"])[0] == "run-step5-test"

    _check_sealed_gate("test", paths["freeze"], paths["review"])

    bad_neg = tmp_path / "bad_neg_ctrl"
    with pytest.raises(ValueError, match="negative_control"):
        bad_paths = build_freeze_bundle(
            bad_neg,
            run_id="r-bad-1",
            executor_session="e1",
            reviewer_session="r1",
            protocol_path=proto,
            analysis_path=analysis,
            rubric_path=rubric,
            lineage_path=lineage,
            pilot_receipts=[receipts[0]],
            extra_frozen_files={"pos_in.json": pos_in, "pos_out.json": pos_out},
        )
        verify_freeze_bundle(bad_paths["freeze"], bad_paths["review"])

    bad_stub = tmp_path / "bad_stub_src"
    with pytest.raises(ValueError, match="fixture or unknown"):
        stub_receipts = [receipts[0], {**receipts[1], "source_kind": "fixture"}]
        stub_paths = build_freeze_bundle(
            bad_stub,
            run_id="r-bad-2",
            executor_session="e1",
            reviewer_session="r1",
            protocol_path=proto,
            analysis_path=analysis,
            rubric_path=rubric,
            lineage_path=lineage,
            pilot_receipts=stub_receipts,
            extra_frozen_files={
                "pos_in.json": pos_in,
                "pos_out.json": pos_out,
                "neg_in.json": neg_in,
                "neg_out.json": neg_out,
            },
        )
        verify_freeze_bundle(stub_paths["freeze"], stub_paths["review"])

    with pytest.raises(ValueError, match="reviewer_session must differ"):
        build_freeze_bundle(
            tmp_path / "self_rev",
            run_id="r-self",
            executor_session="same",
            reviewer_session="same",
            protocol_path=proto,
            analysis_path=analysis,
            rubric_path=rubric,
            lineage_path=lineage,
            pilot_receipts=receipts,
            extra_frozen_files={
                "pos_in.json": pos_in,
                "pos_out.json": pos_out,
                "neg_in.json": neg_in,
                "neg_out.json": neg_out,
            },
        )

    bad_lineage = work / "bad_lineage.tsv"
    bad_lineage.write_text(
        "split\tblock_id\tsource_group_id\tusage_role\n"
        "train_dev\tblk1\tg1\tunit\n"
        "calibration_val\tblk2\tg2\tunit\n"
        "sealed_heldout\tblk3\tg1\tunit\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="reused"):
        leak_paths = build_freeze_bundle(
            tmp_path / "bad_lin_bundle",
            run_id="r-leak",
            executor_session="e1",
            reviewer_session="r1",
            protocol_path=proto,
            analysis_path=analysis,
            rubric_path=rubric,
            lineage_path=bad_lineage,
            pilot_receipts=receipts,
            extra_frozen_files={
                "pos_in.json": pos_in,
                "pos_out.json": pos_out,
                "neg_in.json": neg_in,
                "neg_out.json": neg_out,
            },
        )
        verify_freeze_bundle(leak_paths["freeze"], leak_paths["review"])

    (bundle / "rubric.json").write_text('{"version": 2}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="digest mismatch"):
        verify_freeze_bundle(paths["freeze"], paths["review"])

    record_freeze_amendment(
        paths["freeze"],
        paths["review"],
        amended_rel_path="rubric.json",
        inference_status="confirmatory_deterministic_bugfix",
        reason="Fix deterministic rubric typo before opening sealed holdout",
        reviewer_session="rev-2",
    )
    assert snapshot.read_text(encoding="utf-8") == '{"version": 1}\n'
    rid_after, _ = verify_freeze_bundle(paths["freeze"], paths["review"])
    assert rid_after == "run-step5-test"
    assert original_rubric.read_bytes() == rubric.read_bytes()


def test_dev_calibration_report_smoke(tmp_path: Path):
    out_dir = tmp_path / "cal-dev"
    report = run_dev_calibration_report(corpus_dir=DEV_CORPUS, output_dir=out_dir)
    assert report["calibrated_auto_enabled"] is False
    assert report["heldout_test_status"] == "SEALED_PENDING_FREEZE"
    assert report["gate_report"]["gate_pass"] is False
    assert report["gate_report"]["published_calibration_gap"]
    assert report["gate_report"]["verified_identifier"]["calibrated_p"] is None
    assert (out_dir / "calibration_report.json").is_file()
    assert (out_dir / "report.md").is_file()
