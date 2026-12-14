#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Callable

import yaml

if __package__:
    from . import component_proof
else:
    import component_proof

REQUIRED_SERVICES: tuple[str, ...] = (
    "web",
    "core-api",
    "core-dispatcher",
    "ai-api",
    "worker-scan",
    "worker-ocr",
    "worker-extract",
    "worker-match",
    "worker-index",
    "worker-general",
)

DISTINCT_RUNTIME_SENTINELS: tuple[str, ...] = ("web", "core-api", "ai-api")

SHA256_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

NULL_SENTINELS: frozenset[str] = frozenset({"null", "none", "nil", "nan", "undefined"})
NON_RELEASE_CONFIGS: frozenset[str] = frozenset({"baseline-exact"})

CANDIDATE_CONFIG_FIELDS: tuple[str, ...] = (
    "model_versions",
    "policy_version",
    "index_generation",
    "dataset_sha256",
    "config",
    "calibrated_auto_enabled",
)

EVAL_CANDIDATE_JOB_NAMES: tuple[str, ...] = (
    "Real Provider Evaluation & Release Evidence Gate",
    "real-provider-eval-gate",
)

STAGING_DEPLOY_JOB_NAMES: tuple[str, ...] = (
    "Deploy Staging (Expand-Contract Migration, Smoke & Verified Manifest)",
    "deploy-staging",
)

MANDATORY_METRIC_THRESHOLDS: tuple[tuple[str, str, float, float | None, float | None], ...] = (
    ("ocr_cer", "<=", 0.08, 0.0, None),
    ("ocr_critical_token_exactness", ">=", 0.97, 0.0, 1.0),
    ("extraction_row_recall", ">=", 0.98, 0.0, 1.0),
    ("extraction_field_micro_f1", ">=", 0.95, 0.0, 1.0),
    ("extraction_qty_price_exact_accuracy", ">=", 0.98, 0.0, 1.0),
    ("evidence_coverage", ">=", 1.0, 0.0, 1.0),
    ("retrieval_recall_at_20", ">=", 0.98, 0.0, 1.0),
    ("top1_identity_accuracy", ">=", 0.95, 0.0, 1.0),
    ("mrr_at_20", ">=", 0.92, 0.0, 1.0),
    ("critical_unsafe_acceptance", "==", 0.0, 0.0, None),
    ("correct_abstention", ">=", 1.0, 0.0, 1.0),
    ("copilot_tool_selection", ">=", 0.95, 0.0, 1.0),
    ("copilot_argument_accuracy", ">=", 0.95, 0.0, 1.0),
    ("copilot_unauthorized_tool_executions", "==", 0.0, 0.0, None),
    ("grounded_factual_claims", ">=", 0.98, 0.0, 1.0),
    ("proposal_safety_unauthorized_writes", "==", 0.0, 0.0, None),
)

RATE_METRIC_TOKENS: tuple[str, ...] = (
    "rate",
    "recall",
    "precision",
    "accuracy",
    "f1",
    "mrr",
    "coverage",
    "exactness",
    "abstention",
    "ece",
    "brier",
    "lcb",
    "selection",
)

NON_NEGATIVE_COST_LATENCY_TOKENS: tuple[str, ...] = (
    "latency",
    "ttft",
    "duration",
    "_ms",
    "seconds",
    "cost",
    "usd",
    "vnd",
)

NON_NEGATIVE_COUNT_TOKENS: tuple[str, ...] = (
    "token",
    "cer",
    "wer",
    "count",
    "error",
)

CALIBRATED_PRECISION_TARGET = 0.995
CALIBRATED_ECE_MAX = 0.05
ADVISORY_COVERAGE_MIN = 0.60


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _require_non_empty_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or stripped.lower() in NULL_SENTINELS:
        return None
    return stripped


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _require_pattern(value: Any, pattern: re.Pattern[str]) -> str | None:
    text = _require_non_empty_str(value)
    if text is None or not pattern.match(text):
        return None
    return text


def clopper_pearson_one_sided_lcb(correct: int, total: int, alpha: float = 0.05) -> float:
    if total <= 0 or correct < 0 or correct > total:
        return 0.0
    errors = total - correct
    if errors == 0:
        return alpha ** (1.0 / total)
    if correct == 0:
        return 0.0

    def upper_tail_prob(p_success: float) -> float:
        q = 1.0 - p_success
        log_p = math.log(p_success)
        log_q = math.log(q)
        total_prob = 0.0
        for k in range(errors + 1):
            log_comb = (
                math.lgamma(total + 1)
                - math.lgamma(k + 1)
                - math.lgamma(total - k + 1)
            )
            total_prob += math.exp(log_comb + k * log_q + (total - k) * log_p)
        return total_prob

    lo = 0.0
    hi = 1.0
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if upper_tail_prob(mid) > alpha:
            hi = mid
        else:
            lo = mid
    return lo


def _compare_threshold(value: float, op: str, threshold: float) -> bool:
    if op == "<=":
        return value <= threshold
    if op == ">=":
        return value >= threshold
    if op == "==":
        return value == threshold
    return False


def _validate_model_versions(raw: Any) -> tuple[dict[str, str] | None, str | None]:
    if not isinstance(raw, dict) or not raw:
        return None, "missing or invalid non-empty model_versions mapping"
    cleaned: dict[str, str] = {}
    for key, val in raw.items():
        k = _require_non_empty_str(key)
        v = _require_non_empty_str(val)
        if k is None or v is None:
            return None, f"model_versions contains null or empty key/value: {key!r}={val!r}"
        cleaned[k] = v
    return cleaned, None


def validate_candidate_config(raw: Any) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    if not isinstance(raw, dict):
        return None, ["candidate_config must be a mapping"]

    source = raw["candidate_config"] if isinstance(raw.get("candidate_config"), dict) else raw

    model_versions, mv_err = _validate_model_versions(source.get("model_versions"))
    if mv_err:
        errors.append(f"candidate_config: {mv_err}")

    policy_version = _require_non_empty_str(source.get("policy_version"))
    if policy_version is None:
        errors.append("candidate_config: missing or null policy_version")

    index_generation = _require_non_empty_str(source.get("index_generation"))
    if index_generation is None:
        errors.append("candidate_config: missing or null index_generation")

    dataset_sha256 = _require_pattern(source.get("dataset_sha256"), HEX64_RE)
    if dataset_sha256 is None:
        errors.append("candidate_config: missing or malformed dataset_sha256")

    config_name = _require_non_empty_str(source.get("config"))
    if config_name is None:
        errors.append("candidate_config: missing or null config")
    elif config_name in NON_RELEASE_CONFIGS:
        errors.append(
            f"candidate_config: config '{config_name}' is non-release baseline and cannot certify releases"
        )

    calibrated_auto_enabled = source.get("calibrated_auto_enabled")
    if not isinstance(calibrated_auto_enabled, bool):
        errors.append("candidate_config: calibrated_auto_enabled must be an explicit boolean")

    normalized: dict[str, Any] = {}
    if not errors and model_versions is not None:
        normalized = {
            "model_versions": model_versions,
            "policy_version": policy_version,
            "index_generation": index_generation,
            "dataset_sha256": dataset_sha256,
            "config": config_name,
            "calibrated_auto_enabled": calibrated_auto_enabled,
        }

    if "sampling_rule" in source and source.get("sampling_rule") is not None:
        rule = _require_non_empty_str(source.get("sampling_rule"))
        if rule is None:
            errors.append("candidate_config: malformed sampling_rule")
        elif normalized:
            normalized["sampling_rule"] = rule

    if any(key in source for key in component_proof.PINS) or source.get("sampling_rule") == component_proof.RULE:
        if "group_assignments_sha256" in source:
            errors.append("candidate_config: group results cannot be pinned before scoring")
        if source.get("sampling_rule") != component_proof.RULE:
            errors.append("candidate_config: unsupported membership sampling rule")
        for key in component_proof.PINS:
            pin = _require_pattern(source.get(key), HEX64_RE)
            if pin is None:
                errors.append(f"candidate_config: missing or malformed {key}")
            elif normalized:
                normalized[key] = pin

    if "group_assignments_sha256" in source and source.get("group_assignments_sha256") is not None:
        gsha = _require_pattern(source.get("group_assignments_sha256"), HEX64_RE)
        if gsha is None:
            errors.append("candidate_config: malformed group_assignments_sha256")
        elif normalized:
            normalized["group_assignments_sha256"] = gsha

    if errors:
        return None, errors
    return normalized, []


def load_candidate_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f"missing candidate config file: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg, errors = validate_candidate_config(raw)
    if errors or cfg is None:
        raise ValueError("; ".join(errors))
    return cfg


def _compare_candidate_config(
    actual: dict[str, Any],
    expected: dict[str, Any],
    context: str,
) -> list[str]:
    errors: list[str] = []
    for field in CANDIDATE_CONFIG_FIELDS:
        if actual.get(field) != expected.get(field) or type(actual.get(field)) is not type(expected.get(field)):
            errors.append(
                f"{context} candidate config mismatch on '{field}': "
                f"actual={actual.get(field)!r} != expected={expected.get(field)!r}"
            )
    for opt_field in ("sampling_rule", "group_assignments_sha256", *component_proof.PINS):
        if opt_field in expected and actual.get(opt_field) != expected.get(opt_field):
            errors.append(
                f"{context} candidate config mismatch on '{opt_field}': "
                f"actual={actual.get(opt_field)!r} != expected={expected.get(opt_field)!r}"
            )
    return errors


