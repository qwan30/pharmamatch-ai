from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, cast

from pharmamatch.matching.gates import (
    evaluate_gates_from_dict,
    fold_vietnamese_for_retrieval,
    normalize_identity_text,
)
from pharmamatch.matching.observations import component_evidence
from pharmamatch.parsers.money_and_fields import (
    DOSAGE_FORM_PATTERNS,
    INGREDIENT_NAME_RE,
    MANUFACTURER_CODE_RE,
    normalize_text,
    observed_brand,
    observed_pack,
    observed_release_type,
    observed_route,
)
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.retrieval_client import (
    RetrievalProviderError,
    embed_texts,
    rerank_documents,
)
from pharmamatch.stage_timings import measure

MATCH_MODEL_VERSION = "stub-hybrid-bge-m3-reranker-v1"
DENSE_DIM = 128
RRF_K = 60

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize_for_bm25(text: str) -> list[str]:
    folded = fold_vietnamese_for_retrieval(text)
    normalized_units = re.sub(r"(\d+)\s*(mg|g|mcg|ml|l|iu|ui)\b", r"\1\2", folded)
    return TOKEN_RE.findall(normalized_units)


def build_dense_vector(text: str, dim: int = DENSE_DIM) -> list[float]:
    return _dense_tokens(tokenize_for_bm25(text), dim, {})


def _dense_tokens(
    tokens: list[str], dim: int, projections: dict[str, tuple[int, float]]
) -> list[float]:
    vec = [0.0] * dim
    if not tokens:
        vec[0] = 1.0
        return vec
    occupied: set[int] = set()
    for tok in tokens:
        projection = projections.get(tok)
        if projection is None:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            projection = (
                int.from_bytes(digest[:2], "big") % dim,
                1.0 if (digest[2] & 1) == 0 else -1.0,
            )
            projections[tok] = projection
        idx, sign = projection
        vec[idx] += sign
        occupied.add(idx)
    norm = math.sqrt(sum(vec[i] * vec[i] for i in occupied)) or 1.0
    for i in occupied:
        vec[i] = round(vec[i] / norm, 6)
    return vec


def build_sparse_vector(
    text: str, *, corpus_mean_length: float | None = None
) -> tuple[list[int], list[float]]:
    tokens = tokenize_for_bm25(text)
    counts = Counter(
        int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "big")
        for token in tokens
    )
    indices = sorted(counts)
    if corpus_mean_length is None:
        return indices, [1.0] * len(indices)
    length_factor = 1.5 * (0.25 + 0.75 * len(tokens) / corpus_mean_length)
    return indices, [
        counts[idx] * 2.5 / (counts[idx] + length_factor) for idx in indices
    ]


def _as_dict_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [
        cast(dict[str, Any], item)
        for item in cast(list[Any], value)
        if isinstance(item, dict)
    ]


def _as_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v) for v in cast(list[Any], value) if str(v).strip()]


def sku_search_text(item: dict[str, Any]) -> str:
    comps = " ".join(
        f"{c.get('ingredientCode', '')} {c.get('amount', '')}{c.get('unit', '')}"
        for c in _as_dict_list(item.get("components"))
    )
    aliases = " ".join(_as_str_list(item.get("verifiedAliases")))
    return " ".join(
        str(x)
        for x in (
            item.get("skuCode", ""),
            item.get("brand", ""),
            item.get("genericName", ""),
            comps,
            item.get("dosageForm", ""),
            item.get("manufacturerCode", ""),
            item.get("packOrderUnit", ""),
            item.get("packBaseUnitsPerOrderPack", ""),
            aliases,
        )
        if x
    )


def _bm25_scores(query_tokens: list[str], docs: list[list[str]]) -> list[float]:
    if not query_tokens or not docs:
        return [0.0] * len(docs)
    n_docs = len(docs)
    avgdl = sum(len(d) for d in docs) / max(n_docs, 1)
    df: Counter[str] = Counter()
    for doc in docs:
        for tok in set(doc):
            df[tok] += 1
    k1 = 1.5
    b = 0.75
    scores: list[float] = []
    for doc in docs:
        tf = Counter(doc)
        dl = len(doc)
        score = 0.0
        for q in query_tokens:
            freq = tf.get(q, 0)
            if freq == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / max(avgdl, 1.0)))
            score += idf * ((freq * (k1 + 1.0)) / max(denom, 1e-6))
        scores.append(score)
    return scores


