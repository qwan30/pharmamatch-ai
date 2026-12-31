from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import httpx

from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.provider_resilience import (
    CircuitOpenError,
    ConcurrencyLimitError,
    get_provider_resilience,
    parse_retry_after,
)


class LLMCallError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.status_code = status_code
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True, slots=True)
class LLMUsage:
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cache_tokens: int
    latency_ms: int
    estimated_cost_micro_usd: int


@dataclass(frozen=True, slots=True)
class LLMToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    tool_calls: tuple[LLMToolCall, ...]
    usage: LLMUsage


def estimate_micro_usd(
    *,
    provider: str,
    input_tokens: int,
    output_tokens: int,
    cache_tokens: int = 0,
) -> int:
    # Conservative public list estimates in micro-USD per 1M tokens.
    if provider == "deepseek":
        uncached = max(0, input_tokens - cache_tokens)
        usd = (uncached * 0.27 + cache_tokens * 0.07 + output_tokens * 1.10) / 1_000_000
        return max(1, round(usd * 1_000_000)) if (input_tokens + output_tokens) else 0
    if provider == "gemini":
        usd = (input_tokens * 0.15 + output_tokens * 0.60) / 1_000_000
        return max(1, round(usd * 1_000_000)) if (input_tokens + output_tokens) else 0
    return (input_tokens + output_tokens) * 2