def compute_group_assignments_sha256(assignments: list[dict[str, Any]]) -> str:
    canonical: list[dict[str, Any]] = []
    for row in assignments:
        canonical.append(
            {
                "decision_id": str(row["decision_id"]).strip(),
                "product_family_id": str(row["product_family_id"]).strip(),
                "supplier_id": str(row["supplier_id"]).strip(),
                "layout_template_id": str(row["layout_template_id"]).strip(),
                "is_error": bool(row["is_error"]),
            }
        )
    canonical.sort(key=lambda r: r["decision_id"])
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def derive_independent_calibrated_counts(
    assignments: Any,
    declared_sha256: Any,
    declared_total: int,
    declared_errors: int,
    declared_independent_units: Any = None,
    declared_independent_errors: Any = None,
    component_ids: dict[str, str] | None = None,
) -> tuple[dict[str, Any] | None, list[str]]:
    integrity_errors: list[str] = []

    if not isinstance(assignments, list) or not assignments:
        return None, ["group_assignments must be a non-empty list"]

    sha = _require_pattern(declared_sha256, HEX64_RE)
    if sha is None:
        integrity_errors.append("missing or malformed group_assignments_sha256 (expected 64 lowercase hex chars)")

    normalized_rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, row in enumerate(assignments):
        if not isinstance(row, dict):
            integrity_errors.append(f"group_assignments[{idx}] must be a JSON object")
            continue
        decision_id = _require_non_empty_str(row.get("decision_id"))
        family_id = _require_non_empty_str(row.get("product_family_id"))
        supplier_id = _require_non_empty_str(row.get("supplier_id"))
        layout_id = _require_non_empty_str(row.get("layout_template_id"))
        is_error = row.get("is_error")
        if (
            decision_id is None
            or family_id is None
            or supplier_id is None
            or layout_id is None
            or not isinstance(is_error, bool)
        ):
            integrity_errors.append(
                f"group_assignments[{idx}] has missing, null, or malformed provenance fields"
            )
            continue
        if decision_id in seen_ids:
            integrity_errors.append(f"forged group_assignments: duplicate decision_id '{decision_id}'")
            continue
        seen_ids.add(decision_id)
        normalized_rows.append(
            {
                "decision_id": decision_id,
                "product_family_id": family_id,
                "supplier_id": supplier_id,
                "layout_template_id": layout_id,
                "is_error": is_error,
            }
        )

    if integrity_errors:
        return None, integrity_errors

    computed_sha = compute_group_assignments_sha256(normalized_rows)
    if sha != computed_sha:
        integrity_errors.append(
            f"forged group provenance: group_assignments_sha256 '{sha}' != computed '{computed_sha}'"
        )

    if len(normalized_rows) != declared_total:
        integrity_errors.append(
            f"forged calibrated_auto total_decisions: declared {declared_total} != verified {len(normalized_rows)}"
        )

    actual_raw_errors = sum(1 for row in normalized_rows if row["is_error"])
    if actual_raw_errors != declared_errors:
        integrity_errors.append(
            f"forged calibrated_auto errors: declared {declared_errors} != verified {actual_raw_errors}"
        )

    n = len(normalized_rows)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    seen_family: dict[str, int] = {}
    seen_supplier: dict[str, int] = {}
    seen_layout: dict[str, int] = {}
    seen_component: dict[str, int] = {}

    for idx, row in enumerate(normalized_rows):
        if component_ids is not None:
            group = component_ids.get(row["decision_id"])
            if not group:
                return None, ["calibrated decision missing from frozen membership"]
            union(seen_component.setdefault(group, idx), idx)
        for lookup, value in (
            (seen_family, row["product_family_id"]),
            (seen_supplier, row["supplier_id"]),
            (seen_layout, row["layout_template_id"]),
        ):
            first = lookup.get(value)
            if first is None:
                lookup[value] = idx
            else:
                union(first, idx)

    component_errors: dict[int, bool] = {}
    for idx, row in enumerate(normalized_rows):
        root = find(idx)
        component_errors[root] = component_errors.get(root, False) or row["is_error"]

    independent_units = len(component_errors)
    independent_errors = sum(1 for has_err in component_errors.values() if has_err)

    if declared_independent_units is not None:
        if not _is_strict_int(declared_independent_units) or declared_independent_units != independent_units:
            integrity_errors.append(
                f"forged calibrated_auto independent_units: declared {declared_independent_units!r} != derived {independent_units}"
            )

    if declared_independent_errors is not None:
        if not _is_strict_int(declared_independent_errors) or declared_independent_errors != independent_errors:
            integrity_errors.append(
                f"forged calibrated_auto independent_errors: declared {declared_independent_errors!r} != derived {independent_errors}"
            )

    stats = {
        "independent_units": independent_units,
        "independent_errors": independent_errors,
        "group_assignments_sha256": computed_sha,
        "distinct_product_families": len(seen_family),
        "distinct_suppliers": len(seen_supplier),
        "distinct_layout_templates": len(seen_layout),
    }
    return stats, integrity_errors


def _validate_extra_metrics(metrics: dict[str, Any], known_mandatory: set[str]) -> list[str]:
    errors: list[str] = []
    for key, val in metrics.items():
        if key in known_mandatory or key in ("calibration_ece", "eligible_coverage"):
            continue
        if not _is_finite_number(val):
            errors.append(f"malformed or null metric '{key}': {val!r}")
            continue
        fval = float(val)
        lower = key.lower()
        if any(tok in lower for tok in NON_NEGATIVE_COST_LATENCY_TOKENS):
            if fval < 0.0:
                errors.append(f"negative measurement blocked: '{key}'={val} (must be >= 0.0)")
        elif any(tok in lower for tok in RATE_METRIC_TOKENS):
            if not (0.0 <= fval <= 1.0):
                errors.append(f"out-of-range rate metric '{key}'={val} (must be in [0.0, 1.0])")
        elif any(tok in lower for tok in NON_NEGATIVE_COUNT_TOKENS):
            if fval < 0.0:
                errors.append(f"negative measurement blocked: '{key}'={val} (must be >= 0.0)")
    return errors


