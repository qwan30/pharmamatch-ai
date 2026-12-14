"""Verify a synthetic finalize request, asynchronous dispatch and worker callback in Tempo."""

import base64
import json
import re
import subprocess
import sys
from pathlib import Path


def tempo(path):
    raw = subprocess.check_output(
        [
            "docker",
            "exec",
            "pm-observability-prometheus-1",
            "wget",
            "-qO-",
            "http://tempo:3200/api/" + path,
        ],
        timeout=10,
    )
    return json.loads(raw)


def spans(trace_id):
    if not re.fullmatch("[a-f0-9]{32}", trace_id):
        raise ValueError("invalid trace ID")
    for batch in tempo("traces/" + trace_id)["batches"]:
        service = next(
            attr["value"]["stringValue"]
            for attr in batch["resource"]["attributes"]
            if attr["key"] == "service.name"
        )
        for scope in batch["scopeSpans"]:
            for span in scope["spans"]:
                if (
                    span.get("attributes")
                    or span.get("events")
                    or span.get("traceState")
                ):
                    raise ValueError("unexpected application data in trace")
                yield service, span


def hex_id(value):
    return base64.b64decode(value, validate=True).hex()


def check(files):
    expected = set()
    for record in files:
        _, trace_id, span_id, _ = record["traceparent"].split("-")
        if record["trace_id"] != trace_id or not any(
            service == "core-api" and hex_id(span["spanId"]) == span_id
            for service, span in spans(trace_id)
        ):
            raise ValueError("missing finalize span")
        expected.add((trace_id, span_id))
    if not files or len(expected) != len(files):
        raise ValueError("empty or duplicate trace set")
    linked = {}
    for trace in tempo("search?tags=service.name%3Dcore-dispatcher&limit=100")[
        "traces"
    ]:
        trace_id = trace["traceID"].zfill(32)
        events = list(spans(trace_id))
        for service, span in events:
            if service != "core-dispatcher" or span["name"] != "dispatch":
                continue
            for link in span.get("links", []):
                parent = (hex_id(link["traceId"]), hex_id(link["spanId"]))
                if parent in expected and any(
                    svc == "core-api" and child.get("parentSpanId") == span["spanId"]
                    for svc, child in events
                ):
                    linked[parent] = trace_id
        if expected == linked.keys():
            return {
                "linked_requests": len(expected),
                "dispatcher_traces": sorted(linked.values()),
            }
    raise ValueError(
        f"only {len(linked)} of {len(expected)} requests reached the worker callback"
    )


if __name__ == "__main__":
    print(
        json.dumps(check(json.loads(Path(sys.argv[1]).read_bytes())["files"]), indent=2)
    )
