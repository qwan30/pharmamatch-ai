"""Typed provider metadata and operation routing for the AI plane."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal, cast

from pharmamatch.contracts.document_ir import DEFAULT_STUB_MODEL_VERSION
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.llm_client import (
    LLMResponse,
    LLMUsage,
    call_deepseek_chat,
    call_gemini_generate_json,
)
from pharmamatch.providers.retrieval_client import (
    embed_texts_direct,
    rerank_documents_direct,
)

ProviderOperation = Literal["generate", "embed", "rerank", "health"]
ProviderTransport = Literal["direct", "stub"]
ProviderScalar = str | int | float
ALL_OPERATIONS: frozenset[ProviderOperation] = frozenset(
    {"generate", "embed", "rerank", "health"}
)


class ProviderRegistryError(ValueError):
    """Raised when provider metadata or operation selection is invalid."""


@dataclass(frozen=True, slots=True)
class ProviderHealth:
    key: str
    status: Literal["ready", "unconfigured", "blocked"]
    missing_requirements: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProviderMetadata:
    provider: str
    model: str
    capabilities: frozenset[ProviderOperation]
    context_limit: int
    pricing_metadata: Mapping[str, ProviderScalar]
    timeout_seconds: float
    rate_limit_per_minute: int | None
    data_retention_policy: str
    transport: ProviderTransport
    secret_env_var: str | None = None

    def __post_init__(self) -> None:
        if not self.provider.strip() or not self.model.strip():
            raise ProviderRegistryError("provider and model are required")
        unknown = set(self.capabilities) - ALL_OPERATIONS
        if unknown:
            raise ProviderRegistryError(
                f"unknown provider capabilities: {','.join(sorted(unknown))}"
            )
        if self.context_limit <= 0:
            raise ProviderRegistryError("context_limit must be positive")
        if self.timeout_seconds <= 0:
            raise ProviderRegistryError("timeout_seconds must be positive")
        if self.rate_limit_per_minute is not None and self.rate_limit_per_minute <= 0:
            raise ProviderRegistryError("rate_limit_per_minute must be positive")
        if not self.data_retention_policy.strip():
            raise ProviderRegistryError("data_retention_policy is required")
        object.__setattr__(
            self, "pricing_metadata", MappingProxyType(dict(self.pricing_metadata))
        )


OperationHandler = Callable[..., Any]
ProviderHandlerOverrides = Mapping[str, Mapping[ProviderOperation, OperationHandler]]


@dataclass(frozen=True, slots=True)
class ProviderAdapter:
    key: str
    metadata: ProviderMetadata
    handlers: Mapping[ProviderOperation, OperationHandler]

    def __post_init__(self) -> None:
        if not self.key.strip():
            raise ProviderRegistryError("provider adapter key is required")
        unknown = set(self.handlers) - set(self.metadata.capabilities)
        if unknown:
            raise ProviderRegistryError(
                f"handlers exceed declared capabilities: {','.join(sorted(unknown))}"
            )
        object.__setattr__(self, "handlers", MappingProxyType(dict(self.handlers)))

    def supports(self, operation: ProviderOperation) -> bool:
        return operation in self.metadata.capabilities

    def invoke(self, operation: ProviderOperation, **kwargs: Any) -> Any:
        if not self.supports(operation):
            raise ProviderRegistryError(
                f"provider {self.key!r} does not support {operation!r}"
            )
        handler = self.handlers.get(operation)
        if handler is None:
            raise ProviderRegistryError(
                f"provider {self.key!r} has no handler for {operation!r}"
            )
        return handler(**kwargs)


class ProviderRegistry:
    """In-memory registry that keeps provider selection typed and auditable."""

    def __init__(self, adapters: Iterable[ProviderAdapter] = ()) -> None:
        self._adapters: dict[str, ProviderAdapter] = {}
        for adapter in adapters:
            self.register(adapter)

    def register(self, adapter: ProviderAdapter) -> None:
        if adapter.key in self._adapters:
            raise ProviderRegistryError(
                f"provider adapter already registered: {adapter.key}"
            )
        self._adapters[adapter.key] = adapter

    def get(self, key: str) -> ProviderAdapter:
        try:
            return self._adapters[key]
        except KeyError:
            raise ProviderRegistryError(f"unknown provider adapter: {key}") from None

    def require(self, key: str, operation: ProviderOperation) -> ProviderAdapter:
        adapter = self.get(key)
        if not adapter.supports(operation):
            raise ProviderRegistryError(
                f"provider {key!r} does not support {operation!r}"
            )
        return adapter

    def invoke(self, key: str, operation: ProviderOperation, **kwargs: Any) -> Any:
        return self.require(key, operation).invoke(operation, **kwargs)

    def providers_for(
        self, operation: ProviderOperation
    ) -> tuple[ProviderAdapter, ...]:
        if operation not in ALL_OPERATIONS:
            raise ProviderRegistryError(f"unknown provider operation: {operation}")
        return tuple(
            adapter
            for key, adapter in sorted(self._adapters.items())
            if key and adapter.supports(operation)
        )

    def metadata(self) -> tuple[ProviderMetadata, ...]:
        return tuple(adapter.metadata for _, adapter in sorted(self._adapters.items()))

    @classmethod
    def from_runtime_config(
        cls,
        cfg: AIRuntimeConfig,
        *,
        handler_overrides: ProviderHandlerOverrides | None = None,
    ) -> ProviderRegistry:
        if not cfg.is_real:
            adapters = [_stub_adapter(cfg)]
        else:
            adapters = [
                _deepseek_adapter(cfg),
                _gemini_adapter(cfg),
                _siliconflow_embedding_adapter(cfg),
                _siliconflow_rerank_adapter(cfg),
            ]
        if handler_overrides:
            overridden: list[ProviderAdapter] = []
            for adapter in adapters:
                overrides = handler_overrides.get(adapter.key)
                if not overrides:
                    overridden.append(adapter)
                    continue
                unknown = set(overrides) - set(adapter.metadata.capabilities)
                if unknown:
                    raise ProviderRegistryError(
                        f"handlers exceed declared capabilities: {','.join(sorted(unknown))}"
                    )
                handlers = dict(adapter.handlers)
                handlers.update(overrides)
                overridden.append(
                    ProviderAdapter(
                        key=adapter.key,
                        metadata=adapter.metadata,
                        handlers=handlers,
                    )
                )
            adapters = overridden
        return cls(adapters)


def _health_handler(
    cfg: AIRuntimeConfig,
    key: str,
    stage: str,
    *,
    secret_name: str | None = None,
    secret_value: str | None = None,
) -> ProviderHealth:
    missing_values = cfg.missing_requirements(stage)
    if secret_name and not secret_value:
        missing_values.append(secret_name)
    missing = tuple(dict.fromkeys(missing_values))
    status: Literal["ready", "unconfigured", "blocked"]
    if "CALIBRATED_AUTO_DISABLED_REQUIRED" in missing:
        status = "blocked"
    else:
        status = "ready" if not missing else "unconfigured"
    return ProviderHealth(key=key, status=status, missing_requirements=missing)


def _stub_generate(**kwargs: Any) -> LLMResponse:
    raw_messages = kwargs.get("messages", [])
    if not isinstance(raw_messages, list):
        raise ProviderRegistryError("generate requires a list of messages")
    serialized = json.dumps(
        raw_messages, ensure_ascii=False, sort_keys=True, default=str
    )
    content = json.dumps(
        {
            "documentType": "UNKNOWN",
            "supplierName": None,
            "referenceNo": None,
            "issueDate": None,
            "validUntil": None,
            "rows": [],
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    return LLMResponse(
        content=content,
        tool_calls=(),
        usage=LLMUsage(
            provider="stub",
            model=DEFAULT_STUB_MODEL_VERSION,
            input_tokens=max(1, len(serialized.encode("utf-8")) // 4),
            output_tokens=max(1, len(content.encode("utf-8")) // 4),
            cache_tokens=0,
            latency_ms=0,
            estimated_cost_micro_usd=0,
        ),
    )


def _text_sequence(value: object, operation: str) -> tuple[str, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ProviderRegistryError(f"{operation} requires a sequence of text strings")
    items = cast(Sequence[object], value)
    if not all(isinstance(item, str) for item in items):
        raise ProviderRegistryError(f"{operation} requires a sequence of text strings")
    return tuple(cast(str, item) for item in items)


def _stub_embed_handler(cfg: AIRuntimeConfig) -> OperationHandler:
    def embed(**kwargs: Any) -> list[list[float]]:
        texts = _text_sequence(kwargs.get("texts"), "embed")
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vectors.append(
                [
                    (digest[index % len(digest)] / 255.0) * 2.0 - 1.0
                    for index in range(cfg.embedding_dim)
                ]
            )
        return vectors

    return embed


def _stub_rerank(**kwargs: Any) -> dict[int, float]:
    query = kwargs.get("query")
    if not isinstance(query, str):
        raise ProviderRegistryError("rerank requires a query string")
    documents = _text_sequence(kwargs.get("documents"), "rerank")
    scored = {
        index: int.from_bytes(
            hashlib.sha256(f"{query}\0{document}".encode()).digest()[:8],
            "big",
        )
        / 2**64
        for index, document in enumerate(documents)
    }
    raw_top_n = kwargs.get("top_n")
    top_n = raw_top_n if isinstance(raw_top_n, int) and raw_top_n > 0 else len(scored)
    return dict(sorted(scored.items(), key=lambda item: item[1], reverse=True)[:top_n])


def _stub_adapter(cfg: AIRuntimeConfig) -> ProviderAdapter:
    key = "stub"
    metadata = ProviderMetadata(
        provider="stub",
        model=DEFAULT_STUB_MODEL_VERSION,
        capabilities=frozenset(ALL_OPERATIONS),
        context_limit=8192,
        pricing_metadata={
            "currency": "USD",
            "input_micro_usd_per_1m": 0,
            "output_micro_usd_per_1m": 0,
        },
        timeout_seconds=cfg.http_timeout_seconds,
        rate_limit_per_minute=None,
        data_retention_policy="local synthetic only",
        transport="stub",
    )
    return ProviderAdapter(
        key=key,
        metadata=metadata,
        handlers={
            "generate": _stub_generate,
            "embed": _stub_embed_handler(cfg),
            "rerank": _stub_rerank,
            "health": lambda: _health_handler(cfg, key, "deepseek"),
        },
    )


def _deepseek_adapter(cfg: AIRuntimeConfig) -> ProviderAdapter:
    key = "deepseek.generate"

    def generate(**kwargs: Any) -> LLMResponse:
        return call_deepseek_chat(
            cfg=cfg,
            messages=kwargs["messages"],
            tools=kwargs.get("tools"),
            json_mode=bool(kwargs.get("json_mode", False)),
            max_tokens=int(kwargs.get("max_tokens", 1800)),
            timeout_seconds=kwargs.get("timeout_seconds"),
            max_attempts=kwargs.get("max_attempts"),
        )

    metadata = ProviderMetadata(
        provider="deepseek",
        model=cfg.deepseek_model,
        capabilities=frozenset({"generate", "health"}),
        context_limit=65536,
        pricing_metadata={
            "currency": "USD",
            "pricing_source": "provider documentation",
        },
        timeout_seconds=cfg.http_timeout_seconds,
        rate_limit_per_minute=None,
        data_retention_policy="provider terms require verification before live use",
        transport="direct",
        secret_env_var="DEEPSEEK_API_KEY",
    )
    return ProviderAdapter(
        key=key,
        metadata=metadata,
        handlers={
            "generate": generate,
            "health": lambda: _health_handler(cfg, key, "deepseek"),
        },
    )


def _gemini_adapter(cfg: AIRuntimeConfig) -> ProviderAdapter:
    key = "gemini.generate"

    def generate(**kwargs: Any) -> LLMResponse:
        return call_gemini_generate_json(
            cfg=cfg,
            system_prompt=kwargs["system_prompt"],
            user_prompt=kwargs["user_prompt"],
            image_bytes=kwargs.get("image_bytes"),
            image_mime=str(kwargs.get("image_mime", "image/png")),
            max_output_tokens=int(kwargs.get("max_output_tokens", 1800)),
            timeout_seconds=kwargs.get("timeout_seconds"),
        )

    metadata = ProviderMetadata(
        provider="gemini",
        model=cfg.gemini_model,
        capabilities=frozenset({"generate", "health"}),
        context_limit=1048576,
        pricing_metadata={
            "currency": "USD",
            "pricing_source": "provider documentation",
        },
        timeout_seconds=cfg.http_timeout_seconds,
        rate_limit_per_minute=None,
        data_retention_policy="provider terms require verification before live use",
        transport="direct",
        secret_env_var="GEMINI_API_KEY",
    )
    return ProviderAdapter(
        key=key,
        metadata=metadata,
        handlers={
            "generate": generate,
            "health": lambda: _health_handler(
                cfg,
                key,
                "gemini",
                secret_name="GEMINI_API_KEY",
                secret_value=cfg.gemini_api_key,
            ),
        },
    )


def _siliconflow_embedding_adapter(cfg: AIRuntimeConfig) -> ProviderAdapter:
    key = "siliconflow.embed"

    def embed(**kwargs: Any) -> list[list[float]]:
        raw_texts = kwargs.get("texts")
        if not isinstance(raw_texts, Sequence) or isinstance(raw_texts, (str, bytes)):
            raise ProviderRegistryError("embed requires a sequence of text strings")
        raw_items = cast(Sequence[object], raw_texts)
        if not all(isinstance(item, str) for item in raw_items):
            raise ProviderRegistryError("embed requires a sequence of text strings")
        raw_batch_size = kwargs.get("batch_size", 32)
        batch_size = raw_batch_size if isinstance(raw_batch_size, int) else 32
        return embed_texts_direct(
            cfg=cfg,
            texts=tuple(cast(str, item) for item in raw_items),
            batch_size=batch_size,
        )

    metadata = ProviderMetadata(
        provider="siliconflow",
        model=cfg.embedding_model,
        capabilities=frozenset({"embed", "health"}),
        context_limit=8192,
        pricing_metadata={
            "currency": "USD",
            "pricing_source": "provider documentation",
        },
        timeout_seconds=cfg.http_timeout_seconds,
        rate_limit_per_minute=None,
        data_retention_policy="provider terms require verification before live use",
        transport="direct",
        secret_env_var="EMBEDDING_API_KEY",
    )
    return ProviderAdapter(
        key=key,
        metadata=metadata,
        handlers={
            "embed": embed,
            "health": lambda: _health_handler(cfg, key, "embedding"),
        },
    )


def _siliconflow_rerank_adapter(cfg: AIRuntimeConfig) -> ProviderAdapter:
    key = "siliconflow.rerank"

    def rerank(**kwargs: Any) -> dict[int, float]:
        query = kwargs.get("query")
        raw_documents = kwargs.get("documents")
        if not isinstance(query, str) or (
            not isinstance(raw_documents, Sequence)
            or isinstance(raw_documents, (str, bytes))
        ):
            raise ProviderRegistryError(
                "rerank requires a query and a sequence of document strings"
            )
        raw_items = cast(Sequence[object], raw_documents)
        if not all(isinstance(item, str) for item in raw_items):
            raise ProviderRegistryError(
                "rerank requires a query and a sequence of document strings"
            )
        raw_top_n = kwargs.get("top_n")
        top_n = raw_top_n if isinstance(raw_top_n, int) else None
        return rerank_documents_direct(
            cfg=cfg,
            query=query,
            documents=tuple(cast(str, item) for item in raw_items),
            top_n=top_n,
        )

    metadata = ProviderMetadata(
        provider="siliconflow",
        model=cfg.rerank_model,
        capabilities=frozenset({"rerank", "health"}),
        context_limit=8192,
        pricing_metadata={
            "currency": "USD",
            "pricing_source": "provider documentation",
        },
        timeout_seconds=cfg.http_timeout_seconds,
        rate_limit_per_minute=None,
        data_retention_policy="provider terms require verification before live use",
        transport="direct",
        secret_env_var="RERANK_API_KEY",
    )
    return ProviderAdapter(
        key=key,
        metadata=metadata,
        handlers={
            "rerank": rerank,
            "health": lambda: _health_handler(cfg, key, "rerank"),
        },
    )