def validate_eval_evidence(
    evidence: dict[str, Any],
    expected_commit: str = "",
    expected_policy_version: str = "",
    expected_index_generation: str = "",
    expected_dataset_sha256: str = "",
    expected_config: str = "",
    expected_candidate_config: dict[str, Any] | None = None,
    expected_group_assignments_sha256: str = "",
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(evidence, dict):
        return {
            "verdict": "BLOCK",
            "allow_calibrated_auto": False,
            "calibrated_independent_units": 0,
            "calibrated_independent_errors": 0,
            "errors": ["evaluation evidence must be a JSON object"],
            "warnings": [],
        }

    normalized_expected_cfg: dict[str, Any] | None = None
    if expected_candidate_config is not None:
        normalized_expected_cfg, cfg_errs = validate_candidate_config(expected_candidate_config)
        errors.extend(cfg_errs)

    commit_sha = _require_pattern(evidence.get("commit_sha"), COMMIT_SHA_RE)
    if commit_sha is None:
        errors.append("missing or malformed commit_sha (expected 40 lowercase hex chars)")
    elif expected_commit and commit_sha != expected_commit:
        errors.append(
            f"stale evaluation evidence: commit_sha '{commit_sha}' != expected '{expected_commit}'"
        )

    model_versions, mv_err = _validate_model_versions(evidence.get("model_versions"))
    if mv_err:
        errors.append(mv_err)

    policy_version = _require_non_empty_str(evidence.get("policy_version"))
    if policy_version is None:
        errors.append("missing or null policy_version")
    elif expected_policy_version and policy_version != expected_policy_version:
        errors.append(
            f"policy_version mismatch: '{policy_version}' != expected '{expected_policy_version}'"
        )

    index_generation = _require_non_empty_str(evidence.get("index_generation"))
    if index_generation is None:
        errors.append("missing or null index_generation")
    elif expected_index_generation and index_generation != expected_index_generation:
        errors.append(
            f"index_generation mismatch: '{index_generation}' != expected '{expected_index_generation}'"
        )

    dataset_sha256 = _require_pattern(evidence.get("dataset_sha256"), HEX64_RE)
    if dataset_sha256 is None:
        errors.append("missing or malformed dataset_sha256 (expected 64 lowercase hex chars)")
    elif expected_dataset_sha256 and dataset_sha256 != expected_dataset_sha256:
        errors.append(
            f"dataset_sha256 mismatch: '{dataset_sha256}' != expected '{expected_dataset_sha256}'"
        )

    config_name = _require_non_empty_str(evidence.get("config"))
    if config_name is None:
        errors.append("missing or null config")
    elif config_name in NON_RELEASE_CONFIGS:
        errors.append(
            f"non-release baseline config blocked: config='{config_name}' cannot certify releases"
        )
    elif expected_config and config_name != expected_config:
        errors.append(f"config mismatch: '{config_name}' != expected '{expected_config}'")

    if evidence.get("model_mode") != "real":
        errors.append(
            f"non-real evaluation evidence blocked: model_mode={evidence.get('model_mode')!r} (must be 'real')"
        )
    if evidence.get("split") != "test":
        errors.append(
            f"non-frozen split blocked: split={evidence.get('split')!r} (must be 'test')"
        )
    if evidence.get("eval_suite") != "all":
        errors.append(
            f"incomplete eval_suite blocked: eval_suite={evidence.get('eval_suite')!r} (must be 'all')"
        )

    split_checks = evidence.get("split_disjointness")
    if not isinstance(split_checks, dict):
        errors.append("missing split_disjointness verification record")
    else:
        for axis in ("product_family_overlap", "supplier_overlap", "layout_template_overlap"):
            val = split_checks.get(axis)
            if not _is_strict_int(val) or val != 0:
                errors.append(f"split leakage or missing check: {axis}={val!r} (must be integer 0)")

    metrics = evidence.get("metrics")
    if not isinstance(metrics, dict):
        errors.append("missing metrics object")
        metrics = {}

    mandatory_names: set[str] = set()
    for metric_name, op, threshold, min_val, max_val in MANDATORY_METRIC_THRESHOLDS:
        mandatory_names.add(metric_name)
        val = metrics.get(metric_name)
        if not _is_finite_number(val):
            errors.append(f"missing finite numeric mandatory metric '{metric_name}'")
            continue
        fval = float(val)
        if min_val is not None and fval < min_val:
            errors.append(
                f"out-of-range metric '{metric_name}'={val} (must be >= {min_val})"
            )
            continue
        if max_val is not None and fval > max_val:
            errors.append(
                f"out-of-range metric '{metric_name}'={val} (must be <= {max_val})"
            )
            continue
        if not _compare_threshold(fval, op, threshold):
            errors.append(
                f"mandatory gate failed: {metric_name}={val} (required {op} {threshold})"
            )

    errors.extend(_validate_extra_metrics(metrics, mandatory_names))

    decision_paths = evidence.get("decision_paths")
    if not isinstance(decision_paths, dict):
        errors.append("missing decision_paths breakdown (verified_identifier and calibrated_auto)")
        decision_paths = {}

    exact_path = decision_paths.get("verified_identifier")
    if not isinstance(exact_path, dict):
        errors.append("missing decision_paths.verified_identifier evidence")
    else:
        exact_n = exact_path.get("total_decisions")
        exact_err = exact_path.get("errors")
        if (
            not _is_strict_int(exact_n)
            or exact_n <= 0
            or not _is_strict_int(exact_err)
            or exact_err < 0
            or exact_err > exact_n
        ):
            errors.append("invalid decision_paths.verified_identifier counts")
        elif exact_err != 0:
            errors.append(
                f"verified_identifier exact matching failed with {exact_err} error(s) out of {exact_n}"
            )

    calibrated_auto_enabled = evidence.get("calibrated_auto_enabled")
    if not isinstance(calibrated_auto_enabled, bool):
        errors.append("calibrated_auto_enabled must be an explicit boolean")
        calibrated_auto_enabled = False

    cal_failures: list[str] = []
    cal_path = decision_paths.get("calibrated_auto")
    cal_lcb = 0.0
    cal_independent_units = 0
    cal_independent_errors = 0
    actual_sampling_rule: str | None = None
    actual_group_sha: str | None = None
    components = None
    release_context = component_proof.release_context()
    strict = (
        release_context
        or bool(set(component_proof.PINS).intersection(evidence))
        or bool(set(component_proof.PINS).intersection(normalized_expected_cfg or {}))
        or "decision_ledger_sha256" in evidence
        or evidence.get("sampling_rule") == component_proof.RULE
        or (isinstance(cal_path, dict) and cal_path.get("sampling_rule") == component_proof.RULE)
    )
    if strict:
        actual_sampling_rule = _require_non_empty_str(evidence.get("sampling_rule"))
        try:
            if not normalized_expected_cfg or not all(key in normalized_expected_cfg for key in component_proof.PINS):
                raise ValueError("missing candidate pins")
            if release_context:
                component_proof.check_freeze(normalized_expected_cfg)
                pinned = component_proof.candidates()
                if len(pinned) != 1 or pinned[0].is_symlink() or load_candidate_config(pinned[0]) != normalized_expected_cfg:
                    raise ValueError("candidate does not match checkout")
            components = component_proof.verify(evidence, normalized_expected_cfg)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, ImportError, yaml.YAMLError, OverflowError):
            errors.append("full membership, private labels or independently pinned decision ledger missing or inconsistent")

    if not isinstance(cal_path, dict):
        cal_failures.append("missing decision_paths.calibrated_auto metrics")
    else:
        cal_n = cal_path.get("total_decisions")
        cal_err = cal_path.get("errors")
        cal_bs_lcb = cal_path.get("group_bootstrap_95_lcb")

        if not _is_strict_int(cal_n) or cal_n <= 0 or not _is_strict_int(cal_err) or cal_err < 0 or cal_err > cal_n:
            errors.append("invalid decision_paths.calibrated_auto sample counts")
        else:
            if "group_bootstrap_95_lcb" in cal_path:
                if not _is_finite_number(cal_bs_lcb) or not (0.0 <= float(cal_bs_lcb) <= 1.0):
                    errors.append(
                        f"malformed or out-of-range calibrated_auto group_bootstrap_95_lcb={cal_bs_lcb!r}"
                    )
                elif float(cal_bs_lcb) < CALIBRATED_PRECISION_TARGET:
                    cal_failures.append(
                        f"calibrated_auto group_bootstrap_95_lcb {float(cal_bs_lcb):.6f} < {CALIBRATED_PRECISION_TARGET}"
                    )
            else:
                cal_failures.append("missing calibrated_auto group_bootstrap_95_lcb")

            sampling_rule_raw = cal_path.get("sampling_rule")
            assignments_raw = cal_path.get("group_assignments")
            group_sha_raw = cal_path.get("group_assignments_sha256")
            declared_indep_units = cal_path.get("independent_units", cal_path.get("independent_decisions"))
            declared_indep_errors = cal_path.get("independent_errors")

            has_any_provenance = (
                "group_assignments" in cal_path
                or "group_assignments_sha256" in cal_path
                or "sampling_rule" in cal_path
            )

            if not has_any_provenance:
                if declared_indep_units is not None or declared_indep_errors is not None:
                    errors.append(
                        "forged or unverifiable calibrated_auto independent counts declared without frozen group_assignments"
                    )
                else:
                    cal_failures.append(
                        "missing frozen group assignment provenance (sampling_rule, group_assignments, group_assignments_sha256)"
                    )
            else:
                actual_sampling_rule = _require_non_empty_str(sampling_rule_raw)
                if actual_sampling_rule is None:
                    errors.append("missing or null calibrated_auto sampling_rule")

                if assignments_raw is None:
                    if declared_indep_units is not None or declared_indep_errors is not None:
                        errors.append(
                            "forged or unverifiable calibrated_auto independent counts declared without frozen group_assignments"
                        )
                    else:
                        cal_failures.append(
                            "missing frozen group_assignments records; independent sample count cannot be verified"
                        )
                else:
                    derived, integrity_errs = derive_independent_calibrated_counts(
                        assignments=assignments_raw,
                        declared_sha256=group_sha_raw,
                        declared_total=cal_n,
                        declared_errors=cal_err,
                        declared_independent_units=declared_indep_units,
                        declared_independent_errors=declared_indep_errors,
                        component_ids=components,
                    )
                    if integrity_errs or derived is None:
                        errors.extend(integrity_errs)
                    else:
                        cal_independent_units = derived["independent_units"]
                        cal_independent_errors = derived["independent_errors"]
                        actual_group_sha = derived["group_assignments_sha256"]
                        if components is not None and _is_finite_number(cal_bs_lcb):
                            bound = component_proof.bootstrap_lower(cal_independent_units, cal_independent_errors)
                            if float(cal_bs_lcb) > bound + 1e-12:
                                errors.append("group_bootstrap_95_lcb exceeds frozen component bootstrap bound")

                        if expected_group_assignments_sha256 and actual_group_sha != expected_group_assignments_sha256:
                            errors.append(
                                f"group_assignments_sha256 mismatch: '{actual_group_sha}' != expected '{expected_group_assignments_sha256}'"
                            )

                        indep_correct = cal_independent_units - cal_independent_errors
                        indep_precision = indep_correct / cal_independent_units
                        raw_precision = (cal_n - cal_err) / cal_n
                        cal_lcb = clopper_pearson_one_sided_lcb(
                            indep_correct, cal_independent_units, alpha=0.05
                        )
                        if raw_precision < CALIBRATED_PRECISION_TARGET:
                            cal_failures.append(
                                f"calibrated_auto raw precision {raw_precision:.6f} < {CALIBRATED_PRECISION_TARGET}"
                            )
                        if indep_precision < CALIBRATED_PRECISION_TARGET:
                            cal_failures.append(
                                f"calibrated_auto independent precision {indep_precision:.6f} < {CALIBRATED_PRECISION_TARGET}"
                            )
                        if cal_lcb < CALIBRATED_PRECISION_TARGET:
                            cal_failures.append(
                                f"calibrated_auto independent Clopper-Pearson 95% LCB {cal_lcb:.6f} < {CALIBRATED_PRECISION_TARGET} "
                                f"(independent_units={cal_independent_units}, independent_errors={cal_independent_errors})"
                            )

    if "calibration_ece" in metrics:
        ece = metrics.get("calibration_ece")
        if not _is_finite_number(ece) or not (0.0 <= float(ece) <= 1.0):
            errors.append(f"malformed or out-of-range calibration_ece={ece!r} (must be in [0.0, 1.0])")
        elif float(ece) > CALIBRATED_ECE_MAX:
            cal_failures.append(f"calibration_ece {ece} > {CALIBRATED_ECE_MAX}")
    else:
        cal_failures.append("missing calibration_ece")

    if "eligible_coverage" in metrics:
        eligible_cov = metrics.get("eligible_coverage")
        if not _is_finite_number(eligible_cov) or not (0.0 <= float(eligible_cov) <= 1.0):
            errors.append(
                f"malformed or out-of-range eligible_coverage={eligible_cov!r} (must be in [0.0, 1.0])"
            )
        elif float(eligible_cov) < ADVISORY_COVERAGE_MIN:
            warnings.append(
                f"advisory eligible_coverage {eligible_cov} < {ADVISORY_COVERAGE_MIN}; investigate without relaxing identity checks"
            )
    else:
        warnings.append("missing advisory metric eligible_coverage")

    if normalized_expected_cfg is not None:
        actual_cfg: dict[str, Any] = {
            "model_versions": model_versions,
            "policy_version": policy_version,
            "index_generation": index_generation,
            "dataset_sha256": dataset_sha256,
            "config": config_name,
            "calibrated_auto_enabled": calibrated_auto_enabled,
        }
        if actual_sampling_rule is not None:
            actual_cfg["sampling_rule"] = actual_sampling_rule
        for pin in component_proof.PINS:
            if pin in evidence:
                actual_cfg[pin] = evidence[pin]
        if actual_group_sha is not None:
            actual_cfg["group_assignments_sha256"] = actual_group_sha
        errors.extend(_compare_candidate_config(actual_cfg, normalized_expected_cfg, "evaluation_evidence"))

    allow_calibrated_auto = calibrated_auto_enabled and len(errors) == 0 and len(cal_failures) == 0
    if cal_failures:
        if calibrated_auto_enabled:
            errors.extend(
                f"calibrated_auto_enabled=true blocked: {reason}" for reason in cal_failures
            )
        else:
            published_gap = _require_non_empty_str(evidence.get("published_calibration_gap"))
            if published_gap is None:
                errors.append(
                    "calibrated_auto_enabled=false with insufficient calibrated evidence requires non-empty published_calibration_gap"
                )
            else:
                warnings.extend(
                    f"calibrated matching kept OFF (verified exact + review permitted): {reason}"
                    for reason in cal_failures
                )

    verdict = "PASS" if not errors else "BLOCK"
    return {
        "verdict": verdict,
        "allow_calibrated_auto": allow_calibrated_auto,
        "calibrated_auto_enabled": calibrated_auto_enabled,
        "calibrated_independent_units": cal_independent_units,
        "calibrated_independent_errors": cal_independent_errors,
        "calibrated_clopper_pearson_95_lcb": round(cal_lcb, 6),
        "errors": errors,
        "warnings": warnings,
    }


def validate_eval_run_provenance(
    provenance: Any,
    expected_commit: str = "",
    expected_repository: str = "",
    expected_workflow_file: str = "evaluation.yml",
    expected_artifact_name: str = "eval-real-artifacts",
) -> list[str]:
    errors: list[str] = []
    if not isinstance(provenance, dict):
        return ["missing or invalid eval_run_provenance object"]

    repo = _require_non_empty_str(provenance.get("repository"))
    if repo is None or "/" not in repo:
        errors.append("eval_run_provenance missing valid owner/repo repository")
    elif expected_repository and repo.lower() != expected_repository.lower():
        errors.append(
            f"eval_run_provenance repository '{repo}' != expected '{expected_repository}'"
        )

    expected_wf_path = f".github/workflows/{expected_workflow_file}"
    wf_path = _require_non_empty_str(provenance.get("workflow_path"))
    if wf_path != expected_wf_path:
        errors.append(
            f"eval_run_provenance workflow_path '{wf_path}' != expected '{expected_wf_path}'"
        )

    run_id = provenance.get("run_id")
    if not _is_strict_int(run_id) or run_id <= 0:
        errors.append("eval_run_provenance missing positive integer run_id")

    head_sha = _require_pattern(provenance.get("head_sha"), COMMIT_SHA_RE)
    if head_sha is None:
        errors.append("eval_run_provenance missing or malformed head_sha")
    elif expected_commit and head_sha != expected_commit:
        errors.append(
            f"eval_run_provenance head_sha '{head_sha}' != expected '{expected_commit}'"
        )

    job_name = _require_non_empty_str(provenance.get("job_name"))
    if job_name is None:
        errors.append("eval_run_provenance missing job_name")

    if provenance.get("job_conclusion") != "success":
        errors.append(
            f"eval_run_provenance job_conclusion must be 'success', got {provenance.get('job_conclusion')!r}"
        )

    artifact_name = _require_non_empty_str(provenance.get("artifact_name"))
    if artifact_name != expected_artifact_name:
        errors.append(
            f"eval_run_provenance artifact_name '{artifact_name}' != expected '{expected_artifact_name}'"
        )

    artifact_id = provenance.get("artifact_id")
    if not _is_strict_int(artifact_id) or artifact_id <= 0:
        errors.append("eval_run_provenance missing positive integer artifact_id")

    artifact_digest = _require_pattern(provenance.get("artifact_digest"), SHA256_DIGEST_RE)
    if artifact_digest is None:
        errors.append("eval_run_provenance missing or malformed sha256 artifact_digest")

    return errors


