from __future__ import annotations

from typing import Any, cast

import httpx
from fastapi.testclient import TestClient

from app.main import app
from pharmamatch.clients.core_internal import (
    BudgetReservation,
    ClaimedJob,
    QuarantinePayload,
)
from pharmamatch.indexing.qdrant_indexer import run_index_rebuild
from pharmamatch.matching.engine import match_document_rows
from pharmamatch.security.workload_auth import mint_workload_token

TENANT_ID = "44444444-4444-4444-8444-444444444444"
JOB_ID = "22222222-2222-4222-8222-222222222222"
GEN_ID = "55555555-5555-4555-8555-555555555555"
DOC_ID = "11111111-1111-4111-8111-111111111111"
RUN_ID = "33333333-3333-4333-8333-333333333333"
SKU1_ID = "66666666-6666-4666-8666-666666666661"
REV1_ID = "77777777-7777-4777-8777-777777777771"
SKU2_ID = "66666666-6666-4666-8666-666666666662"
REV2_ID = "77777777-7777-4777-8777-777777777772"
ROW1_ID = "88888888-8888-4888-8888-888888888881"
RREV1_ID = "99999999-9999-4999-8999-999999999991"
ROW2_ID = "88888888-8888-4888-8888-888888888882"
RREV2_ID = "99999999-9999-4999-8999-999999999992"
TRACE = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
TEST_SECRET = "m" * 64


def _unit_vec(seed: int, dim: int = 1024) -> list[float]:
    vec = [0.0] * dim
    vec[seed % dim] = 1.0
    return vec


def _catalog_snapshot() -> dict[str, Any]:
    return {
        "tenantId": TENANT_ID,
        "activeSkuCount": 2,
        "archivedSkuCount": 0,
        "checksum": "c" * 64,
        "watermarkAt": "2026-12-14T10:00:00Z",
        "items": [
            {
                "skuId": SKU1_ID,
                "skuRevisionId": REV1_ID,
                "skuRevisionNo": 1,
                "skuCode": "SYN-PARA-500",
                "brand": "Pana Example",
                "genericName": "Paracetamol",
                "dosageForm": "TABLET",
                "route": "ORAL",
                "releaseType": "IMMEDIATE",
                "manufacturerCode": "SYN-MFR-01",
                "packOrderUnit": "BOX",
                "packBaseUnit": "TABLET",
                "packBaseUnitsPerOrderPack": 100,
                "status": "ACTIVE",
                "identitySignature": "sig-500",
                "components": [
                    {
                        "ingredientCode": "ING-PARA",
                        "ingredientNames": ["PARACETAMOL"],
                        "amount": "500",
                        "unit": "mg",
                        "denominatorAmount": "1",
                        "denominatorUnit": "tablet",
                    }
                ],
                "verifiedIdentifiers": ["SUP-PARA-500"],
                "verifiedAliases": ["Paracetamol 500mg"],
            },
            {
                "skuId": SKU2_ID,
                "skuRevisionId": REV2_ID,
                "skuRevisionNo": 1,
                "skuCode": "SYN-AMOX-500",
                "brand": "Amox Example",
                "genericName": "Amoxicillin",
                "dosageForm": "CAPSULE",
                "route": "ORAL",
                "releaseType": "IMMEDIATE",
                "manufacturerCode": "SYN-MFR-02",
                "packOrderUnit": "BOX",
                "packBaseUnit": "CAPSULE",
                "packBaseUnitsPerOrderPack": 100,
                "status": "ACTIVE",
                "identitySignature": "sig-amox",
                "components": [
                    {
                        "ingredientCode": "ING-AMOX",
                        "ingredientNames": ["AMOXICILLIN"],
                        "amount": "500",
                        "unit": "mg",
                        "denominatorAmount": "1",
                        "denominatorUnit": "capsule",
                    }
                ],
                "verifiedIdentifiers": ["SUP-AMOX-500"],
                "verifiedAliases": ["Amoxicillin 500mg"],
            },
        ],
    }


