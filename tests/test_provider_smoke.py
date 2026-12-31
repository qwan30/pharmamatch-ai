from __future__ import annotations

from typing import Any

from scripts.provider_smoke import run_smoke
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.llm_client import LLMResponse, LLMUsage
from pharmamatch.providers.provider_registry import ProviderRegistry


def _env(**overrides: str) -> dict[str, str]:
    values = {
        "MODEL_MODE": "real",
        "CALIBRATED_AUTO_ENABLED": "false",
        "PM_AI_CAPABILITIES": "extract",
        "DEEPSEEK_API_KEY": "test-key",
        "DEEPSEEK_BASE_URL": "https://api.deepseek.com/v1",
    }
    values.update(overrides)
    return values


def test_smoke_requires_explicit_live_opt_in() -> None:
    result, code = run_smoke(allow_live=False, environ=_env())

    assert code == 0
    assert result["status"] == "NOT_RUN"
    assert result["fallback_reason"] == "LIVE_OPT_IN_REQUIRED"
    assert result["network_attempted"] is False


def test_smoke_reports_unconfigured_without_network() -> None:
    result, code = run_smoke(
        allow_live=True,
        environ=_env(DEEPSEEK_API_KEY=""),
    )

    assert code == 0
    assert result["status"] == "NOT_RUN"
    assert result["fallback_reason"] == "PROVIDER_UNCONFIGURED"
    assert result["error_category"] == "UNCONFIGURED"
    assert result["network_attempted"] is False
    assert "DEEPSEEK_API_KEY" in result["missing_requirements"]


def test_smoke_blocks_calibrated_mode_with_nonzero_exit() -> None:
    result, code = run_smoke(
        allow_live=True,
        environ=_env(CALIBRATED_AUTO_ENABLED="true", DEEPSEEK_API_KEY=""),
    )

    assert code == 1
    assert result["status"] == "NOT_RUN"
    assert result["fallback_reason"] == "PROVIDER_BLOCKED"
    assert result["error_category"] == "BLOCKED"
    assert result["network_attempted"] is False


def test_smoke_success_uses_one_bounded_call() -> None:
    cfg = AIRuntimeConfig(
        model_mode="real",
        calibrated_auto_enabled=False,
        capabilities=frozenset({"extract"}),
        deepseek_api_key="test-key",
        deepseek_base_url="https://example.invalid/v1",
        deepseek_model="deepseek-test",
        gemini_api_key="",
        gemini_model="gemini-test",
        ocr_bridge_url="",
        ocr_bridge_token="",
        embedding_api_key="",
        embedding_base_url="https://example.invalid/v1",
        embedding_model="embed-test",
        embedding_dim=1024,
        rerank_api_key="",
        rerank_base_url="https://example.invalid/v1",
        rerank_model="rerank-test",
        http_timeout_seconds=10.0,
    )
    calls: list[dict[str, Any]] = []

    def health() -> Any:
        return type("Health", (), {"status": "ready", "missing_requirements": ()})()

    def generate(**kwargs: Any) -> LLMResponse:
        calls.append(kwargs)
        return LLMResponse(
            content='{"ok":true}',
            tool_calls=(),
            usage=LLMUsage(
                provider="deepseek",
                model="deepseek-test",
                input_tokens=5,
                output_tokens=2,
                cache_tokens=0,
                latency_ms=3,
                estimated_cost_micro_usd=1,
            ),
        )

    registry = ProviderRegistry.from_runtime_config(
        cfg,
        handler_overrides={
            "deepseek.generate": {"health": health, "generate": generate}
        },
    )
    result, code = run_smoke(
        allow_live=True,
        registry=registry,
        environ=_env(),
        monotonic=iter([10.0, 10.012]).__next__,
    )

    assert code == 0
    assert result["status"] == "PASS"
    assert result["attempt_count"] == 1
    assert result["network_attempted"] is True
    assert result["latency_ms"] == 12.0
    assert len(calls) == 1
    assert calls[0]["max_tokens"] == 8
    assert calls[0]["max_attempts"] == 1
    assert "test-key" not in repr(result)


def test_smoke_failure_is_redacted_and_classified() -> None:
    cfg = AIRuntimeConfig(
        model_mode="real",
        calibrated_auto_enabled=False,
        capabilities=frozenset({"extract"}),
        deepseek_api_key="test-key",
        deepseek_base_url="https://example.invalid/v1",
        deepseek_model="deepseek-test",
        gemini_api_key="",
        gemini_model="gemini-test",
        ocr_bridge_url="",
        ocr_bridge_token="",
        embedding_api_key="",
        embedding_base_url="https://example.invalid/v1",
        embedding_model="embed-test",
        embedding_dim=1024,
        rerank_api_key="",
        rerank_base_url="https://example.invalid/v1",
        rerank_model="rerank-test",
        http_timeout_seconds=10.0,
    )

    def health() -> Any:
        return type("Health", (), {"status": "ready", "missing_requirements": ()})()

    def generate(**_: Any) -> Any:
        raise RuntimeError("provider secret test-key must not be emitted")

    registry = ProviderRegistry.from_runtime_config(
        cfg,
        handler_overrides={
            "deepseek.generate": {"health": health, "generate": generate}
        },
    )
    result, code = run_smoke(allow_live=True, registry=registry, environ=_env())

    assert code == 1
    assert result["status"] == "NOT_RUN"
    assert result["error_category"] == "RUNTIMEERROR"
    assert result["fallback_reason"] == "LIVE_PROVIDER_CALL_FAILED"
    assert "test-key" not in repr(result)


def test_smoke_rejects_malformed_json_contract() -> None:
    cfg = AIRuntimeConfig(
        model_mode="real",
        calibrated_auto_enabled=False,
        capabilities=frozenset({"extract"}),
        deepseek_api_key="test-key",
        deepseek_base_url="https://example.invalid/v1",
        deepseek_model="deepseek-test",
        gemini_api_key="",
        gemini_model="gemini-test",
        ocr_bridge_url="",
        ocr_bridge_token="",
        embedding_api_key="",
        embedding_base_url="https://example.invalid/v1",
        embedding_model="embed-test",
        embedding_dim=1024,
        rerank_api_key="",
        rerank_base_url="https://example.invalid/v1",
        rerank_model="rerank-test",
        http_timeout_seconds=10.0,
    )

    def health() -> Any:
        return type("Health", (), {"status": "ready", "missing_requirements": ()})()

    def generate(**_: Any) -> LLMResponse:
        return LLMResponse(
            content='{"ok":false}',
            tool_calls=(),
            usage=LLMUsage(
                provider="deepseek",
                model="deepseek-test",
                input_tokens=5,
                output_tokens=2,
                cache_tokens=0,
                latency_ms=3,
                estimated_cost_micro_usd=1,
            ),
        )

    registry = ProviderRegistry.from_runtime_config(
        cfg,
        handler_overrides={
            "deepseek.generate": {"health": health, "generate": generate}
        },
    )
    result, code = run_smoke(allow_live=True, registry=registry, environ=_env())

    assert code == 1
    assert result["status"] == "NOT_RUN"
    assert result["error_category"] == "MODEL_SCHEMA_INVALID"
    assert result["fallback_reason"] == "LIVE_PROVIDER_CALL_FAILED"