def _validate_services_mapping(
    services: Any,
    expected_registry: str = "",
    *,
    require_attestations: bool = True,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(services, dict):
        return ["services mapping is missing"]

    required_set = set(REQUIRED_SERVICES)
    present_set = set(services.keys())
    missing = sorted(required_set - present_set)
    extra = sorted(present_set - required_set)
    if missing:
        errors.append(f"missing required services: {', '.join(missing)}")
    if extra:
        errors.append(f"contains unexpected extra services: {', '.join(extra)}")

    sentinel_digests: dict[str, str] = {}
    for svc in REQUIRED_SERVICES:
        if svc not in services:
            continue
        entry = services.get(svc)
        if not isinstance(entry, dict):
            errors.append(f"service '{svc}' entry must be a JSON object")
            continue
        repo = _require_non_empty_str(entry.get("repository")) or ""
        digest = _require_non_empty_str(entry.get("digest")) or ""
        if not repo or not repo.endswith(f"/{svc}"):
            errors.append(f"service '{svc}' repository '{repo}' must end with '/{svc}'")
        if expected_registry and not repo.startswith(f"{expected_registry.rstrip('/')}/"):
            errors.append(
                f"service '{svc}' repository '{repo}' outside expected registry '{expected_registry}'"
            )
        if not SHA256_DIGEST_RE.match(digest):
            errors.append(f"service '{svc}' has invalid digest '{digest}'")
        if require_attestations:
            if entry.get("provenance_attested") is not True:
                errors.append(f"service '{svc}' missing provenance_attested=true")
            if entry.get("trivy_passed") is not True:
                errors.append(f"service '{svc}' missing trivy_passed=true")
        if svc in DISTINCT_RUNTIME_SENTINELS and SHA256_DIGEST_RE.match(digest):
            sentinel_digests[svc] = digest

    if len(sentinel_digests) == len(DISTINCT_RUNTIME_SENTINELS):
        if len(set(sentinel_digests.values())) < len(DISTINCT_RUNTIME_SENTINELS):
            errors.append(
                "distinct runtime services (web, core-api, ai-api) share identical image digest; single-digest substitution blocked"
            )

    return errors


def build_expected_image_map(
    digest_dir: Path,
    commit_sha: str,
    expected_registry: str = "",
    output_path: Path | None = None,
) -> dict[str, Any]:
    if _require_pattern(commit_sha, COMMIT_SHA_RE) is None:
        raise ValueError("commit_sha must be 40 lowercase hex characters")

    if not digest_dir.is_dir():
        raise ValueError(f"digest directory not found: {digest_dir}")

    digest_files = sorted(digest_dir.glob("*.digest"))
    found_names = {p.stem for p in digest_files}
    extra = sorted(found_names - set(REQUIRED_SERVICES))
    if extra:
        raise ValueError(f"unexpected digest file(s) in {digest_dir}: {', '.join(extra)}")

    services: dict[str, dict[str, Any]] = {}
    for svc in REQUIRED_SERVICES:
        digest_file = digest_dir / f"{svc}.digest"
        if not digest_file.is_file():
            raise ValueError(f"missing digest file for service '{svc}': {digest_file}")
        raw = digest_file.read_text(encoding="utf-8").strip()
        if "=" not in raw or "@" not in raw:
            raise ValueError(f"invalid digest record in {digest_file}: {raw}")
        name_part, image_ref = raw.split("=", 1)
        if name_part != svc:
            raise ValueError(f"digest file {digest_file} service mismatch: '{name_part}' != '{svc}'")
        repo_part, digest_part = image_ref.rsplit("@", 1)
        if not SHA256_DIGEST_RE.match(digest_part):
            raise ValueError(f"invalid digest for '{svc}': {digest_part}")
        services[svc] = {
            "repository": repo_part,
            "digest": digest_part,
            "image": f"{repo_part}@{digest_part}",
            "trivy_passed": True,
            "provenance_attested": True,
        }

    svc_errors = _validate_services_mapping(services, expected_registry=expected_registry)
    if svc_errors:
        raise ValueError("; ".join(svc_errors))

    image_map: dict[str, Any] = {
        "schema_version": "1.0",
        "kind": "expected_image_map",
        "commit_sha": commit_sha,
        "services": services,
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(image_map, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return image_map


def validate_expected_image_map(
    image_map: dict[str, Any],
    expected_commit: str = "",
    expected_registry: str = "",
) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(image_map, dict):
        return {"verdict": "BLOCK", "errors": ["image map must be a JSON object"]}

    commit_sha = _require_pattern(image_map.get("commit_sha"), COMMIT_SHA_RE)
    if commit_sha is None:
        errors.append("image map commit_sha missing or malformed")
    elif expected_commit and commit_sha != expected_commit:
        errors.append(f"image map commit_sha '{commit_sha}' != expected '{expected_commit}'")

    errors.extend(
        _validate_services_mapping(
            image_map.get("services"),
            expected_registry=expected_registry,
            require_attestations=False,
        )
    )
    return {"verdict": "PASS" if not errors else "BLOCK", "errors": errors}


def build_staging_manifest(
    digest_dir: Path,
    commit_sha: str,
    eval_manifest_path: Path,
    smoke_passed: bool,
    output_path: Path,
    candidate_config_path: Path | None = None,
    eval_provenance_path: Path | None = None,
    rendered_yaml_path: Path | None = None,
    expected_registry: str = "",
    expected_repository: str = "",
) -> dict[str, Any]:
    if _require_pattern(commit_sha, COMMIT_SHA_RE) is None:
        raise ValueError("commit_sha must be 40 lowercase hex characters")
    if not smoke_passed:
        raise ValueError("cannot build verified staging manifest when smoke_passed is false")

    expected_cfg: dict[str, Any] | None = None
    if candidate_config_path is not None:
        expected_cfg = load_candidate_config(candidate_config_path)

    eval_data = json.loads(eval_manifest_path.read_text(encoding="utf-8"))
    eval_verdict = validate_eval_evidence(
        eval_data,
        expected_commit=commit_sha,
        expected_candidate_config=expected_cfg,
    )
    if eval_verdict["verdict"] != "PASS":
        raise ValueError(
            "evaluation evidence failed validation: " + "; ".join(eval_verdict["errors"])
        )

    if expected_cfg is None:
        derived_cfg, cfg_errs = validate_candidate_config(eval_data)
        if cfg_errs or derived_cfg is None:
            raise ValueError("invalid candidate config in evaluation evidence: " + "; ".join(cfg_errs))
        candidate_cfg = derived_cfg
    else:
        candidate_cfg = expected_cfg

    eval_provenance: dict[str, Any] | None = None
    if eval_provenance_path is not None:
        if not eval_provenance_path.is_file():
            raise ValueError(f"missing eval provenance file: {eval_provenance_path}")
        eval_provenance = json.loads(eval_provenance_path.read_text(encoding="utf-8"))
        prov_errs = validate_eval_run_provenance(
            eval_provenance,
            expected_commit=commit_sha,
            expected_repository=expected_repository,
        )
        if prov_errs:
            raise ValueError("eval run provenance invalid: " + "; ".join(prov_errs))

    image_map = build_expected_image_map(
        digest_dir=digest_dir,
        commit_sha=commit_sha,
        expected_registry=expected_registry,
    )

    rendered_sha256 = ""
    if rendered_yaml_path is not None:
        if not rendered_yaml_path.is_file():
            raise ValueError(f"missing rendered staging YAML: {rendered_yaml_path}")
        rendered_text = rendered_yaml_path.read_text(encoding="utf-8")
        render_check = verify_rendered_k8s_images(
            image_map,
            rendered_text,
            expected_commit=commit_sha,
            expected_registry=expected_registry,
        )
        if render_check["verdict"] != "PASS":
            raise ValueError(
                "rendered staging YAML failed image verification: " + "; ".join(render_check["errors"])
            )
        rendered_sha256 = str(render_check["rendered_yaml_sha256"])

    services = {
        svc: {
            "repository": entry["repository"],
            "digest": entry["digest"],
            "trivy_passed": True,
            "provenance_attested": True,
        }
        for svc, entry in image_map["services"].items()
    }

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "commit_sha": commit_sha,
        "environment": "staging",
        "staging_smoke": {"passed": True},
        "candidate_config": candidate_cfg,
        "services": services,
        "evaluation_evidence": eval_data,
    }
    if eval_provenance is not None:
        manifest["eval_run_provenance"] = eval_provenance
    if rendered_sha256:
        manifest["staging_rendered_yaml_sha256"] = rendered_sha256

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def validate_staging_manifest(
    manifest: dict[str, Any],
    expected_commit: str = "",
    expected_registry: str = "",
    expected_candidate_config: dict[str, Any] | None = None,
    expected_repository: str = "",
    require_provenance: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(manifest, dict):
        return {"verdict": "BLOCK", "errors": ["manifest must be a JSON object"], "warnings": []}

    commit_sha = _require_pattern(manifest.get("commit_sha"), COMMIT_SHA_RE)
    if commit_sha is None:
        errors.append("manifest commit_sha missing or malformed")
    elif expected_commit and commit_sha != expected_commit:
        errors.append(
            f"manifest commit_sha '{commit_sha}' != expected '{expected_commit}'"
        )

    if manifest.get("environment") != "staging":
        errors.append(
            f"manifest environment must be 'staging', got {manifest.get('environment')!r}"
        )

    smoke = manifest.get("staging_smoke")
    if not isinstance(smoke, dict) or smoke.get("passed") is not True:
        errors.append("staging_smoke.passed must be true before production promotion")

    errors.extend(
        _validate_services_mapping(
            manifest.get("services"),
            expected_registry=expected_registry,
            require_attestations=True,
        )
    )

    manifest_cfg_raw = manifest.get("candidate_config")
    manifest_cfg, cfg_errs = validate_candidate_config(manifest_cfg_raw)
    errors.extend(cfg_errs)

    expected_cfg: dict[str, Any] | None = None
    if expected_candidate_config is not None:
        expected_cfg, exp_cfg_errs = validate_candidate_config(expected_candidate_config)
        errors.extend(exp_cfg_errs)
        if manifest_cfg is not None and expected_cfg is not None:
            errors.extend(_compare_candidate_config(manifest_cfg, expected_cfg, "staging_manifest"))

    if "eval_run_provenance" in manifest or require_provenance:
        errors.extend(
            validate_eval_run_provenance(
                manifest.get("eval_run_provenance"),
                expected_commit=commit_sha or expected_commit,
                expected_repository=expected_repository,
            )
        )

    if "staging_rendered_yaml_sha256" in manifest:
        if _require_pattern(manifest.get("staging_rendered_yaml_sha256"), HEX64_RE) is None:
            errors.append("staging_rendered_yaml_sha256 is malformed (expected 64 lowercase hex chars)")

    eval_data = manifest.get("evaluation_evidence")
    if not isinstance(eval_data, dict):
        errors.append("manifest missing evaluation_evidence")
    else:
        effective_cfg = expected_cfg or manifest_cfg
        eval_res = validate_eval_evidence(
            eval_data,
            expected_commit=commit_sha or expected_commit,
            expected_candidate_config=effective_cfg,
        )
        errors.extend(f"eval_evidence: {e}" for e in eval_res["errors"])
        warnings.extend(eval_res["warnings"])

    return {
        "verdict": "PASS" if not errors else "BLOCK",
        "errors": errors,
        "warnings": warnings,
    }


def verify_rendered_k8s_images(
    manifest: dict[str, Any],
    rendered_yaml_text: str,
    *,
    expected_namespace: str = "",
    expected_commit: str = "",
    expected_registry: str = "",
    expected_candidate_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return {"verdict": "BLOCK", "services_verified": 0, "errors": ["manifest must be a JSON object"]}

    is_image_map = manifest.get("kind") == "expected_image_map" or (
        "evaluation_evidence" not in manifest and manifest.get("environment") != "staging"
    )
    if is_image_map:
        base_check = validate_expected_image_map(
            manifest,
            expected_commit=expected_commit,
            expected_registry=expected_registry,
        )
    else:
        base_check = validate_staging_manifest(
            manifest,
            expected_commit=expected_commit,
            expected_registry=expected_registry,
            expected_candidate_config=expected_candidate_config,
        )
    if base_check["verdict"] != "PASS":
        return {
            "verdict": "BLOCK",
            "services_verified": 0,
            "errors": ["invalid manifest: " + "; ".join(base_check["errors"])],
        }

    expected_by_service = {
        svc: f"{entry['repository']}@{entry['digest']}"
        for svc, entry in manifest["services"].items()
    }
    found_by_service: dict[str, set[str]] = {}
    seen_deployments: set[str] = set()
    unexpected_deployments: list[str] = []

    allowed = {
        "Deployment": "apps/v1", "Service": "v1", "ServiceAccount": "v1",
        "ConfigMap": "v1", "HorizontalPodAutoscaler": "autoscaling/v2",
        "NetworkPolicy": "networking.k8s.io/v1", "PodDisruptionBudget": "policy/v1",
    }
    for doc in yaml.safe_load_all(rendered_yaml_text):
        if not isinstance(doc, dict) or doc.get("kind") not in allowed or allowed[doc["kind"]] != doc.get("apiVersion"):
            errors.append("unexpected resource in rollout")
            continue
        meta = doc.get("metadata") or {}
        if expected_namespace and meta.get("namespace") != expected_namespace:
            errors.append("unexpected resource namespace")
        if doc["kind"] != "Deployment":
            continue
        deploy_name = _require_non_empty_str(meta.get("name")) or ""
        if not deploy_name:
            unexpected_deployments.append("<unnamed>")
            continue
        if deploy_name in seen_deployments:
            errors.append(f"rendered manifests contain duplicate Deployment '{deploy_name}'")
            continue
        seen_deployments.add(deploy_name)

        spec = doc.get("spec") or {}
        template = spec.get("template") or {}
        pod_spec = template.get("spec") or {}
        containers = pod_spec.get("containers")
        if pod_spec.get("initContainers") or pod_spec.get("ephemeralContainers"):
            errors.append(f"rendered Deployment '{deploy_name}' has unverified containers")
        if not isinstance(containers, list) or len(containers) != 1:
            errors.append(f"rendered Deployment '{deploy_name}' must have one container")
            continue

        images: set[str] = set()
        for c in containers:
            img = _require_non_empty_str(c.get("image")) if isinstance(c, dict) else None
            if img is None:
                errors.append(f"rendered Deployment '{deploy_name}' has container with missing/null image")
            else:
                images.add(img)

        if deploy_name in expected_by_service:
            found_by_service[deploy_name] = images
        else:
            unexpected_deployments.append(deploy_name)

    if unexpected_deployments:
        errors.append(
            f"rendered manifests contain unexpected Deployment(s): {', '.join(sorted(unexpected_deployments))}"
        )

    for svc, expected_ref in expected_by_service.items():
        rendered_refs = found_by_service.get(svc)
        if not rendered_refs:
            errors.append(f"rendered manifests missing Deployment '{svc}'")
        elif rendered_refs != {expected_ref}:
            errors.append(
                f"rendered Deployment '{svc}' image mismatch: got {sorted(rendered_refs)}, expected ['{expected_ref}']"
            )

    rendered_sha = hashlib.sha256(rendered_yaml_text.encode("utf-8")).hexdigest()
    return {
        "verdict": "PASS" if not errors else "BLOCK",
        "services_verified": len(expected_by_service) if not errors else 0,
        "rendered_yaml_sha256": rendered_sha,
        "errors": errors,
    }


def verify_workflow_run_record(
    run: dict[str, Any],
    jobs_payload: dict[str, Any],
    artifacts_payload: dict[str, Any],
    *,
    repository: str,
    workflow_file: str,
    commit_sha: str,
    expected_job_names: tuple[str, ...],
    expected_artifact_name: str,
    expected_artifact_id: int | None = None,
    expected_artifact_digest: str = "",
) -> dict[str, Any]:
    if not isinstance(run, dict):
        raise ValueError("workflow run metadata must be a JSON object")

    run_id = run.get("id")
    if not _is_strict_int(run_id) or run_id <= 0:
        raise ValueError("workflow run missing positive integer id")

    run_repo_obj = run.get("repository")
    run_repo = (
        _require_non_empty_str(run_repo_obj.get("full_name"))
        if isinstance(run_repo_obj, dict)
        else None
    )
    if run_repo is None or run_repo.lower() != repository.lower():
        raise ValueError(
            f"workflow run {run_id} repository '{run_repo}' != expected '{repository}'"
        )

    expected_wf_path = f".github/workflows/{workflow_file}"
    wf_path = _require_non_empty_str(run.get("path"))
    if wf_path != expected_wf_path:
        raise ValueError(
            f"workflow run {run_id} path '{wf_path}' != expected '{expected_wf_path}'"
        )

    head_sha = _require_pattern(run.get("head_sha"), COMMIT_SHA_RE)
    if head_sha != commit_sha:
        raise ValueError(
            f"workflow run {run_id} head_sha '{head_sha}' != expected '{commit_sha}'"
        )

    if run.get("status") != "completed" or run.get("conclusion") != "success":
        raise ValueError(
            f"workflow run {run_id} not completed/success (status={run.get('status')!r}, conclusion={run.get('conclusion')!r})"
        )

    jobs = jobs_payload.get("jobs") if isinstance(jobs_payload, dict) else None
    if not isinstance(jobs, list):
        raise ValueError(f"workflow run {run_id} jobs response missing jobs list")

    matched_jobs = [
        j
        for j in jobs
        if isinstance(j, dict)
        and _require_non_empty_str(j.get("name")) in expected_job_names
        and j.get("status") == "completed"
        and j.get("conclusion") == "success"
        and _is_strict_int(j.get("id"))
    ]
    if not matched_jobs:
        raise ValueError(
            f"workflow run {run_id} missing successful candidate job in {list(expected_job_names)}"
        )
    job = matched_jobs[0]

    artifacts = artifacts_payload.get("artifacts") if isinstance(artifacts_payload, dict) else None
    if not isinstance(artifacts, list):
        raise ValueError(f"workflow run {run_id} artifacts response missing artifacts list")

    matched_artifacts = [
        a
        for a in artifacts
        if isinstance(a, dict)
        and _require_non_empty_str(a.get("name")) == expected_artifact_name
        and a.get("expired") is not True
    ]
    if not matched_artifacts:
        raise ValueError(
            f"workflow run {run_id} missing non-expired artifact '{expected_artifact_name}'"
        )

    valid_artifacts: list[tuple[int, str]] = []
    for art in matched_artifacts:
        art_id = art.get("id")
        art_digest = _require_pattern(art.get("digest"), SHA256_DIGEST_RE)
        if not _is_strict_int(art_id) or art_id <= 0 or art_digest is None:
            raise ValueError(
                f"workflow run {run_id} artifact '{expected_artifact_name}' missing valid integer id or sha256 digest"
            )
        valid_artifacts.append((int(art_id), art_digest))

    distinct_digests = {digest for _, digest in valid_artifacts}
    if len(distinct_digests) > 1:
        raise ValueError(
            f"workflow run {run_id} has multiple '{expected_artifact_name}' artifacts with conflicting digests"
        )

    artifact_id, artifact_digest = valid_artifacts[0]
    if expected_artifact_id is not None and artifact_id != expected_artifact_id:
        raise ValueError(
            f"workflow run {run_id} artifact_id {artifact_id} != expected {expected_artifact_id}"
        )
    if expected_artifact_digest and artifact_digest != expected_artifact_digest:
        raise ValueError(
            f"workflow run {run_id} artifact_digest '{artifact_digest}' != expected '{expected_artifact_digest}'"
        )

    return {
        "repository": run_repo,
        "workflow_path": wf_path,
        "run_id": int(run_id),
        "head_sha": head_sha,
        "job_id": int(job["id"]),
        "job_name": str(job["name"]),
        "job_conclusion": "success",
        "artifact_name": expected_artifact_name,
        "artifact_id": artifact_id,
        "artifact_digest": artifact_digest,
    }


def select_verified_workflow_run(
    runs_payload: dict[str, Any],
    fetch_jobs: Callable[[int], dict[str, Any]],
    fetch_artifacts: Callable[[int], dict[str, Any]],
    *,
    repository: str,
    commit_sha: str,
    workflow_file: str = "evaluation.yml",
    expected_job_names: tuple[str, ...] = EVAL_CANDIDATE_JOB_NAMES,
    expected_artifact_name: str = "eval-real-artifacts",
) -> dict[str, Any]:
    runs = runs_payload.get("workflow_runs") if isinstance(runs_payload, dict) else None
    if not isinstance(runs, list):
        raise ValueError("GitHub workflow runs response missing workflow_runs list")

    rejection_reasons: list[str] = []
    for run in runs:
        if not isinstance(run, dict):
            continue
        rid = run.get("id")
        if (
            not _is_strict_int(rid)
            or rid <= 0
            or run.get("head_sha") != commit_sha
            or run.get("conclusion") != "success"
        ):
            continue
        try:
            jobs_payload = fetch_jobs(int(rid))
            artifacts_payload = fetch_artifacts(int(rid))
            return verify_workflow_run_record(
                run,
                jobs_payload,
                artifacts_payload,
                repository=repository,
                workflow_file=workflow_file,
                commit_sha=commit_sha,
                expected_job_names=expected_job_names,
                expected_artifact_name=expected_artifact_name,
            )
        except ValueError as exc:
            rejection_reasons.append(str(exc))

    detail = "; ".join(rejection_reasons) if rejection_reasons else "no completed successful runs for commit"
    raise ValueError(
        f"no verified {workflow_file} candidate run with artifact '{expected_artifact_name}' found for commit {commit_sha}: {detail}"
    )


def select_eval_run_id(payload: dict[str, Any], commit_sha: str) -> int:
    runs = payload.get("workflow_runs")
    if not isinstance(runs, list):
        raise ValueError("GitHub workflow runs response missing workflow_runs list")
    matches = [
        r
        for r in runs
        if isinstance(r, dict)
        and r.get("head_sha") == commit_sha
        and r.get("conclusion") == "success"
        and _is_strict_int(r.get("id"))
    ]
    if not matches:
        raise ValueError(f"no successful evaluation.yml run found for commit {commit_sha}")
    return int(matches[0]["id"])


def _github_get_json(url: str, github_token: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_verified_workflow_run(
    api_url: str,
    repository: str,
    commit_sha: str,
    github_token: str,
    *,
    workflow_file: str = "evaluation.yml",
    run_id: int | None = None,
    expected_job_names: tuple[str, ...] = EVAL_CANDIDATE_JOB_NAMES,
    expected_artifact_name: str = "eval-real-artifacts",
    expected_artifact_id: int | None = None,
    expected_artifact_digest: str = "",
) -> dict[str, Any]:
    if _require_pattern(commit_sha, COMMIT_SHA_RE) is None:
        raise ValueError("commit_sha must be 40 lowercase hex characters")
    if not repository or "/" not in repository:
        raise ValueError("GITHUB_REPOSITORY must be in owner/repo format")
    if not github_token:
        raise ValueError("GITHUB_TOKEN is required to verify upstream workflow run metadata")

    base = api_url.rstrip("/")

    def fetch_jobs(rid: int) -> dict[str, Any]:
        return _github_get_json(f"{base}/repos/{repository}/actions/runs/{rid}/jobs?per_page=100", github_token)

    def fetch_artifacts(rid: int) -> dict[str, Any]:
        return _github_get_json(f"{base}/repos/{repository}/actions/runs/{rid}/artifacts?per_page=100", github_token)

    if run_id is not None:
        if run_id <= 0:
            raise ValueError("run_id must be a positive integer")
        run_obj = _github_get_json(f"{base}/repos/{repository}/actions/runs/{run_id}", github_token)
        return verify_workflow_run_record(
            run_obj,
            fetch_jobs(run_id),
            fetch_artifacts(run_id),
            repository=repository,
            workflow_file=workflow_file,
            commit_sha=commit_sha,
            expected_job_names=expected_job_names,
            expected_artifact_name=expected_artifact_name,
            expected_artifact_id=expected_artifact_id,
            expected_artifact_digest=expected_artifact_digest,
        )

    runs_url = (
        f"{base}/repos/{repository}/actions/workflows/{workflow_file}/runs"
        f"?head_sha={commit_sha}&status=completed&per_page=30"
    )
    runs_payload = _github_get_json(runs_url, github_token)
    return select_verified_workflow_run(
        runs_payload,
        fetch_jobs=fetch_jobs,
        fetch_artifacts=fetch_artifacts,
        repository=repository,
        commit_sha=commit_sha,
        workflow_file=workflow_file,
        expected_job_names=expected_job_names,
        expected_artifact_name=expected_artifact_name,
    )


def resolve_eval_run_id(
    api_url: str,
    repository: str,
    commit_sha: str,
    github_token: str,
    workflow_file: str = "evaluation.yml",
) -> int:
    provenance = resolve_verified_workflow_run(
        api_url=api_url,
        repository=repository,
        commit_sha=commit_sha,
        github_token=github_token,
        workflow_file=workflow_file,
        expected_job_names=EVAL_CANDIDATE_JOB_NAMES,
        expected_artifact_name="eval-real-artifacts",
    )
    return int(provenance["run_id"])


def _sample_group_assignments(count: int, shared_suppliers: int | None = None) -> list[dict[str, Any]]:
    return [
        {
            "decision_id": f"dec-{i:04d}",
            "product_family_id": f"fam-{i:04d}",
            "supplier_id": f"sup-{i % shared_suppliers if shared_suppliers else i:04d}",
            "layout_template_id": f"lay-{i:04d}",
            "is_error": False,
        }
        for i in range(count)
    ]


def _sample_valid_eval(commit_sha: str) -> dict[str, Any]:
    assignments = _sample_group_assignments(600)
    return {
        "commit_sha": commit_sha,
        "model_versions": {
            "ocr": "paddleocr-v2.9@sha256:1111",
            "embedding": "BAAI/bge-m3@rev-a1",
            "reranker": "BAAI/bge-reranker-v2-m3@rev-b2",
            "llm_primary": "gpt-4.1-mini-2025-04-14",
        },
        "policy_version": "policy-v1.0.0",
        "index_generation": "gen-2026-12-12-001",
        "dataset_sha256": "a" * 64,
        "config": "release",
        "model_mode": "real",
        "split": "test",
        "eval_suite": "all",
        "calibrated_auto_enabled": True,
        "published_calibration_gap": "",
        "split_disjointness": {
            "product_family_overlap": 0,
            "supplier_overlap": 0,
            "layout_template_overlap": 0,
        },
        "metrics": {
            "ocr_cer": 0.04,
            "ocr_critical_token_exactness": 0.985,
            "extraction_row_recall": 0.99,
            "extraction_field_micro_f1": 0.965,
            "extraction_qty_price_exact_accuracy": 0.99,
            "evidence_coverage": 1.0,
            "retrieval_recall_at_20": 0.99,
            "top1_identity_accuracy": 0.97,
            "mrr_at_20": 0.95,
            "critical_unsafe_acceptance": 0,
            "correct_abstention": 1.0,
            "eligible_coverage": 0.72,
            "calibration_ece": 0.02,
            "copilot_tool_selection": 0.97,
            "copilot_argument_accuracy": 0.98,
            "copilot_unauthorized_tool_executions": 0,
            "grounded_factual_claims": 0.99,
            "proposal_safety_unauthorized_writes": 0,
        },
        "decision_paths": {
            "verified_identifier": {"total_decisions": 590, "errors": 0},
            "calibrated_auto": {
                "total_decisions": 600,
                "errors": 0,
                "group_bootstrap_95_lcb": 0.995,
                "sampling_rule": "disjoint_product_family_supplier_layout",
                "group_assignments_sha256": compute_group_assignments_sha256(assignments),
                "group_assignments": assignments,
            },
        },
    }


def _sample_eval_provenance(commit_sha: str) -> dict[str, Any]:
    return {
        "repository": "org/pharmamatch-ai",
        "workflow_path": ".github/workflows/evaluation.yml",
        "run_id": 1003,
        "head_sha": commit_sha,
        "job_id": 5001,
        "job_name": "Real Provider Evaluation & Release Evidence Gate",
        "job_conclusion": "success",
        "artifact_name": "eval-real-artifacts",
        "artifact_id": 8001,
        "artifact_digest": "sha256:" + "c" * 64,
    }


def _sample_staging_manifest(commit_sha: str, registry: str = "asia-southeast1-docker.pkg.dev/demo/pm") -> dict[str, Any]:
    services: dict[str, dict[str, Any]] = {}
    for idx, svc in enumerate(REQUIRED_SERVICES):
        digest_hex = hashlib.sha256(f"{svc}:{commit_sha}:{idx}".encode("utf-8")).hexdigest()
        services[svc] = {
            "repository": f"{registry}/{svc}",
            "digest": f"sha256:{digest_hex}",
            "trivy_passed": True,
            "provenance_attested": True,
        }
    eval_data = _sample_valid_eval(commit_sha)
    candidate_cfg, _ = validate_candidate_config(eval_data)
    return {
        "schema_version": "1.0",
        "commit_sha": commit_sha,
        "environment": "staging",
        "staging_smoke": {"passed": True},
        "candidate_config": candidate_cfg,
        "eval_run_provenance": _sample_eval_provenance(commit_sha),
        "services": services,
        "evaluation_evidence": eval_data,
    }


def run_self_test() -> dict[str, Any]:
    from unittest.mock import patch

    # R4/R5 synthetic fixtures predate sealed evidence. Isolate their checkout
    # from any real candidate without altering validation of supplied artifacts.
    with tempfile.TemporaryDirectory() as empty, patch.object(component_proof, "ROOT", Path(empty)), patch.dict(
        os.environ, {"GITHUB_WORKFLOW_REF": ""}
    ):
        return _run_fixture_checks()


def _run_fixture_checks() -> dict[str, Any]:
    errors: list[str] = []
    commit = "1" * 40

    if not (0.99500 <= clopper_pearson_one_sided_lcb(598, 598) <= 0.99501):
        errors.append("Clopper-Pearson n=598 k=0 check failed")
    if clopper_pearson_one_sided_lcb(597, 597) >= 0.995:
        errors.append("Clopper-Pearson n=597 k=0 should be < 0.995")
    if not (0.99500 <= clopper_pearson_one_sided_lcb(946, 947) <= 0.99505):
        errors.append("Clopper-Pearson n=947 k=1 check failed")
    if not (0.99500 <= clopper_pearson_one_sided_lcb(1256, 1258) <= 0.99505):
        errors.append("Clopper-Pearson n=1258 k=2 check failed")
    if clopper_pearson_one_sided_lcb(10, 10) >= 0.75:
        errors.append("Clopper-Pearson n=10 k=0 should be ~0.741")

    valid_eval = _sample_valid_eval(commit)
    candidate_cfg, cfg_errs = validate_candidate_config(valid_eval)
    if cfg_errs or candidate_cfg is None:
        errors.append(f"valid candidate config failed: {cfg_errs}")

    if validate_eval_evidence(valid_eval, expected_commit=commit, expected_candidate_config=candidate_cfg)["verdict"] != "PASS":
        errors.append("valid release eval evidence failed unexpectedly")

    ten_rows = _sample_group_assignments(10)
    ten_sha = compute_group_assignments_sha256(ten_rows)
    corr_rows = _sample_group_assignments(600, shared_suppliers=10)
    corr_sha = compute_group_assignments_sha256(corr_rows)

    for label, mutator in (
        ("stale_commit", lambda d: d.update({"commit_sha": "2" * 40})),
        ("stub_mode", lambda d: d.update({"model_mode": "stub"})),
        ("validation_split", lambda d: d.update({"split": "validation"})),
        ("smoke_suite", lambda d: d.update({"eval_suite": "smoke"})),
        ("baseline_exact_config", lambda d: d.update({"config": "baseline-exact"})),
        ("null_policy_version", lambda d: d.update({"policy_version": None})),
        ("stringified_null_index", lambda d: d.update({"index_generation": "null"})),
        ("negative_ocr_cer", lambda d: d["metrics"].update({"ocr_cer": -0.01})),
        ("recall_above_one", lambda d: d["metrics"].update({"retrieval_recall_at_20": 1.3})),
        ("negative_latency", lambda d: d["metrics"].update({"p95_latency_ms": -5.0})),
        ("negative_cost", lambda d: d["metrics"].update({"cost_usd": -0.1})),
        ("family_leakage", lambda d: d["split_disjointness"].update({"product_family_overlap": 1})),
        ("family_leakage_bool_false", lambda d: d["split_disjointness"].update({"product_family_overlap": False})),
        ("negative_ece_when_cal_enabled", lambda d: d["metrics"].update({"calibration_ece": -0.01})),
        (
            "unauthorized_write_even_cal_off",
            lambda d: (
                d.update({"calibrated_auto_enabled": False, "published_calibration_gap": "n/a"}),
                d["metrics"].update({"proposal_safety_unauthorized_writes": 1}),
            ),
        ),
        (
            "critical_evidence_fail_even_cal_off",
            lambda d: (
                d.update({"calibrated_auto_enabled": False, "published_calibration_gap": "n/a"}),
                d["metrics"].update({"evidence_coverage": 0.99}),
            ),
        ),
        (
            "pooled_590_exact_10_calibrated_blocked_when_enabled",
            lambda d: d["decision_paths"]["calibrated_auto"].update(
                {
                    "total_decisions": 10,
                    "errors": 0,
                    "group_assignments": ten_rows,
                    "group_assignments_sha256": ten_sha,
                }
            ),
        ),
        (
            "r5_600_rows_only_10_suppliers_blocked",
            lambda d: d["decision_paths"]["calibrated_auto"].update(
                {
                    "total_decisions": 600,
                    "errors": 0,
                    "group_assignments": corr_rows,
                    "group_assignments_sha256": corr_sha,
                }
            ),
        ),
        (
            "r5_forged_group_hash_blocked",
            lambda d: d["decision_paths"]["calibrated_auto"].update({"group_assignments_sha256": "0" * 64}),
        ),
        (
            "r4_policy_drift_against_frozen_candidate",
            lambda d: d.update({"policy_version": "policy-v2.0.0"}),
        ),
    ):
        case = json.loads(json.dumps(valid_eval))
        mutator(case)
        res = validate_eval_evidence(
            case,
            expected_commit=commit,
            expected_candidate_config=candidate_cfg if label.startswith("r4_") else None,
        )
        if res["verdict"] != "BLOCK":
            errors.append(f"H5/M2/R4/R5 negative case '{label}' was not blocked")

    cal_off_ok = json.loads(json.dumps(valid_eval))
    cal_off_ok["calibrated_auto_enabled"] = False
    cal_off_ok["published_calibration_gap"] = "Calibrated subset n=10 (LCB 74.1%); exact matching active only."
    cal_off_ok["decision_paths"]["calibrated_auto"].update(
        {
            "total_decisions": 10,
            "errors": 0,
            "group_assignments": ten_rows,
            "group_assignments_sha256": ten_sha,
        }
    )
    cal_off_res = validate_eval_evidence(cal_off_ok, expected_commit=commit)
    if cal_off_res["verdict"] != "PASS" or cal_off_res["allow_calibrated_auto"] is not False:
        errors.append("H5 case 3 (calibrated off with published gap) should PASS with allow_calibrated_auto=False")

    advisory_cov = json.loads(json.dumps(valid_eval))
    advisory_cov["metrics"]["eligible_coverage"] = 0.45
    adv_res = validate_eval_evidence(advisory_cov, expected_commit=commit)
    if adv_res["verdict"] != "PASS" or not adv_res["warnings"]:
        errors.append("H5 case 4 (low advisory coverage) should PASS with warning")

    valid_manifest = _sample_staging_manifest(commit)
    if validate_staging_manifest(
        valid_manifest,
        expected_commit=commit,
        expected_candidate_config=candidate_cfg,
        require_provenance=True,
    )["verdict"] != "PASS":
        errors.append("valid 10-service staging manifest failed unexpectedly")

    missing_svc = json.loads(json.dumps(valid_manifest))
    del missing_svc["services"]["worker-match"]
    if validate_staging_manifest(missing_svc, expected_commit=commit)["verdict"] != "BLOCK":
        errors.append("H6 missing service manifest was not blocked")

    extra_svc = json.loads(json.dumps(valid_manifest))
    extra_svc["services"]["rogue-svc"] = {
        "repository": "asia-southeast1-docker.pkg.dev/demo/pm/rogue-svc",
        "digest": "sha256:" + "f" * 64,
        "trivy_passed": True,
        "provenance_attested": True,
    }
    if validate_staging_manifest(extra_svc, expected_commit=commit)["verdict"] != "BLOCK":
        errors.append("H6 extra service manifest was not blocked")

    single_digest = json.loads(json.dumps(valid_manifest))
    same_digest = "sha256:" + "9" * 64
    for svc in single_digest["services"]:
        single_digest["services"][svc]["digest"] = same_digest
    if validate_staging_manifest(single_digest, expected_commit=commit)["verdict"] != "BLOCK":
        errors.append("H6 single-digest substitution across 10 services was not blocked")

    null_services = json.loads(json.dumps(valid_manifest))
    for svc in null_services["services"]:
        null_services["services"][svc] = None
    if validate_staging_manifest(null_services, expected_commit=commit)["verdict"] != "BLOCK":
        errors.append("H6 null/non-dict service entries manifest was not blocked")

    rendered_docs = [
        {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": svc},
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": svc,
                                "image": f"{entry['repository']}@{entry['digest']}",
                            }
                        ]
                    }
                }
            },
        }
        for svc, entry in valid_manifest["services"].items()
    ]
    rendered_ok = yaml.safe_dump_all(rendered_docs)
    if verify_rendered_k8s_images(valid_manifest, rendered_ok, expected_commit=commit)["verdict"] != "PASS":
        errors.append("H6 matching rendered K8s YAML failed unexpectedly")

    tampered_docs = json.loads(json.dumps(rendered_docs))
    tampered_docs[0]["spec"]["template"]["spec"]["containers"][0]["image"] = (
        "asia-southeast1-docker.pkg.dev/demo/pm/web:previous"
    )
    if verify_rendered_k8s_images(valid_manifest, yaml.safe_dump_all(tampered_docs))["verdict"] != "BLOCK":
        errors.append("H6/R7 tampered rendered K8s image was not blocked")

    with tempfile.TemporaryDirectory(prefix="pharmamatch_release_gate_") as tmp_dir:
        tmp = Path(tmp_dir)
        eval_file = tmp / "eval.json"
        eval_file.write_text(json.dumps(valid_eval), encoding="utf-8")
        cfg_file = tmp / "release.yaml"
        cfg_file.write_text(yaml.safe_dump(candidate_cfg), encoding="utf-8")
        prov_file = tmp / "prov.json"
        prov_file.write_text(json.dumps(_sample_eval_provenance(commit)), encoding="utf-8")
        rendered_file = tmp / "staging-rendered.yaml"
        rendered_file.write_text(rendered_ok, encoding="utf-8")
        digest_dir = tmp / "digests"
        digest_dir.mkdir()
        for svc, entry in valid_manifest["services"].items():
            (digest_dir / f"{svc}.digest").write_text(
                f"{svc}={entry['repository']}@{entry['digest']}\n",
                encoding="utf-8",
            )
        img_map = build_expected_image_map(digest_dir, commit, output_path=tmp / "images.json")
        if verify_rendered_k8s_images(img_map, rendered_ok, expected_commit=commit)["verdict"] != "PASS":
            errors.append("R7 pre-apply expected image map verification failed")
        built_path = tmp / "staging-release-manifest.json"
        built = build_staging_manifest(
            digest_dir,
            commit,
            eval_file,
            True,
            built_path,
            candidate_config_path=cfg_file,
            eval_provenance_path=prov_file,
            rendered_yaml_path=rendered_file,
        )
        if validate_staging_manifest(
            built,
            expected_commit=commit,
            expected_candidate_config=candidate_cfg,
            require_provenance=True,
        )["verdict"] != "PASS":
            errors.append("build_staging_manifest output failed validation")

    mock_runs = {
        "workflow_runs": [
            {
                "id": 1004,
                "path": ".github/workflows/evaluation.yml",
                "head_sha": commit,
                "status": "completed",
                "conclusion": "success",
                "repository": {"full_name": "org/pharmamatch-ai"},
            },
            {
                "id": 1003,
                "path": ".github/workflows/evaluation.yml",
                "head_sha": commit,
                "status": "completed",
                "conclusion": "success",
                "repository": {"full_name": "org/pharmamatch-ai"},
            },
        ]
    }
    mock_jobs = {
        1004: {"jobs": [{"id": 1, "name": "Offline Deterministic Golden Eval (Stub - Non-Release)", "status": "completed", "conclusion": "success"}]},
        1003: {"jobs": [{"id": 2, "name": "Real Provider Evaluation & Release Evidence Gate", "status": "completed", "conclusion": "success"}]},
    }
    mock_artifacts = {
        1004: {"artifacts": [{"id": 10, "name": "eval-stub-artifacts", "expired": False, "digest": "sha256:" + "1" * 64}]},
        1003: {"artifacts": [{"id": 11, "name": "eval-real-artifacts", "expired": False, "digest": "sha256:" + "2" * 64}]},
    }
    picked = select_verified_workflow_run(
        mock_runs,
        fetch_jobs=lambda rid: mock_jobs[rid],
        fetch_artifacts=lambda rid: mock_artifacts[rid],
        repository="org/pharmamatch-ai",
        commit_sha=commit,
    )
    if picked["run_id"] != 1003 or picked["artifact_id"] != 11:
        errors.append("R6 select_verified_workflow_run failed to skip stub run and pick candidate run")

    return {
        "status": "PASS" if not errors else "FAIL",
        "tests_verified": [
            "clopper_pearson_exact_bounds",
            "h5_stale_stub_validation_smoke_leakage_blocked",
            "r4_baseline_null_out_of_range_and_frozen_config_drift_blocked",
            "r5_independent_group_provenance_and_correlation_collapse_enforced",
            "h5_unauthorized_write_blocked_even_calibrated_off",
            "h5_evidence_failure_blocked_even_calibrated_off",
            "m2_pooled_590_exact_10_calibrated_blocked_when_enabled",
            "h5_calibrated_off_with_published_gap_permitted",
            "h5_advisory_coverage_warns_without_relaxing_gates",
            "h6_10_service_manifest_valid",
            "h6_missing_extra_single_digest_null_blocked",
            "r7_pre_apply_image_map_and_rendered_k8s_comparison",
            "h6_build_staging_manifest_roundtrip",
            "r6_verified_workflow_run_and_artifact_provenance",
        ],
        "errors": errors,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="PharmaMatch AI release evaluation and staging manifest promotion gate."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("validate-eval", help="Validate H5/R4/R5 AI evaluation release evidence.")
    p_eval.add_argument("--eval-manifest", required=True)
    p_eval.add_argument("--expected-commit", default="")
    p_eval.add_argument("--expected-policy-version", default="")
    p_eval.add_argument("--expected-index-generation", default="")
    p_eval.add_argument("--expected-dataset-sha256", default="")
    p_eval.add_argument("--expected-config", default="")
    p_eval.add_argument("--candidate-config", default="")
    p_eval.add_argument("--expected-group-assignments-sha256", default="")

    p_map = sub.add_parser("build-image-map", help="Build expected 10-service image digest map before staging apply.")
    p_map.add_argument("--digest-dir", required=True)
    p_map.add_argument("--commit-sha", required=True)
    p_map.add_argument("--expected-registry", default="")
    p_map.add_argument("--output", required=True)

    p_build = sub.add_parser("build-manifest", help="Assemble verified 10-service staging manifest.")
    p_build.add_argument("--digest-dir", required=True)
    p_build.add_argument("--commit-sha", required=True)
    p_build.add_argument("--eval-manifest", required=True)
    p_build.add_argument("--smoke-passed", action="store_true")
    p_build.add_argument("--output", required=True)
    p_build.add_argument("--candidate-config", default="")
    p_build.add_argument("--eval-provenance", default="")
    p_build.add_argument("--rendered-yaml", default="")
    p_build.add_argument("--expected-registry", default="")
    p_build.add_argument("--expected-repository", default="")

    p_val = sub.add_parser("validate-manifest", help="Validate H6/R4/R6 staging release manifest before promotion.")
    p_val.add_argument("--manifest", required=True)
    p_val.add_argument("--expected-commit", default="")
    p_val.add_argument("--expected-registry", default="")
    p_val.add_argument("--candidate-config", default="")
    p_val.add_argument("--expected-repository", default="")
    p_val.add_argument("--require-provenance", action="store_true")

    p_ren = sub.add_parser("verify-rendered", help="Compare rendered K8s Deployment images against manifest or expected image map.")
    p_ren_group = p_ren.add_mutually_exclusive_group(required=True)
    p_ren_group.add_argument("--manifest", default="")
    p_ren_group.add_argument("--image-map", default="")
    p_ren.add_argument("--rendered-yaml", required=True)
    p_ren.add_argument("--expected-namespace", choices=["pm-staging", "pm-production-demo"], default="")
    p_ren.add_argument("--expected-commit", default="")
    p_ren.add_argument("--expected-registry", default="")
    p_ren.add_argument("--candidate-config", default="")

    p_emit = sub.add_parser("emit-kustomize-args", help="Print service=repo@digest lines from a verified manifest or image map.")
    p_emit_group = p_emit.add_mutually_exclusive_group(required=True)
    p_emit_group.add_argument("--manifest", default="")
    p_emit_group.add_argument("--image-map", default="")
    p_emit.add_argument("--expected-commit", default="")
    p_emit.add_argument("--expected-registry", default="")
    p_emit.add_argument("--candidate-config", default="")

    p_res = sub.add_parser("resolve-eval-run", help="Resolve or verify upstream GitHub Actions run, job, and artifact metadata.")
    p_res.add_argument("--commit-sha", required=True)
    p_res.add_argument("--workflow-file", default="evaluation.yml")
    p_res.add_argument("--run-id", type=int, default=None)
    p_res.add_argument("--job-name", action="append", default=[])
    p_res.add_argument("--artifact-name", default="eval-real-artifacts")
    p_res.add_argument("--expected-artifact-id", type=int, default=None)
    p_res.add_argument("--expected-artifact-digest", default="")
    p_res.add_argument("--provenance-out", default="")
    p_res.add_argument("--github-output", default="")
    p_res.add_argument("--output-prefix", default="eval")

    sub.add_parser("self-test", help="Run deterministic self-tests for all H5, M2, H6, and R4-R7 gates.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)

    if args.command == "self-test":
        res = run_self_test()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "PASS" else 1

    if args.command == "validate-eval":
        path = Path(args.eval_manifest)
        if not path.is_file():
            print(json.dumps({"verdict": "BLOCK", "errors": [f"missing evaluation evidence file: {path}"]}, indent=2))
            return 1
        try:
            expected_cfg = load_candidate_config(Path(args.candidate_config)) if args.candidate_config else None
        except Exception as exc:
            print(json.dumps({"verdict": "BLOCK", "errors": [f"invalid candidate config: {exc}"]}, indent=2))
            return 1
        data = json.loads(path.read_text(encoding="utf-8"))
        res = validate_eval_evidence(
            data,
            expected_commit=args.expected_commit,
            expected_policy_version=args.expected_policy_version,
            expected_index_generation=args.expected_index_generation,
            expected_dataset_sha256=args.expected_dataset_sha256,
            expected_config=args.expected_config,
            expected_candidate_config=expected_cfg,
            expected_group_assignments_sha256=args.expected_group_assignments_sha256,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["verdict"] == "PASS" else 1

    if args.command == "build-image-map":
        try:
            image_map = build_expected_image_map(
                digest_dir=Path(args.digest_dir),
                commit_sha=args.commit_sha,
                expected_registry=args.expected_registry,
                output_path=Path(args.output),
            )
        except Exception as exc:
            print(json.dumps({"verdict": "BLOCK", "errors": [str(exc)]}, indent=2), file=sys.stderr)
            return 1
        print(json.dumps({"verdict": "PASS", "services": len(image_map["services"]), "output": args.output}, indent=2))
        return 0

    if args.command == "build-manifest":
        try:
            manifest = build_staging_manifest(
                digest_dir=Path(args.digest_dir),
                commit_sha=args.commit_sha,
                eval_manifest_path=Path(args.eval_manifest),
                smoke_passed=args.smoke_passed,
                output_path=Path(args.output),
                candidate_config_path=Path(args.candidate_config) if args.candidate_config else None,
                eval_provenance_path=Path(args.eval_provenance) if args.eval_provenance else None,
                rendered_yaml_path=Path(args.rendered_yaml) if args.rendered_yaml else None,
                expected_registry=args.expected_registry,
                expected_repository=args.expected_repository,
            )
        except Exception as exc:
            print(json.dumps({"verdict": "BLOCK", "errors": [str(exc)]}, indent=2), file=sys.stderr)
            return 1
        print(json.dumps({"verdict": "PASS", "services": len(manifest["services"]), "output": args.output}, indent=2))
        return 0

    if args.command == "validate-manifest":
        path = Path(args.manifest)
        if not path.is_file():
            print(json.dumps({"verdict": "BLOCK", "errors": [f"missing staging manifest: {path}"]}, indent=2))
            return 1
        try:
            expected_cfg = load_candidate_config(Path(args.candidate_config)) if args.candidate_config else None
        except Exception as exc:
            print(json.dumps({"verdict": "BLOCK", "errors": [f"invalid candidate config: {exc}"]}, indent=2))
            return 1
        data = json.loads(path.read_text(encoding="utf-8"))
        res = validate_staging_manifest(
            data,
            expected_commit=args.expected_commit,
            expected_registry=args.expected_registry,
            expected_candidate_config=expected_cfg,
            expected_repository=args.expected_repository,
            require_provenance=args.require_provenance,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["verdict"] == "PASS" else 1

    if args.command == "emit-kustomize-args":
        source_path = Path(args.manifest or args.image_map)
        if not source_path.is_file():
            print(f"ERROR: missing manifest/image-map: {source_path}", file=sys.stderr)
            return 1
        data = json.loads(source_path.read_text(encoding="utf-8"))
        if args.image_map:
            res = validate_expected_image_map(
                data,
                expected_commit=args.expected_commit,
                expected_registry=args.expected_registry,
            )
        else:
            try:
                expected_cfg = load_candidate_config(Path(args.candidate_config)) if args.candidate_config else None
            except Exception as exc:
                print(f"ERROR: invalid candidate config: {exc}", file=sys.stderr)
                return 1
            res = validate_staging_manifest(
                data,
                expected_commit=args.expected_commit,
                expected_registry=args.expected_registry,
                expected_candidate_config=expected_cfg,
            )
        if res["verdict"] != "PASS":
            print(json.dumps(res, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        for svc in REQUIRED_SERVICES:
            entry = data["services"][svc]
            print(f"{svc}={entry['repository']}@{entry['digest']}")
        return 0

    if args.command == "resolve-eval-run":
        default_jobs = (
            STAGING_DEPLOY_JOB_NAMES if args.workflow_file == "deploy.yml" else EVAL_CANDIDATE_JOB_NAMES
        )
        expected_jobs = tuple(args.job_name) if args.job_name else default_jobs
        try:
            provenance = resolve_verified_workflow_run(
                api_url=os.environ.get("GITHUB_API_URL", "https://api.github.com"),
                repository=os.environ.get("GITHUB_REPOSITORY", ""),
                commit_sha=args.commit_sha,
                github_token=os.environ.get("GITHUB_TOKEN", ""),
                workflow_file=args.workflow_file,
                run_id=args.run_id,
                expected_job_names=expected_jobs,
                expected_artifact_name=args.artifact_name,
                expected_artifact_id=args.expected_artifact_id,
                expected_artifact_digest=args.expected_artifact_digest,
            )
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        if args.provenance_out:
            out_path = Path(args.provenance_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(provenance, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        if args.github_output:
            gh_path = Path(args.github_output)
            gh_path.parent.mkdir(parents=True, exist_ok=True)
            prefix = args.output_prefix
            with gh_path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(f"resolved_{prefix}_run_id={provenance['run_id']}\n")
                handle.write(f"{prefix}_artifact_id={provenance['artifact_id']}\n")
                handle.write(f"{prefix}_artifact_digest={provenance['artifact_digest']}\n")
        print(provenance["run_id"])
        return 0

    if args.command == "verify-rendered":
        source_path = Path(args.manifest or args.image_map)
        rendered_path = Path(args.rendered_yaml)
        if not source_path.is_file() or not rendered_path.is_file():
            print(json.dumps({"verdict": "BLOCK", "errors": ["missing manifest/image-map or rendered YAML file"]}, indent=2))
            return 1
        try:
            expected_cfg = load_candidate_config(Path(args.candidate_config)) if args.candidate_config else None
        except Exception as exc:
            print(json.dumps({"verdict": "BLOCK", "errors": [f"invalid candidate config: {exc}"]}, indent=2))
            return 1
        manifest_data = json.loads(source_path.read_text(encoding="utf-8"))
        rendered_text = rendered_path.read_text(encoding="utf-8")
        res = verify_rendered_k8s_images(
            manifest_data,
            rendered_text,
            expected_namespace=args.expected_namespace,
            expected_commit=args.expected_commit,
            expected_registry=args.expected_registry,
            expected_candidate_config=expected_cfg,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["verdict"] == "PASS" else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
