"""Clustered IPW stratified estimators, Bonferroni bootstrap CIs, cost ratios, and power."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any


def aggregate_case_means(scored_rows: list[dict]) -> dict[tuple[str, str], float]:
    """Average 0/1 task success across repeats/seeds within each (arm, case_id)."""
    buckets: dict[tuple[str, str], list[int]] = defaultdict(list)
    for row in scored_rows:
        if row.get("exploratory_no_certificate"):
            continue
        buckets[(str(row["arm"]), str(row["case_id"]))].append(int(row["success"]))
    return {key: sum(vals) / len(vals) for key, vals in buckets.items()}


def _stratum_frame(sampling_frame: dict) -> dict[str, dict]:
    if not sampling_frame.get("inclusion_probability_known", False):
        raise ValueError("Sampling frame inclusion_probability_known must be true.")
    strata_map: dict[str, dict] = {}
    for entry in sampling_frame.get("strata") or []:
        stratum = str(entry["stratum"])
        pi = float(entry["pi_cluster"])
        if pi <= 0.0:
            raise ValueError(f"Non-positive inclusion probability for stratum {stratum}")
        strata_map[stratum] = {
            "target_bps": int(entry["target_bps"]),
            "pi_cluster": pi,
            "inverse_weight": 1.0 / pi,
        }
    return strata_map


def stratified_ipw_score(
    case_means: dict[tuple[str, str], float],
    case_meta: dict[str, dict],
    sampling_frame: dict,
    arm: str,
) -> tuple[float | None, dict[str, float | None], list[str]]:
    """Compute inverse-probability weighted per-stratum means and weighted overall task success."""
    strata_cfg = _stratum_frame(sampling_frame)
    num: dict[str, float] = defaultdict(float)
    den: dict[str, float] = defaultdict(float)

    for (row_arm, case_id), y in case_means.items():
        if row_arm != arm:
            continue
        meta = case_meta[case_id]
        stratum = str(meta["stratum"])
        if stratum not in strata_cfg:
            continue
        pi_cluster = float(meta.get("pi_cluster", strata_cfg[stratum]["pi_cluster"]))
        if pi_cluster <= 0.0:
            return None, {}, [stratum]
        w = 1.0 / pi_cluster
        num[stratum] += w * y
        den[stratum] += w

    missing_strata: list[str] = []
    per_stratum: dict[str, float | None] = {}
    total_bps = sum(cfg["target_bps"] for cfg in strata_cfg.values())
    if total_bps <= 0:
        raise ValueError("Total stratum target_bps must be positive.")

    weighted_sum = 0.0
    for stratum, cfg in strata_cfg.items():
        if den[stratum] <= 0.0:
            per_stratum[stratum] = None
            if cfg["target_bps"] > 0:
                missing_strata.append(stratum)
        else:
            s_mean = round(num[stratum] / den[stratum], 12)
            per_stratum[stratum] = s_mean
            weighted_sum += (cfg["target_bps"] / float(total_bps)) * s_mean

    if missing_strata:
        return None, per_stratum, sorted(missing_strata)
    return round(weighted_sum, 12), per_stratum, []


def _quantile(sorted_vals: list[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("Cannot compute quantile of empty list")
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _cluster_ipw_eval(
    sampled_blocks: list[str],
    block_rows: dict[str, list[tuple[str, float, float]]],
    strata_cfg: dict[str, dict],
    arms: tuple[str, ...],
    case_means: dict[tuple[str, str], float],
) -> dict[str, float] | None:
    total_bps = sum(cfg["target_bps"] for cfg in strata_cfg.values())
    num: dict[tuple[str, str], float] = defaultdict(float)
    den: dict[str, float] = defaultdict(float)

    for block_id in sampled_blocks:
        for case_id, stratum, w in block_rows[block_id]:
            den[stratum] += w
            for arm in arms:
                y = case_means.get((arm, case_id))
                if y is not None:
                    num[(arm, stratum)] += w * y

    for stratum, cfg in strata_cfg.items():
        if cfg["target_bps"] > 0 and den[stratum] <= 0.0:
            return None

    scores: dict[str, float] = {arm: 0.0 for arm in arms}
    for stratum, cfg in strata_cfg.items():
        if cfg["target_bps"] <= 0:
            continue
        weight = cfg["target_bps"] / float(total_bps)
        for arm in arms:
            scores[arm] += weight * (num[(arm, stratum)] / den[stratum])
    return scores


def paired_cluster_bootstrap(
    scored_rows: list[dict],
    case_meta: dict[str, dict],
    sampling_frame: dict,
    *,
    comparisons: tuple[tuple[str, str], ...] = (("M1", "S1"), ("M1", "D0"), ("S1", "D0")),
    n_resamples: int = 20_000,
    seed: int = 405,
    alpha: float = 0.05,
    missing_limit: float = 0.01,
    bonferroni_k: int | None = None,
) -> dict[str, Any]:
    """Resample independent clusters and compute simultaneous Bonferroni percentile CIs."""
    strata_cfg = _stratum_frame(sampling_frame)
    case_means = aggregate_case_means(scored_rows)
    available_arms = sorted({arm for arm, _ in case_means})

    active_comparisons = [
        (a, b)
        for a, b in comparisons
        if a in available_arms and b in available_arms
    ]
    k_eff = bonferroni_k if bonferroni_k is not None else max(1, len(comparisons))

    point_by_arm: dict[str, float | None] = {}
    per_stratum_by_arm: dict[str, dict[str, float | None]] = {}
    missing_all: set[str] = set()
    for arm in available_arms:
        pt, per_s, missing_s = stratified_ipw_score(case_means, case_meta, sampling_frame, arm)
        point_by_arm[arm] = pt
        per_stratum_by_arm[arm] = per_s
        missing_all.update(missing_s)
    if missing_all:
        return {
            "status": "INCONCLUSIVE",
            "reason": "MISSING_STRATUM_IN_SAMPLE",
            "missing_strata": sorted(missing_all),
            "arms": point_by_arm,
            "per_stratum": per_stratum_by_arm,
            "comparisons": {},
            "bonferroni_k": k_eff,
            "n_resamples": n_resamples,
            "seed": seed,
        }

    block_rows: dict[str, list[tuple[str, str, float]]] = defaultdict(list)
    seen_cases = {cid for _, cid in case_means}
    for case_id in sorted(seen_cases):
        meta = case_meta[case_id]
        stratum = str(meta["stratum"])
        pi = float(meta.get("pi_cluster", strata_cfg[stratum]["pi_cluster"]))
        w = 1.0 / pi
        block_rows[str(meta["block_id"])].append((case_id, stratum, w))

    blocks = sorted(block_rows)
    n_clusters = len(blocks)
    if n_clusters == 0:
        return {
            "status": "INCONCLUSIVE",
            "reason": "NO_CLUSTERS",
            "arms": point_by_arm,
            "per_stratum": per_stratum_by_arm,
            "comparisons": {},
            "bonferroni_k": k_eff,
            "n_resamples": n_resamples,
            "seed": seed,
        }

    if not active_comparisons:
        return {
            "status": "OK",
            "n_clusters": n_clusters,
            "n_resamples": n_resamples,
            "valid_resamples": n_resamples,
            "missing_stratum_resamples": 0,
            "missing_stratum_rate": 0.0,
            "seed": seed,
            "alpha": alpha,
            "bonferroni_k": k_eff,
            "arms": point_by_arm,
            "per_stratum": per_stratum_by_arm,
            "comparisons": {},
        }

    needed_arms = tuple(sorted({a for pair in active_comparisons for a in pair}))
    rng = random.Random(seed)
    diffs: dict[str, list[float]] = {f"{a}-{b}": [] for a, b in active_comparisons}
    missing_resamples = 0

    for _ in range(n_resamples):
        drawn = [blocks[rng.randrange(n_clusters)] for _ in range(n_clusters)]
        eval_scores = _cluster_ipw_eval(drawn, block_rows, strata_cfg, needed_arms, case_means)
        if eval_scores is None:
            missing_resamples += 1
            continue
        for a, b in active_comparisons:
            diffs[f"{a}-{b}"].append(eval_scores[a] - eval_scores[b])

    missing_rate = missing_resamples / float(n_resamples)
    valid_resamples = n_resamples - missing_resamples
    if missing_rate > missing_limit or valid_resamples == 0:
        return {
            "status": "INCONCLUSIVE",
            "reason": "MISSING_STRATUM_RESAMPLE_RATE_EXCEEDED",
            "n_clusters": n_clusters,
            "n_resamples": n_resamples,
            "valid_resamples": valid_resamples,
            "missing_stratum_resamples": missing_resamples,
            "missing_stratum_rate": round(missing_rate, 6),
            "seed": seed,
            "alpha": alpha,
            "bonferroni_k": k_eff,
            "arms": point_by_arm,
            "per_stratum": per_stratum_by_arm,
            "comparisons": {},
        }

    alpha_each = alpha / float(k_eff)
    q_lo = alpha_each / 2.0
    q_hi = 1.0 - alpha_each / 2.0

    comp_out: dict[str, dict[str, float]] = {}
    for a, b in active_comparisons:
        key = f"{a}-{b}"
        vals = sorted(diffs[key])
        pt_a = point_by_arm[a]
        pt_b = point_by_arm[b]
        assert pt_a is not None and pt_b is not None
        comp_out[key] = {
            "delta": round(pt_a - pt_b, 6),
            "ci_low": round(_quantile(vals, q_lo), 6),
            "ci_high": round(_quantile(vals, q_hi), 6),
            "simultaneous_coverage_target": round(1.0 - alpha, 4),
            "alpha_each": round(alpha_each, 6),
        }

    return {
        "status": "OK",
        "n_clusters": n_clusters,
        "n_resamples": n_resamples,
        "valid_resamples": valid_resamples,
        "missing_stratum_resamples": missing_resamples,
        "missing_stratum_rate": round(missing_rate, 6),
        "seed": seed,
        "alpha": alpha,
        "bonferroni_k": k_eff,
        "arms": point_by_arm,
        "per_stratum": per_stratum_by_arm,
        "comparisons": comp_out,
    }


def cost_per_success(total_cost_usd: float | None, success_count: int) -> float | str:
    """Compute USD per successful turn across retries/errors/timeouts, or NA."""
    if total_cost_usd is None or total_cost_usd < 0.0 or success_count <= 0:
        return "NA"
    return round(total_cost_usd / float(success_count), 6)


def cost_ratio(m1_cps: float | str, s1_cps: float | str) -> float | str:
    """Compute M1/S1 cost per success ratio, returning NA when undefined."""
    if isinstance(m1_cps, str) or isinstance(s1_cps, str) or s1_cps <= 0.0:
        return "NA"
    return round(m1_cps / s1_cps, 6)


def _stratum_cluster_allocation(sampling_frame: dict, total_clusters: int) -> dict[str, int]:
    strata = sampling_frame.get("strata") or []
    total_bps = sum(int(s["target_bps"]) for s in strata)
    alloc: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    used = 0
    for s in strata:
        stratum = str(s["stratum"])
        exact = (total_clusters * int(s["target_bps"])) / float(total_bps)
        base = max(1, math.floor(exact))
        alloc[stratum] = base
        used += base
        remainders.append((exact - math.floor(exact), stratum))
    remainders.sort(reverse=True)
    idx = 0
    while used < total_clusters:
        _, stratum = remainders[idx % len(remainders)]
        alloc[stratum] += 1
        used += 1
        idx += 1
    return alloc


def simulate_cluster_power(
    pilot_stratum_stats: dict[str, dict[str, float]],
    sampling_frame: dict,
    *,
    candidate_clusters: tuple[int, ...] = (40, 60, 80, 100, 120, 160),
    planned_m1_s1: float = 0.08,
    planned_m1_d0: float = 0.0,
    s1_d0_margin: float = -0.05,
    attrition_rate: float = 0.0,
    n_sim: int = 200,
    n_boot: int = 400,
    seed: int = 405,
    alpha: float = 0.05,
    target_power: float = 0.80,
    missing_limit: float = 0.01,
) -> dict[str, Any]:
    """Monte Carlo cluster sample-size sizing aligned to the 3-way Bonferroni CI selection rule."""
    if not (0.0 <= attrition_rate < 1.0):
        raise ValueError("attrition_rate must be in [0.0, 1.0)")
    strata_cfg = _stratum_frame(sampling_frame)
    total_bps = sum(cfg["target_bps"] for cfg in strata_cfg.values())
    rng = random.Random(seed)
    alpha_each = alpha / 3.0
    q_lo = alpha_each / 2.0

    results: list[dict[str, Any]] = []
    recommended_eval: int | None = None

    for n_clusters in candidate_clusters:
        alloc = _stratum_cluster_allocation(sampling_frame, n_clusters)
        m1_pass_count = 0
        s1_fallback_count = 0

        for _ in range(n_sim):
            cluster_outcomes: dict[str, list[tuple[int, int, int]]] = {}
            for stratum, k_s in alloc.items():
                stats = pilot_stratum_stats.get(stratum) or {}
                p_d0 = min(0.99, max(0.01, float(stats.get("p_d0", 0.90))))
                p_disagree = min(0.45, max(0.02, float(stats.get("p_disagree", 0.20))))
                p_m1 = min(0.99, max(0.01, p_d0 + planned_m1_d0))
                p_s1 = min(0.99, max(0.01, p_m1 - planned_m1_s1))
                p_both_base = max(
                    max(0.0, p_m1 + p_s1 - 1.0),
                    min(p_m1, p_s1) - 0.5 * p_disagree,
                )
                cluster_outcomes[stratum] = []
                for _c in range(k_s):
                    y_d0 = 1 if rng.random() < p_d0 else 0
                    u = rng.random()
                    if u < p_both_base:
                        y_m1, y_s1 = 1, 1
                    elif u < p_m1:
                        y_m1, y_s1 = 1, 0
                    elif u < p_m1 + p_s1 - p_both_base:
                        y_m1, y_s1 = 0, 1
                    else:
                        y_m1, y_s1 = 0, 0
                    cluster_outcomes[stratum].append((y_d0, y_s1, y_m1))

            pt_d0 = 0.0
            pt_s1 = 0.0
            pt_m1 = 0.0
            for stratum, cfg in strata_cfg.items():
                wt = cfg["target_bps"] / float(total_bps)
                items = cluster_outcomes[stratum]
                pt_d0 += wt * (sum(x[0] for x in items) / len(items))
                pt_s1 += wt * (sum(x[1] for x in items) / len(items))
                pt_m1 += wt * (sum(x[2] for x in items) / len(items))

            boot_m1_s1: list[float] = []
            boot_m1_d0: list[float] = []
            boot_s1_d0: list[float] = []
            missing_boot = 0
            flat_blocks = [
                (stratum, idx)
                for stratum, items in cluster_outcomes.items()
                for idx in range(len(items))
            ]
            total_b = len(flat_blocks)
            for _b in range(n_boot):
                s_sum = {s: [0, 0, 0, 0] for s in strata_cfg}
                for _draw in range(total_b):
                    st, idx = flat_blocks[rng.randrange(total_b)]
                    y0, y1, y2 = cluster_outcomes[st][idx]
                    bucket = s_sum[st]
                    bucket[0] += y0
                    bucket[1] += y1
                    bucket[2] += y2
                    bucket[3] += 1
                if any(s_sum[s][3] == 0 for s in strata_cfg):
                    missing_boot += 1
                    continue
                b_d0 = 0.0
                b_s1 = 0.0
                b_m1 = 0.0
                for st, cfg in strata_cfg.items():
                    wt = cfg["target_bps"] / float(total_bps)
                    cnt = float(s_sum[st][3])
                    b_d0 += wt * (s_sum[st][0] / cnt)
                    b_s1 += wt * (s_sum[st][1] / cnt)
                    b_m1 += wt * (s_sum[st][2] / cnt)
                boot_m1_s1.append(b_m1 - b_s1)
                boot_m1_d0.append(b_m1 - b_d0)
                boot_s1_d0.append(b_s1 - b_d0)

            if (missing_boot / float(n_boot)) > missing_limit or not boot_m1_s1:
                continue
            lcb_m1_s1 = _quantile(sorted(boot_m1_s1), q_lo)
            lcb_m1_d0 = _quantile(sorted(boot_m1_d0), q_lo)
            lcb_s1_d0 = _quantile(sorted(boot_s1_d0), q_lo)

            if (pt_m1 - pt_s1) >= 0.05 and lcb_m1_s1 > 0.0 and lcb_m1_d0 > -0.05:
                m1_pass_count += 1
            if lcb_s1_d0 > s1_d0_margin:
                s1_fallback_count += 1

        joint_power = round(m1_pass_count / float(n_sim), 4)
        fallback_power = round(s1_fallback_count / float(n_sim), 4)
        if recommended_eval is None and joint_power >= target_power:
            recommended_eval = n_clusters
        results.append(
            {
                "eval_clusters": n_clusters,
                "adjusted_clusters_with_attrition": math.ceil(
                    n_clusters / (1.0 - attrition_rate)
                ),
                "per_stratum_eval_clusters": alloc,
                "joint_m1_power": joint_power,
                "fallback_s1_power": fallback_power,
            }
        )

    adjusted_rec = (
        math.ceil(recommended_eval / (1.0 - attrition_rate))
        if recommended_eval is not None
        else None
    )
    return {
        "target_power": target_power,
        "alpha": alpha,
        "bonferroni_k": 3,
        "planned_m1_s1": planned_m1_s1,
        "planned_m1_d0": planned_m1_d0,
        "s1_d0_noninferiority_margin": s1_d0_margin,
        "attrition_rate": attrition_rate,
        "recommended_eval_clusters": recommended_eval,
        "recommended_enrolled_clusters": adjusted_rec,
        "per_stratum_enrolled_clusters": (
            _stratum_cluster_allocation(sampling_frame, adjusted_rec)
            if adjusted_rec is not None
            else None
        ),
        "curve": results,
    }
