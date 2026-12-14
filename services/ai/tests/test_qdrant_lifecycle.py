from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import httpx
import pytest

from pharmamatch.clients.core_internal import CoreInternalProtocol
from pharmamatch.indexing.qdrant_indexer import run_index_rebuild

TENANT = "11111111-1111-4111-8111-111111111111"
GENERATION = "12345678-1111-4111-8111-111111111111"


def test_rebuild_uses_bounded_batches_and_isolates_fenced_attempts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collections: dict[str, set[str]] = {}
    upserts: list[int] = []
    promotions: list[dict[str, Any]] = []
    transport_uses = 0

    def request(req: httpx.Request) -> httpx.Response:
        parts = req.url.path.split("/")
        assert parts[1] == "collections"
        name = parts[2]
        if len(parts) == 3 and req.method == "PUT":
            collections[name] = set()
        elif parts[-1] == "index":
            pass
        elif parts[-1] == "points":
            assert req.url.params["wait"] == "true"
            points = json.loads(req.content)["points"]
            upserts.append(len(points))
            assert all(point["payload"]["tenant_id"] == TENANT for point in points)
            collections[name].update(point["id"] for point in points)
        elif parts[-1] == "count":
            return httpx.Response(
                200, json={"result": {"count": len(collections[name])}}
            )
        else:
            pytest.fail(f"unexpected {req.method} {req.url.path}")
        return httpx.Response(200, json={"result": True})

    http_client = httpx.Client

    def client(**kwargs: Any) -> httpx.Client:
        nonlocal transport_uses
        transport_uses += 1
        return http_client(transport=httpx.MockTransport(request), **kwargs)

    monkeypatch.setattr("pharmamatch.indexing.qdrant_indexer.httpx.Client", client)
    rows = [
        {
            "skuId": str(UUID(int=i + 1)),
            "skuRevisionId": str(UUID(int=i + 1000)),
            "skuCode": f"SYN-{i}",
            "brand": "Synthetic",
            "status": "ACTIVE",
        }
        for i in range(513)
    ]

    def promote(*, payload: dict[str, Any], **_: Any) -> dict[str, Any]:
        promotions.append(payload)
        return {"status": "ACTIVE", "activeGeneration": payload["collectionName"]}

    def snapshot(**_: Any) -> dict[str, Any]:
        return {"items": rows}

    core = cast(
        CoreInternalProtocol,
        SimpleNamespace(
            get_catalog_index_snapshot=snapshot,
            promote_catalog_index_generation=promote,
        ),
    )
    for fence in (1, 2):
        report = run_index_rebuild(
            core=core,
            tenant_id=TENANT,
            job_id="22222222-2222-4222-8222-222222222222",
            generation_id=GENERATION,
            worker_id="test-worker",
            fence_token=fence,
            request_id="req-index",
            traceparent="",
        )
        assert report["status"] == "ACTIVE"
        assert report["indexedCount"] == 513
        assert upserts == [256, 256, 1] * fence

    assert transport_uses == 2
    assert list(collections) == [
        promotion["collectionName"] for promotion in promotions
    ]
    assert len(set(collections)) == 2
    assert all(len(points) == 513 for points in collections.values())
