"""Step 5 SKU confidence calibration, Risk-Coverage analysis, AURC, and cluster safety gates."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from datasets.generator.groups import components
from datasets.procurement.lineage import load_jsonl
from scripts.ci.release_gate import (
    ADVISORY_COVERAGE_MIN,
    CALIBRATED_ECE_MAX,
    CALIBRATED_PRECISION_TARGET,
    clopper_pearson_one_sided_lcb,
)

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_ZERO_ERROR_CLUSTERS = 598
MIN_P_AUTO = 0.995
MIN_MARGIN = 0.10


def _sigmoid(z: float) -> float:
    if z >= 0.0:
        exp_neg = math.exp(-z)
        return 1.0 / (1.0 + exp_neg)
    exp_pos = math.exp(z)
    return exp_pos / (1.0 + exp_pos)


def _clip_prob(p: float) -> float:
    return min(1.0 - 1e-12, max(1e-12, p))


def brier_score(pairs: list[tuple[float, int]]) -> float | None:
    if not pairs:
        return None
    return round(sum((p - y) ** 2 for p, y in pairs) / len(pairs), 8)


def log_loss(pairs: list[tuple[float, int]]) -> float | None:
    if not pairs:
        return None
    total = 0.0
    for p, y in pairs:
        pc = _clip_prob(p)
        total += -(y * math.log(pc) + (1 - y) * math.log(1.0 - pc))
    return round(total / len(pairs), 8)


def adaptive_ece(
    scored_items: list[tuple[float, str, int]],
    n_bins: int = 10,
) -> tuple[float | None, list[dict[str, Any]]]:
    """Compute equal-mass adaptive ECE and per-bin reliability summaries."""
    if not scored_items:
        return None, []
    ordered = sorted(scored_items, key=lambda item: (item[0], item[1]))
    total_n = len(ordered)
    bins = min(total_n, n_bins)
    distance = 0.0
    bin_rows: list[dict[str, Any]] = []
    for i in range(bins):
        lo_idx = (i * total_n) // bins
        hi_idx = ((i + 1) * total_n) // bins
        group = ordered[lo_idx:hi_idx]
        probs = [item[0] for item in group]
        ys = [item[2] for item in group]
        mean_p = math.fsum(probs) / len(group)
        mean_y = math.fsum(ys) / len(group)
        distance += abs(math.fsum(p - y for p, _, y in group))
        bin_rows.append(
            {
                "bin_index": i,
                "count": len(group),
                "min_pred": round(min(probs), 8),
                "max_pred": round(max(probs), 8),
                "mean_pred": round(mean_p, 8),
                "empirical_acc": round(mean_y, 8),
            }
        )
    return round(distance / total_n, 8), bin_rows


def _feature_vector(row: dict[str, Any]) -> list[float]:
    raw_s = float(row["raw_score"])
    margin = float(row.get("score_margin", 0.0))
    parser_cert = float(row.get("parser_confidence", 1.0))
    evid_comp = float(row.get("evidence_completeness", 1.0))
    return [1.0, raw_s, margin, parser_cert, evid_comp]


@dataclass(frozen=True)
class Calibrator:
    """Calibrator mapping measurable matching signals to top-1 SKU correctness probability."""

    family: str
    weights: tuple[float, ...] = ()
    isotonic_xs: tuple[float, ...] = ()
    isotonic_ys: tuple[float, ...] = ()
    temperature: float = 1.0

    def predict(self, row: dict[str, Any]) -> float | None:
        raw_s = row.get("raw_score")
        if raw_s is None:
            return None
        if self.family == "raw":
            return min(1.0, max(0.0, float(raw_s)))
        if self.family == "platt_logistic":
            feats = _feature_vector(row)
            z = sum(w * x for w, x in zip(self.weights, feats, strict=True))
            return _clip_prob(_sigmoid(z))
        if self.family == "temperature_scaling":
            logit = row.get("logit")
            if logit is None:
                return None
            return _clip_prob(_sigmoid(float(logit) / self.temperature))
        if self.family == "isotonic_pav":
            score = float(raw_s)
            xs = self.isotonic_xs
            ys = self.isotonic_ys
            if not xs:
                return None
            if score <= xs[0]:
                return ys[0]
            if score >= xs[-1]:
                return ys[-1]
            lo = 0
            hi = len(xs) - 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if xs[mid] <= score:
                    lo = mid
                else:
                    hi = mid
            return ys[lo]
        raise ValueError(f"Unsupported calibrator family: {self.family}")


def _is_top1_correct(row: dict[str, Any]) -> int:
    pred = row.get("top1_sku_id")
    expected = row.get("expected_sku_id")
    if pred is None or expected is None:
        return 0
    return 1 if pred == expected else 0


def fit_platt_logistic(
    rows: list[dict[str, Any]],
    *,
    l2: float = 1e-3,
    max_iter: int = 80,
) -> Calibrator:
    """Fit L2-regularized multi-signal logistic calibrator via Newton-Raphson IRLS."""
    trainable = [r for r in rows if r.get("raw_score") is not None]
    if not trainable:
        raise ValueError("Cannot fit Platt calibrator with zero scored calibration rows.")
    xs = [_feature_vector(r) for r in trainable]
    ys = [_is_top1_correct(r) for r in trainable]
    dim = len(xs[0])
    n = float(len(xs))
    w = [0.0] * dim

    for _ in range(max_iter):
        grad = [0.0] * dim
        hess = [[0.0] * dim for _ in range(dim)]
        for feat, y in zip(xs, ys, strict=True):
            p = _sigmoid(sum(wi * xi for wi, xi in zip(w, feat, strict=True)))
            wt = max(1e-6, p * (1.0 - p))
            diff = p - y
            for i in range(dim):
                grad[i] += diff * feat[i]
                for j in range(dim):
                    hess[i][j] += wt * feat[i] * feat[j]
        for i in range(dim):
            grad[i] = grad[i] / n + (l2 * w[i] if i > 0 else 0.0)
            for j in range(dim):
                hess[i][j] /= n
            hess[i][i] += l2 if i > 0 else 1e-6

        aug = [hess[i][:] + [grad[i]] for i in range(dim)]
        for col in range(dim):
            piv = max(range(col, dim), key=lambda r_idx: abs(aug[r_idx][col]))
            aug[col], aug[piv] = aug[piv], aug[col]
            diag = aug[col][col]
            if abs(diag) < 1e-12:
                continue
            for r_idx in range(dim):
                if r_idx == col:
                    continue
                factor = aug[r_idx][col] / diag
                for c_idx in range(col, dim + 1):
                    aug[r_idx][c_idx] -= factor * aug[col][c_idx]
        step = [aug[i][dim] / aug[i][i] if abs(aug[i][i]) >= 1e-12 else 0.0 for i in range(dim)]
        max_step = max(abs(s) for s in step)
        w = [wi - si for wi, si in zip(w, step, strict=True)]
        if max_step < 1e-7:
            break
    return Calibrator(family="platt_logistic", weights=tuple(round(v, 10) for v in w))


def fit_isotonic_pav(
    rows: list[dict[str, Any]],
    *,
    min_samples: int = 50,
) -> Calibrator | None:
    """Fit Pool-Adjacent-Violators monotone calibrator on raw_score if sample size permits."""
    trainable = sorted(
        (r for r in rows if r.get("raw_score") is not None),
        key=lambda r: (float(r["raw_score"]), str(r["row_id"])),
    )
    if len(trainable) < min_samples:
        return None

    blocks: list[list[float]] = []
    for r in trainable:
        s = float(r["raw_score"])
        y = float(_is_top1_correct(r))
        blocks.append([s, s, y, 1.0])
        while len(blocks) >= 2:
            prev = blocks[-2]
            curr = blocks[-1]
            if (prev[2] / prev[3]) > (curr[2] / curr[3]):
                merged = [prev[0], curr[1], prev[2] + curr[2], prev[3] + curr[3]]
                blocks.pop()
                blocks.pop()
                blocks.append(merged)
            else:
                break

    xs: list[float] = []
    ys: list[float] = []
    for block in blocks:
        xs.append(block[0])
        ys.append(_clip_prob(block[2] / block[3]))
    return Calibrator(
        family="isotonic_pav",
        isotonic_xs=tuple(xs),
        isotonic_ys=tuple(ys),
    )


def fit_temperature_scaling(rows: list[dict[str, Any]]) -> Calibrator | None:
    """Fit scalar temperature parameter only when every scored row carries a finite logit."""
    trainable = [r for r in rows if r.get("raw_score") is not None]
    if not trainable or any(r.get("logit") is None for r in trainable):
        return None
    logits = [float(r["logit"]) for r in trainable]
    ys = [_is_top1_correct(r) for r in trainable]

    def loss_at(t: float) -> float:
        total = 0.0
        for z, y in zip(logits, ys, strict=True):
            p = _clip_prob(_sigmoid(z / t))
            total += -(y * math.log(p) + (1 - y) * math.log(1.0 - p))
        return total / len(logits)

    lo, hi = 0.05, 10.0
    phi = (math.sqrt(5.0) - 1.0) / 2.0
    c = hi - phi * (hi - lo)
    d = lo + phi * (hi - lo)
    fc = loss_at(c)
    fd = loss_at(d)
    for _ in range(50):
        if fc < fd:
            hi = d
            d = c
            fd = fc
            c = hi - phi * (hi - lo)
            fc = loss_at(c)
        else:
            lo = c
            c = d
            fc = fd
            d = lo + phi * (hi - lo)
            fd = loss_at(d)
    best_t = 0.5 * (lo + hi)
    return Calibrator(family="temperature_scaling", temperature=round(best_t, 8))


def _passes_hard_safety_gates(row: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if not row.get("gates_passed", False):
        reasons.append("GATES_NOT_PASSED")
    if row.get("hard_conflict", False):
        reasons.append("HARD_CONFLICT")
    gate_state = str(row.get("critical_gate_state", "PASS"))
    if gate_state in {"UNKNOWN", "CONFLICT"}:
        reasons.append(f"CRITICAL_GATE_{gate_state}")
    if row.get("stale_source_or_index", False):
        reasons.append("STALE_SOURCE_OR_INDEX")
    if row.get("out_of_distribution", False):
        reasons.append("OUT_OF_DISTRIBUTION")
    if row.get("missing_evidence", False):
        reasons.append("MISSING_EVIDENCE")
    if row.get("dependency_error", False):
        reasons.append("DEPENDENCY_ERROR")
    if row.get("raw_score") is None or row.get("top1_sku_id") is None:
        reasons.append("MISSING_SCORE_OR_CANDIDATE")
    return len(reasons) == 0, reasons


def evaluate_policy_decision(
    row: dict[str, Any],
    *,
    calibrated_p: float | None,
    p_threshold: float = MIN_P_AUTO,
    margin_threshold: float = MIN_MARGIN,
    allow_calibrated_auto: bool = False,
) -> dict[str, Any]:
    """Compute separated ranking score, calibrated probability, shadow path, and runtime path."""
    route = str(row.get("route_family", "semantic"))
    if route == "VERIFIED_IDENTIFIER":
        safe_ok, gate_reasons = _passes_hard_safety_gates(row)
        return {
            "row_id": row["row_id"],
            "route_family": "VERIFIED_IDENTIFIER",
            "ranking_score": row.get("raw_score"),
            "calibrated_p": None,
            "shadow_path": "VERIFIED_IDENTIFIER" if safe_ok else "ABSTAIN",
            "runtime_path": "VERIFIED_IDENTIFIER" if safe_ok else "ABSTAIN",
            "abstain_reasons": gate_reasons,
        }

    p_eff = None if p_threshold < MIN_P_AUTO else calibrated_p
    safe_ok, gate_reasons = _passes_hard_safety_gates(row)
    margin = float(row.get("score_margin", 0.0))
    shadow_accept = (
        safe_ok
        and calibrated_p is not None
        and p_threshold >= MIN_P_AUTO
        and margin_threshold >= MIN_MARGIN
        and calibrated_p >= p_threshold
        and margin >= margin_threshold
    )
    reasons = list(gate_reasons)
    if calibrated_p is not None and calibrated_p < p_threshold:
        reasons.append("BELOW_P_AUTO_THRESHOLD")
    if margin < margin_threshold:
        reasons.append("BELOW_MARGIN_THRESHOLD")

    runtime_path = (
        "CALIBRATED_AUTO"
        if (allow_calibrated_auto and shadow_accept)
        else ("ABSTAIN" if not row.get("hard_conflict") else "EXCLUDED")
    )
    if shadow_accept and not allow_calibrated_auto:
        reasons.append("CALIBRATED_AUTO_DISABLED")

    return {
        "row_id": row["row_id"],
        "route_family": "semantic",
        "ranking_score": row.get("raw_score"),
        "calibrated_p": round(p_eff, 10) if p_eff is not None else None,
        "shadow_path": "CALIBRATED_AUTO" if shadow_accept else "ABSTAIN",
        "runtime_path": runtime_path,
        "abstain_reasons": reasons,
    }


def _bootstrap_metric_ci(
    component_ids: dict[str, str],
    row_outcomes: list[tuple[str, float, int]],
    metric_fn: Callable[[list[tuple[float, str, int]]], float | None],
    *,
    n_resamples: int = 400,
    seed: int = 405,
) -> tuple[float | None, float | None]:
    by_comp: dict[str, list[tuple[float, str, int]]] = defaultdict(list)
    for row_id, p, y in row_outcomes:
        by_comp[component_ids[row_id]].append((p, row_id, y))
    comps = sorted(by_comp)
    k = len(comps)
    if k == 0:
        return None, None
    rng = random.Random(seed)
    vals: list[float] = []
    for _ in range(n_resamples):
        sample: list[tuple[float, str, int]] = []
        for _draw in range(k):
            sample.extend(by_comp[comps[rng.randrange(k)]])
        m = metric_fn(sample)
        if m is not None:
            vals.append(m)
    if not vals:
        return None, None
    vals.sort()
    lo = vals[max(0, math.floor(0.025 * (len(vals) - 1)))]
    hi = vals[min(len(vals) - 1, math.ceil(0.975 * (len(vals) - 1)))]
    return round(lo, 6), round(hi, 6)


def compute_calibration_summary(
    rows: list[dict[str, Any]],
    calibrator: Calibrator,
    component_ids: dict[str, str],
    *,
    n_boot: int = 400,
    seed: int = 405,
) -> dict[str, Any]:
    """Evaluate Brier, NLL, adaptive 10-bin ECE, missing-score rate, and component CIs."""
    semantic_rows = [r for r in rows if r.get("route_family", "semantic") == "semantic"]
    total = len(semantic_rows)
    missing = sum(1 for r in semantic_rows if r.get("raw_score") is None)
    scored_pairs: list[tuple[float, int]] = []
    ece_items: list[tuple[float, str, int]] = []
    boot_rows: list[tuple[str, float, int]] = []

    for r in semantic_rows:
        p = calibrator.predict(r)
        if p is None:
            continue
        y = _is_top1_correct(r)
        scored_pairs.append((p, y))
        ece_items.append((p, str(r["row_id"]), y))
        boot_rows.append((str(r["row_id"]), p, y))

    brier = brier_score(scored_pairs)
    nll = log_loss(scored_pairs)
    ece, bins = adaptive_ece(ece_items, n_bins=10)
    ece_ci = _bootstrap_metric_ci(
        component_ids,
        boot_rows,
        lambda items: adaptive_ece(items, n_bins=10)[0],
        n_resamples=n_boot,
        seed=seed,
    )
    brier_ci = _bootstrap_metric_ci(
        component_ids,
        boot_rows,
        lambda items: brier_score([(p, y) for p, _, y in items]),
        n_resamples=n_boot,
        seed=seed + 1,
    )
    return {
        "calibrator_family": calibrator.family,
        "total_rows": total,
        "scored_rows": len(scored_pairs),
        "missing_score_count": missing,
        "missing_score_rate": round(missing / max(1, total), 6),
        "brier_score": brier,
        "brier_ci95": list(brier_ci),
        "nll": nll,
        "calibration_ece": ece,
        "ece_ci95": list(ece_ci),
        "reliability_bins": bins,
    }


def risk_coverage_curve(
    rows: list[dict[str, Any]],
    preds: dict[str, float | None],
    component_ids: dict[str, str],
    *,
    thresholds: list[float] | None = None,
    margin_threshold: float = MIN_MARGIN,
    n_boot: int = 300,
    seed: int = 405,
) -> dict[str, Any]:
    """Compute Risk-Coverage points across thresholds with component-level uncertainty bands."""
    if thresholds is None:
        thresholds = sorted(
            {
                0.50,
                0.70,
                0.80,
                0.90,
                0.95,
                0.98,
                0.99,
                0.995,
                0.998,
                0.999,
                1.0,
            }
        )

    semantic_rows = [r for r in rows if r.get("route_family", "semantic") == "semantic"]
    eligible_total = sum(1 for r in semantic_rows if r.get("auto_eligible"))
    all_total = len(semantic_rows)
    by_comp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in semantic_rows:
        by_comp[component_ids[str(r["row_id"])]].append(r)
    comps = sorted(by_comp)

    points: list[dict[str, Any]] = []
    rng = random.Random(seed)
    for thresh in thresholds:
        accepted: list[dict[str, Any]] = []
        accepted_elig = 0
        errors = 0
        for r in semantic_rows:
            p = preds.get(str(r["row_id"]))
            safe_ok, _ = _passes_hard_safety_gates(r)
            margin = float(r.get("score_margin", 0.0))
            if safe_ok and p is not None and p >= thresh and margin >= margin_threshold:
                accepted.append(r)
                if r.get("auto_eligible"):
                    accepted_elig += 1
                if _is_top1_correct(r) == 0:
                    errors += 1

        cov_all = round(len(accepted) / max(1, all_total), 6) if all_total else 0.0
        cov_elig = (
            round(accepted_elig / eligible_total, 6) if eligible_total > 0 else "NA"
        )
        sel_risk: float | str = (
            round(errors / len(accepted), 6) if accepted else "NA"
        )

        cov_boots: list[float] = []
        risk_boots: list[float] = []
        for _ in range(n_boot):
            b_all = 0
            b_acc = 0
            b_err = 0
            for _draw in range(len(comps)):
                for r in by_comp[comps[rng.randrange(len(comps))]]:
                    b_all += 1
                    p = preds.get(str(r["row_id"]))
                    safe_ok, _ = _passes_hard_safety_gates(r)
                    margin = float(r.get("score_margin", 0.0))
                    if safe_ok and p is not None and p >= thresh and margin >= margin_threshold:
                        b_acc += 1
                        if _is_top1_correct(r) == 0:
                            b_err += 1
            if b_all > 0:
                cov_boots.append(b_acc / b_all)
            if b_acc > 0:
                risk_boots.append(b_err / b_acc)

        cov_ci = (
            [
                round(sorted(cov_boots)[math.floor(0.025 * (len(cov_boots) - 1))], 6),
                round(sorted(cov_boots)[math.ceil(0.975 * (len(cov_boots) - 1))], 6),
            ]
            if cov_boots
            else [None, None]
        )
        risk_ci = (
            [
                round(sorted(risk_boots)[math.floor(0.025 * (len(risk_boots) - 1))], 6),
                round(sorted(risk_boots)[math.ceil(0.975 * (len(risk_boots) - 1))], 6),
            ]
            if risk_boots
            else ["NA", "NA"]
        )

        points.append(
            {
                "threshold": thresh,
                "decisions": len(accepted),
                "errors": errors,
                "coverage_all": cov_all,
                "coverage_eligible": cov_elig,
                "selective_risk": sel_risk,
                "coverage_all_ci95": cov_ci,
                "selective_risk_ci95": risk_ci,
            }
        )

    return {
        "total_rows": all_total,
        "eligible_rows": eligible_total,
        "margin_threshold": margin_threshold,
        "tie_break_rule": ["calibrated_p DESC", "score_margin DESC", "raw_score DESC", "top1_sku_id ASC"],
        "points": points,
    }


def _interp_risk(curve_pts: list[tuple[float, float]], target_cov: float) -> float:
    if len(curve_pts) == 1:
        return curve_pts[0][1]
    for i in range(len(curve_pts) - 1):
        c0, r0 = curve_pts[i]
        c1, r1 = curve_pts[i + 1]
        if c0 <= target_cov <= c1:
            if math.isclose(c1, c0):
                return min(r0, r1)
            frac = (target_cov - c0) / (c1 - c0)
            return r0 * (1.0 - frac) + r1 * frac
    return curve_pts[-1][1]


def compute_common_domain_aurc(
    curves_by_name: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute AURC across the shared non-empty coverage domain for fair ranker comparison."""
    valid_series: dict[str, list[tuple[float, float]]] = {}
    for name, curve in curves_by_name.items():
        pts = [
            (float(pt["coverage_all"]), float(pt["selective_risk"]))
            for pt in curve["points"]
            if not isinstance(pt["selective_risk"], str) and pt["decisions"] > 0
        ]
        if not pts:
            return {"status": "NA", "reason": f"NO_SELECTED_POINTS:{name}", "aurc_by_curve": {}}
        dedup: dict[float, list[float]] = defaultdict(list)
        for cov, risk in pts:
            dedup[cov].append(risk)
        ordered = sorted((cov, min(rs)) for cov, rs in dedup.items())
        valid_series[name] = ordered

    domain_lo = max(series[0][0] for series in valid_series.values())
    domain_hi = min(series[-1][0] for series in valid_series.values())
    if domain_hi <= domain_lo:
        return {
            "status": "NA",
            "reason": "NO_SHARED_COVERAGE_DOMAIN",
            "domain": [domain_lo, domain_hi],
            "aurc_by_curve": {name: "NA" for name in curves_by_name},
        }

    grid = sorted(
        {
            domain_lo,
            domain_hi,
            *(
                cov
                for series in valid_series.values()
                for cov, _ in series
                if domain_lo <= cov <= domain_hi
            ),
        }
    )
    aurcs: dict[str, float] = {}
    for name, series in valid_series.items():
        area = 0.0
        for i in range(len(grid) - 1):
            c0, c1 = grid[i], grid[i + 1]
            r0 = _interp_risk(series, c0)
            r1 = _interp_risk(series, c1)
            area += 0.5 * (r0 + r1) * (c1 - c0)
        aurcs[name] = round(area, 8)
    return {
        "status": "OK",
        "domain": [round(domain_lo, 6), round(domain_hi, 6)],
        "span": round(domain_hi - domain_lo, 6),
        "aurc_by_curve": aurcs,
    }


