import hashlib
from typing import Any
from unittest.mock import patch
from uuid import UUID

import httpx
import pytest

from pharmamatch.clients.core_internal import CoreInternalClient, CoreInternalError

TENANT = str(UUID(int=1234))


def pages(count: int) -> list[dict[str, Any]]:
    rows = [
        {
            "skuId": str(UUID(int=i + 1)),
            "skuRevisionId": str(UUID(int=5000 + i)),
            "identitySignature": "a" * 64,
            "status": "ARCHIVED" if i % 5 == 0 else "ACTIVE",
        }
        for i in range(count)
    ]
    active = [r for r in rows if r["status"] == "ACTIVE"]
    digest = hashlib.sha256(
        "".join(
            f"{r['skuId']}:{r['skuRevisionId']}:{r['identitySignature']}\n"
            for r in active
        ).encode()
    ).hexdigest()
    return [
        {
            "tenantId": TENANT,
            "activeSkuCount": len(active),
            "archivedSkuCount": count - len(active),
            "checksum": digest,
            "watermarkAt": "2026-12-14T00:00:00Z",
            "items": rows[i : i + 200],
        }
        for i in range(0, max(count, 1), 200)
    ]


def read(responses: list[dict[str, Any]]) -> dict[str, Any]:
    client = CoreInternalClient(workload_key="a" * 64)
    with patch.object(
        httpx.Client,
        "get",
        side_effect=[httpx.Response(200, json={"data": p}) for p in responses],
    ) as get:
        snapshot = client.get_catalog_index_snapshot(
            tenant_id=TENANT, request_id="test", traceparent=""
        )
        assert get.call_count == len(responses)
        for i, call in enumerate(get.call_args_list):
            params = call.kwargs["params"]
            assert int(params["limit"]) <= 200
            assert params.get("cursor") == (
                responses[i - 1]["items"][-1]["skuId"] if i else None
            )
        return snapshot


@pytest.mark.parametrize("size", [0, 200, 400, 503])
def test_catalog_pages(size: int) -> None:
    responses = pages(size)
    snapshot = read(responses)
    assert len(snapshot["items"]) == size
    assert snapshot["checksum"] == responses[0]["checksum"]


@pytest.mark.parametrize(
    "change", ["tenant", "cursor", "digest", "edited", "count", "empty", "status"]
)
def test_inconsistent_pages_are_rejected(change: str) -> None:
    responses = pages(202)
    last = responses[-1]
    if change == "tenant":
        last["tenantId"] = str(UUID(int=555))
    elif change == "cursor":
        last["items"][0] = responses[0]["items"][-1]
    elif change == "digest":
        last["checksum"] = "0" * 64
    elif change == "edited":
        last["items"][-1]["identitySignature"] = "b" * 64
    elif change == "count":
        last["activeSkuCount"] += 1
    elif change == "status":
        last["items"][0]["status"] = "DRAFT"
    else:
        last["items"] = []
    with pytest.raises(CoreInternalError):
        read(responses)
