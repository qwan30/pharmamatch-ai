from __future__ import annotations

import hashlib
import os
from itertools import batched
from typing import Annotated, Any, TypedDict

import httpx
from pydantic import StringConstraints, TypeAdapter

from pharmamatch.clients.core_internal import CoreInternalProtocol
from pharmamatch.matching.engine import (
    DENSE_DIM,
    build_dense_vector,
    build_sparse_vector,
    sku_search_text,
)
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.retrieval_client import embed_texts

_Identifier = Annotated[str, StringConstraints(min_length=1, pattern=r"^\S+$")]


class _Payload(TypedDict):
    tenant_id: _Identifier
    sku_id: _Identifier


class _Hit(TypedDict):
    payload: _Payload


class _DenseBatch(TypedDict):
    result: list[list[_Hit]]


_BATCH = TypeAdapter(_DenseBatch)

DEFAULT_QDRANT_URL = "http://qdrant:6333"
EMBEDDING_MODEL = "BAAI/bge-m3@stub-v1"
SPARSE_MODEL = "bm25-vi-en-v1"
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3@stub-v1"


def active_alias_name(tenant_id: str) -> str:
    short = tenant_id.replace("-", "")[:12].lower()
    return f"pm_catalog_v1_active_{short}"


def generation_collection_name(generation_id: str) -> str:
    short = generation_id.replace("-", "")[:12].lower()
    return f"pm_catalog_v1_gen_{short}"


class QdrantRestClient:
    def __init__(
        self, base_url: str | None = None, timeout_seconds: float = 10.0
    ) -> None:
        self.base_url = (
            base_url or os.getenv("QDRANT_URL") or DEFAULT_QDRANT_URL
        ).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def create_generation_collection(
        self, collection_name: str, *, dense_dim: int = DENSE_DIM
    ) -> None:
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.put(
                f"{self.base_url}/collections/{collection_name}",
                json={
                    "vectors": {
                        "dense_bge_m3": {"size": dense_dim, "distance": "Cosine"}
                    },
                    "sparse_vectors": {"sparse_bm25": {}},
                },
            )
            resp.raise_for_status()
            idx_resp = client.put(
                f"{self.base_url}/collections/{collection_name}/index",
                json={"field_name": "tenant_id", "field_schema": "keyword"},
            )
            idx_resp.raise_for_status()

    def upsert_points(self, collection_name: str, points: list[dict[str, Any]]) -> None:
        if not points:
            return
        with httpx.Client(
            timeout=max(self.timeout_seconds, 20.0), trust_env=False
        ) as client:
            resp = client.put(
                f"{self.base_url}/collections/{collection_name}/points",
                params={"wait": "true"},
                json={"points": points},
            )
            resp.raise_for_status()

    def swap_alias(self, alias_name: str, collection_name: str) -> None:
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                f"{self.base_url}/collections/aliases",
                json={
                    "actions": [
                        {"delete_alias": {"alias_name": alias_name}},
                        {
                            "create_alias": {
                                "collection_name": collection_name,
                                "alias_name": alias_name,
                            }
                        },
                    ]
                },
            )
            if not resp.is_success:
                resp2 = client.post(
                    f"{self.base_url}/collections/aliases",
                    json={
                        "actions": [
                            {
                                "create_alias": {
                                    "collection_name": collection_name,
                                    "alias_name": alias_name,
                                }
                            }
                        ]
                    },
                )
                resp2.raise_for_status()

    def search_dense_for_tenant(
        self,
        *,
        tenant_id: str,
        vectors: dict[str, list[float]],
        limit: int = 50,
    ) -> dict[str, dict[str, int]]:
        alias = active_alias_name(tenant_id)
        ranks: dict[str, dict[str, int]] = {}
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            for keys in batched(vectors, 32):
                searches = [
                    {
                        "vector": {"name": "dense_bge_m3", "vector": vectors[key]},
                        "filter": {
                            "must": [
                                {"key": "tenant_id", "match": {"value": tenant_id}},
                                {"key": "status", "match": {"value": "ACTIVE"}},
                            ]
                        },
                        "limit": limit,
                        "with_payload": ["sku_id", "tenant_id"],
                    }
                    for key in keys
                ]
                resp = client.post(
                    f"{self.base_url}/collections/{alias}/points/search/batch",
                    json={"searches": searches},
                )
                resp.raise_for_status()
                results = _BATCH.validate_json(resp.content, strict=True)["result"]
                if len(results) != len(keys):
                    raise ValueError("incomplete Qdrant batch")
                for key, hits in zip(keys, results, strict=True):
                    ranks[key] = self._ranks(tenant_id, hits)
        return ranks

    @staticmethod
    def _ranks(tenant_id: str, hits: list[_Hit]) -> dict[str, int]:
        return {
            hit["payload"]["sku_id"]: rank
            for rank, hit in enumerate(hits, start=1)
            if hit["payload"]["tenant_id"] == tenant_id
        }


