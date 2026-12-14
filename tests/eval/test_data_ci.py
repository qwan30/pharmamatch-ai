from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.ci import preflight

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "path",
    [
        "data/dbt/models/source.sql",
        "datasets/sources/registry.json",
        "tests/eval/test_smoke.py",
        "compose.data.yaml",
        "infra/data/core.tf",
        "scripts/data/stack.py",
        ".github/workflows/evaluation.yml",
    ],
)
def test_data_only_change_is_required(path):
    with patch.object(
        preflight, "_detect_changed_files", return_value=([path], True, "test")
    ):
        r, code = preflight.compute_preflight(
            ROOT, "pull_request", "synchronize", "", "", False, False
        )
    assert r["run_data"] and r["run_eval_smoke"] and r["run_ai_python"]
    assert not code, r["activation_errors"]


def test_real_job_requires_full_runner():
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/evaluation.yml").read_bytes())
    gate = workflow["jobs"]["real-provider-eval-gate"]
    assert "needs.eval-preflight.outputs.has_eval_full == 'true'" in gate["if"]


def test_release_markers_do_not_activate_smoke_only_runner(monkeypatch):
    existing = preflight._is_non_empty_file
    markers = {"frozen-test.sha256", "release.yaml"}
    monkeypatch.setattr(
        preflight, "_is_non_empty_file",
        lambda p: p.name != "run_sealed.py" and (p.name in markers or existing(p)),
    )
    flags, _ = preflight._detect_manifests(ROOT)
    assert flags["has_eval_smoke"]
    assert not flags["has_eval_full"]


def test_missing_runner_fails_closed(tmp_path):
    for f in [
        "datasets/manifests/real-world/x/manifest.json",
        "data/pyproject.toml",
        "Makefile",
    ]:
        path = tmp_path / f
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("dp-test:\n")
    found, errors = preflight._detect_manifests(tmp_path)
    assert not found["has_eval_data"]
    assert any("data platform" in msg for msg in errors)
