from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter
from difflib import SequenceMatcher
from typing import Any, cast

from pharmamatch.matching.gates import (
    evaluate_gates_from_dict,
    fold_vietnamese_for_retrieval,
    normalize_identity_text,
)
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.retrieval_client import (
    RetrievalProviderError,
    embed_texts,
    rerank_documents,
)

MATCH_MODEL_VERSION = "stub-hybrid-bge-m3-reranker-v1"
DENSE_DIM = 128
RRF_K = 60

TOKEN_RE = re.compile(r"[a-z0-9]+")
STRENGTH_PAIR_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(kg|mg|g|mcg|ug|ml|l|iu|ui|%)", re.IGNORECASE
)
PACK_COUNT_RE = re.compile(r"(?:box|hộp|hop)\s*(?:of\s*)?(\d+)", re.IGNORECASE)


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


def build_sparse_vector(text: str) -> tuple[list[int], list[float]]:
    counts = Counter(tokenize_for_bm25(text))
    if not counts:
        return [], []
    index_weights: dict[int, float] = {}
    for tok, tf in counts.items():
        idx = (
            int.from_bytes(hashlib.sha256(tok.encode("utf-8")).digest()[:4], "big")
            % 65536
        )
        index_weights[idx] = index_weights.get(idx, 0.0) + float(tf)
    sorted_items = sorted(index_weights.items())
    return [k for k, _ in sorted_items], [v for _, v in sorted_items]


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


def _extract_observed_pack(pack_raw: str | None) -> tuple[str, str, int]:
    if not pack_raw:
        return "", "", 0
    norm = normalize_identity_text(pack_raw)
    m = PACK_COUNT_RE.search(norm)
    count = int(m.group(1)) if m else 0
    order_unit = "BOX" if ("box" in norm or "hộp" in norm or "hop" in norm) else ""
    base_unit = (
        "TABLET"
        if ("tablet" in norm or "viên" in norm or "vien" in norm)
        else ("CAPSULE" if "capsule" in norm else ("TABLET" if count > 0 else ""))
    )
    return order_unit, base_unit, count


