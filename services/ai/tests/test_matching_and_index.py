from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from app.main import app
from app.routers import tasks as tasks_router
from pharmamatch.clients.core_internal import (
    BudgetReservation,
    ClaimedJob,
    QuarantinePayload,
    StaleFenceError,
)
from pharmamatch.indexing.qdrant_indexer import run_index_rebuild
from pharmamatch.matching.engine import (
    build_dense_vector,
    match_document_rows,
    verified_match,
)
from pharmamatch.matching.gates import evaluate_gates_from_dict
from pharmamatch.security.workload_auth import mint_workload_token
from pharmamatch.workers.celery_app import STAGE_ROUTING
from pharmamatch.workers.match_worker import execute_match_job

REPO_ROOT = Path(__file__).resolve().parents[3]
VECTORS_PATH = REPO_ROOT / "contracts/identity-rules/gate-test-vectors.jsonl"

DOC_ID = "11111111-1111-4111-8111-111111111111"
JOB_ID = "22222222-2222-4222-8222-222222222222"
RUN_ID = "33333333-3333-4333-8333-333333333333"
TENANT_ID = "44444444-4444-4444-8444-444444444444"
GEN_ID = "55555555-5555-4555-8555-555555555555"
SKU1_ID = "66666666-6666-4666-8666-666666666661"
REV1_ID = "77777777-7777-4777-8777-777777777771"
SKU2_ID = "66666666-6666-4666-8666-666666666662"
REV2_ID = "77777777-7777-4777-8777-777777777772"
ROW1_ID = "88888888-8888-4888-8888-888888888881"
RREV1_ID = "99999999-9999-4999-8999-999999999991"
ROW2_ID = "88888888-8888-4888-8888-888888888882"
RREV2_ID = "99999999-9999-4999-8999-999999999992"
ROW3_ID = "88888888-8888-4888-8888-888888888883"
RREV3_ID = "99999999-9999-4999-8999-999999999993"
TRACE = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
TEST_SECRET = "m" * 64


def sample_snapshot() -> dict[str, Any]:
    return {
        "tenantId": TENANT_ID,
        "activeSkuCount": 1,
        "archivedSkuCount": 1,
        "checksum": "a" * 64,
        "watermarkAt": "2026-12-13T15:00:00Z",
        "items": [
            {
                "skuId": SKU1_ID,
                "skuRevisionId": REV1_ID,
                "skuRevisionNo": 1,
                "skuCode": "SYN-PM-0101",
                "brand": "Pana Example Extra",
                "genericName": "Paracetamol Caffeine",
                "dosageForm": "TABLET",
                "route": "ORAL",
                "releaseType": "IMMEDIATE",
                "manufacturerCode": "SYN-MFR-01",
                "packOrderUnit": "BOX",
                "packBaseUnit": "TABLET",
                "packBaseUnitsPerOrderPack": 100,
                "status": "ACTIVE",
                "identitySignature": "sig-0101",
                "components": [
                    {
                        "ingredientCode": "ING-A",
                        "amount": "500",
                        "unit": "mg",
                        "denominatorAmount": "1",
                        "denominatorUnit": "tablet",
                    },
                    {
                        "ingredientCode": "ING-B",
                        "amount": "65",
                        "unit": "mg",
                        "denominatorAmount": "1",
                        "denominatorUnit": "tablet",
                    },
                ],
                "verifiedIdentifiers": ["SUP-0101", "SYN-PM-0101"],
                "verifiedAliases": ["Pana Extra", "Paracetamol Extra Syn"],
            },
            {
                "skuId": SKU2_ID,
                "skuRevisionId": REV2_ID,
                "skuRevisionNo": 1,
                "skuCode": "SYN-PM-ARCH",
                "brand": "Old Archived Med",
                "genericName": "Archived",
                "dosageForm": "TABLET",
                "route": "ORAL",
                "releaseType": "IMMEDIATE",
                "manufacturerCode": "SYN-MFR-01",
                "packOrderUnit": "BOX",
                "packBaseUnit": "TABLET",
                "packBaseUnitsPerOrderPack": 100,
                "status": "ARCHIVED",
                "identitySignature": "sig-arch",
                "components": [
                    {
                        "ingredientCode": "ING-A",
                        "amount": "500",
                        "unit": "mg",
                        "denominatorAmount": "1",
                        "denominatorUnit": "tablet",
                    }
                ],
                "verifiedIdentifiers": ["SUP-ARCH"],
                "verifiedAliases": [],
            },
        ],
    }


