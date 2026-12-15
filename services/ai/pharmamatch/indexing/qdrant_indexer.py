from __future__ import annotations

import hashlib
import os
from collections.abc import Iterable
from itertools import batched
from threading import Event
from typing import Annotated, Any, TypedDict
from uuid import UUID

import httpx
from pydantic import StringConstraints, TypeAdapter

from pharmamatch.clients.core_internal import CoreInternalProtocol, StaleFenceError
from pharmamatch.matching.engine import (
    DENSE_DIM,
    build_dense_vector,
    build_sparse_vector,
    sku_search_text,
    tokenize_for_bm25,
)
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.retrieval_client import embed_texts

_Identifier = Annotated[str, StringConstraints(min_length=1, pattern=r"^\S+$")]


class _Payload(TypedDict):
    tenant_id: _Identifier
    generation_id: _Identifier
    sku_id: _Identifier
    sku_revision_id: _Identifier


class _Hit(TypedDict):
    payload: _Payload


class _QueryResult(TypedDict):
    points: list[_Hit]


class _QueryBatch(TypedDict):
    result: list[_QueryResult]


RankedHits = dict[str, tuple[int, str]]
VectorRanks = dict[str, tuple[RankedHits, RankedHits]]
_BATCH = TypeAdapter(_QueryBatch)

DEFAULT_QDRANT_URL = "http://qdrant:6333"
EMBEDDING_MODEL = "BAAI/bge-m3@stub-v1"
SPARSE_MODEL = "bm25-vi-en-v2-qdrant-idf"
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3@stub-v1"


def active_alias_name(tenant_id: str) -> str:
    short = tenant_id.replace("-", "")[:12].lower()
    return f"pm_catalog_v1_active_{short}"


def generation_collection_name(generation_id: str, fence_token: int) -> str:
    if fence_token < 1:
        raise ValueError("invalid catalog projection fence")
    return f"pm_catalog_v2_gen_{UUID(generation_id).hex}_{fence_token}"


class QdrantRestClient:
    def __init__(
        self, base_url: str | None = None, timeout_seconds: float = 10.0
    ) -> None:
        self.base_url = (
            base_url or os.getenv("QDRANT_URL") or DEFAULT_QDRANT_URL
        ).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def write_generation(
        self,
        collection_name: str,
        points: Iterable[dict[str, Any]],
        abort_event: Event,
        *,
        dense_dim: int = DENSE_DIM,
    ) -> int:
        url = f"{self.base_url}/collections/{collection_name}"
        with httpx.Client(
            timeout=max(self.timeout_seconds, 20.0), trust_env=False
        ) as client:
            if abort_event.is_set():
                raise StaleFenceError("Lease lost before indexing")
            response = client.put(
                url,
                json={
                    "vectors": {
                        "dense_bge_m3": {"size": dense_dim, "distance": "Cosine"}
                    },
                    "sparse_vectors": {"sparse_bm25": {"modifier": "idf"}},
                },
            )
            if response.status_code == 409:
                client.get(url).raise_for_status()
            else:
                response.raise_for_status()
            client.put(
                f"{url}/index",
                params={"wait": "true"},
                json={"field_name": "tenant_id", "field_schema": "keyword"},
            ).raise_for_status()
            for batch in batched(points, 256):
                if abort_event.is_set():
                    raise StaleFenceError("Lease lost while indexing")
                client.put(
                    f"{url}/points",
                    params={"wait": "true"},
                    json={"points": batch},
                ).raise_for_status()
            response = client.post(f"{url}/points/count", json={"exact": True})
            response.raise_for_status()
            count = response.json().get("result", {}).get("count")
            if type(count) is not int or count < 0:
                raise ValueError("invalid Qdrant point count")
            return count

    def query_for_generation(
        self,
        *,
        tenant_id: str,
        generation_id: str,
        collection_name: str,
        texts: dict[str, str],
        dense_vectors: dict[str, list[float]] | None = None,
    ) -> VectorRanks:
        where = {
            "must": [
                {"key": "tenant_id", "match": {"value": tenant_id}},
                {"key": "status", "match": {"value": "ACTIVE"}},
                {"key": "generation_id", "match": {"value": generation_id}},
            ]
        }
        fields = ["sku_id", "sku_revision_id", "tenant_id", "generation_id"]
        ranks: VectorRanks = {}
        legacy = collection_name.startswith("pm_catalog_v1_gen_")
        branch_count = 1 if legacy else 2
        # The two named-vector lists travel in a single batch. Application RRF
        # retains the contract's k=60, deterministic tie break and fuzzy branch.
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            for keys in batched(texts, 32):
                searches: list[dict[str, Any]] = []
                for key in keys:
                    text = texts[key]
                    indices, values = build_sparse_vector(text)
                    options = {"filter": where, "limit": 50, "with_payload": fields}
                    dense_query = (
                        dense_vectors[key]
                        if dense_vectors is not None and key in dense_vectors
                        else build_dense_vector(text)
                    )
                    searches.append(
                        {
                            **options,
                            "using": "dense_bge_m3",
                            "query": dense_query,
                            "score_threshold": 0.1,
                        }
                    )
                    if not legacy:
                        searches.append(
                            {
                                **options,
                                "using": "sparse_bm25",
                                "query": {"indices": indices, "values": values},
                            }
                        )
                response = client.post(
                    f"{self.base_url}/collections/{collection_name}/points/query/batch",
                    json={"searches": searches},
                )
                response.raise_for_status()
                results = _BATCH.validate_json(response.content, strict=True)["result"]
                if len(results) != len(searches):
                    raise ValueError("incomplete Qdrant batch")
                for row_id, branches in zip(
                    keys, batched(results, branch_count), strict=True
                ):
                    dense = self._ranks(tenant_id, generation_id, branches[0]["points"])
                    sparse = (
                        {}
                        if legacy
                        else self._ranks(
                            tenant_id, generation_id, branches[1]["points"]
                        )
                    )
                    ranks[row_id] = dense, sparse
        return ranks

    @staticmethod
    def _ranks(tenant_id: str, generation_id: str, hits: list[_Hit]) -> RankedHits:
        ranks: RankedHits = {}
        for hit in hits:
            payload = hit["payload"]
            if (
                payload["tenant_id"] != tenant_id
                or payload["generation_id"] != generation_id
            ):
                continue
            sku_id = str(UUID(payload["sku_id"]))
            revision_id = str(UUID(payload["sku_revision_id"]))
            if sku_id not in ranks:
                ranks[sku_id] = (len(ranks) + 1, revision_id)
        return ranks


