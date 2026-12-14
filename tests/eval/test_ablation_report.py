import json

import pytest

from evaluation.scripts import register
from evaluation.scripts.ablation_report import write_report
from evaluation.scripts.report import report


def test_report_refuses_altered_decisions_and_unsafe_profiles(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run_id = "a" * 32
    folder = tmp_path / "artifacts/eval/comparison" / run_id
    folder.mkdir(parents=True)
    with pytest.raises(ValueError):
        write_report(folder, {"release_eligible": True}, {})
    names = [
        "exact_only",
        "fuzzy_only",
        "bm25_only",
        "dense_only",
        "hybrid_rrf",
        "hybrid_rerank",
        "hybrid_rerank_gates",
        "calibrated_policy",
    ]
    metrics = {"top_1": 0.5, "recall_at_k": 1, "mrr": 0.75, "review_rows": 2, "rows": 2}
    variants = {
        name: {"overall": metrics, "slices": {"language:vi": metrics}} for name in names
    }
    manifest = {
        "profile": "development",
        "release_eligible": False,
        "candidate_gate": "NOT_ELIGIBLE",
        "model_mode": "stub",
        "calibrated_auto_enabled": False,
        "provider_calls": 0,
        "tokens": 0,
        "compute_latency_ms": {"p95": 7},
        "variants": variants,
        "decision_paths": {
            "VERIFIED_IDENTIFIER": {
                "decisions": 0,
                "independent_components": 0,
                "cp95_lower": None,
                "group_bootstrap_lower": None,
                "errors": 0,
            }
        },
    }
    (folder / "manifest.json").write_text(json.dumps(manifest))
    rows = [
        {"row_id": "a", "expected": "x", "rank": 2, "auto_sku": None},
        {
            "row_id": "b",
            "expected": "y",
            "rank": 1,
            "auto_sku": "y",
            "auto_eligible": False,
        },
    ]
    for name in names:
        (folder / f"{name}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows)
        )
    write_report(folder, manifest, dict.fromkeys(names, rows))
    assert "NOT_ELIGIBLE" in report(run_id)
    errors = [
        json.loads(line) for line in (folder / "errors.jsonl").read_text().splitlines()
    ]
    assert sum(row["kind"] == "lower_rank" for row in errors) == 8
    assert sum(row["kind"] == "ineligible_auto" for row in errors) == 8
    (folder / "dense_only.jsonl").write_text("altered")
    with pytest.raises(ValueError, match="digest"):
        report(run_id)
    monkeypatch.setattr(register, "ROOT", tmp_path)
    monkeypatch.setattr(
        register, "load_env", lambda: pytest.fail("unexpected API setup")
    )
    with pytest.raises(ValueError, match="digest"):
        register.register(folder / "manifest.json")