def _as_int(value: object) -> int:
    return (
        int(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else 0
    )


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _post_json(
    *,
    url: str,
    api_key: str,
    payload: dict[str, Any],
    timeout: float,
    query_key: str | None = None,
) -> httpx.Response:
    headers = {"Content-Type": "application/json"}
    if query_key is None:
        headers["Authorization"] = f"Bearer {api_key}"
        params = None
    else:
        params = {query_key: api_key}
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        return client.post(url, headers=headers, params=params, json=payload)


def _request_with_resilience(
    *,
    provider: str,
    request: Callable[[], httpx.Response],
    max_attempts: int | None = None,
) -> httpx.Response:
    def operation() -> httpx.Response:
        try:
            response = request()
        except httpx.TimeoutException as exc:
            raise LLMCallError(
                "NETWORK_TIMEOUT",
                f"{provider} request timed out: {type(exc).__name__}",
                retryable=True,
            ) from None
        except httpx.HTTPError as exc:
            raise LLMCallError(
                "PROVIDER_TRANSPORT_ERROR",
                f"{provider} transport failure: {type(exc).__name__}",
                retryable=True,
            ) from None

        retry_after = parse_retry_after(response.headers.get("Retry-After"))
        if response.status_code == 429:
            raise LLMCallError(
                "PROVIDER_429",
                f"{provider} rate limit (429)",
                retryable=True,
                status_code=429,
                retry_after_seconds=retry_after,
            )
        if 500 <= response.status_code < 600:
            raise LLMCallError(
                f"PROVIDER_{response.status_code}",
                f"{provider} server error ({response.status_code})",
                retryable=True,
                status_code=response.status_code,
                retry_after_seconds=retry_after,
            )
        if not response.is_success:
            raise LLMCallError(
                f"PROVIDER_{response.status_code}",
                f"{provider} rejected request ({response.status_code})",
                retryable=False,
                status_code=response.status_code,
            )
        return response

    try:
        return get_provider_resilience(provider).execute(
            operation, max_attempts=max_attempts
        )
    except CircuitOpenError as exc:
        raise LLMCallError(exc.code, exc.message, retryable=True) from None
    except ConcurrencyLimitError as exc:
        raise LLMCallError(exc.code, exc.message, retryable=True) from None


def call_deepseek_chat(
    *,
    cfg: AIRuntimeConfig,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    json_mode: bool = False,
    max_tokens: int = 1800,
    timeout_seconds: float | None = None,
    max_attempts: int | None = None,
) -> LLMResponse:
    if not cfg.deepseek_api_key:
        raise LLMCallError("PROVIDER_UNCONFIGURED", "DEEPSEEK_API_KEY is missing")

    payload: dict[str, Any] = {
        "model": cfg.deepseek_model,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    if json_mode and not tools:
        payload["response_format"] = {"type": "json_object"}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    timeout = timeout_seconds or cfg.http_timeout_seconds
    started = time.perf_counter()
    resp = _request_with_resilience(
        provider="deepseek",
        request=lambda: _post_json(
            url=f"{cfg.deepseek_base_url}/chat/completions",
            api_key=cfg.deepseek_api_key,
            payload=payload,
            timeout=timeout,
        ),
        max_attempts=max_attempts,
    )
    latency_ms = max(1, round((time.perf_counter() - started) * 1000))

    try:
        body = cast(dict[str, Any], resp.json())
    except ValueError:
        raise LLMCallError(
            "MODEL_SCHEMA_INVALID", "DeepSeek returned non-JSON response"
        ) from None

    usage_raw = body.get("usage")
    usage_dict = cast(dict[str, Any], usage_raw) if isinstance(usage_raw, dict) else {}
    in_tok = _as_int(usage_dict.get("prompt_tokens"))
    out_tok = _as_int(usage_dict.get("completion_tokens"))
    cache_tok = _as_int(usage_dict.get("prompt_cache_hit_tokens"))
    usage = LLMUsage(
        provider="deepseek",
        model=str(body.get("model") or cfg.deepseek_model),
        input_tokens=in_tok,
        output_tokens=out_tok,
        cache_tokens=cache_tok,
        latency_ms=latency_ms,
        estimated_cost_micro_usd=estimate_micro_usd(
            provider="deepseek",
            input_tokens=in_tok,
            output_tokens=out_tok,
            cache_tokens=cache_tok,
        ),
    )

    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMCallError(
            "MODEL_SCHEMA_INVALID",
            "DeepSeek returned empty choices",
            input_tokens=in_tok,
            output_tokens=out_tok,
        )
    msg = cast(dict[str, Any], choices[0]).get("message")
    if not isinstance(msg, dict):
        raise LLMCallError(
            "MODEL_SCHEMA_INVALID",
            "DeepSeek choice missing message",
            input_tokens=in_tok,
            output_tokens=out_tok,
        )
    msg_dict = cast(dict[str, Any], msg)
    content_raw = msg_dict.get("content")
    content = _strip_json_fences(content_raw) if isinstance(content_raw, str) else ""

    parsed_calls: list[LLMToolCall] = []
    raw_calls = msg_dict.get("tool_calls")
    if isinstance(raw_calls, list):
        for idx, item in enumerate(cast(list[Any], raw_calls)):
            if not isinstance(item, dict):
                continue
            item_d = cast(dict[str, Any], item)
            fn_raw = item_d.get("function")
            if not isinstance(fn_raw, dict):
                continue
            fn_d = cast(dict[str, Any], fn_raw)
            name = str(fn_d.get("name") or "").strip()
            args_raw = fn_d.get("arguments")
            if isinstance(args_raw, dict):
                args_dict = cast(dict[str, Any], args_raw)
            elif isinstance(args_raw, str):
                try:
                    loaded = json.loads(args_raw or "{}")
                except ValueError:
                    raise LLMCallError(
                        "MODEL_SCHEMA_INVALID",
                        f"Invalid tool arguments JSON for {name}",
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                    ) from None
                if not isinstance(loaded, dict):
                    raise LLMCallError(
                        "MODEL_SCHEMA_INVALID",
                        f"Tool arguments must be JSON object for {name}",
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                    )
                args_dict = cast(dict[str, Any], loaded)
            else:
                args_dict = {}
            parsed_calls.append(
                LLMToolCall(
                    call_id=str(item_d.get("id") or f"call-{idx}"),
                    name=name,
                    arguments=args_dict,
                )
            )
    return LLMResponse(content=content, tool_calls=tuple(parsed_calls), usage=usage)


def call_gemini_generate_json(
    *,
    cfg: AIRuntimeConfig,
    system_prompt: str,
    user_prompt: str,
    image_bytes: bytes | None = None,
    image_mime: str = "image/png",
    max_output_tokens: int = 1800,
    timeout_seconds: float | None = None,
) -> LLMResponse:
    if not cfg.gemini_api_key:
        raise LLMCallError("PROVIDER_UNCONFIGURED", "GEMINI_API_KEY is missing")

    parts: list[dict[str, Any]] = [{"text": user_prompt}]
    if image_bytes is not None:
        parts.append(
            {
                "inlineData": {
                    "mimeType": image_mime,
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            }
        )
    payload: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": max_output_tokens,
            "responseMimeType": "application/json",
        },
    }
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{cfg.gemini_model}:generateContent"
    )
    timeout = timeout_seconds or cfg.http_timeout_seconds
    started = time.perf_counter()
    resp = _request_with_resilience(
        provider="gemini",
        request=lambda: _post_json(
            url=url,
            api_key=cfg.gemini_api_key,
            payload=payload,
            timeout=timeout,
            query_key="key",
        ),
    )
    latency_ms = max(1, round((time.perf_counter() - started) * 1000))

    try:
        body = cast(dict[str, Any], resp.json())
    except ValueError:
        raise LLMCallError(
            "MODEL_SCHEMA_INVALID", "Gemini returned non-JSON body"
        ) from None

    meta_raw = body.get("usageMetadata")
    meta = cast(dict[str, Any], meta_raw) if isinstance(meta_raw, dict) else {}
    in_tok = _as_int(meta.get("promptTokenCount"))
    out_tok = _as_int(meta.get("candidatesTokenCount"))
    usage = LLMUsage(
        provider="gemini",
        model=cfg.gemini_model,
        input_tokens=in_tok,
        output_tokens=out_tok,
        cache_tokens=0,
        latency_ms=latency_ms,
        estimated_cost_micro_usd=estimate_micro_usd(
            provider="gemini", input_tokens=in_tok, output_tokens=out_tok
        ),
    )

    candidates = body.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise LLMCallError(
            "MODEL_SCHEMA_INVALID",
            "Gemini returned no candidates",
            input_tokens=in_tok,
            output_tokens=out_tok,
        )
    content_obj = cast(dict[str, Any], candidates[0]).get("content")
    parts_out = (
        cast(dict[str, Any], content_obj).get("parts")
        if isinstance(content_obj, dict)
        else None
    )
    texts: list[str] = []
    if isinstance(parts_out, list):
        for p in cast(list[Any], parts_out):
            if isinstance(p, dict):
                pd = cast(dict[str, Any], p)
                if isinstance(pd.get("text"), str):
                    texts.append(cast(str, pd["text"]))
    joined = _strip_json_fences("\n".join(texts))
    if not joined:
        raise LLMCallError(
            "MODEL_SCHEMA_INVALID",
            "Gemini returned empty text content",
            input_tokens=in_tok,
            output_tokens=out_tok,
        )
    return LLMResponse(content=joined, tool_calls=(), usage=usage)