def _compute_items_checksum(active_items: list[dict[str, Any]]) -> str:
    ordered = sorted(
        f"{i['skuId']}:{i['skuRevisionId']}:{i.get('identitySignature', '')}"
        for i in active_items
    )
    return hashlib.sha256("\n".join(ordered).encode("utf-8")).hexdigest()


def run_index_rebuild(
    *,
    core: CoreInternalProtocol,
    tenant_id: str,
    job_id: str,
    generation_id: str,
    worker_id: str,
    fence_token: int,
    request_id: str,
    traceparent: str,
    simulate_interrupt: bool = False,
    simulate_count_mismatch: bool = False,
    qdrant_enabled: bool = True,
) -> dict[str, Any]:
    snapshot = core.get_catalog_index_snapshot(
        tenant_id=tenant_id,
        request_id=request_id,
        traceparent=traceparent,
    )
    all_items: list[dict[str, Any]] = list(snapshot.get("items") or [])
    active_items = [
        item for item in all_items if str(item.get("status", "")).upper() == "ACTIVE"
    ]
    expected_active = int(snapshot.get("activeSkuCount", len(active_items)))
    checksum = str(snapshot.get("checksum") or _compute_items_checksum(active_items))
    collection = generation_collection_name(generation_id)

    cfg = AIRuntimeConfig.from_env()
    is_stub = not cfg.is_real
    if not is_stub and (missing := cfg.missing_requirements("match")):
        raise ValueError(f"Real index runtime unconfigured ({', '.join(missing[:3])})")

    if is_stub and simulate_interrupt:
        return {
            "tenantId": tenant_id,
            "generationId": generation_id,
            "collectionName": collection,
            "status": "FAILED",
            "expectedActiveCount": expected_active,
            "indexedCount": 0,
            "checksum": checksum,
            "preservedPrevious": True,
        }

    texts = [sku_search_text(item) for item in active_items]
    dense_vectors = (
        [build_dense_vector(t) for t in texts]
        if is_stub
        else embed_texts(cfg=cfg, texts=texts, batch_size=32)
    )
    dense_dim = DENSE_DIM if is_stub else cfg.embedding_dim

    points: list[dict[str, Any]] = []
    for item, text, dense in zip(active_items, texts, dense_vectors, strict=True):
        sp_indices, sp_values = build_sparse_vector(text)
        points.append(
            {
                "id": str(item["skuId"]),
                "vector": {
                    "dense_bge_m3": dense,
                    "sparse_bm25": {"indices": sp_indices, "values": sp_values},
                },
                "payload": {
                    "tenant_id": tenant_id,
                    "sku_id": str(item["skuId"]),
                    "sku_revision_id": str(item["skuRevisionId"]),
                    "sku_code": str(item["skuCode"]),
                    "status": "ACTIVE",
                    "generation_id": generation_id,
                },
            }
        )

    if qdrant_enabled:
        qdrant = QdrantRestClient()
        qdrant.create_generation_collection(collection, dense_dim=dense_dim)
        qdrant.upsert_points(collection, points)

    reported_indexed = (
        max(expected_active - 1, 0)
        if (is_stub and simulate_count_mismatch)
        else len(points)
    )
    if is_stub and simulate_count_mismatch and reported_indexed == expected_active:
        reported_indexed = expected_active + 1

    promoted = core.promote_catalog_index_generation(
        generation_id=generation_id,
        payload={
            "tenantId": tenant_id,
            "jobId": job_id,
            "workerId": worker_id,
            "fenceToken": fence_token,
            "collectionName": collection,
            "expectedActiveCount": expected_active,
            "indexedCount": reported_indexed,
            "checksum": checksum,
            "embeddingModel": EMBEDDING_MODEL if is_stub else cfg.embedding_model,
            "sparseModel": SPARSE_MODEL,
            "rerankerModel": RERANKER_MODEL if is_stub else cfg.rerank_model,
        },
        idempotency_key=f"promote:{generation_id}:{fence_token}"[:128],
        request_id=request_id,
        traceparent=traceparent,
    )

    status = str(promoted.get("status") or "FAILED")
    preserved_prev = bool(promoted.get("preservedPrevious", status != "ACTIVE"))
    if status == "ACTIVE" and qdrant_enabled:
        QdrantRestClient().swap_alias(active_alias_name(tenant_id), collection)

    return {
        "tenantId": tenant_id,
        "generationId": generation_id,
        "collectionName": collection,
        "status": status,
        "expectedActiveCount": expected_active,
        "indexedCount": reported_indexed,
        "checksum": checksum,
        "preservedPrevious": preserved_prev,
    }
