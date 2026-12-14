"""Probe local provisioned dashboards, readiness and trace redaction."""

import base64
import json
import os
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

LOCAL = "http://127.0.0.1"
GRAFANA = LOCAL + ":13000"
COLLECTOR = LOCAL + ":14318"
PROM = LOCAL + ":19090"
OPENER = build_opener(ProxyHandler({}))


def request(url, payload=None):
    headers = {"Accept": "application/json"}
    if url.startswith(GRAFANA + "/"):
        token = base64.b64encode(
            ("admin:" + os.environ["PM_GRAFANA_PASSWORD"]).encode()
        )
        headers["Authorization"] = "Basic " + token.decode("ascii")
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode()
    req = Request(url, data=body, headers=headers)
    with OPENER.open(req, timeout=5) as response:
        return json.load(response)


def wait_for(label, probe, seconds=90):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = probe()
            if result:
                return result
        except HTTPError as exc:
            if exc.code not in (404, 502, 503):
                raise
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {label}")


def probe_trace():
    trace_id = secrets.token_hex(16)
    marker = "synthetic-sensitive-" + secrets.token_hex(8)
    now = time.time_ns()
    attributes = [
        {"key": key, "value": {"stringValue": marker}}
        for key in ("authorization", "http.url", "prompt", "raw_document", "reasoning")
    ]
    span = {
        "name": "redaction-probe",
        "traceId": trace_id,
        "spanId": secrets.token_hex(8),
        "kind": 1,
        "startTimeUnixNano": str(now - 10_000),
        "endTimeUnixNano": str(now),
        "attributes": attributes,
        "status": {"code": 2, "message": marker},
        "events": [
            {"name": marker, "timeUnixNano": str(now), "attributes": attributes}
        ],
    }
    resource = {
        "resource": {
            "attributes": attributes
            + [{"key": "service.name", "value": {"stringValue": "core-api"}}]
        },
        "scopeSpans": [{"scope": {"name": marker}, "spans": [span]}],
    }
    response = request(COLLECTOR + "/v1/traces", {"resourceSpans": [resource]})
    if response.get("partialSuccess", {}).get("rejectedSpans", 0):
        raise RuntimeError("Collector rejected the redaction trace")
    endpoint = GRAFANA + "/api/datasources/proxy/uid/pm-traces/api/traces/" + trace_id
    stored = wait_for("synthetic trace in Tempo", lambda: request(endpoint))
    serialized = json.dumps(stored)
    if (
        marker in serialized
        or "redaction-probe" not in serialized
        or "core-api" not in serialized
    ):
        raise RuntimeError("Synthetic trace did not retain only the expected metadata")


def query(expr):
    result = request(PROM + "/api/v1/query?" + urlencode({"query": expr}))
    if result["status"] != "success":
        raise RuntimeError("Prometheus query failed")
    return result["data"]["result"]


def dashboards():
    found = request(GRAFANA + "/api/search?tag=pharmamatch&type=dash-db")
    return found if len(found) == 6 else None


def ready():
    samples = query('probe_success{job="readiness"}')
    healthy = {s["metric"]["service"] for s in samples if s["value"][1] == "1"}
    return healthy == {"web", "core-api", "core-dispatcher", "ai-api"}


def application_metrics():
    samples = query('up{job="core-metrics"}')
    if len(samples) != 1 or samples[0]["value"][1] != "1":
        return False
    for name in (
        "http_requests_total",
        "http_request_duration_seconds_count",
        "job_oldest_age_seconds",
        "job_dead_letter_total",
        "job_lease_expired_total",
        "stock_reconciliation_mismatch",
        "outbox_lag_seconds",
        "backup_last_success",
        "index_stale_seconds",
        "daily_budget_ratio",
    ):
        if not query(name + '{job="core-metrics"}'):
            return False
    return True


def main():
    wait_for("private Core metrics", application_metrics)
    panels = 0
    missing = []
    for dashboard in wait_for("six provisioned dashboards", dashboards):
        view = request(GRAFANA + "/api/dashboards/uid/" + dashboard["uid"])["dashboard"]
        for panel in view["panels"]:
            panels += 1
            for target in panel["targets"]:
                if not query(target["expr"]):
                    missing.append(panel["title"])
    wait_for("healthy application probes", ready)
    probe_trace()
    print(
        json.dumps(
            {
                "dashboards": 6,
                "panel_queries_checked": panels,
                "panels_without_series": missing,
                "trace_redaction": "passed",
                "readiness": "passed",
                "application_metrics": "passed",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
