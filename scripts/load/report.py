"""Summarize completed local full profiles, preserving original measurements."""

import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

from scripts.load.profile import schedule


def summarize(host, metrics):
    if host["profile"] != "full" or host["schedule"] != schedule("full"):
        raise ValueError("expected the complete six-stage k6 schedule")
    seconds = (
        datetime.fromisoformat(host["finished"])
        - datetime.fromisoformat(host["started"])
    ).total_seconds()
    minimum = sum(stage["duration"] for stage in host["schedule"])
    invalid = metrics["invalid_reads"]["values"]
    failed = metrics["http_req_failed"]["values"]["passes"]
    limited = metrics["rate_limited"]["values"]["count"]
    valid_reads = invalid["fails"]  # k6 Rate.add(false) records a valid response here.
    peak = max(sum(sample["queued"].values()) for sample in host["resource_samples"])
    passed = (
        host["exit_code"] == 0
        and seconds >= minimum
        and invalid["passes"] == failed == limited == 0
    )
    stages = {}
    counted = 0
    for stage in host["schedule"][1:]:
        name = stage["name"]
        endpoints = stages[name] = {}
        for route in ("catalog_skus", "purchase_orders", "inventory_stock"):
            metric = name + "_" + route
            values = metrics[metric]["values"]
            count = values["count"]
            passed &= count > 0
            counted += count
            endpoints[route] = {
                k: values[k] for k in ("count", "med", "p(95)", "p(99)", "max")
            }
            if name in ("steady", "stress", "soak"):
                minimum_reads = stage["vus"] * stage["duration"] // 30
                passed &= (
                    count == metrics[metric + "_samples"]["values"]["count"]
                    and count >= minimum_reads
                    and all(
                        math.isfinite(values[key]) and values[key] >= 0
                        for key in ("med", "p(95)", "p(99)", "max")
                    )
                    and values["p(95)"] <= 300
                )
        endpoints["valid_reads_per_second"] = round(
            sum(v["count"] for v in endpoints.values()) / stage["duration"], 3
        )
    passed &= 0 < counted < valid_reads
    return {
        "status": "PASS" if passed else "FAIL",
        "scope": "Local paced reads only, three synthetic accounts, 5 s between iterations, no inference",
        "threshold": "Steady, stress and soak per-route p95 <= 300 ms, sufficient samples and no invalid requests",
        "host": {k: v for k, v in host.items() if k != "resource_samples"},
        "duration_seconds": round(seconds, 2),
        "resource_samples": len(host["resource_samples"]),
        "peak_sampled_queued": peak,
        "valid_reads_including_warmup": valid_reads,
        "warmup_reads": valid_reads - counted,
        "invalid_read_or_login_events": invalid["passes"],
        "failed_http_requests": failed,
        "rate_limited": limited,
        "stages_ms": stages,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    files = {key: (folder / key).read_bytes() for key in ("host.json", "summary.json")}
    report = summarize(
        json.loads(files["host.json"]), json.loads(files["summary.json"])
    )
    report["input_sha256"] = {
        k: hashlib.sha256(v).hexdigest() for k, v in files.items()
    }
    output = folder / "k6-load-report.json"
    output.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(report["status"], output)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
