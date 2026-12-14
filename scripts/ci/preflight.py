#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

RELEASE_MANIFEST_SPECS: tuple[tuple[str, str], ...] = (
    ("services/core/go.mod", "non_empty_file"),
    ("services/ai/pyproject.toml", "non_empty_file"),
    ("apps/web/package.json", "non_empty_file"),
    ("contracts/openapi/core.yaml", "non_empty_file"),
    ("db/migrations", "non_empty_sql_dir"),
)

DOCS_ONLY_EXACT = {"readme.md", "license", "license.md", "changelog.md"}

MAKE_TARGET_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", re.MULTILINE)

EXPECTED_VERIFY_FEATURES: tuple[str, ...] = (
    "01-auth-and-tenant-isolation.md",
    "02-catalog-and-indexing.md",
    "03-document-ingestion-ocr.md",
    "04-entity-resolution-review.md",
    "05-procurement-sourcing-approvals.md",
    "06-receiving-lots-inventory.md",
    "07-three-way-invoice-reconcile.md",
    "08-procurement-copilot-and-ai-ops.md",
)

REQUIRED_LOCKFILES: tuple[str, ...] = (
    "services/core/go.sum",
    "services/ai/uv.lock",
    "apps/web/pnpm-lock.yaml",
    ".agents/skills/verify-pharmamatch/pnpm-lock.yaml",
)