def _compute_items_checksum(active_items: list[dict[str, Any]]) -> str:
    ordered = sorted(
        f"{i['skuId']}:{i['skuRevisionId']}:{i.get('identitySignature', '')}"
        for i in active_items
    )
    return hashlib.sha256("\n".join(ordered).encode("utf-8")).hexdigest()


def _generation_points(
    items: list[dict[str, Any]],
    tenant_id: str,
    generation_id: str,
    *,
    cfg: AIRuntimeConfig | None = None,
    is_stub: bool = True,
) -> Iterable[dict[str, Any]]:
    texts = [sku_search_text(item) for item in items]
    mean_length = sum(len(tokenize_for_bm25(text)) for text in texts) / max(
        1, len(texts)
    )
    dense_vectors: Iterable[list[float]] = (
        (build_dense_vector(t) for t in texts)
        if (is_stub or cfg is None)
        else (embed_texts(cfg=cfg, texts=texts, batch_size=32) if texts else [])
    )
    for item, text, dense in zip(items, texts, dense_vectors, strict=True):
        sparse_indices, sparse_values = build_sparse_vector(
            text, corpus_mean_length=mean_length or 1
        )
        yield {
            "id": str(item["skuId"]),
            "vector": {
                "dense_bge_m3": dense,
                "sparse_bm25": {"indices": sparse_indices, "values": sparse_values},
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
    abort_event: Event | None = None,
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
    collection = generation_collection_name(generation_id, fence_token)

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

    dense_dim = DENSE_DIM if is_stub else cfg.embedding_dim
    abort_event = abort_event or Event()
    indexed = (
        QdrantRestClient().write_generation(
            collection,
            _generation_points(
                active_items,
                tenant_id,
                generation_id,
                cfg=cfg,
                is_stub=is_stub,
            ),
            abort_event,
            dense_dim=dense_dim,
        )
        if qdrant_enabled
        else len(active_items)
    )
    if abort_event.is_set():
        raise StaleFenceError("Lease lost before promoting catalog index")

    reported_indexed = (
        max(expected_active - 1, 0) if is_stub and simulate_count_mismatch else indexed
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
