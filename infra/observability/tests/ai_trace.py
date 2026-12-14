"""Find fresh API and AI trace chains from a local synthetic test run in Tempo."""

import argparse
import json
import time
from datetime import datetime

from worker_trace import spans, tempo


def child(events, parent, service, operation):
    return next(
        (
            span
            for name, span in events
            if name == service
            and (operation is None or span["name"] == operation)
            and span.get("parentSpanId") == parent["spanId"]
        ),
        None,
    )


def complete(events, service, operation, since_ns):
    for parent_service, root in events:
        if parent_service != (
            "core-api" if operation == "copilot" else "core-dispatcher"
        ):
            continue
        if parent_service == "core-dispatcher" and (
            root["name"] != "dispatch" or not root.get("links")
        ):
            continue
        activity = child(events, root, service, operation)
        if not activity or int(activity["startTimeUnixNano"]) < since_ns:
            continue
        if operation == "match":
            if not all(
                child(events, activity, service, stage)
                for stage in ("retrieve", "decision")
            ):
                continue
        if operation == "copilot":
            tool = child(events, activity, service, "tool")
            if not tool or not child(events, tool, "core-api", None):
                continue
        return True
    return False


def check(since):
    since_ns = int(since.timestamp() * 1_000_000_000)
    pending = {
        "extract": "worker-extract",
        "match": "worker-match",
        "copilot": "ai-api",
    }
    found = {}
    until = time.monotonic() + 75
    while pending and time.monotonic() < until:
        for operation, service in list(pending.items()):
            traces = tempo("search?tags=service.name%3D" + service + "&limit=40")[
                "traces"
            ]
            for trace in traces:
                trace_id = trace["traceID"].zfill(32)
                if int(trace["startTimeUnixNano"]) < since_ns - 60_000_000_000:
                    continue
                if complete(list(spans(trace_id)), service, operation, since_ns):
                    found[operation] = trace_id
                    del pending[operation]
                    break
        if pending:
            time.sleep(4)
    if pending:
        raise ValueError("missing AI trace chains for " + ", ".join(pending))
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("since", type=datetime.fromisoformat)
    args = parser.parse_args()
    if not args.since.tzinfo:
        parser.error("include the timezone in the start timestamp")
    print(json.dumps(check(args.since), indent=2))
