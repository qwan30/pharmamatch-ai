"""Bounded, metadata-only OTLP spans. Never attach a request, tool result or exception."""

from __future__ import annotations

import logging
import os
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from functools import lru_cache
from threading import Lock
from typing import Literal

import httpx
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, SpanLimits, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import Span, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

Operation = Literal["copilot", "tool", "extract", "retrieve", "match", "decision"]
_SERVICES = {
    "copilot": "ai-api",
    "tool": "ai-api",
    "extract": "worker-extract",
    "retrieve": "worker-match",
    "match": "worker-match",
    "decision": "worker-match",
}
_init = Lock()
_log = logging.getLogger(__name__)


class _MetadataExporter(SpanExporter):
    def __init__(self, endpoint: str, credential: str = "") -> None:
        self.endpoint = endpoint
        self.credential = credential

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        headers = {"Content-Type": "application/x-protobuf"}
        if self.credential:
            headers["Authorization"] = "Basic " + self.credential
        try:
            data = encode_spans(spans).SerializeToString()
            with httpx.Client(
                trust_env=False, timeout=1.0, follow_redirects=False
            ) as client:
                request = client.build_request(
                    "POST", self.endpoint, content=data, headers=headers
                )
                response = client.send(request, stream=True)
                response.close()
                if response.is_success:
                    return SpanExportResult.SUCCESS
        except (httpx.HTTPError, ValueError):
            pass
        _log.warning("AI telemetry batch could not be delivered")
        return SpanExportResult.FAILURE


@lru_cache(maxsize=3)
def provider(pid: int, service: str) -> TracerProvider | None:
    # Initialize batch threads in the Celery child, never rely on inherited queues.
    exporters: list[_MetadataExporter] = []
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "")
    if endpoint:
        try:
            otlp = httpx.URL(endpoint)
            local = otlp.host == "127.0.0.1" or (
                otlp.host == "otel-collector" and otlp.port == 4318
            )
            if (
                (otlp.scheme == "https" or (otlp.scheme == "http" and local))
                and otlp.host
                and not otlp.userinfo
                and otlp.raw_path == b"/v1/traces"
                and not otlp.fragment
            ):
                exporters.append(_MetadataExporter(str(otlp)))
            else:
                _log.warning("Invalid OTLP endpoint, skipping export")
        except httpx.InvalidURL:
            _log.warning("Invalid OTLP endpoint, skipping export")
    origin = os.getenv("PM_LANGFUSE_ORIGIN", "")
    key = os.getenv("PM_LANGFUSE_BASIC", "")
    if origin and key:
        try:
            url = httpx.URL(origin)
            if (
                url.scheme == "https"
                and url.host
                and not url.userinfo
                and url.raw_path == b"/"
                and not url.fragment
            ):
                exporters.append(
                    _MetadataExporter(str(url.join("/api/public/otel/v1/traces")), key)
                )
            else:
                _log.warning("Invalid Langfuse origin, skipping export")
        except httpx.InvalidURL:
            _log.warning("Invalid Langfuse origin, skipping export")
    if not exporters:
        return None
    result = TracerProvider(
        resource=Resource({"service.name": service}),
        span_limits=SpanLimits(max_attributes=0, max_events=0, max_links=0),
    )
    for exporter in exporters:
        result.add_span_processor(
            BatchSpanProcessor(
                exporter,
                max_queue_size=256,
                max_export_batch_size=64,
                schedule_delay_millis=1000,
            )
        )
    return result


def _start(operation: Operation, parent: str) -> tuple[Span | None, str]:
    try:
        with _init:
            configured = provider(os.getpid(), _SERVICES[operation])
        if configured is not None:
            context = TraceContextTextMapPropagator().extract({"traceparent": parent})
            span = configured.get_tracer("pharmamatch").start_span(
                operation, context=context
            )
            current = span.get_span_context()
            return (
                span,
                f"00-{current.trace_id:032x}-{current.span_id:016x}-{int(current.trace_flags):02x}",
            )
    except Exception:  # noqa: BLE001 - SDK errors must not change business outcomes
        _log.warning("AI tracing unavailable")
    return None, parent


@contextmanager
def observe(operation: Operation, parent: str) -> Generator[str, None, None]:
    span, child = _start(operation, parent)
    failed = True
    try:
        yield child
        failed = False
    finally:
        if span is not None:
            try:
                if failed:
                    span.set_status(StatusCode.ERROR)
                span.end()
            except Exception:  # noqa: BLE001 - SDK errors must not change business outcomes
                _log.warning("AI tracing could not finish span")