def sample_rows() -> list[dict[str, Any]]:
    return [
        {
            "rowId": ROW1_ID,
            "rowRevisionId": RREV1_ID,
            "sourceRowKey": "BaoGia!R3",
            "rawName": "Pana Example Extra 500mg + 65mg tablet Box 100",
            "supplierSku": "SUP-0101",
            "brand": "Pana Example Extra",
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "strengthRaw": ["500 mg", "65 mg"],
            "evidenceIds": ["ev-1"],
            "issues": [],
        },
        {
            "rowId": ROW2_ID,
            "rowRevisionId": RREV2_ID,
            "sourceRowKey": "BaoGia!R4",
            "rawName": "Pana Example Extra 650mg tablet Box 100",
            "supplierSku": "SUP-0101",
            "brand": "Pana Example Extra",
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "strengthRaw": ["650 mg"],
            "evidenceIds": ["ev-2"],
            "issues": [],
        },
        {
            "rowId": ROW3_ID,
            "rowRevisionId": RREV3_ID,
            "sourceRowKey": "BaoGia!R5",
            "rawName": "Pana Exampel Extra",
            "supplierSku": None,
            "brand": "Pana Exampel Extra",
            "dosageForm": None,
            "route": None,
            "releaseType": None,
            "manufacturer": None,
            "packRaw": None,
            "strengthRaw": [],
            "evidenceIds": ["ev-3"],
            "issues": [],
        },
    ]


