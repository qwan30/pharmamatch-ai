from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, cast

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
EVAL_SCRIPT = REPO_ROOT / "evaluation/scripts/run_real_eval.py"


def _load_eval_module() -> Any:
    spec = importlib.util.spec_from_file_location("run_real_eval", EVAL_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_real_eval_corpus_sizes_and_matching_gate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod = _load_eval_module()
    corpus = mod.build_extraction_corpus()
    assert len(corpus) >= 20
    assert any(c["expect_kind"] == "abstain" for c in corpus)
    assert any(c["expect_kind"] == "injection" for c in corpus)

    snapshot, rows = mod.build_matching_benchmark()
    assert len(rows) >= 100
    assert len(cast(list[Any], snapshot["items"])) >= 12

    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("CALIBRATED_AUTO_ENABLED", "false")
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("RERANK_API_KEY", raising=False)

    cfg = mod.AIRuntimeConfig.from_env()
    match_out = mod._eval_matching(cfg)
    base = match_out["baseline_stub_hybrid"]
    assert base["total_rows"] == 120
    assert base["false_auto_match_count"] == 0
    assert base["conflict_blocked_count"] == base["conflict_rows"]
    assert match_out["real_bge_m3_reranker"]["status"] == "BLOCKED_MISSING_CREDENTIALS"