def fuzzy_score(query_text: str, item: dict[str, Any]) -> float:
    return _score_targets(fold_vietnamese_for_retrieval(query_text), item, {})


def _score_targets(q: str, item: dict[str, Any], ratios: dict[str, float]) -> float:
    if not q:
        return 0.0
    targets = [
        fold_vietnamese_for_retrieval(str(item.get("brand") or "")),
        fold_vietnamese_for_retrieval(str(item.get("genericName") or "")),
        *[
            fold_vietnamese_for_retrieval(a)
            for a in _as_str_list(item.get("verifiedAliases"))
        ],
    ]
    best = 0.0
    for target in targets:
        if not target:
            continue
        ratio = ratios.get(target)
        if ratio is None:
            ratio = SequenceMatcher(None, q, target).ratio()
            ratios[target] = ratio
        best = max(best, ratio)
    return best


def _reconcile(raw: str, structured: Any) -> tuple[str, bool]:
    value = str(structured or "").strip().upper()
    if value in {"", "UNKNOWN", "NOT_APPLICABLE"}:
        return raw, False
    return value, bool(raw and raw.upper() != value)


def _evidence_blocked(row: dict[str, Any]) -> bool:
    return bool(
        row.get("issues")
        or row.get("promptInjectionFlags")
        or not _as_str_list(row.get("evidenceIds"))
    )


def _raw_forms(text: str) -> set[str]:
    forms: set[str] = set()
    for pattern, form in DOSAGE_FORM_PATTERNS:
        if pattern.search(text):
            forms.add(form)
            text = pattern.sub(" ", text)
    return forms


def build_observed_for_candidate(
    row: dict[str, Any],
    candidate: dict[str, Any],
    *,
    exact_id_match: bool,
    identifier_conflict: bool = False,
) -> dict[str, Any]:
    supplier_sku = normalize_identity_text(str(row.get("supplierSku") or ""))
    if supplier_sku in {"unknown", "not_applicable"}:
        supplier_sku = ""
    barcode = normalize_identity_text(str(row.get("barcode") or ""))
    if barcode in {"unknown", "not_applicable"}:
        barcode = ""
    verified_ids = _verified_identifier_values(candidate)
    if exact_id_match and supplier_sku not in verified_ids and barcode in verified_ids:
        id_val, id_kind = barcode, "BARCODE"
    elif supplier_sku:
        id_val, id_kind = supplier_sku, "SUPPLIER_SKU"
    else:
        id_val, id_kind = barcode, "BARCODE"
    id_matches = bool(id_val and id_val in verified_ids)

    pack_order, pack_base, pack_count, pack_conflict = observed_pack(
        str(row.get("rawName") or ""), str(row.get("packRaw") or "")
    )
    order_unit = str(row.get("orderUnit") or "").strip().upper()
    if order_unit != "PACK":
        pack_order, unit_conflict = _reconcile(pack_order, order_unit)
        pack_conflict |= unit_conflict
    raw_name = normalize_text(str(row.get("rawName") or "")) or ""
    raw_brand = observed_brand(raw_name)
    brand_val = str(row.get("brand") or "").strip() or raw_brand

    ingredient_codes = {
        normalize_identity_text(name): str(component["ingredientCode"])
        for component in _as_dict_list(candidate.get("components"))
        if component.get("ingredientCode")
        for name in _as_str_list(component.get("ingredientNames"))
    }
    components, component_conflict = component_evidence(row, ingredient_codes)
    forms = _raw_forms(raw_name)
    manufacturers = {m[1].upper() for m in MANUFACTURER_CODE_RE.finditer(raw_name)}
    dosage_form, form_conflict = _reconcile(
        next(iter(forms)) if len(forms) == 1 else "", row.get("dosageForm")
    )
    route, route_conflict = observed_route(raw_name, str(row.get("route") or ""))
    manufacturer_code, manufacturer_conflict = _reconcile(
        next(iter(manufacturers)) if len(manufacturers) == 1 else "",
        row.get("manufacturer"),
    )
    release, release_conflict = _reconcile(
        observed_release_type(raw_name), row.get("releaseType")
    )
    return {
        "identifierKind": id_kind,
        "identifierValue": id_val,
        "identifierVerified": exact_id_match,
        "identifierMatchesSku": id_matches,
        "identifierConflict": identifier_conflict,
        "brand": brand_val,
        "rawBrand": raw_brand,
        "brandWithoutIngredient": INGREDIENT_NAME_RE.sub(
            "", MANUFACTURER_CODE_RE.sub("", raw_brand)
        ).strip(),
        "genericOnly": bool(row.get("genericOnly", False)),
        "components": components,
        "componentEvidenceConflict": component_conflict,
        "dosageForm": dosage_form,
        "formEvidenceConflict": form_conflict or len(forms) > 1,
        "route": route,
        "routeEvidenceConflict": route_conflict,
        "releaseType": release,
        "releaseEvidenceConflict": release_conflict,
        "manufacturerCode": manufacturer_code,
        "manufacturerEvidenceConflict": manufacturer_conflict or len(manufacturers) > 1,
        "packOrderUnit": pack_order,
        "packEvidenceConflict": pack_conflict,
        "packBaseUnit": pack_base,
        "packBaseUnitsPerOrderPack": pack_count,
        "evidenceSupported": bool(_as_str_list(row.get("evidenceIds"))),
        "hasCriticalIssue": bool(row.get("issues") or row.get("promptInjectionFlags")),
    }


