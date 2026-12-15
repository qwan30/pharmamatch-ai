"""Offline benchmark CLI runner and deterministic no-model replay verifier."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from datasets.procurement.lineage import load_jsonl

from .adapters import (
    DeterministicD0Adapter,
    RealModelAuthorizationPendingError,
    ResearchAdapter,
    StubFallbackForbiddenError,
    WP09W0Adapter,
)
from .scorer import score_case_output, verify_scorer_on_fixed_errors
from .stats import cost_per_success, paired_cluster_bootstrap

ROOT = Path(__file__).resolve().parents[2]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def _canonical_jsonl(rows: list[dict]) -> str:
    return "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows) + (
        "\n" if rows else ""
    )


def _git_head_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
        ).strip()
    except (subprocess.SubprocessError, OSError):
        return "UNKNOWN"


def load_and_verify_corpus(corpus_dir: Path) -> dict[str, Any]:
    """Verify corpus file checksums against manifest.json and load inputs, labels, and blocks."""
    manifest_path = corpus_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pinned_files: dict[str, str] = manifest.get("files") or {}
    for rel_name, expected_sha in pinned_files.items():
        path = corpus_dir / rel_name
        if path.is_symlink():
            raise ValueError(f"Symlink corpus file rejected: {path}")
        actual_sha = _sha256_file(path)
        if actual_sha != expected_sha:
            raise ValueError(
                f"Corpus checksum mismatch for {rel_name}: expected {expected_sha}, got {actual_sha}"
            )

    inputs = load_jsonl(corpus_dir / "inputs.jsonl")
    labels = load_jsonl(corpus_dir / "labels.jsonl")
    membership = load_jsonl(corpus_dir / "membership.jsonl")
    sampling_frame = json.loads((corpus_dir / "sampling_frame.json").read_text(encoding="utf-8"))
    dev_inspected = json.loads((corpus_dir / "dev_inspected_ids.json").read_text(encoding="utf-8"))

    block_by_case: dict[str, str] = {}
    with (corpus_dir / "lineage.tsv").open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        group_to_block = {row["source_group_id"]: row["block_id"] for row in reader}
    for m in membership:
        block_by_case[str(m["row_id"])] = group_to_block[str(m["derivation_root_id"])]

    if isinstance(dev_inspected, list):
        dev_inspected_ids = {str(x) for x in dev_inspected}
        dev_inspected_groups: set[str] = set()
    else:
        dev_inspected_ids = set(dev_inspected.get("inspected_row_ids") or [])
        dev_inspected_groups = set(dev_inspected.get("inspected_groups") or [])

    return {
        "manifest": manifest,
        "inputs_by_id": {str(r["case_id"]): r for r in inputs},
        "labels_by_id": {str(r["case_id"]): r for r in labels},
        "membership_by_id": {str(r["row_id"]): r for r in membership},
        "block_by_case": block_by_case,
        "sampling_frame": sampling_frame,
        "dev_inspected_ids": dev_inspected_ids,
        "dev_inspected_groups": dev_inspected_groups,
    }


def _check_sealed_gate(split: str, freeze_file: Path | None, review_file: Path | None) -> None:
    if split != "test":
        return
    if freeze_file is None or review_file is None or not freeze_file.exists() or not review_file.exists():
        raise PermissionError(
            "Sealed heldout split='test' is blocked without verified --freeze-file and --review-file."
        )
    freeze_doc = json.loads(freeze_file.read_text(encoding="utf-8"))
    review_doc = json.loads(review_file.read_text(encoding="utf-8"))
    if _sha256_file(freeze_file) != review_doc.get("freeze_sha256") or review_doc.get("decision") != "APPROVE":
        raise PermissionError("Freeze review receipt does not approve the supplied freeze.json.")
    if freeze_doc.get("require_pilot_controls") is not True or not freeze_doc.get("pilot_controls_digest"):
        raise PermissionError("Freeze file missing signed pilot control verification.")


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    pos = (p / 100.0) * (len(ordered) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return round(ordered[lo] * (1.0 - frac) + ordered[hi] * frac, 3)


def _compute_metrics_and_summaries(
    scored_dicts: list[dict],
    corpus: dict[str, Any],
    cfg: dict[str, Any],
    raw_outputs: list[dict],
    arms: list[str],
) -> tuple[dict[str, Any], list[dict], list[dict], dict[str, Any], dict[str, Any]]:
    case_meta: dict[str, dict] = {}
    for cid, label in corpus["labels_by_id"].items():
        case_meta[cid] = {
            "stratum": label["stratum"],
            "block_id": corpus["block_by_case"][cid],
        }

    protocol = cfg["protocol"]
    comparisons: list[tuple[str, str]] = [
        (pair[0], pair[1]) for pair in (protocol.get("bonferroni_comparisons") or [])
    ]
    if "W0" in arms and "D0" in arms and ("W0", "D0") not in comparisons:
        comparisons.append(("W0", "D0"))

    stats_result = paired_cluster_bootstrap(
        scored_dicts,
        case_meta,
        corpus["sampling_frame"],
        comparisons=tuple(comparisons),
        n_resamples=int(protocol["bootstrap_resamples"]),
        seed=int(protocol["bootstrap_seed"]),
        alpha=float(protocol["alpha"]),
        missing_limit=float(protocol["missing_stratum_resample_limit"]),
        bonferroni_k=len(protocol["bonferroni_comparisons"]),
    )

    crit_by_arm: dict[str, int] = defaultdict(int)
    cap_limited_by_arm: dict[str, int] = defaultdict(int)
    grounded_counts: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))
    raw_by_key = {(r["arm"], int(r["repeat_index"]), r["case_id"]): r for r in raw_outputs}
    for row in scored_dicts:
        arm = row["arm"]
        crit_by_arm[arm] += len(row["critical_errors"])
        raw = raw_by_key[(arm, int(row["repeat_index"]), row["case_id"])]
        if raw.get("capability_limited"):
            cap_limited_by_arm[arm] += 1
        ok_cnt, tot_cnt = grounded_counts[arm]
        grounded_counts[arm] = (ok_cnt + (1 if row["grounded_claims_ok"] else 0), tot_cnt + 1)

    metrics = {
        **stats_result,
        "critical_errors_by_arm": {arm: crit_by_arm[arm] for arm in arms},
        "capability_limited_by_arm": {arm: cap_limited_by_arm[arm] for arm in arms},
        "grounded_claim_rate_by_arm": {
            arm: round(grounded_counts[arm][0] / max(1, grounded_counts[arm][1]), 6) for arm in arms
        },
        "real_llm_matrix_status": "PENDING",
        "real_data_status": "PENDING",
    }

    slice_buckets: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in scored_dicts:
        slice_buckets[(row["arm"], row["stratum"])].append(row)
    per_slice_rows: list[dict] = []
    for arm in arms:
        for entry in corpus["sampling_frame"]["strata"]:
            stratum = entry["stratum"]
            rows = slice_buckets.get((arm, stratum), [])
            per_slice_rows.append(
                {
                    "arm": arm,
                    "stratum": stratum,
                    "cases": len(rows),
                    "mean_success": (
                        round(sum(r["success"] for r in rows) / len(rows), 6) if rows else 0.0
                    ),
                    "ipw_success": stats_result["per_stratum"].get(arm, {}).get(stratum),
                    "critical_errors": sum(len(r["critical_errors"]) for r in rows),
                    "capability_limited": sum(
                        1
                        for r in rows
                        if raw_by_key[(r["arm"], int(r["repeat_index"]), r["case_id"])].get(
                            "capability_limited"
                        )
                    ),
                }
            )

    errors_rows = [
        {
            **row,
            "capability_limited": bool(
                raw_by_key[(row["arm"], int(row["repeat_index"]), row["case_id"])].get(
                    "capability_limited"
                )
            ),
        }
        for row in scored_dicts
        if row["success"] == 0 or row["critical_errors"]
    ]

    deadline_ms = float(cfg["load_profile"]["hard_deadline_ms"])
    latency_out: dict[str, Any] = {"hard_deadline_ms": deadline_ms, "arms": {}}
    cost_out: dict[str, Any] = {
        "max_spend_usd": float(cfg["max_spend_usd"]),
        "real_llm_authorization_status": "PENDING",
        "arms": {},
    }
    for arm in arms:
        arm_raws = [r for r in raw_outputs if r["arm"] == arm]
        arm_scores = [s for s in scored_dicts if s["arm"] == arm]
        latencies = [
            deadline_ms if r.get("timed_out") or r.get("error_code") else float(r["latency_ms"])
            for r in arm_raws
        ]
        first_latencies = [
            deadline_ms
            if r.get("timed_out") or r.get("error_code") or r.get("first_status_ms") is None
            else float(r["first_status_ms"])
            for r in arm_raws
        ]
        latency_out["arms"][arm] = {
            "count": len(arm_raws),
            "p50_ms": _percentile(latencies, 50.0),
            "p95_ms": _percentile(latencies, 95.0),
            "p99_ms": _percentile(latencies, 99.0),
            "first_status_p95_ms": _percentile(first_latencies, 95.0),
            "max_ms": round(max(latencies), 3) if latencies else 0.0,
        }
        total_cost = round(sum(float(r["cost_usd"]) for r in arm_raws), 6)
        succ_count = sum(int(s["success"]) for s in arm_scores)
        cost_out["arms"][arm] = {
            "attempts": len(arm_raws),
            "successes": succ_count,
            "total_spend_usd": total_cost,
            "cost_per_success_usd": cost_per_success(total_cost, succ_count),
            "reasoning_tokens_visible": all(not r.get("reasoning_tokens_hidden") for r in arm_raws),
        }

    return metrics, per_slice_rows, errors_rows, latency_out, cost_out


def _build_adapter(arm: str, cfg: dict[str, Any]) -> ResearchAdapter:
    if arm == "D0":
        return DeterministicD0Adapter()
    if arm == "W0":
        return WP09W0Adapter()
    model_mode = str(cfg.get("model_mode", "stub")).lower()
    if model_mode == "stub":
        raise StubFallbackForbiddenError(
            f"Arm {arm} requires a real-LLM backend; MODEL_MODE=stub is blocked."
        )
    max_spend = float(cfg.get("max_spend_usd", 0.0))
    families = cfg.get("model_families") or {}
    unapproved = [
        name
        for name, pin in families.items()
        if str(pin.get("authorization_status", "PENDING")) != "APPROVED"
    ]
    if max_spend <= 0.0 or unapproved:
        raise RealModelAuthorizationPendingError(
            f"Arm {arm} requires approved model authorization and max_spend_usd > 0.0 "
            f"(max_spend_usd={max_spend}, unapproved={unapproved})."
        )
    raise RealModelAuthorizationPendingError(
        f"Arm {arm} cannot execute without approved real-LLM adapter binding."
    )


def run_benchmark(
    *,
    config_path: Path,
    split: str,
    arms: list[str],
    output_dir: Path,
    freeze_file: Path | None = None,
    review_file: Path | None = None,
) -> dict[str, Any]:
    """Execute specified benchmark arms and emit immutable evaluation artifacts."""
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if cfg.get("release_eligible") is not False or cfg.get("calibrated_auto_enabled") is not False:
        raise ValueError("Benchmark config must keep release_eligible=false and calibrated_auto=false")

    _check_sealed_gate(split, freeze_file, review_file)
    corpus_dir = ROOT / str(cfg["corpus"]["corpus_dir"])
    corpus = load_and_verify_corpus(corpus_dir)

    case_ids = [
        cid
        for cid, inp in sorted(corpus["inputs_by_id"].items())
        if inp["split"] == split
    ]
    if split == "test":
        inspected = corpus["dev_inspected_ids"]
        inspected_groups = corpus["dev_inspected_groups"]
        leaked = [
            cid
            for cid in case_ids
            if cid in inspected or corpus["block_by_case"][cid] in inspected_groups
        ]
        if leaked:
            raise ValueError(f"Dev-inspected ids present in sealed split: {leaked[:5]}")

    first_feasible = next(
        cid
        for cid in case_ids
        if corpus["labels_by_id"][cid]["stratum"] == "feasible_optimal"
    )
    fixed_probe = verify_scorer_on_fixed_errors(
        corpus["inputs_by_id"][first_feasible],
        corpus["labels_by_id"][first_feasible],
        arms=tuple(cfg["arms"]),
    )

    adapters = {arm: _build_adapter(arm, cfg) for arm in arms}
    raw_outputs: list[dict] = []
    scored_rows: list[dict] = []
    for arm in arms:
        adapter = adapters[arm]
        for cid in case_ids:
            inp = corpus["inputs_by_id"][cid]
            gold = corpus["labels_by_id"][cid]
            block_id = corpus["block_by_case"][cid]
            res = adapter.run_case(inp, repeat_index=0, seed=None)
            raw_dict = res.to_dict()
            raw_outputs.append(raw_dict)
            score = score_case_output(
                inp,
                gold,
                raw_dict,
                block_id=block_id,
                arm=arm,
                repeat_index=0,
                seed=None,
            )
            scored_rows.append(score.to_dict())

    raw_outputs.sort(key=lambda r: (r["arm"], int(r["repeat_index"]), r["case_id"]))
    scored_rows.sort(key=lambda r: (r["arm"], int(r["repeat_index"]), r["case_id"]))
    metrics, per_slice, errors_rows, latency_out, cost_out = _compute_metrics_and_summaries(
        scored_rows, corpus, cfg, raw_outputs, arms
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    raw_text = _canonical_jsonl(raw_outputs)
    scores_text = _canonical_jsonl(scored_rows)
    metrics_text = _canonical_json(metrics)
    errors_text = _canonical_jsonl(errors_rows)
    latency_text = _canonical_json(latency_out)
    cost_text = _canonical_json(cost_out)

    (output_dir / "raw_outputs.jsonl").write_text(raw_text, encoding="utf-8", newline="\n")
    (output_dir / "case_scores.jsonl").write_text(scores_text, encoding="utf-8", newline="\n")
    (output_dir / "metrics.json").write_text(metrics_text, encoding="utf-8", newline="\n")
    (output_dir / "errors.jsonl").write_text(errors_text, encoding="utf-8", newline="\n")
    (output_dir / "latency.json").write_text(latency_text, encoding="utf-8", newline="\n")
    (output_dir / "cost.json").write_text(cost_text, encoding="utf-8", newline="\n")

    with (output_dir / "per_slice.csv").open("w", encoding="utf-8", newline="\n") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "arm",
                "stratum",
                "cases",
                "mean_success",
                "ipw_success",
                "critical_errors",
                "capability_limited",
            ],
        )
        writer.writeheader()
        writer.writerows(per_slice)

    report_lines = [
        "# Procurement Benchmark Run Report",
        "",
        f"- **Split**: `{split}` (`{len(case_ids)}` cases, `{metrics['n_clusters']}` independent clusters)",
        f"- **Model Mode**: `{cfg['model_mode']}` (`calibrated_auto_enabled={cfg['calibrated_auto_enabled']}`, `release_eligible={cfg['release_eligible']}`)",
        (
            f"- **Real-LLM Matrix (`S1`/`M1`)**: `PENDING` "
            f"(`max_spend_usd={float(cfg.get('max_spend_usd', 0.0))}`, real model authorization pending)"
        ),
        "- **Real Pharma Corpus**: `PENDING` (synthetic simulated business corpus only)",
        f"- **Fixed-Error Scorer Probe**: `{fixed_probe['status']}` ({fixed_probe['probes_checked']} probes checked)",
        "",
        "## Stratified Task Success (`[measured]` on validation)",
        "",
        "| Arm | Stratified IPW Success | Critical Errors | Capability Limited | p95 Latency (ms) | Cost/Success (USD) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for arm in arms:
        arm_score = metrics["arms"].get(arm)
        arm_score_str = f"{arm_score:.4f}" if isinstance(arm_score, (int, float)) else "INCONCLUSIVE"
        crit = metrics["critical_errors_by_arm"][arm]
        cap = metrics["capability_limited_by_arm"][arm]
        p95 = latency_out["arms"][arm]["p95_ms"]
        cps = cost_out["arms"][arm]["cost_per_success_usd"]
        report_lines.append(
            f"| `{arm}` | {arm_score_str} | {crit} | {cap} | {p95} | {cps} |"
        )
    if metrics["comparisons"]:
        report_lines.extend(["", "## Paired Cluster Bootstrap Comparisons (Bonferroni k=3)", ""])
        for comp_name, vals in metrics["comparisons"].items():
            report_lines.append(
                f"- `{comp_name}`: delta={vals['delta']:.4f}, simultaneous CI95=[{vals['ci_low']:.4f}, {vals['ci_high']:.4f}]"
            )
    else:
        report_lines.extend(
            [
                "",
                "## Paired Cluster Bootstrap Status",
                "",
                (
                    f"- `status={metrics['status']}`, `reason={metrics.get('reason', 'NONE')}`, "
                    f"`missing_stratum_rate={metrics.get('missing_stratum_rate', 0.0):.4f}`"
                ),
            ]
        )
    (output_dir / "report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8", newline="\n")

    manifest = {
        "schema_version": "procurement-eval-run.v1",
        "generated_utc": datetime.now(UTC).isoformat(),
        "git_sha": _git_head_sha(),
        "config_path": str(config_path.relative_to(ROOT)).replace("\\", "/"),
        "config_sha256": _sha256_file(config_path),
        "corpus_dir": str(cfg["corpus"]["corpus_dir"]),
        "corpus_files": corpus["manifest"]["files"],
        "split": split,
        "arms": arms,
        "model_mode": cfg["model_mode"],
        "calibrated_auto_enabled": cfg["calibrated_auto_enabled"],
        "release_eligible": cfg["release_eligible"],
        "real_llm_matrix_status": "PENDING",
        "real_data_status": "PENDING",
        "fixed_error_probe": fixed_probe,
        "artifact_sha256": {
            "raw_outputs.jsonl": _sha256_file(output_dir / "raw_outputs.jsonl"),
            "case_scores.jsonl": _sha256_file(output_dir / "case_scores.jsonl"),
            "metrics.json": _sha256_file(output_dir / "metrics.json"),
            "per_slice.csv": _sha256_file(output_dir / "per_slice.csv"),
            "errors.jsonl": _sha256_file(output_dir / "errors.jsonl"),
            "latency.json": _sha256_file(output_dir / "latency.json"),
            "cost.json": _sha256_file(output_dir / "cost.json"),
            "report.md": _sha256_file(output_dir / "report.md"),
        },
    }
    (output_dir / "manifest.json").write_text(_canonical_json(manifest), encoding="utf-8", newline="\n")
    return {"manifest": manifest, "metrics": metrics, "latency": latency_out, "cost": cost_out}


def replay_benchmark(output_dir: Path) -> dict[str, Any]:
    """Deterministically re-score raw_outputs.jsonl without invoking any model or adapter."""
    manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    pinned_hashes = manifest.get("artifact_sha256") or {}
    for name in ("raw_outputs.jsonl", "case_scores.jsonl", "metrics.json"):
        actual = _sha256_file(output_dir / name)
        if actual != pinned_hashes.get(name):
            raise ValueError(f"Artifact checksum mismatch during replay for {name}")

    cfg = yaml.safe_load((ROOT / manifest["config_path"]).read_text(encoding="utf-8"))
    corpus = load_and_verify_corpus(ROOT / str(manifest["corpus_dir"]))
    raw_outputs = load_jsonl(output_dir / "raw_outputs.jsonl")
    raw_outputs.sort(key=lambda r: (r["arm"], int(r["repeat_index"]), r["case_id"]))

    recomputed_scores: list[dict] = []
    for raw in raw_outputs:
        cid = str(raw["case_id"])
        score = score_case_output(
            corpus["inputs_by_id"][cid],
            corpus["labels_by_id"][cid],
            raw,
            block_id=corpus["block_by_case"][cid],
            arm=str(raw["arm"]),
            repeat_index=int(raw["repeat_index"]),
            seed=raw.get("seed"),
        )
        recomputed_scores.append(score.to_dict())

    recomputed_scores.sort(key=lambda r: (r["arm"], int(r["repeat_index"]), r["case_id"]))
    recomputed_scores_text = _canonical_jsonl(recomputed_scores)
    if _sha256_bytes(recomputed_scores_text.encode("utf-8")) != pinned_hashes["case_scores.jsonl"]:
        raise AssertionError("Replay case_scores.jsonl digest mismatch against manifest.")

    recomputed_metrics, _, _, _, _ = _compute_metrics_and_summaries(
        recomputed_scores, corpus, cfg, raw_outputs, list(manifest["arms"])
    )
    if _canonical_json(recomputed_metrics) != (output_dir / "metrics.json").read_text(encoding="utf-8"):
        raise AssertionError("Replay metrics.json content mismatch against saved metrics.")

    return {
        "status": "REPLAY_MATCH",
        "split": manifest["split"],
        "arms": manifest["arms"],
        "metrics_sha256": pinned_hashes["metrics.json"],
        "case_scores_sha256": pinned_hashes["case_scores.jsonl"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Procurement AI benchmark runner and replay verifier.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true", help="Run selected benchmark arms.")
    mode.add_argument("--replay", type=Path, help="Replay scorer on saved output_dir without adapters.")
    parser.add_argument("--config", type=Path, default=ROOT / "evaluation/configs/procurement-benchmark.yaml")
    parser.add_argument("--split", default="validation", choices=["train", "calibration", "validation", "test"])
    parser.add_argument("--arms", nargs="+", default=["D0", "W0"])
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/eval/procurement-d0-w0-dev")
    parser.add_argument("--freeze-file", type=Path, default=None)
    parser.add_argument("--review-file", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.replay is not None:
        out_dir = args.replay if args.replay.is_absolute() else ROOT / args.replay
        res = replay_benchmark(out_dir)
        print(json.dumps(res, indent=2))
        return 0

    cfg_path = args.config if args.config.is_absolute() else ROOT / args.config
    out_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    res = run_benchmark(
        config_path=cfg_path,
        split=args.split,
        arms=args.arms,
        output_dir=out_dir,
        freeze_file=args.freeze_file,
        review_file=args.review_file,
    )
    print(json.dumps({"manifest": res["manifest"], "metrics": res["metrics"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