class _CoreStub:
    def __init__(self) -> None:
        self.promoted: list[dict[str, Any]] = []

    def claim_job(self, **_kwargs: Any) -> ClaimedJob:
        return ClaimedJob(
            claimed=True,
            reason=None,
            job_id=JOB_ID,
            tenant_id=TENANT_ID,
            entity_type="DOCUMENT",
            entity_id=DOC_ID,
            run_id=RUN_ID,
            stage="MATCH_ROWS",
            queue="match",
            generation=1,
            fence_token=1,
            attempt_no=1,
            lease_until="2026-12-14T11:00:00Z",
            input_hash="h" * 64,
            traceparent=TRACE,
            payload={},
        )

    def heartbeat_job(self, **_kwargs: Any) -> dict[str, Any]:
        return {"jobId": JOB_ID, "state": "RUNNING"}

    def fetch_quarantine_content(self, **_kwargs: Any) -> QuarantinePayload:
        return QuarantinePayload(
            content=b"",
            sha256="0" * 64,
            filename="q.csv",
            declared_mime="text/csv",
            exceeded_max_bytes=False,
        )

    def record_scan_result(self, **_kwargs: Any) -> dict[str, Any]:
        return {}

    def upload_document_artifact(self, **_kwargs: Any) -> dict[str, Any]:
        return {}

    def reserve_ai_budget(self, **_kwargs: Any) -> BudgetReservation:
        return BudgetReservation(True, None, "2026-12-14", 50000, 0, 50000, None)

    def record_ai_usage(self, **_kwargs: Any) -> dict[str, Any]:
        return {}

    def record_extraction_result(self, **_kwargs: Any) -> dict[str, Any]:
        return {}

    def get_catalog_index_snapshot(self, **_kwargs: Any) -> dict[str, Any]:
        return _catalog_snapshot()

    def record_match_result(self, **_kwargs: Any) -> dict[str, Any]:
        return {}

    def promote_catalog_index_generation(
        self, *, generation_id: str, payload: dict[str, Any], **_kwargs: Any
    ) -> dict[str, Any]:
        self.promoted.append(payload)
        return {
            "generationId": generation_id,
            "status": "ACTIVE",
            "activeGeneration": payload["collectionName"],
            "preservedPrevious": False,
        }

    def fail_job(self, **_kwargs: Any) -> dict[str, Any]:
        return {"jobId": JOB_ID, "state": "RETRY_WAIT"}


def test_real_index_rebuild_uses_bge_m3_1024_and_reports_real_models(
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sk-sf-test")
    monkeypatch.setenv("QDRANT_URL", "http://qdrant.local:6333")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    qdrant_puts: list[tuple[str, dict[str, Any]]] = []
    qdrant_posts: list[tuple[str, dict[str, Any]]] = []

    def fake_post(
        _self: httpx.Client, url: httpx.URL | str, **kwargs: Any
    ) -> httpx.Response:
        target = str(url)
        body = cast(dict[str, Any], kwargs.get("json") or {})
        if target.endswith("/embeddings"):
            texts = cast(list[str], body.get("input") or [])
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": idx, "embedding": _unit_vec(idx)}
                        for idx in range(len(texts))
                    ]
                },
                request=httpx.Request("POST", target),
            )
        if target.endswith("/points/count"):
            qdrant_posts.append((target, body))
            counted = sum(len(b.get("points") or []) for _, b in qdrant_puts)
            return httpx.Response(
                200,
                json={"result": {"count": counted}},
                request=httpx.Request("POST", target),
            )
        raise AssertionError(f"Unexpected POST {target}")

    def fake_put(
        _self: httpx.Client, url: httpx.URL | str, **kwargs: Any
    ) -> httpx.Response:
        target = str(url)
        body = cast(dict[str, Any], kwargs.get("json") or {})
        qdrant_puts.append((target, body))
        return httpx.Response(
            200, json={"result": True}, request=httpx.Request("PUT", target)
        )

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    monkeypatch.setattr(httpx.Client, "put", fake_put)

    core = _CoreStub()
    result = run_index_rebuild(
        core=core,
        tenant_id=TENANT_ID,
        job_id=JOB_ID,
        generation_id=GEN_ID,
        worker_id="worker-real-index",
        fence_token=1,
        request_id="req-real-idx-1",
        traceparent=TRACE,
        qdrant_enabled=True,
    )

    assert result["status"] == "ACTIVE"
    assert result["indexedCount"] == 2
    assert core.promoted[0]["embeddingModel"] == "BAAI/bge-m3"
    assert core.promoted[0]["rerankerModel"] == "BAAI/bge-reranker-v2-m3"

    create_req = qdrant_puts[0][1]
    assert create_req["vectors"]["dense_bge_m3"]["size"] == 1024
    points_req = qdrant_puts[2][1]
    assert len(points_req["points"][0]["vector"]["dense_bge_m3"]) == 1024
    assert len(qdrant_posts) == 1