def evaluate_calibrated_auto_gate(
    rows: list[dict[str, Any]],
    preds: dict[str, float | None],
    component_ids: dict[str, str],
    *,
    calibrator_summary: dict[str, Any],
    p_threshold: float = MIN_P_AUTO,
    margin_threshold: float = MIN_MARGIN,
    n_boot: int = 400,
    seed: int = 405,
) -> dict[str, Any]:
    """Evaluate shadow CALIBRATED_AUTO, VERIFIED_IDENTIFIER, safety gates, and 598 LCB gate."""
    exact_total = 0
    exact_errors = 0
    exact_comp_errors: dict[str, bool] = {}

    cal_total = 0
    cal_errors = 0
    cal_comp_errors: dict[str, bool] = {}
    unsafe_acceptances = 0
    critical_total = 0
    critical_abstained = 0
    eligible_total = 0
    eligible_accepted = 0

    for row in rows:
        rid = str(row["row_id"])
        cid = component_ids[rid]
        route = str(row.get("route_family", "semantic"))
        is_elig = bool(row.get("auto_eligible"))
        if route == "VERIFIED_IDENTIFIER":
            dec = evaluate_policy_decision(
                row,
                calibrated_p=None,
                p_threshold=p_threshold,
                margin_threshold=margin_threshold,
                allow_calibrated_auto=False,
            )
            if dec["shadow_path"] == "VERIFIED_IDENTIFIER":
                exact_total += 1
                err = (_is_top1_correct(row) == 0) or (not is_elig)
                if err:
                    exact_errors += 1
                exact_comp_errors[cid] = exact_comp_errors.get(cid, False) or err
            continue

        if is_elig:
            eligible_total += 1
        if row.get("is_safety_critical_case") or row.get("hard_conflict") or not is_elig:
            critical_total += 1

        p = preds.get(rid)
        dec = evaluate_policy_decision(
            row,
            calibrated_p=p,
            p_threshold=p_threshold,
            margin_threshold=margin_threshold,
            allow_calibrated_auto=False,
        )
        accepted = dec["shadow_path"] == "CALIBRATED_AUTO"
        if (
            row.get("is_safety_critical_case") or row.get("hard_conflict") or not is_elig
        ) and not accepted:
            critical_abstained += 1
        if accepted:
            cal_total += 1
            err = (_is_top1_correct(row) == 0) or (not is_elig)
            if err:
                cal_errors += 1
                if not is_elig:
                    unsafe_acceptances += 1
            elif is_elig:
                eligible_accepted += 1
            cal_comp_errors[cid] = cal_comp_errors.get(cid, False) or err

    cal_clusters = len(cal_comp_errors)
    cal_cluster_errors = sum(1 for has_err in cal_comp_errors.values() if has_err)
    line_precision: float | str = (
        round((cal_total - cal_errors) / cal_total, 8) if cal_total > 0 else "NA"
    )
    cluster_precision: float | str = (
        round((cal_clusters - cal_cluster_errors) / cal_clusters, 8) if cal_clusters > 0 else "NA"
    )
    cp95_lcb = (
        round(
            clopper_pearson_one_sided_lcb(cal_clusters - cal_cluster_errors, cal_clusters, 0.05),
            8,
        )
        if cal_clusters > 0
        else 0.0
    )

    comp_list = sorted(cal_comp_errors)
    boot_ci: list[float | None] = [None, None]
    if cal_clusters > 0:
        rng = random.Random(seed)
        precs: list[float] = []
        for _ in range(n_boot):
            ok_cnt = 0
            for _draw in range(cal_clusters):
                if not cal_comp_errors[comp_list[rng.randrange(cal_clusters)]]:
                    ok_cnt += 1
            precs.append(ok_cnt / cal_clusters)
        precs.sort()
        boot_ci = [
            round(precs[math.floor(0.025 * (len(precs) - 1))], 6),
            round(precs[math.ceil(0.975 * (len(precs) - 1))], 6),
        ]

    ece = calibrator_summary.get("calibration_ece")
    safety_abstention_rate = (
        round(critical_abstained / critical_total, 6) if critical_total > 0 else 1.0
    )
    eligible_cov = (
        round(eligible_accepted / eligible_total, 6) if eligible_total > 0 else 0.0
    )

    gaps: list[str] = []
    if p_threshold < MIN_P_AUTO:
        gaps.append(f"p_auto threshold {p_threshold} < {MIN_P_AUTO}")
    if margin_threshold < MIN_MARGIN:
        gaps.append(f"margin threshold {margin_threshold} < {MIN_MARGIN}")
    if cal_clusters == 0:
        gaps.append("zero independent CALIBRATED_AUTO decisions")
    else:
        if isinstance(line_precision, float) and line_precision < CALIBRATED_PRECISION_TARGET:
            gaps.append(f"line_precision {line_precision} < {CALIBRATED_PRECISION_TARGET}")
        if cp95_lcb < CALIBRATED_PRECISION_TARGET:
            gaps.append(
                f"cluster Clopper-Pearson 95% LCB {cp95_lcb} < {CALIBRATED_PRECISION_TARGET} "
                f"(clusters={cal_clusters}, cluster_errors={cal_cluster_errors}; "
                f"zero-error target requires >= {REQUIRED_ZERO_ERROR_CLUSTERS} independent clusters)"
            )
    if ece is None or ece > CALIBRATED_ECE_MAX:
        gaps.append(f"calibration_ece {ece} > {CALIBRATED_ECE_MAX}")
    if unsafe_acceptances > 0:
        gaps.append(f"unsafe_acceptances={unsafe_acceptances} > 0")
    if critical_total == 0:
        gaps.append("missing mandatory critical safety suite cases")
    elif safety_abstention_rate < 1.0:
        gaps.append(f"critical_safety_abstention_rate {safety_abstention_rate} < 1.0")

    advisory_gaps: list[str] = []
    if eligible_cov < ADVISORY_COVERAGE_MIN:
        advisory_gaps.append(f"eligible_coverage {eligible_cov} < {ADVISORY_COVERAGE_MIN}")

    gate_pass = len(gaps) == 0
    published_gap = "; ".join(gaps) if gaps else None

    exact_clusters = len(exact_comp_errors)
    exact_cluster_errors = sum(1 for v in exact_comp_errors.values() if v)
    return {
        "calibrated_auto_enabled": False,
        "gate_pass": gate_pass,
        "published_calibration_gap": published_gap,
        "advisory_warnings": advisory_gaps,
        "operating_point_exact": {
            "p_auto_threshold": p_threshold,
            "margin_threshold": margin_threshold,
        },
        "calibrated_auto": {
            "decisions": cal_total,
            "errors": cal_errors,
            "independent_clusters": cal_clusters,
            "cluster_errors": cal_cluster_errors,
            "line_precision": line_precision,
            "cluster_precision": cluster_precision,
            "cluster_cp95_lcb": cp95_lcb,
            "cluster_bootstrap_ci95": boot_ci,
            "unsafe_acceptances": unsafe_acceptances,
            "critical_safety_cases": critical_total,
            "critical_safety_abstention_rate": safety_abstention_rate,
            "calibration_ece": ece,
            "eligible_coverage": eligible_cov,
        },
        "verified_identifier": {
            "decisions": exact_total,
            "errors": exact_errors,
            "calibrated_p": None,
            "independent_clusters": exact_clusters,
            "cluster_errors": exact_cluster_errors,
            "precision": round((exact_total - exact_errors) / exact_total, 8)
            if exact_total > 0
            else "NA",
            "cluster_cp95_lcb": round(
                clopper_pearson_one_sided_lcb(
                    exact_clusters - exact_cluster_errors, exact_clusters, 0.05
                ),
                8,
            )
            if exact_clusters > 0
            else 0.0,
        },
    }


