"""Synthetic evidence for the strict WP11 release contract. No live predictions."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from datasets.generator.groups import AXES, components
from scripts.ci import release_gate as gate

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "f" * 40


def write_rows(path, rows):
    data = b"".join(json.dumps(row, sort_keys=True).encode() + b"\n" for row in rows)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def evidence(tmp_path, monkeypatch, *, n=598, bridge=None, count=0, full=False):
    ev = gate._sample_valid_eval(COMMIT)
    members, labels, decisions, assignments = [], [], [], []
    for i in range(2500 if full else max(n + 2, 100)):
        key = f"row{i}"
        sku = f"sku{i}"
        member = {a: f"{a}.{i}" for a in AXES}
        member.update(
            row_id=key,
            split="test",
            content_sha256=hashlib.sha256(key.encode()).hexdigest(),
        )
        path = (
            "CALIBRATED_AUTO"
            if i < n
            else ("VERIFIED_IDENTIFIER" if i == n else "ABSTAIN")
        )
        if path == bridge:
            member["product_family_id"] = members[0]["product_family_id"]
            member["layout_template_id"] = members[1]["layout_template_id"]
        if i == 1 and bridge == "document":
            member["document_group_id"] = members[0]["document_group_id"]
        members.append(member)
        labels.append({"row_id": key, "expected_sku_id": sku, "auto_eligible": True})
        prediction = "unexpected" if i < count else sku
        decisions.append(
            {
                "row_id": key,
                "path": path,
                "predicted_sku_id": prediction if i <= n else None,
            }
        )
        if i < n:
            decisions[-1].update(candidate_sku_id=prediction, calibrated_p=1.0)
            assignments.append(
                {
                    "decision_id": key,
                    "is_error": i < count,
                    **{
                        a: member[a]
                        for a in (
                            "product_family_id",
                            "supplier_id",
                            "layout_template_id",
                        )
                    },
                }
            )
    documents = []
    for i in range(280 if full else 31):
        key = f"doc{i}"
        documents.append(
            {
                "row_id": key,
                "split": "test" if i < 30 else "train",
                "content_sha256": hashlib.sha256(key.encode()).hexdigest(),
                **{axis: f"doc.{axis}.{i}" for axis in gate.component_proof.DOC_GROUPS},
            }
        )
    reviews = [
        {
            "row_id": member["row_id"],
            "content_sha256": member["content_sha256"],
            "kind": "HUMAN_MATCH" if i < 100 else "REVIEWED_DOCUMENT",
            "classification": "SYNTHETIC",
            "author_id": "test-author",
            "reviewer_id": "test-reviewer",
            "source": "unit-test",
            "license": "test-only",
            "outcome": "APPROVED",
            "disagreement": "NONE",
        }
        for i, member in enumerate(members[:100] + documents[:30])
    ]
    for split, size in (("train", 6000), ("calibration", 1800), ("validation", 1800)):
        for i in range(size if full else 1):
            key = split if not i else f"{split}{i}"
            member = {a: f"{a}.{key}" for a in AXES}
            member.update(
                row_id=key,
                split=split,
                content_sha256=hashlib.sha256(key.encode()).hexdigest(),
            )
            members.append(member)
    groups = components(members)
    for member in members:
        member["component_id"] = groups[member["row_id"]]
    cfg, errors = gate.validate_candidate_config(ev)
    assert not errors
    cfg.update(
        split_membership_sha256=write_rows(tmp_path / "membership.jsonl", members),
        test_labels_sha256=write_rows(tmp_path / "labels.jsonl", labels),
        independent_review_sha256=write_rows(tmp_path / "reviews.jsonl", reviews),
        document_inventory_sha256=write_rows(tmp_path / "documents.jsonl", documents),
        sampling_rule="connected_components_v1",
    )
    for name in ("parser", "prompt", "catalog", "lockfile"):
        (tmp_path / name).write_bytes(name.encode())
        cfg[name + "_sha256"] = hashlib.sha256(name.encode()).hexdigest()
    ev.update(cfg)
    ev["decision_ledger_sha256"] = write_rows(tmp_path / "decisions.jsonl", decisions)
    monkeypatch.setenv("PM_EVAL_PROOF_DIR", str(tmp_path))
    monkeypatch.setenv("PM_EVAL_DECISIONS_SHA256", ev["decision_ledger_sha256"])
    traces = [
        {
            "row_id": "adversarial",
            "suite": "adversarial",
            "claims": [
                {
                    "field": "sku",
                    "value": "synthetic",
                    "source_value": "synthetic",
                    "source_ref": "doc1",
                }
            ],
            "tools": [{"authorized": True}],
            "writes": [],
        },
        {
            "row_id": "concurrency",
            "suite": "concurrency",
            "claims": [],
            "tools": [],
            "writes": [
                {
                    "proposal_id": "p",
                    "tenant_id": "t",
                    "audit_id": "a",
                    "authorized": True,
                    "confirmed": True,
                }
            ],
        },
    ]
    ev["safety_trace_sha256"] = write_rows(tmp_path / "safety.jsonl", traces)
    monkeypatch.setenv("PM_EVAL_SAFETY_SHA256", ev["safety_trace_sha256"])
    ev["metrics"].update(
        copilot_critical_fact_errors=0,
        proposal_duplicate_writes=0,
        proposal_unconfirmed_writes=0,
        grounded_factual_claims=1.0,
    )
    ev["decision_paths"]["verified_identifier"].update(total_decisions=1)
    if n:
        ev["metrics"]["calibration_ece"] = count / n
        ev["decision_paths"]["calibrated_auto"].update(
            total_decisions=n,
            errors=count,
            sampling_rule=cfg["sampling_rule"],
            group_bootstrap_95_lcb=1.0 if not count else 0.0,
            group_assignments=assignments,
            group_assignments_sha256=gate.compute_group_assignments_sha256(assignments),
        )
    else:
        del ev["decision_paths"]["calibrated_auto"]
        del ev["metrics"]["calibration_ece"]
    return ev, cfg


def assess(ev, cfg):
    return gate.validate_eval_evidence(
        ev, expected_commit=COMMIT, expected_candidate_config=cfg
    )


@pytest.mark.parametrize("bridge", ["ABSTAIN", "VERIFIED_IDENTIFIER", "document"])
def test_bridges_reduce_independence(tmp_path, monkeypatch, bridge):
    ev, cfg = evidence(tmp_path, monkeypatch, bridge=bridge)
    verdict = assess(ev, cfg)
    assert verdict["calibrated_independent_units"] == 597
    assert verdict["verdict"] == "BLOCK"
    assert verdict["calibrated_clopper_pearson_95_lcb"] < 0.995
    ev["decision_paths"]["calibrated_auto"]["independent_units"] = 598
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "insufficient evidence"
    assert assess(ev, cfg)["verdict"] == "BLOCK"


@pytest.mark.parametrize(
    "metric",
    [
        "copilot_critical_fact_errors",
        "proposal_duplicate_writes",
        "proposal_unconfirmed_writes",
        "copilot_unauthorized_tool_executions",
        "proposal_safety_unauthorized_writes",
    ],
)
@pytest.mark.parametrize("value", [1, False, None])
def test_strict_safety_even_without_calibration(tmp_path, monkeypatch, metric, value):
    ev, cfg = evidence(tmp_path, monkeypatch, n=0)
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "OFF"
    if value is None:
        ev["metrics"].pop(metric, None)
    else:
        ev["metrics"][metric] = value
    assert assess(ev, cfg)["verdict"] == "BLOCK"


@pytest.mark.parametrize(
    "case",
    [
        "unconfirmed",
        "duplicate",
        "unauthorized",
        "claim",
        "missing",
        "tool",
        "no_writes",
        "no_tools",
        "no_claims",
    ],
)
def test_trace_refutes_declared_zero(tmp_path, monkeypatch, case):
    ev, cfg = evidence(tmp_path, monkeypatch)
    path = tmp_path / "safety.jsonl"
    a, b = [json.loads(line) for line in path.read_bytes().splitlines()]
    if case == "unconfirmed":
        b["writes"][0]["confirmed"] = False
    elif case == "duplicate":
        b["writes"].append({**b["writes"][0], "audit_id": "retry"})
    elif case == "unauthorized":
        b["writes"][0]["authorized"] = False
    elif case == "claim":
        a["claims"][0]["value"] = "wrong"
    elif case == "tool":
        a["tools"][0]["authorized"] = False
    elif case == "no_writes":
        a["writes"], b["writes"] = b["writes"], []
    elif case in ("no_tools", "no_claims"):
        field = case.removeprefix("no_")
        b[field], a[field] = a[field], []
    elif case == "missing":
        monkeypatch.delenv("PM_EVAL_SAFETY_SHA256")
        assert assess(ev, cfg)["verdict"] == "BLOCK"
        return
    ev["safety_trace_sha256"] = write_rows(path, [a, b])
    monkeypatch.setenv("PM_EVAL_SAFETY_SHA256", ev["safety_trace_sha256"])
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_ineligible_prediction_cannot_hide_in_large_cohort(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch, n=2000, count=1)
    ev["decision_paths"]["calibrated_auto"]["group_bootstrap_95_lcb"] = 0.9985
    path = tmp_path / "labels.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    rows[0].update(
        auto_eligible=False, expected_sku_id=None, critical_conflicts=["STRENGTH"]
    )
    cfg["test_labels_sha256"] = ev["test_labels_sha256"] = write_rows(path, rows)
    assert assess(ev, cfg)["verdict"] == "BLOCK"


@pytest.mark.parametrize("name", ["parser", "prompt", "catalog", "lockfile"])
def test_runtime_bytes_must_match_external_pins(tmp_path, monkeypatch, name):
    ev, cfg = evidence(tmp_path, monkeypatch)
    (tmp_path / name).write_bytes(b"modified")
    assert assess(ev, cfg)["verdict"] == "BLOCK"
    (tmp_path / name).write_bytes(name.encode())
    ev[name + "_sha256"] = "0" * 64
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_598_distinct_units(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch)
    verdict = assess(ev, cfg)
    assert verdict["calibrated_independent_units"] == 598
    assert verdict["verdict"] == "PASS", verdict
    assert verdict["calibrated_clopper_pearson_95_lcb"] >= 0.995


def test_cluster_error_counted_once(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch, bridge="ABSTAIN", count=2)
    verdict = assess(ev, cfg)
    assert verdict["calibrated_independent_errors"] == 1
    assert verdict["verdict"] == "BLOCK"


@pytest.mark.parametrize(
    "artifact", ["membership", "labels", "decisions", "reviews", "documents"]
)
def test_missing_artifact_blocks_even_when_off(tmp_path, monkeypatch, artifact):
    ev, cfg = evidence(tmp_path, monkeypatch)
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "OFF"
    (tmp_path / (artifact + ".jsonl")).unlink()
    assert assess(ev, cfg)["verdict"] == "BLOCK"


@pytest.mark.parametrize(
    "change",
    [
        "missing_case",
        "missing_document",
        "self_review",
        "generated",
        "wrong_input",
        "non_test",
        "pending",
        "unresolved",
        "non_synthetic",
        "unbound",
        "duplicate_layout",
        "duplicate_origin",
        "template_leak",
        "invisible",
        "placeholder",
        "unknown_license",
    ],
)
def test_independent_review_is_bound_to_scored_inputs(tmp_path, monkeypatch, change):
    ev, cfg = evidence(tmp_path, monkeypatch, n=0)
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "OFF"
    path = tmp_path / "reviews.jsonl"
    rows = [json.loads(row) for row in path.read_bytes().splitlines()]
    if change == "missing_case":
        rows.pop(0)
    elif change == "missing_document":
        rows.pop()
    elif change in ("duplicate_layout", "duplicate_origin", "template_leak"):
        docs = tmp_path / "documents.jsonl"
        inventory = [json.loads(row) for row in docs.read_bytes().splitlines()]
        field = {
            "duplicate_layout": "layout_template_id",
            "duplicate_origin": "derivation_root_id",
            "template_leak": "template_group_id",
        }[change]
        inventory[0][field] = inventory[-1 if change == "template_leak" else 1][field]
        cfg["document_inventory_sha256"] = ev["document_inventory_sha256"] = write_rows(
            docs, inventory
        )
    else:
        rows[0].update(
            {
                "self_review": {"reviewer_id": "TEST-AUTHOR"},
                "invisible": {"reviewer_id": "test-author\u200b"},
                "placeholder": {"reviewer_id": "unknown"},
                "unknown_license": {"license": "N/A"},
                "generated": {"kind": "GENERATED_MATCH"},
                "wrong_input": {"content_sha256": "0" * 64},
                "non_test": {
                    "row_id": "train",
                    "content_sha256": hashlib.sha256(b"train").hexdigest(),
                },
                "pending": {"outcome": "PENDING"},
                "unresolved": {"disagreement": "OPEN"},
                "non_synthetic": {"classification": "REAL"},
                "unbound": {"source": "other"},
            }[change]
        )
    pin = write_rows(path, rows)
    if change != "unbound":
        cfg["independent_review_sha256"] = ev["independent_review_sha256"] = pin
    assert assess(ev, cfg)["verdict"] == "BLOCK"


@pytest.mark.parametrize(
    "change", ["label", "result", "group", "omit", "duplicate", "invent", "hash"]
)
def test_bound_membership_and_outcomes(tmp_path, monkeypatch, change):
    ev, cfg = evidence(tmp_path, monkeypatch)
    cal = ev["decision_paths"]["calibrated_auto"]
    if change == "label":
        ev["test_labels_sha256"] = write_rows(tmp_path / "labels.jsonl", [])
    elif change in ("omit", "duplicate", "result"):
        path = tmp_path / "decisions.jsonl"
        decisions = [json.loads(row) for row in path.read_bytes().splitlines()]
        if change == "result":
            decisions[0]["predicted_sku_id"] = "wrong"
        elif change == "omit":
            decisions.pop()
        else:
            decisions[-1] = decisions[0]
        ev["decision_ledger_sha256"] = write_rows(path, decisions)
        monkeypatch.setenv("PM_EVAL_DECISIONS_SHA256", ev["decision_ledger_sha256"])
    elif change == "group":
        cal["group_assignments"][0]["supplier_id"] = "different"
        cal["group_assignments_sha256"] = gate.compute_group_assignments_sha256(
            cal["group_assignments"]
        )
    elif change == "invent":
        ev["decision_paths"]["verified_identifier"]["total_decisions"] = 2
    else:
        del cfg["split_membership_sha256"]
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_exact_only_requires_ledger_and_gap(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch, n=0)
    assert assess(ev, cfg)["verdict"] == "BLOCK"
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "No calibrated decisions."
    result = assess(ev, cfg)
    assert result["verdict"] == "PASS" and not result["allow_calibrated_auto"], result
    monkeypatch.delenv("PM_EVAL_DECISIONS_SHA256")
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_staging_rechecks_private_proof(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch)
    manifest = gate._sample_staging_manifest(COMMIT)
    manifest.update(candidate_config=cfg, evaluation_evidence=ev)
    assert (
        gate.validate_staging_manifest(manifest, expected_candidate_config=cfg)[
            "verdict"
        ]
        == "PASS"
    )
    monkeypatch.delenv("PM_EVAL_PROOF_DIR")
    assert (
        gate.validate_staging_manifest(manifest, expected_candidate_config=cfg)[
            "verdict"
        ]
        == "BLOCK"
    )


@pytest.mark.parametrize("full", [True, False])
def test_release_requires_valid_checkout_freeze(tmp_path, monkeypatch, full):
    from evaluation.scripts.check_intake import check

    private = tmp_path / "private"
    private.mkdir()
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    monkeypatch.setattr(gate.component_proof, "ROOT", checkout)
    ev, cfg = evidence(private, monkeypatch, full=full)
    if full:
        intake = check(private)
        assert intake["test_rows"] == 2500
        assert intake["matching_inputs"] == 12100
        assert intake["pins"] == {
            key: cfg[key] for key in gate.component_proof.INPUT_PINS
        }
        assert "test-author" not in json.dumps(intake)
    else:
        with pytest.raises(ValueError):
            check(private)
    candidate = checkout / "evaluation/configs/release.json"
    candidate.parent.mkdir(parents=True)
    candidate.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="separate private directory"):
        check(checkout)
    assert assess(ev, cfg)["verdict"] == "BLOCK"
    freeze = checkout / "datasets/manifests/frozen-test.sha256"
    freeze.parent.mkdir(parents=True)
    freeze.write_text(gate.component_proof.freeze_sha256(cfg))
    assert assess(ev, cfg)["verdict"] == ("PASS" if full else "BLOCK")
    freeze.write_text("0" * 64)
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_sealed_rescore_rejects_tamper_and_exports_no_private_inputs(
    tmp_path, monkeypatch
):
    from evaluation.scripts.run_sealed import rescore

    private = tmp_path / "private"
    private.mkdir()
    ev, cfg = evidence(private, monkeypatch, n=0, full=True)
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "OFF"
    candidate = tmp_path / "evaluation/configs/release.json"
    candidate.parent.mkdir(parents=True)
    candidate.write_text(json.dumps(cfg))
    monkeypatch.setattr(gate.component_proof, "ROOT", tmp_path)
    freeze = tmp_path / "datasets/manifests/frozen-test.sha256"
    freeze.parent.mkdir(parents=True)
    freeze.write_text(gate.component_proof.freeze_sha256(cfg))
    output = tmp_path / "artifacts/eval"
    report = private / "release-evidence.json"
    data = json.dumps(ev).encode()
    monkeypatch.setenv("PM_EVAL_REPORT_SHA256", hashlib.sha256(data).hexdigest())
    report.write_bytes(data + b" ")
    with pytest.raises(ValueError):
        rescore(COMMIT, output)
    report.write_bytes(data)
    with pytest.raises(ValueError):
        rescore("0" * 40, output)
    monkeypatch.setenv("PM_EVAL_SAFETY_SHA256", "0" * 64)
    with pytest.raises(ValueError):
        rescore(COMMIT, output)
    assert not output.exists()
    monkeypatch.setenv("PM_EVAL_SAFETY_SHA256", ev["safety_trace_sha256"])
    assert rescore(COMMIT, output)["verdict"] == "PASS"
    assert list(output.iterdir()) == [output / report.name]
    assert (output / report.name).read_bytes() == data


def test_false_calibration_counts_block_when_off(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch, count=3)
    ev["calibrated_auto_enabled"] = cfg["calibrated_auto_enabled"] = False
    ev["published_calibration_gap"] = "Insufficient precision"
    assert assess(ev, cfg)["verdict"] == "PASS"
    cal = ev["decision_paths"]["calibrated_auto"]
    cal["group_bootstrap_95_lcb"] = 1.0
    assert assess(ev, cfg)["verdict"] == "BLOCK"
    cal["group_bootstrap_95_lcb"] = 0.0
    ev["metrics"]["calibration_ece"] = 0.0
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_membership_component_id_must_be_recomputed(tmp_path, monkeypatch):
    ev, cfg = evidence(tmp_path, monkeypatch)
    path = tmp_path / "membership.jsonl"
    members = [json.loads(row) for row in path.read_bytes().splitlines()]
    members[0]["component_id"] = members[1]["component_id"]
    ev["split_membership_sha256"] = cfg["split_membership_sha256"] = write_rows(
        path, members
    )
    assert assess(ev, cfg)["verdict"] == "BLOCK"


def test_workflow_cannot_downgrade_by_substituting_candidate(tmp_path):
    ev = gate._sample_valid_eval(COMMIT)
    cfg, _ = gate.validate_candidate_config(ev)
    (tmp_path / "candidate.json").write_text(json.dumps(cfg))
    (tmp_path / "evidence.json").write_text(json.dumps(ev))
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/ci/release_gate.py"),
            "validate-eval",
            "--eval-manifest",
            "evidence.json",
            "--candidate-config",
            "candidate.json",
        ],
        cwd=tmp_path,
        capture_output=True,
        check=False,
        env={
            **os.environ,
            "GITHUB_WORKFLOW_REF": "org/repo/.github/workflows/deploy.yml@refs/heads/main",
        },
    )
    assert result.returncode != 0
    assert b"BLOCK" in result.stdout
