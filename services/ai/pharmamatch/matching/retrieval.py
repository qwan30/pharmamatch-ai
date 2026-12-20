from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, cast

import httpx

from pharmamatch.clients.core_internal import MatchCoreProtocol
from pharmamatch.indexing.qdrant_indexer import QdrantRestClient, VectorRanks
from pharmamatch.matching.engine import (
    RRF_K,
    RetrievedRow,
    evaluate_verified_candidate,
    match_query_text,
    tokenize_for_bm25,
)
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.retrieval_client import RetrievalProviderError, embed_texts
from pharmamatch.stage_timings import measure

PAGE_SIZE = 100
MAX_CANDIDATES = 50


def query_qdrant_ranks(
    *,
    tenant_id: str,
    generation_id: str | None,
    collection_name: str | None,
    rows: list[dict[str, Any]],
    simulate_outage: bool,
) -> tuple[VectorRanks, bool]:
    if not rows:
        return {}, False
    if (
        simulate_outage
        or not generation_id
        or not collection_name
        or not os.getenv("QDRANT_URL")
    ):
        return {}, True
    texts = {str(row["rowId"]): match_query_text(row) for row in rows}
    texts = {key: value for key, value in texts.items() if tokenize_for_bm25(value)}
    if not texts:
        return {}, False
    cfg = AIRuntimeConfig.from_env()
    dense_vectors: dict[str, list[float]] | None = None
    try:
        if cfg.is_real:
            if cfg.missing_requirements("match"):
                return {}, True
            ordered_keys = list(texts.keys())
            with measure("EMBEDDING"):
                embedded = embed_texts(
                    cfg=cfg, texts=[texts[k] for k in ordered_keys], batch_size=32
                )
                dense_vectors = dict(zip(ordered_keys, embedded, strict=True))
        extra: dict[str, Any] = (
            {"dense_vectors": dense_vectors} if dense_vectors is not None else {}
        )
        return QdrantRestClient().query_for_generation(
            tenant_id=tenant_id,
            generation_id=generation_id,
            collection_name=collection_name,
            texts=texts,
            **extra,
        ), collection_name.startswith("pm_catalog_v1_gen_")
    except (RetrievalProviderError, httpx.HTTPError, OSError, ValueError):
        return {}, True


def _select_candidates(
    exact: str | None, fuzzy: dict[str, int], branches: tuple[dict[str, int], ...]
) -> list[str]:
    fused: defaultdict[str, float] = defaultdict(float)
    for branch in (*branches, fuzzy):
        for sku_id, rank in branch.items():
            fused[sku_id] += 1 / (RRF_K + rank)
    ranked = sorted(
        (sku_id for sku_id in fused if sku_id != exact),
        key=lambda sku_id: (-fused[sku_id], sku_id),
    )
    protected = [exact] if exact else []
    protected.extend(
        sorted((key for key in fuzzy if key != exact), key=fuzzy.__getitem__)[:10]
    )
    reserved = set(protected)
    protected.extend(key for key in ranked if key not in reserved)
    return protected[:MAX_CANDIDATES]


@dataclass(frozen=True)
class MatchLookup:
    core: MatchCoreProtocol
    job_id: str
    worker_id: str
    fence_token: int
    request_id: str
    traceparent: str

    def resolve(
        self, *, row_offset: int | None = None, sku_ids: list[str] | None = None
    ) -> dict[str, Any]:
        return self.core.resolve_match_candidates(
            job_id=self.job_id,
            worker_id=self.worker_id,
            fence_token=self.fence_token,
            request_id=self.request_id,
            traceparent=self.traceparent,
            row_offset=row_offset,
            sku_ids=sku_ids,
        )


def retrieve_match_rows(
    lookup: MatchLookup,
    *,
    tenant_id: str,
    rows: list[dict[str, Any]],
    simulate_outage: bool,
) -> tuple[dict[str, RetrievedRow], bool, str | None]:
    all_results: dict[str, RetrievedRow] = {}
    degraded = False
    generation = None
    for offset in range(0, len(rows), PAGE_SIZE):
        with measure("RETRIEVAL") as retrieval:
            page = rows[offset : offset + PAGE_SIZE]
            response = lookup.resolve(row_offset=offset)
            if [row["rowId"] for row in response["rows"]] != [
                row["rowId"] for row in page
            ]:
                raise ValueError("Core returned an inconsistent match row page")
            current_gen = response["activeGenerationId"]
            collection_name = response["collectionName"]
            generation = current_gen if offset == 0 else generation
            changed = generation != current_gen
            resolved, page_degraded = _retrieve_page(
                lookup,
                page,
                response,
                tenant_id,
                current_gen,
                collection_name,
                simulate_outage or changed,
            )
            all_results.update(resolved)
            degraded = degraded or page_degraded or changed
            retrieval.degraded = degraded
    return all_results, degraded, generation