class StubCoreForMatch:
    def __init__(self, *, stale_on_commit: bool = False) -> None:
        self.stale_on_commit = stale_on_commit
        self.committed_matches: list[dict[str, Any]] = []
        self.promoted: list[dict[str, Any]] = []
        self.failures: list[dict[str, Any]] = []

    def claim_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        queue: str,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> ClaimedJob:
        return ClaimedJob(
            claimed=True,
            reason=None,
            job_id=job_id,
            tenant_id=TENANT_ID,
            entity_type="DOCUMENT",
            entity_id=DOC_ID,
            run_id=RUN_ID,
            stage="MATCH_ROWS",
            queue=queue,
            generation=1,
            fence_token=9,
            attempt_no=1,
            lease_until="2026-12-13T16:00:00Z",
            input_hash="h" * 64,
            traceparent=traceparent,
            payload={
                "documentId": DOC_ID,
                "runId": RUN_ID,
                "policyVersion": "policy-v1",
                "calibratedAutoEnabled": False,
                "rows": sample_rows(),
            },
        )

    def heartbeat_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {"jobId": job_id, "fenceToken": fence_token, "state": "RUNNING"}

    def fetch_quarantine_content(
        self,
        *,
        document_id: str,
        job_id: str,
        fence_token: int,
        worker_id: str,
        max_bytes: int,
        request_id: str,
        traceparent: str,
    ) -> QuarantinePayload:
        return QuarantinePayload(
            content=b"",
            sha256="0" * 64,
            filename="doc.csv",
            declared_mime="text/csv",
            exceeded_max_bytes=False,
        )

    def record_scan_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def upload_document_artifact(
        self,
        *,
        document_id: str,
        artifact_name: str,
        kind: str,
        content: bytes,
        job_id: str,
        fence_token: int,
        worker_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def reserve_ai_budget(
        self,
        *,
        tenant_id: str,
        job_id: str | None,
        call_id: str,
        provider: str,
        model: str,
        estimated_tokens: int,
        request_id: str,
        traceparent: str,
    ) -> BudgetReservation:
        return BudgetReservation(True, None, "2026-12-13", 50000, 0, 50000, None)

    def record_ai_usage(
        self,
        *,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def record_extraction_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return {}

    def get_catalog_index_snapshot(
        self,
        *,
        tenant_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        return sample_snapshot()

    def resolve_match_candidates(
        self,
        *,
        row_offset: int | None = None,
        sku_ids: list[str] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        items = [
            item for item in sample_snapshot()["items"] if item["status"] == "ACTIVE"
        ]
        rows: list[dict[str, Any]] = []
        if row_offset is not None:
            for row in sample_rows()[row_offset : row_offset + 100]:
                exact = SKU1_ID if row["supplierSku"] == "SUP-0101" else None
                rows.append(
                    {
                        "rowId": row["rowId"],
                        "exactSkuId": exact,
                        "exactConflict": False,
                        "fuzzySkuIds": [SKU1_ID],
                    }
                )
        return {
            "activeGenerationId": GEN_ID,
            "collectionName": "test_collection",
            "rows": rows,
            "items": [
                item for item in items if sku_ids is None or item["skuId"] in sku_ids
            ],
        }

    def record_match_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        if self.stale_on_commit:
            raise StaleFenceError("409 STALE_FENCE")
        self.committed_matches.append(payload)
        return {
            "documentId": document_id,
            "documentStatus": "NEEDS_REVIEW",
            "matchRunId": RUN_ID,
            "jobId": payload["jobId"],
            "jobState": "SUCCEEDED",
            "summary": {
                "totalRows": len(payload["rows"]),
                "autoMatchedCount": 1,
                "needsReviewCount": 1,
                "unmatchedCount": 0,
                "rejectedConflictCount": 1,
                "manualMatchedCount": 0,
                "excludedCount": 0,
                "retrievalDegraded": payload["retrievalDegraded"],
            },
        }

    def promote_catalog_index_generation(
        self,
        *,
        generation_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        self.promoted.append(payload)
        mismatch = payload["indexedCount"] != payload["expectedActiveCount"]
        return {
            "generationId": generation_id,
            "status": "FAILED" if mismatch else "ACTIVE",
            "activeGeneration": None if mismatch else payload["collectionName"],
            "preservedPrevious": mismatch,
            "reason": "COUNT_MISMATCH" if mismatch else None,
        }

    def fail_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        error_code: str,
        error_message: str,
        retryable: bool,
        retry_after_seconds: int | None,
        observations: list[dict[str, object]] | None = None,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        self.failures.append(
            {
                "job_id": job_id,
                "error_code": error_code,
                "error_message": error_message,
                "observations": observations,
            }
        )
        return {"jobId": job_id, "state": "RETRY_WAIT"}


def test_all_gate_test_vectors_exact_parity() -> None:
    lines = [
        line.strip()
        for line in VECTORS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lines) >= 260
    for line in lines:
        vec = json.loads(line)
        result = evaluate_gates_from_dict(vec["observed"], vec["candidate"])
        assert result == vec["expected"], (
            vec["id"],
            vec["description"],
            result,
            vec["expected"],
        )


def test_at07_at08_at09_at10_at11_hybrid_matching_engine() -> None:
    report = match_document_rows(
        document_id=DOC_ID,
        run_id=RUN_ID,
        tenant_id=TENANT_ID,
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=sample_rows(),
        snapshot=sample_snapshot(),
        simulate_qdrant_outage=True,
    )
    assert report["retrievalDegraded"] is True
    r1, r2, r3 = report["rows"]
    assert r1["decision"] == "AUTO_MATCHED"
    assert r1["decisionReason"] == "VERIFIED_IDENTIFIER"
    assert r1["usedExactFastPath"] is True
    assert r1["usedSemanticRetrieval"] is False
    assert r1["selectedSkuId"] == SKU1_ID

    assert r2["decision"] == "REJECTED_CONFLICT"
    assert r2["selectedSkuId"] is None

    assert r3["decision"] == "NEEDS_REVIEW"
    assert r3["selectedSkuId"] is None


def test_at34_index_rebuild_interrupt_and_count_mismatch_preserve_previous() -> None:
    core = StubCoreForMatch()
    res_int = run_index_rebuild(
        core=core,
        tenant_id=TENANT_ID,
        job_id=JOB_ID,
        generation_id=GEN_ID,
        worker_id="worker-index-1",
        fence_token=2,
        request_id="req-int",
        traceparent=TRACE,
        simulate_interrupt=True,
        qdrant_enabled=False,
    )
    assert res_int["status"] == "FAILED"
    assert res_int["preservedPrevious"] is True
    assert len(core.promoted) == 0

    res_mis = run_index_rebuild(
        core=core,
        tenant_id=TENANT_ID,
        job_id=JOB_ID,
        generation_id=GEN_ID,
        worker_id="worker-index-1",
        fence_token=2,
        request_id="req-mis",
        traceparent=TRACE,
        simulate_count_mismatch=True,
        qdrant_enabled=False,
    )
    assert res_mis["status"] == "FAILED"
    assert res_mis["preservedPrevious"] is True
    assert len(core.promoted) == 1

    res_ok = run_index_rebuild(
        core=core,
        tenant_id=TENANT_ID,
        job_id=JOB_ID,
        generation_id=GEN_ID,
        worker_id="worker-index-1",
        fence_token=2,
        request_id="req-ok",
        traceparent=TRACE,
        qdrant_enabled=False,
    )
    assert res_ok["status"] == "ACTIVE"
    assert res_ok["indexedCount"] == 1
    assert res_ok["preservedPrevious"] is False


def test_match_worker_and_ai_endpoints(monkeypatch: Any) -> None:
    assert STAGE_ROUTING["MATCH_ROWS"] == ("match", "pharmamatch.match.document")
    assert STAGE_ROUTING["CATALOG_INDEX_REBUILD"] == (
        "index",
        "pharmamatch.index.rebuild",
    )

    core = StubCoreForMatch()
    out = execute_match_job(
        core=core,
        job_id=JOB_ID,
        worker_id="worker-match-1",
        request_id="req-m1",
        traceparent=TRACE,
        heartbeat_interval_seconds=60.0,
    )
    assert out["status"] == "RECORDED"
    assert len(core.committed_matches) == 1

    core_stale = StubCoreForMatch(stale_on_commit=True)
    out_stale = execute_match_job(
        core=core_stale,
        job_id=JOB_ID,
        worker_id="worker-match-stale",
        request_id="req-m2",
        traceparent=TRACE,
        heartbeat_interval_seconds=60.0,
    )
    assert out_stale["status"] == "ABORTED_STALE_FENCE"
    assert core_stale.committed_matches == []
    assert core_stale.failures == []

    monkeypatch.setenv("PM_WORKLOAD_KEY", TEST_SECRET)
    monkeypatch.setattr(tasks_router, "build_core_client", lambda: core)
    token = mint_workload_token(
        secret=TEST_SECRET,
        audience="pm-ai",
        scope="documents.match",
        subject="core",
    )
    client = TestClient(app)
    resp = client.post(
        "/ai/v1/match",
        json={
            "documentId": DOC_ID,
            "jobId": JOB_ID,
            "runId": RUN_ID,
            "tenantId": TENANT_ID,
            "workerId": "worker-match-1",
            "fenceToken": 9,
            "policyVersion": "policy-v1",
            "calibratedAutoEnabled": False,
            "simulateQdrantOutage": True,
        },
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": "match-idem-1",
            "X-Request-Id": "req-match-api",
            "traceparent": TRACE,
        },
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["retrievalDegraded"] is True


@given(
    mg=st.integers(min_value=1, max_value=5000),
    status=st.sampled_from(["ARCHIVED", "DRAFT"]),
)
def test_hypothesis_unit_equivalence_and_inactive_sku_never_auto(
    mg: int, status: str
) -> None:
    observed_equiv = {
        "identifierKind": "SUPPLIER_SKU",
        "identifierValue": "SUP-1",
        "identifierVerified": True,
        "identifierMatchesSku": True,
        "identifierConflict": False,
        "brand": "SynBrand",
        "genericOnly": False,
        "components": [
            {
                "ingredientCode": "ING-A",
                "amount": str(mg * 1000),
                "unit": "mcg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        "dosageForm": "TABLET",
        "route": "ORAL",
        "releaseType": "IMMEDIATE",
        "manufacturerCode": "MFR-1",
        "packOrderUnit": "BOX",
        "packBaseUnit": "TABLET",
        "packBaseUnitsPerOrderPack": 100,
        "evidenceSupported": True,
        "hasCriticalIssue": False,
    }
    candidate_active = {
        "skuCode": "SYN-1",
        "brand": "SynBrand",
        "verifiedAliases": [],
        "components": [
            {
                "ingredientCode": "ING-A",
                "amount": str(mg),
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        "dosageForm": "TABLET",
        "route": "ORAL",
        "releaseType": "IMMEDIATE",
        "manufacturerCode": "MFR-1",
        "packOrderUnit": "BOX",
        "packBaseUnit": "TABLET",
        "packBaseUnitsPerOrderPack": 100,
        "status": "ACTIVE",
        "completeIdentity": True,
        "indexCurrent": True,
        "mappingVerified": True,
    }
    res_active = evaluate_gates_from_dict(observed_equiv, candidate_active)
    assert res_active["G04"] == "PASS"
    assert res_active["eligibleForAuto"] is True

    res_inactive = evaluate_gates_from_dict(
        observed_equiv, {**candidate_active, "status": status}
    )
    assert res_inactive["G10"] == "CONFLICT"
    assert res_inactive["eligibleForAuto"] is False


def test_verified_and_explicit_empty_ranks_do_not_embed():
    rows = sample_rows()
    assert [
        row["rowId"]
        for row in rows
        if verified_match(row, sample_snapshot()["items"]) is None
    ] == [ROW3_ID]
    with patch(
        "pharmamatch.matching.engine._dense_tokens",
        side_effect=AssertionError("unexpected local vector"),
    ):
        report = match_document_rows(
            document_id=DOC_ID,
            run_id=RUN_ID,
            tenant_id=TENANT_ID,
            policy_version="policy-v1",
            calibrated_auto_enabled=False,
            rows=rows,
            snapshot=sample_snapshot(),
            qdrant_dense_ranks={ROW3_ID: {}},
        )
    assert report["rows"][0]["decision"] == "AUTO_MATCHED"
    assert report["rows"][1]["decision"] == "REJECTED_CONFLICT"
    assert report["rows"][2]["candidates"]
    assert all(
        candidate["denseRank"] is None for candidate in report["rows"][2]["candidates"]
    )


def test_exact_and_hard_conflict_skip_retrieval_preparation():
    with patch(
        "pharmamatch.matching.engine.sku_search_text",
        side_effect=AssertionError("unexpected retrieval preparation"),
    ):
        result = match_document_rows(
            document_id=DOC_ID,
            run_id=RUN_ID,
            tenant_id=TENANT_ID,
            policy_version="policy-v1",
            calibrated_auto_enabled=False,
            rows=sample_rows()[:2],
            snapshot=sample_snapshot(),
        )
    assert [row["decision"] for row in result["rows"]] == [
        "AUTO_MATCHED",
        "REJECTED_CONFLICT",
    ]


def test_stub_vector_parity_across_collisions_and_dimensions():
    # Fixed digest from before the token-projection optimization, including sign cancellation.
    texts = [
        "",
        "Trường Đà Nẵng 10 mg 5ml",
        "SYN medication 500mg",
        "X-500-abc 79 90 ml",
        *(f"SYN {i} {i + 1} {i + 3} 5 ml" for i in range(100)),
    ]
    vectors = [build_dense_vector(text, dim) for dim in (1, 5, 128) for text in texts]
    assert (
        hashlib.sha256(json.dumps(vectors).encode()).hexdigest()
        == "031799ca8eeafecdde97a30d8d3be61f90d9d7e936fa081afc43a7eb9a8d4322"
    )
