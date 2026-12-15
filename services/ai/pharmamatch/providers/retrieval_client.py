from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any, cast

import httpx

from pharmamatch.providers.config import AIRuntimeConfig


class RetrievalProviderError(RuntimeError):
    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def _post_with_retry(
    *,
    url: str,
    api_key: str,
    payload: dict[str, Any],
    timeout_seconds: float,
    max_attempts: int = 3,
) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    last_err: RetrievalProviderError | None = None
    for attempt in range(max_attempts):
        try:
            with httpx.Client(timeout=timeout_seconds, trust_env=False) as client:
                resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            last_err = RetrievalProviderError(
                "RETRIEVAL_TIMEOUT",
                f"Retrieval provider timeout: {type(exc).__name__}",
                retryable=True,
            )
        except httpx.HTTPError as exc:
            last_err = RetrievalProviderError(
                "RETRIEVAL_TRANSPORT_ERROR",
                f"Retrieval transport failure: {type(exc).__name__}",
                retryable=True,
            )
        else:
            if resp.status_code == 429 or 500 <= resp.status_code < 600:
                last_err = RetrievalProviderError(
                    f"RETRIEVAL_HTTP_{resp.status_code}",
                    f"Retrieval transient HTTP {resp.status_code}",
                    retryable=True,
                )
            elif not resp.is_success:
                raise RetrievalProviderError(
                    f"RETRIEVAL_HTTP_{resp.status_code}",
                    f"Retrieval provider rejected request ({resp.status_code})",
                    retryable=False,
                )
            else:
                try:
                    body = resp.json()
                except ValueError:
                    raise RetrievalProviderError(
                        "RETRIEVAL_INVALID_JSON",
                        "Retrieval provider returned non-JSON body",
                    ) from None
                if not isinstance(body, dict):
                    raise RetrievalProviderError(
                        "RETRIEVAL_INVALID_JSON",
                        "Retrieval response must be a JSON object",
                    )
                return cast(dict[str, Any], body)
        if attempt < max_attempts - 1:
            time.sleep(min(2.0**attempt, 4.0))
    assert last_err is not None
    raise last_err


def embed_texts(
    *,
    cfg: AIRuntimeConfig,
    texts: Sequence[str],
    batch_size: int = 32,
) -> list[list[float]]:
    if not texts:
        return []
    if not cfg.embedding_api_key:
        raise RetrievalProviderError(
            "EMBEDDING_UNCONFIGURED", "EMBEDDING_API_KEY / SILICONFLOW_API_KEY missing"
        )
    all_vectors: list[list[float]] = []
    safe_batch = max(1, batch_size)
    for start in range(0, len(texts), safe_batch):
        batch = [t.strip() or " " for t in texts[start : start + safe_batch]]
        body = _post_with_retry(
            url=f"{cfg.embedding_base_url}/embeddings",
            api_key=cfg.embedding_api_key,
            payload={"model": cfg.embedding_model, "input": batch},
            timeout_seconds=cfg.http_timeout_seconds,
        )
        raw_data_obj = body.get("data")
        if not isinstance(raw_data_obj, list):
            raise RetrievalProviderError(
                "EMBEDDING_COUNT_MISMATCH",
                "Embedding API response length mismatch",
            )
        raw_data = cast(list[Any], raw_data_obj)
        if len(raw_data) != len(batch):
            raise RetrievalProviderError(
                "EMBEDDING_COUNT_MISMATCH",
                "Embedding API response length mismatch",
            )
        ordered = sorted(
            (cast(dict[str, Any], item) for item in raw_data if isinstance(item, dict)),
            key=lambda d: int(d.get("index", 0)),
        )
        if len(ordered) != len(batch):
            raise RetrievalProviderError(
                "EMBEDDING_SCHEMA_INVALID", "Embedding entries missing object payload"
            )
        for item in ordered:
            vec_raw = item.get("embedding")
            if not isinstance(vec_raw, list):
                raise RetrievalProviderError(
                    "EMBEDDING_DIM_MISMATCH",
                    f"Expected embedding dim {cfg.embedding_dim}, got -1",
                )
            vec_list = cast(list[Any], vec_raw)
            if len(vec_list) != cfg.embedding_dim:
                raise RetrievalProviderError(
                    "EMBEDDING_DIM_MISMATCH",
                    f"Expected embedding dim {cfg.embedding_dim}, got {len(vec_list)}",
                )
            all_vectors.append([float(v) for v in vec_list])
    return all_vectors


def rerank_documents(
    *,
    cfg: AIRuntimeConfig,
    query: str,
    documents: Sequence[str],
    top_n: int | None = None,
) -> dict[int, float]:
    if not documents:
        return {}
    if not cfg.rerank_api_key:
        raise RetrievalProviderError(
            "RERANK_UNCONFIGURED", "RERANK_API_KEY / SILICONFLOW_API_KEY missing"
        )
    payload: dict[str, Any] = {
        "model": cfg.rerank_model,
        "query": query.strip() or " ",
        "documents": [d.strip() or " " for d in documents],
        "return_documents": False,
    }
    if top_n is not None and top_n > 0:
        payload["top_n"] = min(top_n, len(documents))

    body = _post_with_retry(
        url=f"{cfg.rerank_base_url}/rerank",
        api_key=cfg.rerank_api_key,
        payload=payload,
        timeout_seconds=cfg.http_timeout_seconds,
    )
    results = body.get("results")
    if not isinstance(results, list):
        raise RetrievalProviderError(
            "RERANK_SCHEMA_INVALID", "Rerank API missing results list"
        )
    scores: dict[int, float] = {}
    for entry in cast(list[Any], results):
        if not isinstance(entry, dict):
            continue
        ed = cast(dict[str, Any], entry)
        idx = ed.get("index")
        score = ed.get("relevance_score")
        if (
            isinstance(idx, int)
            and not isinstance(idx, bool)
            and 0 <= idx < len(documents)
            and isinstance(score, (int, float))
            and not isinstance(score, bool)
        ):
            scores[idx] = max(0.0, min(1.0, float(score)))
    return scores