def _build_observed_for_candidate(
    row: dict[str, Any], candidate: dict[str, Any], *, exact_id_match: bool
) -> dict[str, Any]:
    supplier_sku = normalize_identity_text(str(row.get("supplierSku") or ""))
    barcode = normalize_identity_text(str(row.get("barcode") or ""))
    id_val = supplier_sku or barcode
    verified_ids = {
        normalize_identity_text(v)
        for v in _as_str_list(candidate.get("verifiedIdentifiers"))
    }
    sku_code_norm = normalize_identity_text(str(candidate.get("skuCode") or ""))
    if sku_code_norm:
        verified_ids.add(sku_code_norm)
    id_matches = bool(id_val and id_val in verified_ids)

    strength_pairs: list[tuple[str, str]] = []
    for s in _as_str_list(row.get("strengthRaw")):
        for m in STRENGTH_PAIR_RE.finditer(s):
            strength_pairs.append((m.group(1), m.group(2)))
    if not strength_pairs and row.get("rawName"):
        for m in STRENGTH_PAIR_RE.finditer(str(row["rawName"])):
            strength_pairs.append((m.group(1), m.group(2)))

    cand_comps = _as_dict_list(candidate.get("components"))
    obs_comps: list[dict[str, Any]] = []
    if strength_pairs and cand_comps:
        for idx, (amt, unit) in enumerate(strength_pairs):
            if idx < len(cand_comps):
                cc = cand_comps[idx]
                obs_comps.append(
                    {
                        "ingredientCode": cc.get("ingredientCode", ""),
                        "amount": amt,
                        "unit": unit,
                        "denominatorAmount": cc.get("denominatorAmount", "1"),
                        "denominatorUnit": cc.get("denominatorUnit", "tablet"),
                    }
                )
            else:
                obs_comps.append(
                    {
                        "ingredientCode": f"EXTRA-{idx + 1}",
                        "amount": amt,
                        "unit": unit,
                        "denominatorAmount": "1",
                        "denominatorUnit": "tablet",
                    }
                )

    pack_order, pack_base, pack_count = _extract_observed_pack(
        str(row["packRaw"]) if row.get("packRaw") else None
    )
    brand_val = str(row.get("brand") or "").strip()
    if not brand_val and row.get("rawName"):
        brand_val = str(row["rawName"]).strip()

    evidence_ids = _as_str_list(row.get("evidenceIds"))
    row_issues = _as_str_list(row.get("issues"))
    has_critical = any(
        code
        in {
            "EVIDENCE_MISSING",
            "OCR_LOW_QUALITY",
            "PROMPT_INJECTION_DETECTED",
            "UNSUPPORTED_FORMULA",
        }
        for code in row_issues
    )
    return {
        "identifierKind": "SUPPLIER_SKU" if supplier_sku else "BARCODE",
        "identifierValue": id_val,
        "identifierVerified": exact_id_match,
        "identifierMatchesSku": id_matches,
        "identifierConflict": False,
        "brand": brand_val,
        "genericOnly": bool(row.get("genericOnly", False)),
        "components": obs_comps,
        "dosageForm": row.get("dosageForm") or "",
        "route": row.get("route") or "",
        "releaseType": row.get("releaseType") or "",
        "manufacturerCode": row.get("manufacturer") or "",
        "packOrderUnit": pack_order,
        "packBaseUnit": pack_base,
        "packBaseUnitsPerOrderPack": pack_count,
        "evidenceSupported": len(evidence_ids) > 0,
        "hasCriticalIssue": has_critical,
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


def verified_match(
    row: dict[str, Any], items: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    supplier_sku = normalize_identity_text(str(row.get("supplierSku") or ""))
    barcode = normalize_identity_text(str(row.get("barcode") or ""))
    id_val = supplier_sku or barcode

    exact_items: list[dict[str, Any]] = []
    if id_val:
        for item in items:
            v_ids = {
                normalize_identity_text(v)
                for v in _as_str_list(item.get("verifiedIdentifiers"))
            }
            v_ids.add(normalize_identity_text(str(item.get("skuCode") or "")))
            if id_val in v_ids:
                exact_items.append(item)

    if len(exact_items) == 1:
        exact_item = exact_items[0]
        obs = _build_observed_for_candidate(row, exact_item, exact_id_match=True)
        cand_eval_input = {
            **exact_item,
            "completeIdentity": True,
            "indexCurrent": True,
            "mappingVerified": True,
        }
        gate_eval = evaluate_gates_from_dict(obs, cand_eval_input)
        if gate_eval["eligibleForAuto"] or gate_eval["hasConflict"]:
            return exact_item, gate_eval
    return None


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (na * nb)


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
    cfg: AIRuntimeConfig | None = None,
) -> dict[str, Any]:
    _ = tenant_id
    runtime_cfg = cfg or AIRuntimeConfig.from_env()
    is_real = runtime_cfg.is_real
    items: list[dict[str, Any]] = list(snapshot.get("items") or [])
    env_calibrated = os.getenv("CALIBRATED_AUTO_ENABLED", "false").lower() == "true"
    effective_calibrated = bool(calibrated_auto_enabled and env_calibrated)
    retrieval_degraded = bool(simulate_qdrant_outage)
    if is_real and runtime_cfg.missing_requirements("match"):
        retrieval_degraded = True

    sku_tokens: list[list[str]] = []
    sku_vecs: list[list[float]] = []
    sku_texts_cache: list[str] = []
    real_sku_vecs: list[list[float]] = []

    row_results: list[dict[str, Any]] = []
    auto_count = 0
    review_count = 0
    unmatched_count = 0
    conflict_count = 0

    for row in rows:
        row_id = str(row["rowId"])
        row_rev_id = str(row["rowRevisionId"])
        source_key = str(row["sourceRowKey"])
        verified = verified_match(row, items)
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
            if gate_eval["hasConflict"]:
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
                        "usedExactFastPath": True,
                        "usedSemanticRetrieval": False,
                        "reasonCodes": cand["rejectionReasons"],
                        "candidates": [cand],
                    }
                )
                continue

        query_text = " ".join(
            str(x)
            for x in (
                row.get("supplierSku") or "",
                row.get("brand") or "",
                row.get("rawName") or "",
                row.get("packRaw") or "",
                row.get("manufacturer") or "",
            )
            if x
        )
        q_tokens = tokenize_for_bm25(query_text)

        if not sku_tokens and items:
            sku_tokens.extend(
                tokenize_for_bm25(sku_search_text(item)) for item in items
            )
        bm25_raw = _bm25_scores(q_tokens, sku_tokens)
        bm25_ranked = [
            idx
            for idx, score in sorted(
                enumerate(bm25_raw), key=lambda p: (-p[1], str(items[p[0]]["skuId"]))
            )
            if score > 0
        ]
        bm25_rank_map = {
            idx: rank for rank, idx in enumerate(bm25_ranked[:50], start=1)
        }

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
                    if not sku_texts_cache and items:
                        sku_texts_cache.extend(sku_search_text(item) for item in items)
                    if not real_sku_vecs and sku_texts_cache:
                        real_sku_vecs.extend(
                            embed_texts(
                                cfg=runtime_cfg, texts=sku_texts_cache, batch_size=32
                            )
                        )
                    if real_sku_vecs:
                        q_real_vec = embed_texts(
                            cfg=runtime_cfg, texts=[query_text], batch_size=1
                        )[0]
                        dense_scores = [
                            _cosine_similarity(q_real_vec, sv) for sv in real_sku_vecs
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
                            idx: rank
                            for rank, idx in enumerate(dense_ranked[:50], start=1)
                        }
                except (RetrievalProviderError, ValueError):
                    retrieval_degraded = True
            else:
                if not sku_vecs and sku_tokens:
                    projections: dict[str, tuple[int, float]] = {}
                    sku_vecs.extend(
                        _dense_tokens(t, DENSE_DIM, projections) for t in sku_tokens
                    )
                q_vec = _dense_tokens(q_tokens, DENSE_DIM, {})
                active = [(i, weight) for i, weight in enumerate(q_vec) if weight]
                dense_scores = [
                    sum(weight * v[i] for i, weight in active) for v in sku_vecs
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
        fuzzy_rank_map = {
            idx: rank for rank, idx in enumerate(fuzzy_ranked[:30], start=1)
        }

        candidate_indices = (
            set(bm25_rank_map) | set(dense_rank_map) | set(fuzzy_rank_map)
        )
        max_rrf = 3.0 / (RRF_K + 1)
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
            key=lambda idx: (-rrf_by_idx[idx], str(items[idx]["skuId"])),
        )
        rerank_scores_by_idx: dict[int, float] = {}
        if is_real and not retrieval_degraded and ordered_indices:
            rerank_subset = ordered_indices[:20]
            try:
                rerank_docs = [sku_search_text(items[idx]) for idx in rerank_subset]
                rerank_map = rerank_documents(
                    cfg=runtime_cfg, query=query_text, documents=rerank_docs
                )
                for pos, idx in enumerate(rerank_subset):
                    if pos in rerank_map:
                        rerank_scores_by_idx[idx] = rerank_map[pos]
            except (RetrievalProviderError, ValueError):
                retrieval_degraded = True

        scored_candidates: list[
            tuple[int, float, str, dict[str, Any], dict[str, Any]]
        ] = []
        for idx in candidate_indices:
            item = items[idx]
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

            obs = _build_observed_for_candidate(row, item, exact_id_match=False)
            cand_eval_input = {
                **item,
                "completeIdentity": True,
                "indexCurrent": not retrieval_degraded,
                "mappingVerified": False,
            }
            gate_eval = evaluate_gates_from_dict(obs, cand_eval_input)
            cand = _candidate_dict(
                item=item,
                exact_match=False,
                bm25_rank=br,
                dense_rank=dr,
                fuzzy_rank=fr,
                rrf_bps=rrf_bps,
                reranker_bps=rerank_bps,
                gate_eval=gate_eval,
            )
            primary_sort = rerank_bps if (is_real and rerank_scores_by_idx) else rrf_bps
            scored_candidates.append(
                (primary_sort, rrf, str(item["skuId"]), cand, gate_eval)
            )

        scored_candidates.sort(key=lambda t: (-t[0], -t[1], t[2]))
        top_cands = [t[3] for t in scored_candidates[:20]]

        if not scored_candidates:
            unmatched_count += 1
            reason_codes = (
                ["INDEX_UNAVAILABLE"] if retrieval_degraded else ["NO_CANDIDATES"]
            )
            row_results.append(
                {
                    "rowId": row_id,
                    "rowRevisionId": row_rev_id,
                    "sourceRowKey": source_key,
                    "decision": "UNMATCHED",
                    "decisionReason": reason_codes[0],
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
        reasons: list[str] = list(top_cand["rejectionReasons"])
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
                    "usedExactFastPath": False,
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