def test_real_matching_uses_bge_m3_and_reranker_and_preserves_g01_g11(
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("CALIBRATED_AUTO_ENABLED", "false")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sk-sf-test")

    seen_endpoints: list[str] = []

    def fake_post(
        _self: httpx.Client, url: httpx.URL | str, **kwargs: Any
    ) -> httpx.Response:
        target = str(url)
        seen_endpoints.append(target)
        body = cast(dict[str, Any], kwargs.get("json") or {})
        if target.endswith("/embeddings"):
            texts = cast(list[str], body.get("input") or [])
            embeddings: list[dict[str, Any]] = []
            for idx, txt in enumerate(texts):
                seed = 0 if "Paracetamol" in txt else 1
                embeddings.append({"index": idx, "embedding": _unit_vec(seed)})
            return httpx.Response(
                200,
                json={"data": embeddings},
                request=httpx.Request("POST", target),
            )
        if target.endswith("/rerank"):
            docs = cast(list[str], body.get("documents") or [])
            scores = [
                {
                    "index": idx,
                    "relevance_score": 0.94 if "Paracetamol" in doc else 0.12,
                }
                for idx, doc in enumerate(docs)
            ]
            return httpx.Response(
                200,
                json={"results": scores},
                request=httpx.Request("POST", target),
            )
        raise AssertionError(f"Unexpected POST {target}")

    monkeypatch.setattr(httpx.Client, "post", fake_post)

    rows: list[dict[str, Any]] = [
        {
            "rowId": ROW1_ID,
            "rowRevisionId": RREV1_ID,
            "sourceRowKey": "BaoGia!R1",
            "rawName": "Paracetamol 500mg tablet Box 100",
            "supplierSku": None,
            "brand": "Pana Example",
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "strengthRaw": ["500 mg"],
            "evidenceIds": ["ev-1"],
            "issues": [],
        },
        {
            "rowId": ROW2_ID,
            "rowRevisionId": RREV2_ID,
            "sourceRowKey": "BaoGia!R2",
            "rawName": "Pana Example 650mg tablet Box 100",
            "supplierSku": "SUP-PARA-500",
            "brand": "Pana Example",
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "strengthRaw": ["650 mg"],
            "evidenceIds": ["ev-2"],
            "issues": [],
        },
    ]

    report = match_document_rows(
        document_id=DOC_ID,
        run_id=RUN_ID,
        tenant_id=TENANT_ID,
        policy_version="policy-v1",
        calibrated_auto_enabled=True,
        rows=rows,
        snapshot=_catalog_snapshot(),
    )

    assert any(u.endswith("/embeddings") for u in seen_endpoints)
    assert any(u.endswith("/rerank") for u in seen_endpoints)
    assert report["retrievalDegraded"] is False
    assert report["modelVersion"] == "BAAI/bge-m3+BAAI/bge-reranker-v2-m3"

    matched_rows = cast(list[dict[str, Any]], report["rows"])
    r1, r2 = matched_rows
    assert r1["decision"] == "NEEDS_REVIEW"
    assert r1["selectedSkuId"] is None
    assert "CALIBRATED_AUTO_DISABLED" in r1["reasonCodes"]
    cands1 = cast(list[dict[str, Any]], r1["candidates"])
    assert cands1[0]["skuId"] == SKU1_ID
    assert cands1[0]["rerankerScoreBps"] == 9400

    assert r2["decision"] == "REJECTED_CONFLICT"
    assert r2["selectedSkuId"] is None
    assert "G04_CONFLICT" in r2["reasonCodes"] or any(
        str(code).startswith("G04_") for code in cast(list[Any], r2["reasonCodes"])
    )


def test_real_matching_and_index_endpoints_fail_closed_503_when_siliconflow_missing(
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("PM_WORKLOAD_KEY", TEST_SECRET)
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("RERANK_API_KEY", raising=False)

    client = TestClient(app)

    match_tok = mint_workload_token(
        secret=TEST_SECRET,
        audience="pm-ai",
        scope="documents.match",
        subject="core",
    )
    resp_match = client.post(
        "/ai/v1/match",
        json={
            "documentId": DOC_ID,
            "jobId": JOB_ID,
            "runId": RUN_ID,
            "tenantId": TENANT_ID,
            "workerId": "worker-real-match",
            "fenceToken": 1,
            "policyVersion": "policy-v1",
            "calibratedAutoEnabled": False,
        },
        headers={
            "Authorization": f"Bearer {match_tok}",
            "Idempotency-Key": "real-match-503",
            "traceparent": TRACE,
        },
    )
    assert resp_match.status_code == 503
    assert resp_match.json()["code"] == "UNAVAILABLE"

    idx_tok = mint_workload_token(
        secret=TEST_SECRET,
        audience="pm-ai",
        scope="catalog.index",
        subject="core",
    )
    resp_idx = client.post(
        "/ai/v1/index/rebuild",
        json={
            "tenantId": TENANT_ID,
            "jobId": JOB_ID,
            "generationId": GEN_ID,
            "workerId": "worker-real-index",
            "fenceToken": 1,
        },
        headers={
            "Authorization": f"Bearer {idx_tok}",
            "Idempotency-Key": "real-idx-503",
            "traceparent": TRACE,
        },
    )
    assert resp_idx.status_code == 503
    assert resp_idx.json()["code"] == "UNAVAILABLE"
