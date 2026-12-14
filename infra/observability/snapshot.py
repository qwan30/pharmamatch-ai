"""Publish a single local Docker and optional synthetic evaluation snapshot over OTLP."""

import argparse
import json
import math
import os
import subprocess
import time
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from evaluation.scripts.ablation_report import verified_manifest

ROOT = Path(__file__).resolve().parents[2]
SERVICES = (
    "postgres",
    "qdrant",
    "minio",
    "broker",
    "cache",
    "core",
    "ai",
    "web",
    "dispatcher",
    "worker-match",
    "worker-scan",
    "worker-extract",
    "keycloak",
)


def sample(name, value, **labels):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("invalid measurement")
    return name, value, labels


def evaluation(path):
    folder = path.resolve(strict=True).parent
    if (
        path.name != "manifest.json"
        or folder.parent != (ROOT / "artifacts/eval/comparison").resolve()
    ):
        raise ValueError("expected local comparison manifest")
    data = json.loads(verified_manifest(folder))
    if (
        data["suite"] != "matching-comparison"
        or data["split"] != "test"
        or data["top_k"] != 10
    ):
        raise ValueError("unexpected comparison settings")
    verified = data["decision_paths"]["VERIFIED_IDENTIFIER"]
    precision = verified["precision"]
    recall = data["variants"]["hybrid_rerank_gates"]["overall"]["recall_at_k"]
    if (
        not 0 < verified["decisions"]
        or not math.isclose(precision, 1 - verified["errors"] / verified["decisions"])
        or not 0 < verified["independent_components"] <= verified["decisions"]
        or not 0 <= verified["component_failures"] <= verified["independent_components"]
        or verified["cp95_lower"]
        > 1 - verified["component_failures"] / verified["independent_components"]
        or precision > 1
        or recall > 1
    ):
        raise ValueError("inconsistent development metrics")
    return [
        sample(
            "eval_match_precision_ratio",
            precision,
            split="test",
            branch="verified_identifier",
        ),
        sample(
            "eval_match_recall_at_10_ratio",
            recall,
            split="test",
            branch="hybrid_rerank_gates",
        ),
        sample(
            "eval_match_independent_groups",
            verified["independent_components"],
            split="test",
        ),
        sample(
            "eval_match_group_success_lower_bound_ratio",
            verified["cp95_lower"],
            split="test",
        ),
    ]


def local_engine():
    host = (
        os.environ.get("DOCKER_HOST")
        or subprocess.check_output(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            text=True,
            timeout=10,
        ).strip()
    )
    if host not in {
        "npipe:////./pipe/dockerDesktopLinuxEngine",
        "npipe:////./pipe/docker_engine",
    } and not host.startswith("unix:///"):
        raise ValueError("local Docker socket required")
    return host


def docker(host, *args):
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"DOCKER_HOST", "DOCKER_CONTEXT"}
    }
    return subprocess.check_output(
        ["docker", "--host", host, *args], env=env, text=True, timeout=20
    )


def resources():
    host = local_engine()
    row = docker(
        host, "exec", "pmwp01-postgres-1", "sh", "-c", 'df -Pk "$PGDATA"'
    ).splitlines()[-1]
    used, available = map(int, row.split()[2:4])
    if used < 0 or available < 0 or used + available == 0:
        raise ValueError("invalid disk size")
    points = [sample("db_disk_used_ratio", used / (used + available))]
    containers = {"pmwp01-" + service + "-1": service for service in SERVICES}
    stats = docker(
        host,
        "stats",
        "--no-stream",
        "--format",
        "{{.Name}} {{.CPUPerc}} {{.MemPerc}}",
        *containers,
    )
    for line in stats.splitlines():
        name, cpu, memory = line.split()
        service = containers.pop(name)
        if not cpu.endswith("%") or not memory.endswith("%"):
            raise ValueError("invalid container stats")
        points.extend(
            [
                sample(
                    "pm_container_cpu_cores", float(cpu[:-1]) / 100, service=service
                ),
                sample(
                    "pm_container_memory_ratio",
                    float(memory[:-1]) / 100,
                    service=service,
                ),
            ]
        )
    if containers:
        raise ValueError("incomplete local container snapshot")
    return points


def metrics(points):
    by_name = {}
    now = str(time.time_ns())
    for name, value, labels in points:
        attributes = [
            {"key": key, "value": {"stringValue": val}} for key, val in labels.items()
        ]
        by_name.setdefault(name, []).append(
            {"timeUnixNano": now, "asDouble": value, "attributes": attributes}
        )
    return [
        {"name": name, "gauge": {"dataPoints": values}}
        for name, values in by_name.items()
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparison", type=Path)
    args = parser.parse_args()
    points = resources()
    if args.comparison:
        points.extend(evaluation(args.comparison))
    body = {"resourceMetrics": [{"scopeMetrics": [{"metrics": metrics(points)}]}]}
    request = Request(
        "http://127.0.0.1:14318/v1/metrics",
        data=json.dumps(body, allow_nan=False).encode(),
        headers={"Content-Type": "application/json"},
    )
    with build_opener(ProxyHandler({})).open(request, timeout=5) as response:
        if int(
            json.load(response).get("partialSuccess", {}).get("rejectedDataPoints", 0)
        ):
            raise RuntimeError("collector rejected data points")
    print(json.dumps(points, indent=2))


if __name__ == "__main__":
    main()
