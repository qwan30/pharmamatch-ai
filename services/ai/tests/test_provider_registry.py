from __future__ import annotations

from typing import Any

import pytest

from pharmamatch.providers import provider_registry, retrieval_client
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.provider_registry import (
    ALL_OPERATIONS,
    ProviderAdapter,
    ProviderMetadata,
    ProviderRegistry,
    ProviderRegistryError,
)


def runtime_config(monkeypatch: pytest.MonkeyPatch, *, mode: str) -> AIRuntimeConfig:
    monkeypatch.setenv("MODEL_MODE", mode)
    monkeypatch.setenv("CALIBRATED_AUTO_ENABLED", "false")
    monkeypatch.setenv("PM_AI_CAPABILITIES", "extract,match,copilot")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-only")
    monkeypatch.setenv("GEMINI_API_KEY", "gem-test-only")
    monkeypatch.setenv("OCR_BRIDGE_URL", "http://127.0.0.1:8899")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sf-test-only")
    return AIRuntimeConfig.from_env()


def test_stub_registry_is_deterministic_and_does_not_expose_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = runtime_config(monkeypatch, mode="stub")
    registry = ProviderRegistry.from_runtime_config(cfg)

    adapter = registry.get("stub")
    assert adapter.metadata.transport == "stub"
    assert adapter.metadata.capabilities == ALL_OPERATIONS
    assert registry.invoke("stub", "health").status == "ready"
    assert "sk-test-only" not in repr(registry.metadata())
    generated = registry.invoke("stub", "generate", messages=[])
    repeated = registry.invoke("stub", "generate", messages=[])
    assert generated.content == repeated.content
    assert generated.usage.provider == "stub"
    vectors = registry.invoke("stub", "embed", texts=["Paracetamol 500mg"])
    assert len(vectors) == 1
    assert len(vectors[0]) == cfg.embedding_dim
    assert vectors == registry.invoke("stub", "embed", texts=["Paracetamol 500mg"])
    scores = registry.invoke(
        "stub",
        "rerank",
        query="Paracetamol",
        documents=["Amoxicillin", "Paracetamol 500mg"],
    )
    assert set(scores) == {0, 1}
    assert scores == registry.invoke(
        "stub",
        "rerank",
        query="Paracetamol",
        documents=["Amoxicillin", "Paracetamol 500mg"],
    )


def test_real_registry_exposes_typed_operations_and_health(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = runtime_config(monkeypatch, mode="real")
    registry = ProviderRegistry.from_runtime_config(cfg)

    assert {adapter.key for adapter in registry.providers_for("generate")} == {
        "deepseek.generate",
        "gemini.generate",
    }
    assert [adapter.key for adapter in registry.providers_for("embed")] == [
        "siliconflow.embed"
    ]
    assert [adapter.key for adapter in registry.providers_for("rerank")] == [
        "siliconflow.rerank"
    ]
    assert registry.invoke("deepseek.generate", "health").status == "ready"
    assert registry.invoke("siliconflow.embed", "health").status == "ready"
    assert all("sk-test-only" not in repr(metadata) for metadata in registry.metadata())


def test_gemini_health_reports_missing_fallback_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = runtime_config(monkeypatch, mode="real")
    monkeypatch.delenv("GEMINI_API_KEY")
    cfg = AIRuntimeConfig.from_env()
    health = ProviderRegistry.from_runtime_config(cfg).invoke(
        "gemini.generate", "health"
    )

    assert health.status == "unconfigured"
    assert health.missing_requirements == ("GEMINI_API_KEY",)


def test_gemini_health_does_not_require_deepseek(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = runtime_config(monkeypatch, mode="real")
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    cfg = AIRuntimeConfig.from_env()

    health = ProviderRegistry.from_runtime_config(cfg).invoke(
        "gemini.generate", "health"
    )

    assert health.status == "ready"
    assert health.missing_requirements == ()


def test_deepseek_health_does_not_require_ocr_bridge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime_config(monkeypatch, mode="real")
    monkeypatch.delenv("OCR_BRIDGE_URL")
    cfg = AIRuntimeConfig.from_env()

    health = ProviderRegistry.from_runtime_config(cfg).invoke(
        "deepseek.generate", "health"
    )

    assert health.status == "ready"
    assert health.missing_requirements == ()


def test_embedding_and_rerank_health_are_operation_specific(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime_config(monkeypatch, mode="real")
    monkeypatch.delenv("SILICONFLOW_API_KEY")
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    monkeypatch.setenv("RERANK_API_KEY", "rerank-test-only")
    cfg = AIRuntimeConfig.from_env()
    registry = ProviderRegistry.from_runtime_config(cfg)

    embedding = registry.invoke("siliconflow.embed", "health")
    rerank = registry.invoke("siliconflow.rerank", "health")

    assert embedding.status == "unconfigured"
    assert embedding.missing_requirements == ("EMBEDDING_API_KEY",)
    assert rerank.status == "ready"
    assert rerank.missing_requirements == ()


def test_real_retrieval_calls_route_through_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = runtime_config(monkeypatch, mode="real")

    def fake_embed(**_: Any) -> list[list[float]]:
        return [[0.25] * cfg.embedding_dim]

    def fake_rerank(**_: Any) -> dict[int, float]:
        return {0: 0.75}

    monkeypatch.setattr(
        provider_registry,
        "embed_texts_direct",
        fake_embed,
    )
    monkeypatch.setattr(
        provider_registry,
        "rerank_documents_direct",
        fake_rerank,
    )

    assert retrieval_client.embed_texts(cfg=cfg, texts=["Paracetamol"]) == [
        [0.25] * cfg.embedding_dim
    ]
    assert retrieval_client.rerank_documents(
        cfg=cfg, query="Paracetamol", documents=["Paracetamol 500mg"]
    ) == {0: 0.75}


def test_registry_rejects_duplicate_and_unknown_capabilities() -> None:
    metadata = ProviderMetadata(
        provider="test",
        model="test-v1",
        capabilities=frozenset({"health"}),
        context_limit=1,
        pricing_metadata={},
        timeout_seconds=1.0,
        rate_limit_per_minute=1,
        data_retention_policy="local",
        transport="stub",
    )
    adapter = ProviderAdapter(key="test", metadata=metadata, handlers={})
    registry = ProviderRegistry([adapter])
    with pytest.raises(ProviderRegistryError, match="already registered"):
        registry.register(adapter)
    with pytest.raises(ProviderRegistryError, match="unknown provider"):
        registry.get("missing")
    with pytest.raises(ProviderRegistryError, match="does not support"):
        registry.require("test", "generate")

    with pytest.raises(ProviderRegistryError, match="unknown provider capabilities"):
        ProviderMetadata(
            provider="test",
            model="test-v1",
            capabilities=frozenset({"unknown"}),  # type: ignore[arg-type]
            context_limit=1,
            pricing_metadata={},
            timeout_seconds=1.0,
            rate_limit_per_minute=1,
            data_retention_policy="local",
            transport="stub",
        )
