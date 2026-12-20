from __future__ import annotations

import io
from typing import Any

import pytest
import test_matching_and_index as fixtures
from PIL import Image
from test_document_pipeline import StubCoreForExtract
from test_matching_and_index import JOB_ID, StubCoreForMatch

from pharmamatch.indexing.qdrant_indexer import QdrantRestClient
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.ocr_client import OCRBridgeError
from pharmamatch.providers.retrieval_client import RetrievalProviderError
from pharmamatch.stage_timings import AttemptTimings, measure
from pharmamatch.workers.extract_worker import execute_extract_job
from pharmamatch.workers.match_worker import execute_match_job


def stages(payload: dict[str, Any]) -> dict[str, str]:
    data: list[dict[str, Any]] = payload["observations"]
    result = {item["stage"]: item["status"] for item in data}
    assert len(result) == len(data)
    for item in data:
        assert set(item) == {"stage", "status", "calls", "durationMs"}
        assert 0 <= item["durationMs"] <= 86_400_000
        if item["status"] == "SKIPPED":
            assert item["durationMs"] == item["calls"] == 0
        else:
            assert 1 <= item["calls"] <= 1_000_000
    return result


def test_worker_stub_and_failed_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QDRANT_URL", raising=False)
    core = StubCoreForMatch()
    assert execute_match_job(core=core, job_id=JOB_ID)["status"] == "RECORDED"
    assert stages(core.committed_matches[0]) == {
        "EMBEDDING": "SKIPPED",
        "RETRIEVAL": "DEGRADED",
        "RERANKING": "SKIPPED",
        "MATCHING": "DEGRADED",
    }

    def unavailable(**kwargs: Any) -> None:
        raise ValueError("private service details")

    monkeypatch.setattr(core, "resolve_match_candidates", unavailable)
    assert execute_match_job(core=core, job_id=JOB_ID)["status"] == "FAILED_INFRA"
    assert stages(core.failures[0]) == {
        "EMBEDDING": "SKIPPED",
        "RETRIEVAL": "FAILED",
        "RERANKING": "SKIPPED",
        "MATCHING": "SKIPPED",
    }


@pytest.mark.parametrize("failure", ["EMBEDDING", "RERANKING", None])
def test_provider_failures_are_visible_after_recovery(
    monkeypatch: pytest.MonkeyPatch, failure: str | None
) -> None:
    monkeypatch.setattr(AIRuntimeConfig, "is_real", True)
    monkeypatch.setenv("QDRANT_URL", "http://unused.invalid")
    rows = [row | {"supplierSku": None} for row in fixtures.sample_rows()]
    monkeypatch.setattr(fixtures, "sample_rows", lambda: rows)
    calls = 0

    def embed(*, texts: list[str], **kwargs: Any) -> list[list[float]]:
        if failure == "EMBEDDING":
            raise RetrievalProviderError("UNAVAILABLE", "private input")
        return [[1.0] for _ in texts]

    def rerank(**kwargs: Any) -> dict[int, float]:
        nonlocal calls
        calls += 1
        if failure == "RERANKING":
            raise RetrievalProviderError("UNAVAILABLE", "private input")
        return {0: 0.75}

    monkeypatch.setattr("pharmamatch.matching.retrieval.embed_texts", embed)
    monkeypatch.setattr("pharmamatch.matching.engine.rerank_documents", rerank)

    def empty_ranks(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {}

    monkeypatch.setattr(QdrantRestClient, "query_for_generation", empty_ranks)
    core = StubCoreForMatch()
    assert execute_match_job(core=core, job_id=JOB_ID)["status"] == "RECORDED"
    payload = core.committed_matches[0]
    observed = stages(payload)
    assert observed["MATCHING"] == ("DEGRADED" if failure else "SUCCEEDED")
    if failure:
        assert observed[failure] == "FAILED"
    if failure == "EMBEDDING":
        assert observed["RETRIEVAL"] == "DEGRADED"
        assert observed["RERANKING"] == "SKIPPED"
    else:
        assert observed["EMBEDDING"] == observed["RETRIEVAL"] == "SUCCEEDED"
        if not failure:
            assert calls > 1
            assert observed["RERANKING"] == "SUCCEEDED"
    stats = next(s for s in payload["observations"] if s["stage"] == "RERANKING")
    assert stats["calls"] == calls


def test_extraction_and_ocr_observations(monkeypatch: pytest.MonkeyPatch) -> None:
    core = StubCoreForExtract(
        content=b"Name,Qty,Price\nExample,1,100",
        filename="quote.csv",
        declared_mime="text/csv",
    )
    assert execute_extract_job(core=core, job_id=JOB_ID)["status"] == "RECORDED"
    assert stages(core.committed_results[0]) == {
        "OCR": "SKIPPED",
        "EXTRACTION": "SUCCEEDED",
    }

    def down(**kwargs: Any) -> None:
        raise OCRBridgeError("OCR_BRIDGE_UNAVAILABLE", "private message")

    monkeypatch.setattr(AIRuntimeConfig, "is_real", True)
    monkeypatch.setattr("pharmamatch.parsers.pdf_and_image.call_ocr_bridge", down)
    buf = io.BytesIO()
    Image.new("RGB", (400, 400)).save(buf, "PNG")
    image = StubCoreForExtract(
        content=buf.getvalue(), filename="quote.png", declared_mime="image/png"
    )
    assert execute_extract_job(core=image, job_id=JOB_ID)["status"] == "RECORDED"
    assert stages(image.committed_results[0]) == {
        "OCR": "FAILED",
        "EXTRACTION": "DEGRADED",
    }


def test_extract_failure_has_no_untrusted_error_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(**kwargs: Any) -> None:
        raise RuntimeError("private input")

    monkeypatch.setattr(
        "pharmamatch.workers.extract_worker.run_extraction_pipeline", fail
    )
    core = StubCoreForExtract(
        content=b"a", filename="quote.csv", declared_mime="text/csv"
    )
    assert execute_extract_job(core=core, job_id=JOB_ID)["status"] == "FAILED_INFRA"
    assert stages(core.failures[0]) == {"OCR": "SKIPPED", "EXTRACTION": "FAILED"}
    assert "private" not in str(core.failures[0])


def test_timing_aggregates_partial_failures_and_resets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ticks = iter([0, 2_400_000, 3_000_000, 7_700_000])
    monkeypatch.setattr("pharmamatch.stage_timings.monotonic_ns", lambda: next(ticks))
    timings = AttemptTimings("RERANKING")
    with timings.collect():
        with measure("RERANKING"):
            pass
        with pytest.raises(ValueError), measure("RERANKING"):
            raise ValueError("untrusted details")
    assert timings.observations() == [
        {"stage": "RERANKING", "durationMs": 7, "calls": 2, "status": "DEGRADED"}
    ]
    with measure("RERANKING"):
        pass
    assert timings.observations()[0]["calls"] == 2