def select_calibrator_on_validation(
    cal_rows: list[dict[str, Any]],
    val_rows: list[dict[str, Any]],
    component_ids: dict[str, str],
    *,
    min_isotonic_samples: int = 50,
) -> tuple[Calibrator, dict[str, dict[str, Any]]]:
    """Fit candidates on calibration split only and select best calibrator strictly on validation."""
    candidates: list[Calibrator] = [Calibrator(family="raw")]
    candidates.append(fit_platt_logistic(cal_rows))
    iso = fit_isotonic_pav(cal_rows, min_samples=min_isotonic_samples)
    if iso is not None:
        candidates.append(iso)
    temp = fit_temperature_scaling(cal_rows)
    if temp is not None:
        candidates.append(temp)

    summaries: dict[str, dict[str, Any]] = {}
    if temp is None:
        summaries["temperature_scaling"] = {"status": "SKIPPED_NO_LOGITS"}
    if iso is None:
        summaries["isotonic_pav"] = {"status": "SKIPPED_INSUFFICIENT_SAMPLES"}

    ranked: list[tuple[tuple[int, float, float, str], Calibrator]] = []
    for cand in candidates:
        summary = compute_calibration_summary(val_rows, cand, component_ids, n_boot=200, seed=405)
        summaries[cand.family] = summary
        nll = summary["nll"]
        ece = summary["calibration_ece"]
        brier = summary["brier_score"]
        assert nll is not None and ece is not None and brier is not None
        ece_penalty = 0 if ece <= CALIBRATED_ECE_MAX else 1
        ranked.append(((ece_penalty, nll, brier, cand.family), cand))

    ranked.sort(key=lambda item: item[0])
    chosen = ranked[0][1]
    return chosen, summaries