def _candidate_dict(
    *,
    item: dict[str, Any],
    exact_match: bool,
    bm25_rank: int | None,
    dense_rank: int | None,
    fuzzy_rank: int | None,
    rrf_bps: int,
    reranker_bps: int,
    gate_eval: dict[str, Any],
) -> dict[str, Any]:
    gates = {k: str(gate_eval[k]) for k in (f"G{i:02d}" for i in range(1, 12))}
    reasons = [f"{k}_{v}" for k, v in gates.items() if v in ("CONFLICT", "UNKNOWN")]
    return {
        "skuId": str(item["skuId"]),
        "skuRevisionId": str(item["skuRevisionId"]),
        "skuCode": str(item["skuCode"]),
        "skuRevisionNo": int(item["skuRevisionNo"]),
        "brand": str(item["brand"]),
        "exactMatch": exact_match,
        "bm25Rank": bm25_rank,
        "denseRank": dense_rank,
        "fuzzyRank": fuzzy_rank,
        "rrfScoreBps": rrf_bps,
        "rerankerScoreBps": reranker_bps,
        "calibratedPBps": None,
        "gates": gates,
        "eligibleForAuto": bool(gate_eval["eligibleForAuto"]),
        "rejectionReasons": reasons,
    }


def _verified_identifier_values(item: dict[str, Any]) -> set[str]:
    values = {
        normalize_identity_text(value)
        for value in _as_str_list(item.get("verifiedIdentifiers"))
    }
    values.add(normalize_identity_text(str(item.get("skuCode") or "")))
    values.discard("")
    return values


