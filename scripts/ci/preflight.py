#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

RELEASE_MANIFEST_SPECS: tuple[tuple[str, str], ...] = (
    ("services/core/go.mod", "file"),
    ("services/ai/pyproject.toml", "file"),
    ("apps/web/package.json", "file"),
    ("contracts/openapi/core.yaml", "file"),
    ("db/migrations", "non_empty_dir"),
)

DOCS_ONLY_EXACT = {"readme.md", "license", "license.md", "changelog.md"}


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _dir_has_files(path: Path) -> bool:
    if not path.is_dir():
        return False
    return any(
        child.is_file() and not child.name.startswith(".")
        for child in path.rglob("*")
    )


def _detect_manifests(repo_root: Path) -> dict[str, bool]:
    has_contracts = (repo_root / "contracts" / "openapi" / "core.yaml").is_file()
    has_migrations = _dir_has_files(repo_root / "db" / "migrations")
    has_core_go = (repo_root / "services" / "core" / "go.mod").is_file()
    has_ai_python = (repo_root / "services" / "ai" / "pyproject.toml").is_file()
    has_web_node = (repo_root / "apps" / "web" / "package.json").is_file()

    has_e2e = any(
        (repo_root / candidate).is_file()
        for candidate in (
            "tests/e2e/playwright.config.ts",
            "tests/e2e/playwright.config.js",
            "apps/web/playwright.config.ts",
            "apps/web/playwright.config.js",
        )
    ) or (
        (repo_root / "tests" / "e2e").is_dir()
        and any((repo_root / "tests" / "e2e").rglob("*.spec.ts"))
    )

    has_eval = (
        (repo_root / "evaluation" / "scripts").is_dir()
        and any((repo_root / "evaluation" / "scripts").glob("*.py"))
    ) or (
        (repo_root / "datasets" / "manifests").is_dir()
        and _dir_has_files(repo_root / "datasets" / "manifests")
    )

    has_lockfiles = any(
        (repo_root / lockfile).is_file()
        for lockfile in (
            "services/core/go.sum",
            "services/ai/uv.lock",
            "apps/web/pnpm-lock.yaml",
            "apps/web/package-lock.json",
            "apps/web/yarn.lock",
        )
    )

    has_verify_skill = (
        repo_root / ".agents" / "skills" / "verify-pharmamatch" / "SKILL.md"
    ).is_file()

    has_fault_suite = _dir_has_files(repo_root / "tests" / "fault-injection")

    return {
        "has_contracts": has_contracts,
        "has_migrations": has_migrations,
        "has_core_go": has_core_go,
        "has_ai_python": has_ai_python,
        "has_web_node": has_web_node,
        "has_e2e": has_e2e,
        "has_eval": has_eval,
        "has_lockfiles": has_lockfiles,
        "has_verify_skill": has_verify_skill,
        "has_fault_suite": has_fault_suite,
    }


def _missing_release_manifests(repo_root: Path) -> list[str]:
    missing: list[str] = []
    for rel_path, kind in RELEASE_MANIFEST_SPECS:
        target = repo_root / rel_path
        if kind == "file" and not target.is_file():
            missing.append(rel_path)
        elif kind == "non_empty_dir" and not _dir_has_files(target):
            missing.append(rel_path)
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
    manifests = _detect_manifests(repo_root)
    missing_release = _missing_release_manifests(repo_root)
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
            ("Makefile", "compose.yaml", ".github/workflows/ci.yml", "scripts/ci/"),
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
            manifests["has_eval"]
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

    strict_release_ok = len(missing_release) == 0
    exit_code = 1 if (strict_release and not strict_release_ok) else 0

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
        **manifests,
        "run_plan_ci_gate": run_plan_ci_gate,
        "run_contracts": run_contracts,
        "run_core_go": run_core_go,
        "run_ai_python": run_ai_python,
        "run_web_node": run_web_node,
        "run_integration": run_integration,
        "run_e2e": run_e2e,
        "run_eval_smoke": run_eval_smoke,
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
        "has_eval",
        "has_lockfiles",
        "has_verify_skill",
        "has_fault_suite",
        "run_plan_ci_gate",
        "run_contracts",
        "run_core_go",
        "run_ai_python",
        "run_web_node",
        "run_integration",
        "run_e2e",
        "run_eval_smoke",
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
        help="Fail closed if any required application release manifest is missing.",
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

    if exit_code != 0:
        missing_str = ", ".join(payload["missing_release_manifests"])
        print(
            f"ERROR: --strict-release failed; missing required release manifests: {missing_str}",
            file=sys.stderr,
        )

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