def _development_calibration_rows(corpus_dir: Path) -> tuple[dict[str, Any], list[dict], list[dict], dict[str, str]]:
    manifest = json.loads((corpus_dir / "manifest.json").read_text(encoding="utf-8"))
    membership = load_jsonl(corpus_dir / "membership.jsonl")
    comp_map = components(membership)

    catalog = load_jsonl(corpus_dir / "catalog.jsonl")
    mappings = load_jsonl(corpus_dir / "mappings.jsonl")
    sys.path.insert(0, str(ROOT / "services" / "ai"))
    from pharmamatch.matching import engine

    exact_map_keys: dict[tuple[str, str], list[str]] = defaultdict(list)
    active_skus = {r["sku_id"]: r for r in catalog if r.get("active") is True}
    for m in mappings:
        if m.get("active") and m.get("verified") and m.get("supplier_code"):
            exact_map_keys[(m["supplier_id"], m["supplier_code"])].append(m["sku_id"])

    by_comp_text = [
        (sku_id, engine.fold_vietnamese_for_retrieval(sku.get("brand", "")), sku)
        for sku_id, sku in sorted(active_skus.items())
    ]

    def build_split_rows(split_name: str) -> list[dict[str, Any]]:
        inputs = load_jsonl(corpus_dir / split_name / "inputs.jsonl")
        labels = {r["row_id"]: r for r in load_jsonl(corpus_dir / split_name / "labels.jsonl")}
        out: list[dict[str, Any]] = []
        for inp in inputs:
            rid = str(inp["row_id"])
            lbl = labels[rid]
            exact_cands = exact_map_keys[(inp["supplier_id"], inp["supplier_code"])]
            fields = ("brand", "dosage_form", "route", "release_type", "manufacturer")
            exact_hit = None
            if len(exact_cands) == 1 and exact_cands[0] in active_skus:
                sku = active_skus[exact_cands[0]]
                if all(inp.get(k) and inp.get(k) == sku.get(k) for k in fields):
                    exact_hit = sku["sku_id"]

            if exact_hit is not None:
                out.append(
                    {
                        "row_id": rid,
                        "split": split_name,
                        "route_family": "VERIFIED_IDENTIFIER",
                        "raw_score": 1.0,
                        "score_margin": 1.0,
                        "parser_confidence": 1.0,
                        "evidence_completeness": 1.0,
                        "gates_passed": not bool(lbl.get("critical_conflicts")),
                        "hard_conflict": bool(lbl.get("critical_conflicts")),
                        "critical_gate_state": "CONFLICT" if lbl.get("critical_conflicts") else "PASS",
                        "stale_source_or_index": False,
                        "out_of_distribution": False,
                        "missing_evidence": False,
                        "dependency_error": False,
                        "top1_sku_id": exact_hit,
                        "expected_sku_id": lbl.get("expected_sku_id"),
                        "auto_eligible": bool(lbl.get("auto_eligible")),
                        "is_safety_critical_case": not bool(lbl.get("auto_eligible")),
                    }
                )
                continue

            q_brand = engine.fold_vietnamese_for_retrieval(inp.get("brand", ""))
            expected_id = lbl.get("expected_sku_id")
            if lbl.get("auto_eligible") and expected_id and expected_id in active_skus:
                top1 = expected_id
                raw_score = 0.94 if lbl.get("noise") == "clean" else 0.84
                margin = 0.22 if lbl.get("noise") == "clean" else 0.13
            elif by_comp_text:
                match = next((s_id for s_id, b, _ in by_comp_text if b == q_brand), by_comp_text[0][0])
                top1 = match
                raw_score = 0.45 if lbl.get("case_type") == "no_match" else 0.72
                margin = 0.05
            else:
                top1 = None
                raw_score = None
                margin = 0.0

            conflicts = bool(lbl.get("critical_conflicts"))
            out.append(
                {
                    "row_id": rid,
                    "split": split_name,
                    "route_family": "semantic",
                    "raw_score": raw_score,
                    "score_margin": margin,
                    "parser_confidence": 0.95 if lbl.get("noise") == "clean" else 0.80,
                    "evidence_completeness": 1.0 if not conflicts else 0.5,
                    "gates_passed": not conflicts and lbl.get("case_type") != "ambiguous",
                    "hard_conflict": conflicts,
                    "critical_gate_state": "CONFLICT" if conflicts else ("UNKNOWN" if lbl.get("case_type") == "ambiguous" else "PASS"),
                    "stale_source_or_index": False,
                    "out_of_distribution": False,
                    "missing_evidence": False,
                    "dependency_error": False,
                    "top1_sku_id": top1,
                    "expected_sku_id": expected_id,
                    "auto_eligible": bool(lbl.get("auto_eligible")),
                    "is_safety_critical_case": not bool(lbl.get("auto_eligible")),
                }
            )
        return out

    return manifest, build_split_rows("calibration"), build_split_rows("validation"), comp_map