def verified_match(
    row: dict[str, Any], items: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    identifiers = {
        normalize_identity_text(str(row.get(field) or ""))
        for field in ("supplierSku", "barcode")
    } - {"", "unknown", "not_applicable"}
    if not identifiers:
        return None
    exact_items = [
        item for item in items if identifiers & _verified_identifier_values(item)
    ]
    if len(exact_items) != 1:
        return None
    return evaluate_verified_candidate(row, exact_items[0])


def evaluate_verified_candidate(
    row: dict[str, Any], item: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    obs = build_observed_for_candidate(row, item, exact_id_match=True)
    candidate = {
        **item,
        "completeIdentity": item.get("identitySignature") not in (None, "", "UNKNOWN"),
        "indexCurrent": True,
        "mappingVerified": True,
    }
    gate_eval = evaluate_gates_from_dict(obs, candidate)
    if (
        gate_eval["eligibleForAuto"]
        or gate_eval["hasConflict"]
        or gate_eval["G11"] == "UNKNOWN"
    ):
        return item, gate_eval
    return None


@dataclass(frozen=True)
class RetrievedRow:
    verified: tuple[dict[str, Any], dict[str, Any]] | None
    items: list[dict[str, Any]]
    sparse_ranks: dict[str, int]
    dense_ranks: dict[str, int]
    fuzzy_ranks: dict[str, int]
    exact_conflict: bool = False
    exact_sku_id: str | None = None


def match_query_text(row: dict[str, Any]) -> str:
    return " ".join(
        str(row[key])
        for key in ("supplierSku", "brand", "rawName", "packRaw", "manufacturer")
        if row.get(key)
    )


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (na * nb)


@dataclass
class _CatalogCache:
    sku_tokens: list[list[str]]
    sku_tokens_ready: bool
    sku_vecs: list[list[float]]
    sku_vecs_ready: bool
    sku_texts: list[str]
    real_sku_vecs: list[list[float]]


def _score_real_dense(
    *,
    cfg: AIRuntimeConfig,
    query_text: str,
    sku_vecs: list[list[float]],
    items: list[dict[str, Any]],
) -> dict[int, int]:
    if not sku_vecs:
        return {}
    q_real_vec = embed_texts(cfg=cfg, texts=[query_text], batch_size=1)[0]
    scores: list[float] = [_cosine_similarity(q_real_vec, vec) for vec in sku_vecs]
    ranked = [
        idx
        for idx, score in sorted(
            enumerate(scores),
            key=lambda p: (-p[1], str(items[p[0]]["skuId"])),
        )
        if score > 0.1
    ]
    return {idx: rank for rank, idx in enumerate(ranked[:50], start=1)}


def _snapshot_ranks(
    *,
    row_id: str,
    query_text: str,
    items: list[dict[str, Any]],
    cache: _CatalogCache,
    runtime_cfg: AIRuntimeConfig,
    is_real: bool,
    retrieval_degraded: bool,
    qdrant_dense_ranks: dict[str, dict[str, int]] | None,
) -> tuple[dict[int, int], dict[int, int], dict[int, int], list[float], bool]:
    q_tokens = tokenize_for_bm25(query_text)
    if not cache.sku_tokens_ready:
        cache.sku_tokens = [tokenize_for_bm25(sku_search_text(item)) for item in items]
        cache.sku_tokens_ready = True
    bm25_raw = _bm25_scores(q_tokens, cache.sku_tokens)
    bm25_ranked = [
        idx
        for idx, score in sorted(
            enumerate(bm25_raw),
            key=lambda p: (-p[1], str(items[p[0]]["skuId"])),
        )
        if score > 0
    ]
    bm25_rank_map = {idx: rank for rank, idx in enumerate(bm25_ranked[:50], start=1)}

    dense_rank_map: dict[int, int] = {}
    if not retrieval_degraded:
        external_ranks = (qdrant_dense_ranks or {}).get(row_id)
        if external_ranks is not None:
            for idx, item in enumerate(items):
                r = external_ranks.get(str(item["skuId"]))
                if r is not None:
                    dense_rank_map[idx] = r
        elif is_real:
            try:
                if not cache.sku_texts and items:
                    cache.sku_texts = [sku_search_text(item) for item in items]
                if not cache.real_sku_vecs and cache.sku_texts:
                    cache.real_sku_vecs = embed_texts(
                        cfg=runtime_cfg,
                        texts=cache.sku_texts,
                        batch_size=32,
                    )
                if cache.real_sku_vecs:
                    dense_rank_map = _score_real_dense(
                        cfg=runtime_cfg,
                        query_text=query_text,
                        sku_vecs=cache.real_sku_vecs,
                        items=items,
                    )
            except (RetrievalProviderError, ValueError):
                retrieval_degraded = True
        else:
            if not cache.sku_vecs_ready:
                projections: dict[str, tuple[int, float]] = {}
                cache.sku_vecs = [
                    _dense_tokens(t, DENSE_DIM, projections) for t in cache.sku_tokens
                ]
                cache.sku_vecs_ready = True
            q_vec = _dense_tokens(q_tokens, DENSE_DIM, {})
            active = [(i, weight) for i, weight in enumerate(q_vec) if weight]
            dense_scores = [
                sum(weight * v[i] for i, weight in active) for v in cache.sku_vecs
            ]
            dense_ranked = [
                idx
                for idx, score in sorted(
                    enumerate(dense_scores),
                    key=lambda p: (-p[1], str(items[p[0]]["skuId"])),
                )
                if score > 0.1
            ]
            dense_rank_map = {
                idx: rank for rank, idx in enumerate(dense_ranked[:50], start=1)
            }

    folded = fold_vietnamese_for_retrieval(query_text)
    ratios: dict[str, float] = {}
    fuzzy_scores = [_score_targets(folded, item, ratios) for item in items]
    fuzzy_ranked = [
        idx
        for idx, score in sorted(
            enumerate(fuzzy_scores),
            key=lambda p: (-p[1], str(items[p[0]]["skuId"])),
        )
        if score >= 0.35
    ]
    fuzzy_rank_map = {idx: rank for rank, idx in enumerate(fuzzy_ranked[:30], start=1)}
    return (
        bm25_rank_map,
        dense_rank_map,
        fuzzy_rank_map,
        fuzzy_scores,
        retrieval_degraded,
    )


def match_document_rows(
    *,
    document_id: str,
    run_id: str,
    tenant_id: str,
    policy_version: str,
    calibrated_auto_enabled: bool,
    rows: list[dict[str, Any]],
    snapshot: dict[str, Any],
    index_generation: str | None = None,
    simulate_qdrant_outage: bool = False,
    qdrant_dense_ranks: dict[str, dict[str, int]] | None = None,
    retrieved_rows: dict[str, RetrievedRow] | None = None,
    cfg: AIRuntimeConfig | None = None,
) -> dict[str, Any]:
    _ = tenant_id
    runtime_cfg = cfg or AIRuntimeConfig.from_env()
    is_real = runtime_cfg.is_real
    catalog_items: list[dict[str, Any]] = list(snapshot.get("items") or [])
    env_calibrated = os.getenv("CALIBRATED_AUTO_ENABLED", "false").lower() == "true"
    effective_calibrated = bool(calibrated_auto_enabled and env_calibrated)
    retrieval_degraded = bool(simulate_qdrant_outage)
    if is_real and runtime_cfg.missing_requirements("match"):
        retrieval_degraded = True

    cache = _CatalogCache(
        sku_tokens=[],
        sku_tokens_ready=False,
        sku_vecs=[],
        sku_vecs_ready=False,
        sku_texts=[],
        real_sku_vecs=[],
    )

    row_results: list[dict[str, Any]] = []
    auto_count = 0
    review_count = 0
    unmatched_count = 0
    conflict_count = 0

    for row in rows:
        row_id = str(row["rowId"])
        issues = _as_str_list(row.get("issues"))
        row_rev_id = str(row["rowRevisionId"])
        source_key = str(row["sourceRowKey"])
        retrieved = retrieved_rows[row_id] if retrieved_rows is not None else None
        items = retrieved.items if retrieved is not None else catalog_items
        verified = (
            retrieved.verified if retrieved is not None else verified_match(row, items)
        )
        if verified is not None:
            exact_item, gate_eval = verified
            cand = _candidate_dict(
                item=exact_item,
                exact_match=True,
                bm25_rank=None,
                dense_rank=None,
                fuzzy_rank=None,
                rrf_bps=10000,
                reranker_bps=10000,
                gate_eval=gate_eval,
            )
            if gate_eval["eligibleForAuto"]:
                auto_count += 1
                row_results.append(
                    {
                        "rowId": row_id,
                        "rowRevisionId": row_rev_id,
                        "sourceRowKey": source_key,
                        "decision": "AUTO_MATCHED",
                        "decisionReason": "VERIFIED_IDENTIFIER",
                        "selectedSkuId": cand["skuId"],
                        "selectedSkuRevisionId": cand["skuRevisionId"],
                        "calibratedPBps": None,
                        "usedExactFastPath": True,
                        "usedSemanticRetrieval": False,
                        "reasonCodes": ["VERIFIED_IDENTIFIER"],
                        "candidates": [cand],
                    }
                )
                continue
            if gate_eval["hasConflict"] or gate_eval["G11"] == "UNKNOWN":
                conflict = bool(gate_eval["hasConflict"])
                conflict_count += int(conflict)
                review_count += int(not conflict)
                row_results.append(
                    {
                        "rowId": row_id,
                        "rowRevisionId": row_rev_id,
                        "sourceRowKey": source_key,
                        "decision": "REJECTED_CONFLICT" if conflict else "NEEDS_REVIEW",
                        "decisionReason": "HARD_GATE_CONFLICT"
                        if conflict
                        else "INSUFFICIENT_EVIDENCE",
                        "selectedSkuId": None,
                        "selectedSkuRevisionId": None,
                        "calibratedPBps": None,
                        "usedExactFastPath": True,
                        "usedSemanticRetrieval": False,
                        "reasonCodes": cand["rejectionReasons"] + issues,
                        "candidates": [cand],
                    }
                )
                continue

        query_text = match_query_text(row)
        if retrieved is not None:
            bm25_rank_map, dense_rank_map, fuzzy_rank_map = (
                {
                    i: ranks[item["skuId"]]
                    for i, item in enumerate(items)
                    if item["skuId"] in ranks
                }
                for ranks in (
                    retrieved.sparse_ranks,
                    retrieved.dense_ranks,
                    retrieved.fuzzy_ranks,
                )
            )
            folded = fold_vietnamese_for_retrieval(query_text)
            ratios: dict[str, float] = {}
            fuzzy_scores = [_score_targets(folded, item, ratios) for item in items]
            candidate_indices: range | set[int] = range(len(items))
        else:
            (
                bm25_rank_map,
                dense_rank_map,
                fuzzy_rank_map,
                fuzzy_scores,
                retrieval_degraded,
            ) = _snapshot_ranks(
                row_id=row_id,
                query_text=query_text,
                items=items,
                cache=cache,
                runtime_cfg=runtime_cfg,
                is_real=is_real,
                retrieval_degraded=retrieval_degraded,
                qdrant_dense_ranks=qdrant_dense_ranks,
            )
            candidate_indices = (
                set(bm25_rank_map) | set(dense_rank_map) | set(fuzzy_rank_map)
            )

        max_rrf = 3.0 / (RRF_K + 1)
        exact_sku_id = retrieved.exact_sku_id if retrieved is not None else None
        rrf_by_idx: dict[int, float] = {}
        for idx in candidate_indices:
            rrf = 0.0
            if (br := bm25_rank_map.get(idx)) is not None:
                rrf += 1.0 / (RRF_K + br)
            if (dr := dense_rank_map.get(idx)) is not None:
                rrf += 1.0 / (RRF_K + dr)
            if (fr := fuzzy_rank_map.get(idx)) is not None:
                rrf += 1.0 / (RRF_K + fr)
            rrf_by_idx[idx] = rrf

        ordered_indices = sorted(
            candidate_indices,
            key=lambda idx: (
                -(
                    1
                    if exact_sku_id is not None
                    and str(items[idx]["skuId"]) == exact_sku_id
                    else 0
                ),
                -rrf_by_idx[idx],
                str(items[idx]["skuId"]),
            ),
        )
        rerank_scores_by_idx: dict[int, float] = {}
        if is_real and not retrieval_degraded and ordered_indices:
            rerank_subset = ordered_indices[:20]
            try:
                with measure("RERANKING") as rerank:
                    rerank_docs = [sku_search_text(items[idx]) for idx in rerank_subset]
                    rerank_map = rerank_documents(
                        cfg=runtime_cfg, query=query_text, documents=rerank_docs
                    )
                    for pos, idx in enumerate(rerank_subset):
                        if pos in rerank_map:
                            rerank_scores_by_idx[idx] = rerank_map[pos]
                    rerank.degraded |= len(rerank_scores_by_idx) < len(rerank_subset)
            except (RetrievalProviderError, ValueError):
                retrieval_degraded = True

        scored_candidates: list[
            tuple[tuple[int, int], float, str, dict[str, Any], dict[str, Any]]
        ] = []
        for idx in candidate_indices:
            item = items[idx]
            sku_id = str(item["skuId"])
            is_exact = exact_sku_id is not None and sku_id == exact_sku_id
            row_id_conflict = (
                retrieved.exact_conflict if retrieved is not None else False
            ) or (exact_sku_id is not None and not is_exact)
            rrf = rrf_by_idx[idx]
            br = bm25_rank_map.get(idx)
            dr = dense_rank_map.get(idx)
            fr = fuzzy_rank_map.get(idx)
            rrf_bps = min(round((rrf / max_rrf) * 10000), 10000)
            if idx in rerank_scores_by_idx:
                rerank_bps = min(round(rerank_scores_by_idx[idx] * 10000), 10000)
            else:
                rerank_bps = min(
                    round((fuzzy_scores[idx] * 0.5 + (rrf / max_rrf) * 0.5) * 10000),
                    10000,
                )

            obs = build_observed_for_candidate(
                row,
                item,
                exact_id_match=is_exact,
                identifier_conflict=row_id_conflict,
            )
            cand_eval_input = {
                **item,
                "completeIdentity": item.get("identitySignature")
                not in (None, "", "UNKNOWN"),
                "indexCurrent": not retrieval_degraded,
                "mappingVerified": is_exact,
            }
            gate_eval = evaluate_gates_from_dict(obs, cand_eval_input)
            cand = _candidate_dict(
                item=item,
                exact_match=is_exact,
                bm25_rank=br,
                dense_rank=dr,
                fuzzy_rank=fr,
                rrf_bps=rrf_bps,
                reranker_bps=rerank_bps,
                gate_eval=gate_eval,
            )
            rerank_sort = rerank_bps if (is_real and rerank_scores_by_idx) else 0
            scored_candidates.append(
                (((1 if is_exact else 0), rerank_sort), rrf, sku_id, cand, gate_eval)
            )

        scored_candidates.sort(key=lambda t: (-t[0][0], -t[0][1], -t[1], t[2]))
        top_cands = [t[3] for t in scored_candidates[:20]]

        if not scored_candidates:
            reason_codes: list[str] = []
            if retrieved is not None and retrieved.exact_conflict:
                reason_codes.append("G01_CONFLICT")
            if retrieval_degraded:
                reason_codes.append("INDEX_UNAVAILABLE")
            if _evidence_blocked(row):
                reason_codes.extend(["INSUFFICIENT_EVIDENCE", "G11_UNKNOWN", *issues])
            if "G01_CONFLICT" in reason_codes:
                conflict_count += 1
                decision, reason = "REJECTED_CONFLICT", "HARD_GATE_CONFLICT"
            elif reason_codes:
                review_count += 1
                decision, reason = "NEEDS_REVIEW", reason_codes[0]
            else:
                unmatched_count += 1
                decision, reason = "UNMATCHED", "NO_CANDIDATES"
                reason_codes.append(reason)
            row_results.append(
                {
                    "rowId": row_id,
                    "rowRevisionId": row_rev_id,
                    "sourceRowKey": source_key,
                    "decision": decision,
                    "decisionReason": reason,
                    "selectedSkuId": None,
                    "selectedSkuRevisionId": None,
                    "calibratedPBps": None,
                    "usedExactFastPath": False,
                    "usedSemanticRetrieval": not retrieval_degraded,
                    "reasonCodes": reason_codes,
                    "candidates": [],
                }
            )
            continue

        top_cand = scored_candidates[0][3]
        top_eval = scored_candidates[0][4]
        reasons: list[str] = list(top_cand["rejectionReasons"]) + issues
        if retrieval_degraded and "INDEX_UNAVAILABLE" not in reasons:
            reasons.append("INDEX_UNAVAILABLE")

        hard_clinical_conflict = any(
            top_eval[g] == "CONFLICT"
            for g in ("G01", "G03", "G04", "G05", "G06", "G07", "G08", "G09", "G10")
        )
        if (
            top_eval["eligibleForAuto"]
            and effective_calibrated
            and not retrieval_degraded
        ):
            auto_count += 1
            row_results.append(
                {
                    "rowId": row_id,
                    "rowRevisionId": row_rev_id,
                    "sourceRowKey": source_key,
                    "decision": "AUTO_MATCHED",
                    "decisionReason": "CALIBRATED_AUTO",
                    "selectedSkuId": top_cand["skuId"],
                    "selectedSkuRevisionId": top_cand["skuRevisionId"],
                    "calibratedPBps": top_cand["rerankerScoreBps"],
                    "usedExactFastPath": bool(top_cand["exactMatch"]),
                    "usedSemanticRetrieval": True,
                    "reasonCodes": ["CALIBRATED_AUTO"],
                    "candidates": top_cands,
                }
            )
        elif hard_clinical_conflict and not any(
            t[4]["eligibleForAuto"]
            or not any(
                t[4][g] == "CONFLICT"
                for g in ("G01", "G03", "G04", "G05", "G06", "G07", "G08", "G09", "G10")
            )
            for t in scored_candidates[:3]
        ):
            conflict_count += 1
            row_results.append(
                {
                    "rowId": row_id,
                    "rowRevisionId": row_rev_id,
                    "sourceRowKey": source_key,
                    "decision": "REJECTED_CONFLICT",
                    "decisionReason": "HARD_GATE_CONFLICT",
                    "selectedSkuId": None,
                    "selectedSkuRevisionId": None,
                    "calibratedPBps": None,
                    "usedExactFastPath": False,
                    "usedSemanticRetrieval": not retrieval_degraded,
                    "reasonCodes": reasons or ["HARD_GATE_CONFLICT"],
                    "candidates": top_cands,
                }
            )
        else:
            review_count += 1
            if not effective_calibrated and "CALIBRATED_AUTO_DISABLED" not in reasons:
                reasons.append("CALIBRATED_AUTO_DISABLED")
            row_results.append(
                {
                    "rowId": row_id,
                    "rowRevisionId": row_rev_id,
                    "sourceRowKey": source_key,
                    "decision": "NEEDS_REVIEW",
                    "decisionReason": "INDEX_UNAVAILABLE"
                    if retrieval_degraded
                    else "HUMAN_REVIEW_REQUIRED",
                    "selectedSkuId": None,
                    "selectedSkuRevisionId": None,
                    "calibratedPBps": None,
                    "usedExactFastPath": False,
                    "usedSemanticRetrieval": not retrieval_degraded,
                    "reasonCodes": reasons,
                    "candidates": top_cands,
                }
            )

    return {
        "documentId": document_id,
        "runId": run_id,
        "policyVersion": policy_version,
        "indexGeneration": index_generation,
        "retrievalDegraded": retrieval_degraded,
        "modelVersion": (
            f"{runtime_cfg.embedding_model}+{runtime_cfg.rerank_model}"[:120]
            if is_real
            else MATCH_MODEL_VERSION
        ),
        "summary": {
            "totalRows": len(row_results),
            "autoMatchedCount": auto_count,
            "needsReviewCount": review_count,
            "unmatchedCount": unmatched_count,
            "rejectedConflictCount": conflict_count,
            "manualMatchedCount": 0,
            "excludedCount": 0,
            "retrievalDegraded": retrieval_degraded,
        },
        "rows": row_results,
    }