def _retrieve_page(
    lookup: MatchLookup,
    rows: list[dict[str, Any]],
    response: dict[str, Any],
    tenant_id: str,
    generation_id: str | None,
    collection_name: str | None,
    simulate_outage: bool,
) -> tuple[dict[str, RetrievedRow], bool]:
    resolved: dict[str, RetrievedRow] = {}
    core_rows = {row["rowId"]: row for row in response["rows"]}
    exact_items = {item["skuId"]: item for item in response["items"]}
    pending: list[dict[str, Any]] = []
    for row in rows:
        row_id = row["rowId"]
        exact_conflict = bool(core_rows[row_id].get("exactConflict", False))
        exact = (
            None if exact_conflict else exact_items.get(core_rows[row_id]["exactSkuId"])
        )
        if (
            exact is not None
            and (verified := evaluate_verified_candidate(row, exact)) is not None
        ):
            resolved[row_id] = RetrievedRow(verified, [], {}, {}, {})
        else:
            pending.append(row)

    vectors, degraded = query_qdrant_ranks(
        tenant_id=tenant_id,
        generation_id=generation_id,
        collection_name=collection_name,
        rows=pending,
        simulate_outage=simulate_outage,
    )

    fuzzy_by_row = {
        row["rowId"]: {
            sku_id: rank
            for rank, sku_id in enumerate(
                cast(list[str], core_rows[row["rowId"]]["fuzzySkuIds"]), 1
            )
        }
        for row in pending
    }
    selected: dict[str, list[str]] = {}
    for row in pending:
        row_id = row["rowId"]
        dense, sparse = vectors.get(row_id, ({}, {}))
        chosen = _select_candidates(
            core_rows[row_id]["exactSkuId"],
            fuzzy_by_row[row_id],
            (
                {key: rank for key, (rank, _) in dense.items()},
                {key: rank for key, (rank, _) in sparse.items()},
            ),
        )
        selected[row_id] = chosen

    sku_ids = sorted({sku_id for values in selected.values() for sku_id in values})
    hydrated: dict[str, dict[str, Any]] = {}
    if sku_ids:
        current = lookup.resolve(sku_ids=sku_ids)
        if generation_id != current["activeGenerationId"]:
            vectors = {}
            degraded = True
        hydrated = {item["skuId"]: item for item in current["items"]}

    for row in pending:
        row_id = row["rowId"]
        exact_id = core_rows[row_id]["exactSkuId"]
        dense, sparse = vectors.get(row_id, ({}, {}))
        fuzzy = fuzzy_by_row[row_id]
        items: list[dict[str, Any]] = []
        valid_dense: dict[str, int] = {}
        valid_sparse: dict[str, int] = {}
        for sku_id in selected[row_id]:
            item = hydrated.get(sku_id)
            if item is None:
                degraded |= sku_id in dense or sku_id in sparse
                continue
            current_revision = item["skuRevisionId"]
            for branch, valid in ((dense, valid_dense), (sparse, valid_sparse)):
                hit = branch.get(sku_id)
                if hit is not None:
                    if hit[1] == current_revision:
                        valid[sku_id] = hit[0]
                    else:
                        degraded = True
            if (
                sku_id == exact_id
                or sku_id in fuzzy
                or sku_id in valid_dense
                or sku_id in valid_sparse
            ):
                items.append(item)
        exact_conflict = bool(core_rows[row_id].get("exactConflict", False))
        resolved[row_id] = RetrievedRow(
            None,
            items,
            valid_sparse,
            valid_dense,
            fuzzy,
            exact_conflict=exact_conflict,
            exact_sku_id=None if exact_conflict else exact_id,
        )
    return resolved, degraded
