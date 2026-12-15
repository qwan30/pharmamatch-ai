from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import httpx

from pharmamatch.indexing.qdrant_indexer import VectorRanks
from pharmamatch.matching.engine import (
    RetrievedRow,
    build_sparse_vector,
    match_document_rows,
)
from pharmamatch.matching.retrieval import (
    MatchLookup,
    query_qdrant_ranks,
    retrieve_match_rows,
)


def test_bm25_document_length_can_outweigh_repetition() -> None:
    target = build_sparse_vector("target")[0][0]
    short = "target"
    long = "target target " + "filler " * 100

    def target_weight(text: str) -> float:
        terms, weights = build_sparse_vector(text, corpus_mean_length=51.5)
        return dict(zip(terms, weights, strict=True))[target]

    assert target_weight(short) > target_weight(long)


def test_stale_vector_shortlist_preserves_current_fuzzy_candidate(
    monkeypatch: Any,
) -> None:
    vector_hits = {f"STALE-{i}": (i + 1, "old") for i in range(50)}

    def query(**_: Any) -> tuple[VectorRanks, bool]:
        return {"row": (vector_hits, vector_hits)}, False

    monkeypatch.setattr("pharmamatch.matching.retrieval.query_qdrant_ranks", query)

    def resolve(
        *, sku_ids: list[str] | None = None, row_offset: int | None = None
    ) -> dict[str, Any]:
        if row_offset is not None:
            return {
                "activeGenerationId": "generation",
                "collectionName": "collection",
                "rows": [
                    {
                        "rowId": "row",
                        "exactSkuId": None,
                        "exactConflict": False,
                        "fuzzySkuIds": ["live"],
                    }
                ],
                "items": [],
            }
        assert sku_ids is not None and len(sku_ids) == 50
        assert "live" in sku_ids
        return {
            "activeGenerationId": "generation",
            "items": [{"skuId": key, "skuRevisionId": "current"} for key in sku_ids],
        }

    lookup = cast(MatchLookup, SimpleNamespace(resolve=resolve))
    result, degraded, _ = retrieve_match_rows(
        lookup,
        tenant_id="tenant",
        rows=[{"rowId": "row", "rawName": "Example"}],
        simulate_outage=False,
    )
    assert degraded
    assert [item["skuId"] for item in result["row"].items] == ["live"]


