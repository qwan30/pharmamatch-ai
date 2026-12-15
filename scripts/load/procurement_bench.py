"""Synthetic load profile schedule and deadline-censored latency evaluator for Step 4."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "evaluation/configs/procurement-benchmark.yaml"


def load_schedule(config_path: Path = DEFAULT_CONFIG, profile: str = "full") -> dict[str, Any]:
    """Return interleaved multi-run k6/browser load schedule aligned with section 4 and section 18.3."""
    if profile not in {"check", "full"}:
        raise ValueError(f"Unsupported load profile: {profile}")
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    lp = cfg["load_profile"]
    scale = 1 if profile == "full" else 10
    warmup_s = max(1, int(lp["warmup_seconds"]) // scale)
    steady_s = max(1, int(lp["steady_seconds"]) // scale)
    vus = list(lp["concurrency_levels"])
    return {
        "profile": profile,
        "min_interleaved_runs": int(lp["min_interleaved_runs"]),
        "warmup_seconds": warmup_s,
        "steady_seconds": steady_s,
        "concurrency_levels": vus,
        "tracks": ["k6_api_load", "browser_walkthrough"],
        "cache_regimes": ["cold", "warm"],
        "slo_limits": {
            "p95_typical_read_ms": float(lp["p95_typical_read_ms_limit"]),
            "p95_first_status_ms": float(lp["p95_first_status_ms_limit"]),
            "hard_deadline_ms": float(lp["hard_deadline_ms"]),
        },
        "phases": [
            {"name": "warmup", "vus": vus[0], "duration_s": warmup_s},
            {"name": "ramp_5", "vus": vus[1], "duration_s": max(1, warmup_s // 2)},
            {"name": "ramp_20", "vus": vus[-1], "duration_s": max(1, warmup_s // 2)},
            {"name": "steady_20", "vus": vus[-1], "duration_s": steady_s},
        ],
    }


def _percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    pos = (p / 100.0) * (len(ordered) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return round(ordered[lo] * (1.0 - frac) + ordered[hi] * frac, 3)


def summarize_latency_runs(
    runs: list[list[dict]],
    *,
    min_runs: int = 5,
    hard_deadline_ms: float = 45_000.0,
    p95_read_limit_ms: float = 12_000.0,
    p95_first_status_limit_ms: float = 3_000.0,
) -> dict[str, Any]:
    """Summarize interleaved latency runs with failed/missing requests censored at 45s."""
    if not runs:
        raise ValueError("runs must not be empty")

    all_totals: list[float] = []
    all_first: list[float] = []
    per_run_stats: list[dict[str, Any]] = []
    total_errors = 0
    total_retries = 0
    total_requests = 0

    for run_idx, samples in enumerate(runs):
        if not samples:
            raise ValueError(f"Run {run_idx} is empty")
        run_totals: list[float] = []
        run_first: list[float] = []
        run_errors = 0
        run_retries = 0
        for item in samples:
            total_requests += 1
            failed = bool(item.get("failed") or item.get("timed_out"))
            run_retries += int(item.get("retries", 0))
            if failed:
                run_errors += 1
                total_ms = hard_deadline_ms
                first_ms = hard_deadline_ms
            else:
                raw_tot = item.get("total_ms")
                raw_first = item.get("first_status_ms")
                total_ms = min(hard_deadline_ms, float(raw_tot)) if raw_tot is not None else hard_deadline_ms
                first_ms = min(hard_deadline_ms, float(raw_first)) if raw_first is not None else hard_deadline_ms
            run_totals.append(total_ms)
            run_first.append(first_ms)
            all_totals.append(total_ms)
            all_first.append(first_ms)

        total_errors += run_errors
        total_retries += run_retries
        per_run_stats.append(
            {
                "run_index": run_idx,
                "count": len(samples),
                "errors": run_errors,
                "retries": run_retries,
                "p50_ms": _percentile(run_totals, 50.0),
                "p95_ms": _percentile(run_totals, 95.0),
                "p99_ms": _percentile(run_totals, 99.0),
                "first_status_p95_ms": _percentile(run_first, 95.0),
            }
        )

    p95_runs = [r["p95_ms"] for r in per_run_stats]
    first_p95_runs = [r["first_status_p95_ms"] for r in per_run_stats]
    overall_p50 = _percentile(all_totals, 50.0)
    overall_p95 = _percentile(all_totals, 95.0)
    overall_p99 = _percentile(all_totals, 99.0)
    overall_first_p95 = _percentile(all_first, 95.0)
    max_observed = round(max(all_totals), 3)

    slo_pass = (
        len(runs) >= min_runs
        and overall_p95 <= p95_read_limit_ms
        and overall_first_p95 <= p95_first_status_limit_ms
        and max_observed <= hard_deadline_ms
    )

    return {
        "run_count": len(runs),
        "min_required_runs": min_runs,
        "total_requests": total_requests,
        "total_errors": total_errors,
        "total_retries": total_retries,
        "overall_p50_ms": overall_p50,
        "overall_p95_ms": overall_p95,
        "overall_p99_ms": overall_p99,
        "overall_first_status_p95_ms": overall_first_p95,
        "max_observed_ms": max_observed,
        "interleaved_p95_median_ms": round(statistics.median(p95_runs), 3),
        "interleaved_p95_range_ms": [min(p95_runs), max(p95_runs)],
        "interleaved_first_status_p95_median_ms": round(statistics.median(first_p95_runs), 3),
        "interleaved_first_status_p95_range_ms": [min(first_p95_runs), max(first_p95_runs)],
        "slo_pass": slo_pass,
        "per_run": per_run_stats,
    }


def _run_synthetic_check(config_path: Path) -> dict[str, Any]:
    sched = load_schedule(config_path, profile="full")
    good_runs = [
        [
            {"total_ms": 1800.0 + run_idx * 40.0 + i * 25.0, "first_status_ms": 420.0 + i * 10.0}
            for i in range(20)
        ]
        for run_idx in range(5)
    ]
    good_summary = summarize_latency_runs(
        good_runs,
        min_runs=sched["min_interleaved_runs"],
        hard_deadline_ms=sched["slo_limits"]["hard_deadline_ms"],
        p95_read_limit_ms=sched["slo_limits"]["p95_typical_read_ms"],
        p95_first_status_limit_ms=sched["slo_limits"]["p95_first_status_ms"],
    )
    censored_runs = [
        [*run[:18], {"failed": True, "retries": 1}, {"timed_out": True}]
        for run in good_runs
    ]
    censored_summary = summarize_latency_runs(
        censored_runs,
        min_runs=sched["min_interleaved_runs"],
        hard_deadline_ms=sched["slo_limits"]["hard_deadline_ms"],
        p95_read_limit_ms=sched["slo_limits"]["p95_typical_read_ms"],
        p95_first_status_limit_ms=sched["slo_limits"]["p95_first_status_ms"],
    )
    if not good_summary["slo_pass"] or censored_summary["slo_pass"]:
        raise AssertionError("Synthetic load bench check failed expected SLO pass/fail separation.")
    return {
        "status": "PASS",
        "schedule": sched,
        "good_summary": good_summary,
        "censored_summary": censored_summary,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Procurement load schedule and latency verifier.")
    parser.add_argument("--mode", choices=["plan", "synthetic-check"], default="plan")
    parser.add_argument("--profile", choices=["check", "full"], default="full")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    cfg_path = args.config if args.config.is_absolute() else ROOT / args.config
    if args.mode == "plan":
        print(json.dumps(load_schedule(cfg_path, profile=args.profile), indent=2))
        return 0
    print(json.dumps(_run_synthetic_check(cfg_path), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
