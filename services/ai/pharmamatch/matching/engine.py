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
    observed_brand,
    observed_dosage_form,
    observed_manufacturer_code,
    observed_pack,
    observed_release_type,
    observed_route,
)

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
    brand_val = str(row.get("brand") or "").strip()
    if not brand_val and row.get("rawName"):
        brand_val = observed_brand(str(row["rawName"]))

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
    ingredient_codes = {
        normalize_identity_text(name): str(component["ingredientCode"])
        for component in _as_dict_list(candidate.get("components"))
        if component.get("ingredientCode")
        for name in _as_str_list(component.get("ingredientNames"))
    }
    components, component_conflict = component_evidence(row, ingredient_codes)
    raw_name = str(row.get("rawName") or "")
    dosage_form = str(row.get("dosageForm") or "").strip()
    if not dosage_form or dosage_form.upper() in {"UNKNOWN", "NOT_APPLICABLE"}:
        dosage_form = observed_dosage_form(raw_name)
    route = str(row.get("route") or "").strip()
    if not route or route.upper() in {"UNKNOWN", "NOT_APPLICABLE"}:
        route = observed_route(raw_name)
    manufacturer_code = str(row.get("manufacturer") or "").strip()
    if not manufacturer_code or manufacturer_code.upper() in {
        "UNKNOWN",
        "NOT_APPLICABLE",
    }:
        manufacturer_code = observed_manufacturer_code(raw_name)
    raw_release = observed_release_type(raw_name)
    extracted_release = str(row.get("releaseType") or "").strip().upper()
    if extracted_release in {"UNKNOWN", "NOT_APPLICABLE"}:
        extracted_release = ""
    return {
        "identifierKind": id_kind,
        "identifierValue": id_val,
        "identifierVerified": exact_id_match,
        "identifierMatchesSku": id_matches,
        "identifierConflict": identifier_conflict,
        "brand": brand_val,
        "genericOnly": bool(row.get("genericOnly", False)),
        "components": components,
        "componentEvidenceConflict": component_conflict,
        "dosageForm": dosage_form,
        "route": route,
        "releaseType": extracted_release or raw_release,
        "releaseEvidenceConflict": bool(
            raw_release and extracted_release and raw_release != extracted_release
        ),
        "manufacturerCode": manufacturer_code,
        "packOrderUnit": pack_order,
        "packEvidenceConflict": pack_conflict,
        "packBaseUnit": pack_base,
        "packBaseUnitsPerOrderPack": pack_count,
        "evidenceSupported": len(evidence_ids) > 0,
        "hasCriticalIssue": has_critical or bool(row.get("promptInjectionFlags")),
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
    if gate_eval["eligibleForAuto"] or gate_eval["hasConflict"]:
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
) -> dict[str, Any]:
    _ = tenant_id
    catalog_items: list[dict[str, Any]] = list(snapshot.get("items") or [])
    env_calibrated = os.getenv("CALIBRATED_AUTO_ENABLED", "false").lower() == "true"
    effective_calibrated = bool(calibrated_auto_enabled and env_calibrated)
    retrieval_degraded = bool(simulate_qdrant_outage)

    sku_tokens: list[list[str]] | None = None
    sku_vecs: list[list[float]] | None = None

    row_results: list[dict[str, Any]] = []
    auto_count = 0
    review_count = 0
    unmatched_count = 0
    conflict_count = 0

    for row in rows:
        row_id = str(row["rowId"])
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
            candidate_indices = range(len(items))
        else:
            q_tokens = tokenize_for_bm25(query_text)

            if sku_tokens is None:
                sku_tokens = [
                    tokenize_for_bm25(sku_search_text(item)) for item in items
                ]
            doc_tokens: list[list[str]] = sku_tokens
            bm25_raw = _bm25_scores(q_tokens, doc_tokens)
            bm25_ranked = [
                idx
                for idx, score in sorted(
                    enumerate(bm25_raw),
                    key=lambda p: (-p[1], str(items[p[0]]["skuId"])),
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
                else:
                    if sku_vecs is None:
                        projections: dict[str, tuple[int, float]] = {}
                        sku_vecs = [
                            _dense_tokens(t, DENSE_DIM, projections) for t in doc_tokens
                        ]
                    doc_vecs: list[list[float]] = sku_vecs
                    q_vec = _dense_tokens(q_tokens, DENSE_DIM, {})
                    active = [(i, weight) for i, weight in enumerate(q_vec) if weight]
                    dense_scores = [
                        sum(weight * v[i] for i, weight in active) for v in doc_vecs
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
        scored_candidates: list[
            tuple[int, float, str, dict[str, Any], dict[str, Any]]
        ] = []
        max_rrf = 3.0 / (RRF_K + 1)
        exact_sku_id = retrieved.exact_sku_id if retrieved is not None else None

        for idx in candidate_indices:
            item = items[idx]
            sku_id = str(item["skuId"])
            is_exact = exact_sku_id is not None and sku_id == exact_sku_id
            row_id_conflict = (
                retrieved.exact_conflict if retrieved is not None else False
            ) or (exact_sku_id is not None and not is_exact)
            rrf = 0.0
            br = bm25_rank_map.get(idx)
            dr = dense_rank_map.get(idx)
            fr = fuzzy_rank_map.get(idx)
            if br is not None:
                rrf += 1.0 / (RRF_K + br)
            if dr is not None:
                rrf += 1.0 / (RRF_K + dr)
            if fr is not None:
                rrf += 1.0 / (RRF_K + fr)
            rrf_bps = min(round((rrf / max_rrf) * 10000), 10000)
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
            scored_candidates.append(
                (1 if is_exact else 0, rrf, sku_id, cand, gate_eval)
            )

        scored_candidates.sort(key=lambda t: (-t[0], -t[1], t[2]))
        top_cands = [t[3] for t in scored_candidates[:20]]

        if not scored_candidates:
            if retrieved is not None and retrieved.exact_conflict:
                conflict_count += 1
                reason_codes = ["G01_CONFLICT"]
                if retrieval_degraded:
                    reason_codes.append("INDEX_UNAVAILABLE")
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
                        "reasonCodes": reason_codes,
                        "candidates": [],
                    }
                )
                continue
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
        "modelVersion": MATCH_MODEL_VERSION,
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