REQUIRED_ACCEPTANCE_SCENARIOS: tuple[str, ...] = tuple(f"AT-{i:02d}" for i in range(1, 41))
AT_ID_RE = re.compile(r"\bAT-(?:0[1-9]|[1-3][0-9]|40)\b")
PENDING_WP_RE = re.compile(r"\bpending_wp\b", re.IGNORECASE)
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _is_non_empty_file(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0


def _dir_has_files(path: Path, suffix: str = "") -> bool:
    if not path.is_dir():
        return False
    for child in path.rglob("*"):
        if not child.is_file() or child.name.startswith("."):
            continue
        if suffix and child.suffix.lower() != suffix.lower():
            continue
        if child.stat().st_size > 0:
            return True
    return False


def _has_any_non_empty_file(base_dir: Path, names: tuple[str, ...]) -> bool:
    return any(_is_non_empty_file(base_dir / name) for name in names)


def _parse_make_targets(repo_root: Path) -> set[str]:
    makefile = repo_root / "Makefile"
    if not _is_non_empty_file(makefile):
        return set()
    text = makefile.read_text(encoding="utf-8", errors="replace")
    return set(MAKE_TARGET_RE.findall(text))


def _check_verify_skill_package(pkg_path: Path) -> bool:
    if not _is_non_empty_file(pkg_path):
        return False
    try:
        data = json.loads(pkg_path.read_text(encoding="utf-8"))
    except Exception:
        return False
    scripts = data.get("scripts") if isinstance(data, dict) else None
    return isinstance(scripts, dict) and isinstance(scripts.get("verify"), str) and bool(scripts["verify"].strip())


def _detect_manifests(repo_root: Path) -> tuple[dict[str, Any], list[str]]:
    activation_errors: list[str] = []
    make_targets = _parse_make_targets(repo_root)
    compose_targets = {"up", "migrate", "seed", "down"}
    has_compose_targets = compose_targets.issubset(make_targets)

    has_contracts = _is_non_empty_file(repo_root / "contracts" / "openapi" / "core.yaml")
    has_migrations = _dir_has_files(repo_root / "db" / "migrations", suffix=".sql")
    has_core_go = _is_non_empty_file(repo_root / "services" / "core" / "go.mod")
    has_ai_python = _is_non_empty_file(repo_root / "services" / "ai" / "pyproject.toml")
    has_web_node = _is_non_empty_file(repo_root / "apps" / "web" / "package.json")

    has_e2e_files = any(
        _is_non_empty_file(repo_root / candidate)
        for candidate in (
            ".agents/skills/verify-pharmamatch/scripts/journey.ts",
            "tests/e2e/playwright.config.ts",
            "tests/e2e/playwright.config.js",
            "apps/web/playwright.config.ts",
            "apps/web/playwright.config.js",
        )
    ) or (
        (repo_root / "tests" / "e2e").is_dir()
        and any(
            p.is_file() and p.stat().st_size > 0
            for p in (repo_root / "tests" / "e2e").rglob("*.spec.ts")
        )
    )
    e2e_required_targets = compose_targets | {"test-e2e"}
    if has_e2e_files and not e2e_required_targets.issubset(make_targets):
        missing_t = sorted(e2e_required_targets - make_targets)
        activation_errors.append(
            f"E2E tests present but Makefile missing required targets: {', '.join(missing_t)}"
        )
    has_e2e = has_e2e_files and has_web_node and e2e_required_targets.issubset(make_targets)

    manifests_dir = repo_root / "datasets" / "manifests"
    has_eval_data = any(
        _is_non_empty_file(f) and not f.name.startswith((".", "real-world"))
        and f.suffix in {".sha256", ".json"} for f in manifests_dir.glob("*")
    )
    data_files = (
        "data/pyproject.toml", "data/uv.lock", "data/src/pharmamatch_data/cli.py",
        "data/src/pharmamatch_data/pipeline.py", "data/dbt/dbt_project.yml",
        "datasets/sources/registry.json", "datasets/manifests/synthetic-dev.json",
        "datasets/fixtures/smoke/manifest.json", "datasets/generator/__init__.py",
        "evaluation/configs/smoke.yaml", "evaluation/scripts/run_eval.py",
        "scripts/data/stack.py", "compose.data.yaml", "data/tests/recovery/test_pipeline.py",
        "data/tests/recovery/test_publication.py", "data/src/pharmamatch_data/control.py",
        "scripts/data/parity.py", "data/tests/quality/test_parity.py",
        "data/tests/quality/test_catalog.py", "scripts/ci/component_proof.py",
        "data/src/pharmamatch_data/verification.py", "tests/eval/test_components_gate.py",
    )
    if "dp-test" in make_targets or (repo_root / "data").is_dir():
        missing_data = [f for f in data_files if not _is_non_empty_file(repo_root / f)]
        required = {"dp-test", "dp-bootstrap", "dp-test-integration", "dp-verify", "eval", "dataset"}
        missing_data.extend(sorted(required - make_targets))
        if missing_data:
            activation_errors.append("incomplete data platform: " + ", ".join(missing_data))
    eval_cfg_dir = repo_root / "evaluation" / "configs"
    smoke_cfg_present = _has_any_non_empty_file(
        eval_cfg_dir, ("smoke.yaml", "smoke.yml", "smoke.json")
    )
    release_cfg_present = _has_any_non_empty_file(
        eval_cfg_dir, ("release.yaml", "release.yml", "release.json")
    )
    eval_scripts_present = _is_non_empty_file(repo_root / "evaluation/scripts/run_eval.py")
    has_frozen_test = _is_non_empty_file(
        repo_root / "datasets" / "manifests" / "frozen-test.sha256"
    )
    has_eval_target = "eval" in make_targets
    has_dataset_target = "dataset" in make_targets

    if smoke_cfg_present or release_cfg_present:
        if not has_eval_data:
            activation_errors.append(
                "Evaluation config present but datasets/manifests has no files"
            )
        if not has_ai_python:
            activation_errors.append(
                "Evaluation config present but services/ai/pyproject.toml is missing"
            )
        if not eval_scripts_present:
            activation_errors.append(
                "Evaluation activated by evaluation/configs/* but evaluation/scripts/run_eval.py runner is missing"
            )
        if not has_eval_target:
            activation_errors.append(
                "Evaluation activated by evaluation/configs/* but Makefile 'eval' target is missing"
            )
    if release_cfg_present:
        if not has_frozen_test:
            activation_errors.append(
                "Full evaluation activated by evaluation/configs/release.* but datasets/manifests/frozen-test.sha256 is missing"
            )
        if not has_dataset_target:
            activation_errors.append(
                "Full evaluation activated by evaluation/configs/release.* but Makefile 'dataset' target is missing"
            )

    has_eval_smoke = (
        has_eval_data
        and has_ai_python
        and smoke_cfg_present
        and eval_scripts_present
        and has_eval_target
    )
    sealed_runner = (
        "eval-sealed" in make_targets
        and _is_non_empty_file(repo_root / "evaluation/scripts/run_sealed.py")
    )
    if release_cfg_present and not sealed_runner:
        activation_errors.append("Release markers require the separate sealed evaluation runner")
    has_eval_full = (
        has_eval_smoke
        and sealed_runner
        and release_cfg_present
        and has_frozen_test
        and has_dataset_target
    )
    has_eval = has_eval_smoke

    has_lockfiles = any(
        _is_non_empty_file(repo_root / lockfile)
        for lockfile in (
            *REQUIRED_LOCKFILES,
            "apps/web/package-lock.json",
            "apps/web/yarn.lock",
        )
    )
    has_all_lockfiles = all(
        _is_non_empty_file(repo_root / lockfile) for lockfile in REQUIRED_LOCKFILES
    )

    verify_dir = repo_root / ".agents" / "skills" / "verify-pharmamatch"
    has_verify_skill_doc = _is_non_empty_file(verify_dir / "SKILL.md")
    verify_pkg_path = verify_dir / "package.json"
    verify_manifest_path = verify_dir / "manifest.json"
    verify_script_path = verify_dir / "scripts" / "verify.ts"
    verify_activated = any(p.is_file() for p in (verify_pkg_path, verify_manifest_path, verify_script_path))
    verify_manifest_ok = False

    verify_pkg_ok = _check_verify_skill_package(verify_pkg_path)
    verify_script_ok = _is_non_empty_file(verify_script_path)
    verify_full_ready = False
    verify_scope = ""

    if verify_activated:
        if not has_verify_skill_doc:
            activation_errors.append(
                "verify-pharmamatch runner activated but SKILL.md is missing"
            )
        if not verify_pkg_ok:
            activation_errors.append(
                "verify-pharmamatch runner activated but package.json with scripts.verify is missing or invalid"
            )
        if not verify_script_ok:
            activation_errors.append(
                "verify-pharmamatch runner activated but scripts/verify.ts is missing"
            )
        if not has_compose_targets:
            missing_t = sorted(compose_targets - make_targets)
            activation_errors.append(
                f"verify-pharmamatch runner activated but Makefile missing targets: {', '.join(missing_t)}"
            )

        cards = {card[3:-3]: card for card in EXPECTED_VERIFY_FEATURES}
        try:
            manifest = json.loads(verify_manifest_path.read_text(encoding="utf-8"))
            enabled = manifest["enabled_features"]
            scopes = manifest["scopes"]
            full = manifest["full_ready"]
            if not isinstance(enabled, list) or not enabled or type(full) is not bool:
                raise ValueError("expected enabled_features array and full_ready boolean")
            if not isinstance(scopes, dict) or set(enabled) != scopes.keys() or len(enabled) != len(scopes):
                raise ValueError("one unique scope per enabled feature required")
            for feature in enabled:
                if feature not in cards or not _is_non_empty_file(verify_dir / "features" / cards[feature]):
                    raise ValueError("unknown feature or missing card")
                if not re.fullmatch(r"full|wp(?:0[1-9]|1[0-2])-[a-z0-9-]+", scopes[feature]):
                    raise ValueError("invalid feature scope")
            if full and (scopes.keys() != cards.keys() or set(scopes.values()) != {"full"}):
                raise ValueError("full_ready requires all eight full scopes")
            verify_manifest_ok = True
            verify_full_ready = full
        except (OSError, TypeError, ValueError, KeyError) as exc:
            activation_errors.append(f"verify-pharmamatch manifest.json invalid: {exc}")

    has_verify_skill = (
        verify_activated
        and has_verify_skill_doc
        and verify_pkg_ok
        and verify_script_ok
        and verify_manifest_ok
        and has_compose_targets
    )
    verify_full_ready = bool(has_verify_skill and verify_full_ready)
    if has_verify_skill:
        verify_scope = "all" if verify_full_ready else "enabled"

    has_fault_files = _dir_has_files(repo_root / "tests" / "fault-injection")
    fault_required_targets = compose_targets | {"test-faults", "test-security"}
    if has_fault_files and not fault_required_targets.issubset(make_targets):
        missing_t = sorted(fault_required_targets - make_targets)
        activation_errors.append(
            f"Fault injection suite present but Makefile missing required targets: {', '.join(missing_t)}"
        )
    has_fault_suite = has_fault_files and fault_required_targets.issubset(make_targets)

    checklist_complete, _, _ = _inspect_release_checklist(repo_root)

    manifests: dict[str, Any] = {
        "has_contracts": has_contracts,
        "has_migrations": has_migrations,
        "has_core_go": has_core_go,
        "has_ai_python": has_ai_python,
        "has_web_node": has_web_node,
        "has_e2e": has_e2e,
        "has_eval_data": has_eval_data,
        "has_eval_smoke": has_eval_smoke,
        "has_eval_full": has_eval_full,
        "has_eval": has_eval,
        "has_lockfiles": has_lockfiles,
        "has_all_lockfiles": has_all_lockfiles,
        "has_verify_skill_doc": has_verify_skill_doc,
        "has_verify_skill": has_verify_skill,
        "verify_skill_full_ready": verify_full_ready,
        "verify_skill_scope": verify_scope,
        "has_fault_suite": has_fault_suite,
        "has_release_checklist_complete": checklist_complete,
    }
    return manifests, activation_errors


def _inspect_release_checklist(repo_root: Path) -> tuple[bool, int, list[str]]:
    checklist_path = repo_root / "docs" / "release-checklist.md"
    if not _is_non_empty_file(checklist_path):
        return False, 0, list(REQUIRED_ACCEPTANCE_SCENARIOS)

    pending_wp_rows = 0
    covered: set[str] = set()
    for raw_line in checklist_path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = raw_line.strip()
        if not stripped.startswith("|") or TABLE_SEP_RE.match(stripped):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells:
            continue
        if PENDING_WP_RE.search(stripped):
            pending_wp_rows += 1
            continue
        first_cell = cells[0]
        if first_cell.lower() in ("scenario", "id"):
            continue
        row_ids = AT_ID_RE.findall(first_cell)
        if row_ids and any(cell for cell in cells[1:]):
            covered.update(row_ids)

    missing_scenarios = sorted(set(REQUIRED_ACCEPTANCE_SCENARIOS) - covered)
    complete = pending_wp_rows == 0 and len(missing_scenarios) == 0
    return complete, pending_wp_rows, missing_scenarios


def _missing_release_manifests(repo_root: Path, manifests: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    for rel_path, kind in RELEASE_MANIFEST_SPECS:
        target = repo_root / rel_path
        if kind == "non_empty_file" and not _is_non_empty_file(target):
            missing.append(rel_path)
        elif kind == "non_empty_sql_dir" and not _dir_has_files(target, suffix=".sql"):
            missing.append(f"{rel_path}/*.sql")

    for lockfile in REQUIRED_LOCKFILES:
        if not _is_non_empty_file(repo_root / lockfile):
            missing.append(f"required lockfile: {lockfile}")

    for flag, label in (
        ("has_e2e", "runnable Playwright E2E harness + Makefile test-e2e"),
        ("has_eval_full", "runnable full M09 evaluation harness + frozen-test.sha256"),
        ("verify_skill_full_ready", "full 8-journey verify-pharmamatch harness (full_ready=true)"),
        ("has_fault_suite", "runnable fault-injection suite + Makefile test-faults"),
    ):
        if not manifests.get(flag):
            missing.append(label)

    checklist_path = repo_root / "docs" / "release-checklist.md"
    if not _is_non_empty_file(checklist_path):
        missing.append("docs/release-checklist.md (all AT-01..AT-40 passing with 0 pending_wp)")
    else:
        _, pending_wp_rows, missing_scenarios = _inspect_release_checklist(repo_root)
        if pending_wp_rows > 0:
            missing.append(
                f"docs/release-checklist.md has {pending_wp_rows} pending_wp row(s) (must be 0 for release)"
            )
        if missing_scenarios:
            missing.append(
                f"docs/release-checklist.md missing passing scenario(s): {', '.join(missing_scenarios)}"
            )

    return missing


def _run_git(repo_root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _normalize_git_paths(stdout: str) -> list[str]:
    paths: list[str] = []
    for raw_line in stdout.splitlines():
        cleaned = raw_line.strip().replace("\\", "/")
        if cleaned:
            paths.append(cleaned)
    return sorted(set(paths))


def _unquote_git_path(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return text.replace("\\", "/")


def _parse_porcelain_paths(stdout: str) -> list[str]:
    paths: list[str] = []
    for line in stdout.splitlines():
        if len(line) < 4:
            continue
        payload = line[3:].strip()
        if " -> " in payload:
            old_part, new_part = payload.split(" -> ", 1)
            for candidate in (old_part, new_part):
                cleaned = _unquote_git_path(candidate)
                if cleaned:
                    paths.append(cleaned)
        else:
            cleaned = _unquote_git_path(payload)
            if cleaned:
                paths.append(cleaned)
    return sorted(set(paths))


def _detect_changed_files(
    repo_root: Path,
    event_name: str,
    base_ref: str,
    head_ref: str,
) -> tuple[list[str], bool, str]:
    git_dir = _run_git(repo_root, ["rev-parse", "--git-dir"])
    if git_dir.returncode != 0:
        return [], False, "not_a_git_repo"

    head_check = _run_git(repo_root, ["rev-parse", "--verify", "HEAD"])
    if head_check.returncode != 0:
        status_proc = _run_git(
            repo_root,
            ["-c", "core.quotePath=false", "status", "--porcelain", "-uall"],
        )
        if status_proc.returncode == 0:
            return _parse_porcelain_paths(status_proc.stdout), False, "initial_unborn_head"
        return [], False, "initial_unborn_head"

    zero_sha = "0" * 40
    resolved_base = base_ref.strip()
    resolved_head = head_ref.strip() or "HEAD"

    if resolved_base == zero_sha and event_name == "push":
        return [], False, "new_branch_push"

    if resolved_base and resolved_base != zero_sha:
        diff_proc = _run_git(
            repo_root,
            ["diff", "--name-only", f"{resolved_base}...{resolved_head}"],
        )
        if diff_proc.returncode == 0:
            return _normalize_git_paths(diff_proc.stdout), True, "three_dot_diff"

        fallback_proc = _run_git(
            repo_root,
            ["diff", "--name-only", resolved_base, resolved_head],
        )
        if fallback_proc.returncode == 0:
            return _normalize_git_paths(fallback_proc.stdout), True, "two_dot_diff"
        return [], False, "diff_ref_unavailable"

    if event_name == "push":
        parent_check = _run_git(repo_root, ["rev-parse", "--verify", "HEAD~1"])
        if parent_check.returncode == 0:
            push_diff = _run_git(repo_root, ["diff", "--name-only", "HEAD~1", "HEAD"])
            if push_diff.returncode == 0:
                return _normalize_git_paths(push_diff.stdout), True, "head_parent_diff"
        return [], False, "root_commit_push"

    if event_name == "local":
        status_proc = _run_git(
            repo_root,
            ["-c", "core.quotePath=false", "status", "--porcelain", "-uall"],
        )
        if status_proc.returncode == 0:
            local_files = _parse_porcelain_paths(status_proc.stdout)
            if local_files:
                return local_files, True, "local_working_tree"
        return [], False, "local_clean_tree"

    return [], False, "non_diff_event"


def _is_pure_doc_path(rel_path: str) -> bool:
    lower = rel_path.lower()
    if lower in DOCS_ONLY_EXACT:
        return True
    if lower.startswith("docs/") and lower.endswith(".md"):
        return True
    if "/" not in lower and lower.endswith(".md"):
        return True
    return False


def _matches_any_prefix(paths: list[str], prefixes: tuple[str, ...]) -> bool:
    for path in paths:
        for prefix in prefixes:
            if path == prefix or path.startswith(prefix):
                return True
    return False


def _compute_trust(
    event_name: str,
    repository: str,
    pr_head_repo: str,
) -> tuple[str, str, bool]:
    if event_name == "pull_request_target":
        return "fork", "readonly", False
    if event_name == "pull_request":
        if not repository or not pr_head_repo or pr_head_repo.lower() != repository.lower():
            return "fork", "readonly", False
        return "trusted", "readwrite", True
    return "trusted", "readwrite", True


def compute_preflight(
    repo_root: Path,
    event_name: str,
    event_action: str,
    base_ref: str,
    head_ref: str,
    force_full: bool,
    strict_release: bool,
    repository: str = "",
    pr_head_repo: str = "",
) -> tuple[dict[str, Any], int]:
    manifests, activation_errors = _detect_manifests(repo_root)
    missing_release = _missing_release_manifests(repo_root, manifests)
    changed_files, diff_available, diff_source = _detect_changed_files(
        repo_root=repo_root,
        event_name=event_name,
        base_ref=base_ref,
        head_ref=head_ref,
    )
    candidate_trust, cache_mode, cache_write_allowed = _compute_trust(
        event_name=event_name,
        repository=repository,
        pr_head_repo=pr_head_repo,
    )

    short_circuit_reason = ""
    if event_name == "pull_request" and event_action == "converted_to_draft":
        short_circuit_reason = "converted_to_draft"

    docs_only = (
        not short_circuit_reason
        and not force_full
        and diff_available
        and len(changed_files) > 0
        and event_name in ("pull_request", "push", "local")
        and all(_is_pure_doc_path(p) for p in changed_files)
    )

    full_scope = (
        force_full
        or not diff_available
        or event_name in ("schedule", "workflow_dispatch")
        or _matches_any_prefix(
            changed_files,
            ("Makefile", "compose.yaml", ".github/workflows/ci.yml", "scripts/ci/",
             "data/", "datasets/", "evaluation/", "tests/eval/", "infra/data/",
             "compose.data.yaml", "scripts/data/", ".github/workflows/evaluation.yml"),
        )
    )

    if short_circuit_reason:
        run_plan_ci_gate = False
        run_contracts = False
        run_core_go = False
        run_ai_python = False
        run_web_node = False
        run_integration = False
        run_e2e = False
        run_eval_smoke = False
    else:
        run_plan_ci_gate = True

        run_contracts = manifests["has_contracts"] and (
            full_scope
            or (
                not docs_only
                and _matches_any_prefix(
                    changed_files,
                    (
                        "contracts/",
                        "db/migrations/",
                        "services/core/",
                        "services/ai/",
                        "apps/web/",
                    ),
                )
            )
        )

        run_core_go = manifests["has_core_go"] and (
            full_scope
            or (
                not docs_only
                and _matches_any_prefix(
                    changed_files,
                    ("services/core/", "contracts/", "db/migrations/"),
                )
            )
        )

        run_ai_python = manifests["has_ai_python"] and (
            full_scope
            or (
                not docs_only
                and _matches_any_prefix(
                    changed_files,
                    ("services/ai/", "contracts/", "datasets/", "evaluation/"),
                )
            )
        )

        run_web_node = manifests["has_web_node"] and (
            full_scope
            or (
                not docs_only
                and _matches_any_prefix(changed_files, ("apps/web/", "contracts/"))
            )
        )

        run_integration = (
            (manifests["has_core_go"] or manifests["has_ai_python"])
            and manifests["has_migrations"]
            and (
                full_scope
                or run_core_go
                or run_ai_python
                or run_contracts
                or (
                    not docs_only
                    and _matches_any_prefix(
                        changed_files,
                        (
                            "db/migrations/",
                            "tests/contract/",
                            "tests/security/",
                            "tests/fault-injection/",
                        ),
                    )
                )
            )
        )

        run_e2e = (
            manifests["has_e2e"]
            and manifests["has_web_node"]
            and (
                full_scope
                or run_web_node
                or run_core_go
                or run_ai_python
                or (
                    not docs_only
                    and _matches_any_prefix(changed_files, ("tests/e2e/",))
                )
            )
        )

        run_eval_smoke = (
            manifests["has_eval_smoke"]
            and manifests["has_ai_python"]
            and (
                full_scope
                or run_ai_python
                or run_contracts
                or (
                    not docs_only
                    and _matches_any_prefix(
                        changed_files,
                        ("datasets/", "evaluation/", "services/ai/prompts/"),
                    )
                )
            )
        )

    run_data = not short_circuit_reason and (full_scope or run_ai_python or run_contracts)
    strict_release_ok = len(missing_release) == 0 and len(activation_errors) == 0
    exit_code = 1 if (len(activation_errors) > 0 or (strict_release and not strict_release_ok)) else 0

    result: dict[str, Any] = {
        "event_name": event_name,
        "event_action": event_action,
        "short_circuit_reason": short_circuit_reason,
        "diff_source": diff_source,
        "diff_available": diff_available,
        "changed_files_count": len(changed_files),
        "changed_files": changed_files,
        "docs_only": docs_only,
        "candidate_trust": candidate_trust,
        "cache_mode": cache_mode,
        "cache_write_allowed": cache_write_allowed,
        "strict_release": strict_release,
        "strict_release_ok": strict_release_ok,
        "missing_release_manifests": missing_release,
        "activation_errors": activation_errors,
        **manifests,
        "run_plan_ci_gate": run_plan_ci_gate,
        "run_contracts": run_contracts,
        "run_core_go": run_core_go,
        "run_ai_python": run_ai_python,
        "run_web_node": run_web_node,
        "run_integration": run_integration,
        "run_e2e": run_e2e,
        "run_eval_smoke": run_eval_smoke,
        "run_data": run_data,
    }
    return result, exit_code


def _write_github_output(output_path: Path, payload: dict[str, Any]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    scalar_keys = (
        "short_circuit_reason",
        "docs_only",
        "candidate_trust",
        "cache_mode",
        "cache_write_allowed",
        "strict_release_ok",
        "has_contracts",
        "has_migrations",
        "has_core_go",
        "has_ai_python",
        "has_web_node",
        "has_e2e",
        "has_eval_data",
        "has_eval_smoke",
        "has_eval_full",
        "has_eval",
        "has_lockfiles",
        "has_all_lockfiles",
        "has_verify_skill_doc",
        "has_verify_skill",
        "verify_skill_full_ready",
        "verify_skill_scope",
        "has_fault_suite",
        "has_release_checklist_complete",
        "run_plan_ci_gate",
        "run_contracts",
        "run_core_go",
        "run_ai_python",
        "run_web_node",
        "run_integration",
        "run_e2e",
        "run_eval_smoke",
        "run_data",
    )
    lines: list[str] = []
    for key in scalar_keys:
        value = payload[key]
        if isinstance(value, bool):
            formatted = "true" if value else "false"
        else:
            formatted = str(value)
        lines.append(f"{key}={formatted}\n")
    with output_path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.writelines(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="PharmaMatch AI progressive CI/CD preflight router."
    )
    parser.add_argument("--repo-root", default=".", help="Repository root path.")
    parser.add_argument(
        "--event-name",
        default=os.environ.get("GITHUB_EVENT_NAME", "local"),
        help="GitHub Actions event name or local.",
    )
    parser.add_argument(
        "--event-action",
        default=os.environ.get("GITHUB_EVENT_ACTION")
        or os.environ.get("EVENT_ACTION")
        or "",
        help="GitHub Actions event action (e.g. converted_to_draft).",
    )
    parser.add_argument("--base-ref", default="", help="Git base ref or SHA.")
    parser.add_argument("--head-ref", default="", help="Git head ref or SHA.")
    parser.add_argument(
        "--force-full",
        action="store_true",
        help="Force all existing service verification stripes to run.",
    )
    parser.add_argument(
        "--strict-release",
        action="store_true",
        help="Fail closed if any required application or verification release prerequisite is missing.",
    )
    parser.add_argument(
        "--github-output",
        default="",
        help="Optional path to append GitHub Actions key=value outputs.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    repo_root = Path(args.repo_root).resolve()

    payload, exit_code = compute_preflight(
        repo_root=repo_root,
        event_name=args.event_name,
        event_action=args.event_action,
        base_ref=args.base_ref,
        head_ref=args.head_ref,
        force_full=args.force_full,
        strict_release=args.strict_release,
        repository=os.environ.get("GITHUB_REPOSITORY", ""),
        pr_head_repo=os.environ.get("PR_HEAD_REPO", ""),
    )

    if args.github_output:
        _write_github_output(Path(args.github_output), payload)

    print(json.dumps(payload, indent=2, ensure_ascii=False))

    if payload["activation_errors"]:
        for err in payload["activation_errors"]:
            print(f"ERROR: broken CI runner activation: {err}", file=sys.stderr)

    if exit_code != 0 and args.strict_release and payload["missing_release_manifests"]:
        missing_str = ", ".join(payload["missing_release_manifests"])
        print(
            f"ERROR: --strict-release failed; missing required release prerequisites: {missing_str}",
            file=sys.stderr,
        )

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
