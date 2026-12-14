from typing import Any

import httpx
import pytest

from pharmamatch.workers.match_worker import query_qdrant_ranks


@pytest.mark.parametrize("partial", [True, False])
def test_dense_batches_preserve_row_order_and_scope(
    monkeypatch: Any, partial: bool
) -> None:
    monkeypatch.setenv("QDRANT_URL", "http://qdrant:6333")
    sizes: list[int] = []

    def post(self: httpx.Client, url: str, *, json: Any) -> httpx.Response:
        assert url.endswith(
            "/collections/pm_catalog_v1_active_synthetic/points/search/batch"
        )
        queries = json["searches"]
        start = sum(sizes)
        sizes.append(len(queries))
        results: list[list[dict[str, dict[str, str]]]] = []
        for index, query in enumerate(queries, start):
            assert query["filter"]["must"] == [
                {"key": "tenant_id", "match": {"value": "synthetic"}},
                {"key": "status", "match": {"value": "ACTIVE"}},
            ]
            assert query["limit"] == 50
            results.append(
                [
                    {"payload": {"tenant_id": "other", "sku_id": "hidden"}},
                    {"payload": {"tenant_id": "synthetic", "sku_id": f"s{index}"}},
                ]
            )
        if partial and start:
            results.pop()
        return httpx.Response(
            200, json={"result": results}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    rows = [{"rowId": str(i), "rawName": f"Demo {i}"} for i in range(65)]
    rows.insert(1, {"rowId": "blank"})
    result, degraded = query_qdrant_ranks(
        tenant_id="synthetic", rows=rows, simulate_outage=False
    )
    assert degraded is partial
    assert result == ({} if partial else {str(i): {f"s{i}": 2} for i in range(65)})
    assert sizes == ([32, 32] if partial else [32, 32, 1])


@pytest.mark.parametrize(
    ("status", "hit"),
    [
        (404, None),
        (503, None),
        (200, {}),
        (200, {"payload": {"tenant_id": "synthetic", "sku_id": {"id": "bogus"}}}),
        (200, {"payload": {"sku_id": "x"}}),
        (200, {"payload": {"tenant_id": "synthetic", "sku_id": " "}}),
    ],
)
def test_missing_alias_or_invalid_payload_degrades(
    monkeypatch: pytest.MonkeyPatch, status: int, hit: object
):
    monkeypatch.setenv("QDRANT_URL", "http://qdrant:6333")

    def post(self: httpx.Client, url: str, *, json: Any) -> httpx.Response:
        return httpx.Response(
            status, json={"result": [[hit]]}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    assert query_qdrant_ranks(
        tenant_id="synthetic",
        rows=[{"rowId": "row", "rawName": "Demo"}],
        simulate_outage=False,
    ) == ({}, True)