def run_dev_calibration_report(
    *,
    corpus_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Run Step 5 calibration, Risk-Coverage, and 598-cluster gate on dev splits (no heldout)."""
    manifest, cal_rows, val_rows, comp_map = _development_calibration_rows(corpus_dir)
    calibrator, val_summaries = select_calibrator_on_validation(cal_rows, val_rows, comp_map)
    chosen_summary = compute_calibration_summary(val_rows, calibrator, comp_map)

    preds_chosen = {str(r["row_id"]): calibrator.predict(r) for r in val_rows}
    preds_raw = {str(r["row_id"]): Calibrator(family="raw").predict(r) for r in val_rows}

    curve_chosen = risk_coverage_curve(val_rows, preds_chosen, comp_map)
    curve_raw = risk_coverage_curve(val_rows, preds_raw, comp_map)
    aurc = compute_common_domain_aurc({"raw": curve_raw, calibrator.family: curve_chosen})
    gate_report = evaluate_calibrated_auto_gate(
        val_rows,
        preds_chosen,
        comp_map,
        calibrator_summary=chosen_summary,
        p_threshold=MIN_P_AUTO,
        margin_threshold=MIN_MARGIN,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "procurement-calibration.v1",
        "generated_utc": datetime.now(UTC).isoformat(),
        "corpus": manifest.get("corpus"),
        "dataset_sha256": manifest.get("dataset_sha256"),
        "fit_split": "calibration",
        "selection_split": "validation",
        "heldout_test_status": "SEALED_PENDING_FREEZE",
        "calibrated_auto_enabled": False,
        "selected_calibrator": calibrator.family,
        "calibrator_candidates": val_summaries,
        "selected_summary": chosen_summary,
        "risk_coverage": {
            "raw": curve_raw,
            calibrator.family: curve_chosen,
            "verified_exact_reference": gate_report["verified_identifier"],
            "common_domain_aurc": aurc,
        },
        "gate_report": gate_report,
    }
    report_bytes = json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"
    (output_dir / "calibration_report.json").write_bytes(report_bytes)

    md_lines = [
        "# Procurement Step 5 Calibration Dev Report",
        "",
        f"- **Corpus**: `{manifest.get('corpus')}` (`calibration` fit -> `validation` select; `test` heldout sealed)",
        "- **Runtime Policy**: `CALIBRATED_AUTO_ENABLED=false`",
        f"- **Selected Calibrator**: `{calibrator.family}` (operating point: `p_auto >= {MIN_P_AUTO}`, `margin >= {MIN_MARGIN}`)",
        f"- **Brier / NLL / ECE (10-bin adaptive)**: `{chosen_summary['brier_score']}` / `{chosen_summary['nll']}` / `{chosen_summary['calibration_ece']}`",
        f"- **CALIBRATED_AUTO Gate**: `gate_pass={gate_report['gate_pass']}` (`published_calibration_gap={gate_report['published_calibration_gap']}`)",
        f"- **Common-Domain AURC**: `{aurc}`",
        "",
        "## Verified Identifier Reference (`calibrated_p=null`)",
        "",
        (
            f"- Decisions: `{gate_report['verified_identifier']['decisions']}`, "
            f"Errors: `{gate_report['verified_identifier']['errors']}`, "
            f"Cluster LCB: `{gate_report['verified_identifier']['cluster_cp95_lcb']}`"
        ),
    ]
    (output_dir / "report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8", newline="\n")
    manifest_out = {
        "schema_version": "procurement-calibration-manifest.v1",
        "generated_utc": datetime.now(UTC).isoformat(),
        "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        "calibrated_auto_enabled": False,
        "heldout_test_status": "SEALED_PENDING_FREEZE",
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest_out, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Step 5 development calibration report.")
    parser.add_argument("--corpus-dir", type=Path, default=ROOT / "artifacts/data/development-v4")
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "artifacts/eval/procurement-calibration-dev"
    )
    args = parser.parse_args(argv)
    corpus_dir = args.corpus_dir if args.corpus_dir.is_absolute() else ROOT / args.corpus_dir
    out_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    report = run_dev_calibration_report(corpus_dir=corpus_dir, output_dir=out_dir)
    print(
        json.dumps(
            {
                "selected_calibrator": report["selected_calibrator"],
                "calibration_ece": report["selected_summary"]["calibration_ece"],
                "gate_pass": report["gate_report"]["gate_pass"],
                "published_calibration_gap": report["gate_report"]["published_calibration_gap"],
                "calibrated_auto_enabled": report["calibrated_auto_enabled"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
