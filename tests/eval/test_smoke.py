import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from evaluation.scripts.run_eval import exact_predictions, run


def test_all_unsafe_predictions_fail_with_bounded_coverage(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "evaluation.scripts.run_eval.exact_predictions",
        lambda rows, *_: {r["row_id"]: "wrong" for r in rows},
    )
    result = run(tmp_path)
    metrics = result["metrics"]
    assert result["verdict"] == "FAIL"
    assert metrics["unsafe_acceptance"] == metrics["validation_rows"]
    assert metrics["eligible_coverage"] == 1


def test_dev_only(tmp_path):
    result = run(tmp_path)
    assert result["release_eligible"] is False
    assert result["metrics"]["unsafe_acceptance"] == 0
    assert result["metrics"]["verified_correct"] > 0
    assert result["metrics"]["eligible_coverage"] < 1
    path = tmp_path / result["run_id"]
    assert json.loads((path / "metrics.json").read_text()) == result["metrics"]
    assert (path / "per_slice.csv").read_text().count("\n") >= 6
    assert not (tmp_path / "release-evidence.json").exists()


@pytest.mark.parametrize(
    "key,value",
    [
        ("MODEL_MODE", "real"),
        ("CALIBRATED_AUTO_ENABLED", "true"),
        ("SPLIT", "test"),
        ("EVAL_SUITE", "all"),
        ("CONFIG", "release"),
    ],
)
def test_unauthorized_mode(key, value):
    env = dict(os.environ)
    env[key] = value
    proc = subprocess.run(
        [sys.executable, "-m", "evaluation.scripts.run_eval"],
        env=env,
        capture_output=True,
        check=False,
    )
    assert proc.returncode != 0 and b"only smoke" in proc.stderr


def test_smoke_never_opens_other_labels(tmp_path, monkeypatch):
    original = Path.open

    def scoped(path, *args, **kwargs):
        if path.name == "labels.jsonl":
            assert path.parent.name == "validation"
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", scoped)
    run(tmp_path)


def test_full_tuple_cannot_run_on_development_evidence(tmp_path):
    env = dict(
        os.environ,
        EVAL_SUITE="all",
        SPLIT="test",
        CONFIG="release",
        MODEL_MODE="stub",
        CALIBRATED_AUTO_ENABLED="false",
    )
    env.pop("PM_EVAL_PROOF_DIR", None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    result = subprocess.run(
        [sys.executable, "-m", "evaluation.scripts.run_eval"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0 and b"protected scorer" in result.stderr
    assert not (tmp_path / "artifacts").exists()


def test_one_mapping_required():
    root = Path("datasets/fixtures/smoke")

    def rows(name):
        return [
            json.loads(line)
            for line in (root / f"{name}.jsonl").read_bytes().splitlines()
        ]

    inputs = rows("validation/inputs")
    mappings = rows("mappings")
    catalog = rows("catalog")
    exact = exact_predictions(inputs, catalog, mappings)
    assert any(exact.values())
    assert not any(exact_predictions(inputs, catalog, mappings + mappings).values())
    for row in inputs:
        row["pack"] = None
    assert not any(exact_predictions(inputs, catalog, mappings).values())