def test_reads_two_ranked_branches_from_concrete_generation(monkeypatch: Any) -> None:
    monkeypatch.setenv("QDRANT_URL", "http://qdrant:6333")

    def post(self: httpx.Client, url: str, *, json: Any) -> httpx.Response:
        assert url.endswith("/collections/current_collection/points/query/batch")
        assert [q["using"] for q in json["searches"]] == ["dense_bge_m3", "sparse_bm25"]
        results: list[dict[str, Any]] = []
        for i, q in enumerate(json["searches"]):
            assert q["filter"]["must"] == [
                {"key": "tenant_id", "match": {"value": "t1"}},
                {"key": "status", "match": {"value": "ACTIVE"}},
                {"key": "generation_id", "match": {"value": "g1"}},
            ]
            results.append(
                {
                    "points": [
                        {
                            "payload": {
                                "tenant_id": "t1",
                                "generation_id": "g0",
                                "sku_id": "stale",
                                "sku_revision_id": "v0",
                            }
                        },
                        {
                            "payload": {
                                "tenant_id": "t1",
                                "generation_id": "g1",
                                "sku_id": str(UUID(int=i + 1)),
                                "sku_revision_id": str(UUID(int=i + 3)),
                            }
                        },
                    ]
                }
            )
        return httpx.Response(
            200, json={"result": results}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    ranks, degraded = query_qdrant_ranks(
        tenant_id="t1",
        generation_id="g1",
        collection_name="current_collection",
        rows=[{"rowId": "row", "rawName": "Demo", "packRaw": "Box 10"}],
        simulate_outage=False,
    )
    assert not degraded
    assert ranks == {
        "row": tuple(
            {str(UUID(int=i + 1)): (1, str(UUID(int=i + 3)))} for i in range(2)
        )
    }


def test_exact_identifier_conflict_from_core_sets_g01_conflict(
    monkeypatch: Any,
) -> None:
    def query(**_: Any) -> tuple[VectorRanks, bool]:
        return {}, False

    monkeypatch.setattr("pharmamatch.matching.retrieval.query_qdrant_ranks", query)
    sku_id = "66666666-6666-4666-8666-666666666661"
    rev_id = "77777777-7777-4777-8777-777777777771"
    row_id = "88888888-8888-4888-8888-888888888881"
    rrev_id = "99999999-9999-4999-8999-999999999991"

    def resolve(
        *, sku_ids: list[str] | None = None, row_offset: int | None = None
    ) -> dict[str, Any]:
        if row_offset is not None:
            return {
                "activeGenerationId": "generation",
                "collectionName": "collection",
                "rows": [
                    {
                        "rowId": row_id,
                        "exactSkuId": None,
                        "exactConflict": True,
                        "fuzzySkuIds": [sku_id],
                    }
                ],
                "items": [],
            }
        return {
            "activeGenerationId": "generation",
            "items": [
                {
                    "skuId": sku_id,
                    "skuRevisionId": rev_id,
                    "skuRevisionNo": 1,
                    "skuCode": "SYN-1",
                    "brand": "Example",
                    "status": "ACTIVE",
                    "identitySignature": "sig-1",
                    "components": [],
                    "verifiedIdentifiers": ["SUP-1"],
                    "verifiedAliases": [],
                }
            ],
        }

    rows = [
        {
            "rowId": row_id,
            "rowRevisionId": rrev_id,
            "sourceRowKey": "S!R1",
            "rawName": "Example 500mg",
            "supplierSku": "SUP-1",
            "barcode": "9999999999999",
            "evidenceIds": ["ev-1"],
            "issues": [],
        }
    ]
    lookup = cast(MatchLookup, SimpleNamespace(resolve=resolve))
    retrieved, _, _ = retrieve_match_rows(
        lookup, tenant_id="tenant", rows=rows, simulate_outage=False
    )
    assert retrieved[row_id].exact_conflict is True
    report = match_document_rows(
        document_id="11111111-1111-4111-8111-111111111111",
        run_id="33333333-3333-4333-8333-333333333333",
        tenant_id="44444444-4444-4444-8444-444444444444",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=rows,
        snapshot={},
        retrieved_rows=retrieved,
    )
    assert report["rows"][0]["decision"] == "REJECTED_CONFLICT"
    assert report["rows"][0]["candidates"][0]["gates"]["G01"] == "CONFLICT"


def test_empty_candidates_with_exact_conflict_returns_rejected_conflict() -> None:
    row_id = "88888888-8888-4888-8888-888888888889"
    rrev_id = "99999999-9999-4999-8999-999999999999"
    report = match_document_rows(
        document_id="11111111-1111-4111-8111-111111111111",
        run_id="33333333-3333-4333-8333-333333333333",
        tenant_id="44444444-4444-4444-8444-444444444444",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[
            {
                "rowId": row_id,
                "rowRevisionId": rrev_id,
                "sourceRowKey": "S!R1",
                "rawName": "Completely unrelated text",
                "supplierSku": "SUP-CONFLICT",
                "evidenceIds": ["ev-1"],
                "issues": [],
            }
        ],
        snapshot={},
        retrieved_rows={
            row_id: RetrievedRow(None, [], {}, {}, {}, exact_conflict=True)
        },
    )
    assert report["rows"][0]["decision"] == "REJECTED_CONFLICT"
    assert "G01_CONFLICT" in report["rows"][0]["reasonCodes"]


def test_resolve_match_candidates_scopes_idempotency_key_per_page(
    monkeypatch: Any,
) -> None:
    from pharmamatch.clients.core_internal import CoreInternalClient

    seen_keys: list[str] = []

    def fake_post(
        self: Any, url: str, headers: dict[str, str], json: dict[str, Any]
    ) -> httpx.Response:
        seen_keys.append(headers["Idempotency-Key"])
        return httpx.Response(200, json={"data": {"rows": [], "items": []}})

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    client = CoreInternalClient(base_url="http://127.0.0.1:8181", workload_key="k")
    client.resolve_match_candidates(
        job_id="job-1",
        worker_id="w-1",
        fence_token=3,
        row_offset=0,
        request_id="req-1",
        traceparent="tp-1",
    )
    client.resolve_match_candidates(
        job_id="job-1",
        worker_id="w-1",
        fence_token=3,
        row_offset=100,
        request_id="req-2",
        traceparent="tp-2",
    )
    client.resolve_match_candidates(
        job_id="job-1",
        worker_id="w-1",
        fence_token=3,
        sku_ids=["sku-1", "sku-2"],
        request_id="req-3",
        traceparent="tp-3",
    )
    assert len(set(seen_keys)) == 3


def test_pending_exact_sku_keeps_exact_fast_path_and_conflicts_other_skus() -> None:
    from pharmamatch.matching.engine import match_document_rows

    sku1 = "11111111-1111-4111-8111-111111111111"
    sku2 = "22222222-2222-4222-8222-222222222222"
    rev1 = "33333333-3333-4333-8333-333333333331"
    rev2 = "33333333-3333-4333-8333-333333333332"
    row_id = "44444444-4444-4444-8444-444444444441"
    rrev_id = "55555555-5555-4555-8555-555555555551"

    def item(
        sku_id: str, rev_id: str, sku_code: str, verified_ids: list[str]
    ) -> dict[str, Any]:
        return {
            "skuId": sku_id,
            "skuRevisionId": rev_id,
            "skuRevisionNo": 1,
            "skuCode": sku_code,
            "brand": "Alpha",
            "genericName": "Paracetamol",
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturerCode": "MFR-1",
            "packOrderUnit": "BOX",
            "packBaseUnit": "TABLET",
            "packBaseUnitsPerOrderPack": 100,
            "status": "ACTIVE",
            "identitySignature": "sig-1",
            "verifiedIdentifiers": verified_ids,
            "verifiedAliases": [],
            "components": [
                {
                    "ingredientCode": "PARACETAMOL",
                    "ingredientNames": ["PARACETAMOL"],
                    "amount": "500",
                    "unit": "mg",
                    "denominatorAmount": "1",
                    "denominatorUnit": "tablet",
                }
            ],
        }

    item1 = item(sku1, rev1, "SKU-1", ["SUP-1"])
    item2 = item(sku2, rev2, "SKU-2", [])
    report = match_document_rows(
        document_id="66666666-6666-4666-8666-666666666661",
        run_id="77777777-7777-4777-8777-777777777771",
        tenant_id="88888888-8888-4888-8888-888888888881",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[
            {
                "rowId": row_id,
                "rowRevisionId": rrev_id,
                "sourceRowKey": "S!R1",
                "rawName": "Alpha Paracetamol 500mg/1 viên",
                "supplierSku": "SUP-1",
                "evidenceIds": ["ev-1"],
                "issues": ["OCR_LOW_QUALITY"],
            }
        ],
        snapshot={},
        retrieved_rows={
            row_id: RetrievedRow(
                None,
                [item1, item2],
                {sku2: 1},
                {sku2: 1},
                {sku2: 1},
                exact_conflict=False,
                exact_sku_id=sku1,
            )
        },
    )
    cands = report["rows"][0]["candidates"]
    assert [c["skuId"] for c in cands] == [sku1, sku2]
    assert cands[0]["exactMatch"] is True
    assert cands[0]["gates"]["G01"] == "PASS"
    assert cands[1]["exactMatch"] is False
    assert cands[1]["gates"]["G01"] == "CONFLICT"
