"""Local synthetic k6 profile and Docker resource measurements."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
from datetime import UTC, datetime
from urllib.parse import urlencode
from uuid import uuid4

from tests.wp03_helpers import ROOT, TENANT_A, api_request, load_env, oidc_token


def schedule(profile):
    if profile not in {"check", "full"}:
        raise ValueError("unknown load profile")
    durations = (
        (120, 60, 60, 600, 60, 1800) if profile == "full" else (6, 6, 6, 24, 12, 18)
    )
    return [
        {"name": name, "vus": vus, "duration": seconds}
        for name, vus, seconds in zip(
            ("warmup", "ramp_5", "ramp_20", "steady", "stress", "soak"),
            (1, 5, 20, 20, 25, 20),
            durations,
            strict=True,
        )
    ]


def capture(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()


def catalog_size(local):
    token = oidc_token("admin", local)
    query = {"limit": 100}
    ids = set()
    while True:
        _, _, result = api_request(
            "GET",
            "/api/v1/catalog/skus?" + urlencode(query),
            token=token,
            tenant=TENANT_A,
        )
        page = result["data"]
        before = len(ids)
        ids.update(row["id"] for row in page)
        if not page or len(ids) != before + len(page):
            raise ValueError("expected populated, disjoint synthetic catalog pages")
        if not result["meta"]["has_more"]:
            return len(ids)
        query["cursor"] = result["meta"]["next_cursor"]


def sample():
    stats = capture(
        "docker",
        "stats",
        "--no-stream",
        "--format",
        "{{.Name}} {{.CPUPerc}} {{.MemUsage}}",
    )
    queues = ["scan", "ocr", "extract", "index", "match", "general", "eval"]
    output = subprocess.check_output(
        ["docker", "exec", "-i", "pmwp01-broker-1", "redis-cli", "--raw"],
        input="".join(f"LLEN {queue}\n" for queue in queues),
        text=True,
        timeout=10,
    )
    return {
        "at": datetime.now(UTC).isoformat(),
        "queued": dict(zip(queues, map(int, output.splitlines()), strict=True)),
        "containers": [s for s in stats.splitlines() if s.startswith("pmwp01-")],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="full", choices=("check", "full"))
    args = parser.parse_args()
    binary = shutil.which("k6")
    if not binary:
        parser.error("k6 must be on PATH")
    local = load_env()
    if local["PHARMAMATCH_OIDC_ISSUER"] != "http://127.0.0.1:8180/realms/pharmamatch":
        parser.error("only the local synthetic realm is allowed")
    directory = ROOT / "artifacts/wp11/load" / uuid4().hex
    directory.mkdir(parents=True)
    stages = schedule(args.profile)
    report = {
        "profile": args.profile,
        "schedule": stages,
        "k6": capture(binary, "version"),
        "host": capture(
            "docker", "info", "--format", "{{.NCPU}} CPUs, {{.MemTotal}} bytes"
        ),
        "revision": capture("git", "rev-parse", "HEAD"),
        "harness_sha256": {
            file: hashlib.sha256(
                (ROOT / "scripts/load" / file).read_bytes()
            ).hexdigest()
            for file in ("profile.py", "reads.js")
        },
        "core_image": capture(
            "docker", "inspect", "pmwp01-core-1", "--format", "{{.Image}}"
        ),
        "cpu": platform.processor() or platform.machine(),
        "gpu": "not used",
        "network": "localhost HTTP via Docker port mapping",
        "model": "stub, no inference on read routes",
        "cache": "existing local stack, catalog pre-read and warm-up",
        "visible_catalog_skus": catalog_size(local),
        "started": datetime.now(UTC).isoformat(),
        "synthetic_accounts": 3,
        "resource_samples": [],
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper()
        in {
            "SYSTEMROOT",
            "PATH",
            "TEMP",
            "TMP",
            "HOME",
            "USERPROFILE",
            "LOCALAPPDATA",
            "APPDATA",
        }
    }
    env.update(
        PM_LOAD_PASSWORD=local["PM_USER_PASSWORD"],
        PM_SCHEDULE=json.dumps(stages),
        K6_NO_USAGE_REPORT="true",
        NO_PROXY="127.0.0.1",
    )
    print(directory, flush=True)
    with subprocess.Popen(
        [
            binary,
            "run",
            "--quiet",
            "--no-usage-report",
            str(ROOT / "scripts/load/reads.js"),
        ],
        cwd=directory,
        env=env,
    ) as proc:
        try:
            while proc.poll() is None:
                report["resource_samples"].append(sample())
                (directory / "host.json").write_text(
                    json.dumps(report, indent=2), encoding="utf-8"
                )
                try:
                    proc.wait(timeout=30 if args.profile == "full" else 10)
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if proc.poll() is None:
                proc.terminate()
    report["finished"] = datetime.now(UTC).isoformat()
    report["exit_code"] = proc.returncode
    (directory / "host.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not (directory / "summary.json").is_file():
        raise RuntimeError("missing k6 summary")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
