import os
import threading
from unittest.mock import patch

import httpx
import pytest

from pharmamatch.observability import observe, provider

PARENT = "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01"


def test_metadata_only_and_correlated_even_on_failure(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OTEL_RESOURCE_ATTRIBUTES", "private=secret")
    monkeypatch.setenv(
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "http://127.0.0.1:4318/v1/traces"
    )
    monkeypatch.setenv("PM_LANGFUSE_ORIGIN", "https://example.test")
    monkeypatch.setenv("PM_LANGFUSE_BASIC", "test-credential")
    calls: list[httpx.Request] = []
    thread = threading.current_thread()
    sent = threading.Event()

    def record(
        client: httpx.Client, request: httpx.Request, *, stream: bool
    ) -> httpx.Response:
        assert thread is not threading.current_thread()
        calls.append(request)
        if len(calls) == 2:
            sent.set()
        raise httpx.ConnectError("collector offline")

    child = ""
    with patch.object(httpx.Client, "send", record):
        with (
            pytest.raises(ValueError, match="secret"),
            observe("copilot", PARENT) as child,
        ):
            assert child.startswith(PARENT[:36]) and child != PARENT
            with observe("tool", child):
                raise ValueError("secret")
        tracer = provider(os.getpid(), "ai-api")
        assert tracer and sent.wait(timeout=5)
        tracer.shutdown()
        provider.cache_clear()
    assert len(calls) == 2
    for req in calls:
        assert b"secret" not in req.content and b"test-credential" not in req.content
        assert b"copilot" in req.content and b"tool" in req.content
        assert bytes.fromhex(PARENT[3:35]) in req.content
        assert bytes.fromhex(child[36:52]) in req.content
        if req.url.host == "example.test":
            assert req.url.path == "/api/public/otel/v1/traces"
            assert req.headers["Authorization"] == "Basic test-credential"
        else:
            assert "Authorization" not in req.headers


@pytest.mark.parametrize(
    "origin",
    [
        "http://example.test",
        "https://user@example.test",
        "https://example.test/?token=secret",
        "",
    ],
)
def test_no_insecure_destination(origin: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", raising=False)
    monkeypatch.setenv("PM_LANGFUSE_ORIGIN", origin)
    monkeypatch.setenv("PM_LANGFUSE_BASIC", "test-credential")
    provider.cache_clear()
    assert provider(os.getpid(), "ai-api") is None
    with observe("tool", PARENT) as parent:
        assert parent == PARENT
    provider.cache_clear()


def test_sdk_failures_preserve_outcome():
    with patch("pharmamatch.observability.provider") as factory:
        tracer = factory.return_value.get_tracer.return_value
        span = tracer.start_span.return_value
        span.get_span_context.return_value.trace_id = 1
        span.get_span_context.return_value.span_id = 2
        span.end.side_effect = RuntimeError("end failed")
        with observe("match", PARENT):
            pass
        span.end.assert_called_once()
        span.set_status.side_effect = RuntimeError("status failed")
        with (
            pytest.raises(ValueError, match="business failure"),
            observe("match", PARENT),
        ):
            raise ValueError("business failure")
        factory.side_effect = RuntimeError("init failed")
        with observe("match", PARENT) as child:
            assert child == PARENT


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://example.test/v1/traces",
        "https://user@example.test/v1/traces",
        "https://example.test/v1/traces?token=secret",
        "https://example.test/wrong",
        "http://otel-collector:4319/v1/traces",
    ],
)
def test_no_unsafe_collector(endpoint: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", endpoint)
    monkeypatch.delenv("PM_LANGFUSE_ORIGIN", raising=False)
    provider.cache_clear()
    assert provider(os.getpid(), "worker-match") is None
    provider.cache_clear()
