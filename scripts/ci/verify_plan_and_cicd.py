#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import yaml

REQUIRED_WORKFLOWS: tuple[str, ...] = (
    "ci.yml",
    "evaluation.yml",
    "deploy.yml",
    "verification-factory.yml",
)

AUTHORITATIVE_PLAN_FILES: tuple[str, ...] = (
    "README.md",
    "00-master-executive-plan.md",
    "01-buymed-company-and-jd-alignment.md",
    "02-poteto-agentic-architecture.md",
    "03-work-packages-execution-roadmap.md",
    "04-ui-ux-design-and-feature-map.md",
    "05-verification-and-recheck-loop.md",
    "06-cicd-and-devops-blueprint.md",
    "07-career-portfolio-execution-playbook.md",
)

REQUIRED_PLAN_FILES: tuple[str, ...] = (
    *AUTHORITATIVE_PLAN_FILES,
    "08-verification-audit-report.md",
)

SUPPORTED_MERMAID_HEADERS: tuple[str, ...] = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "stateDiagram-v2",
    "stateDiagram",
    "erDiagram",
    "classDiagram",
    "xychart-beta",
)

JD_TECH_KEYWORDS: tuple[str, ...] = (
    "Python",
    "FastAPI",
    "Golang",
    "Next.js",
    "PaddleOCR",
    "Docling",
    "Qdrant",
    "BM25",
    "RRF",
    "LangGraph",
    "Celery",
    "Redis",
    "PostgreSQL",
    "Langfuse",
    "OpenTelemetry",
    "GCP",
    "Terraform",
    "GitHub Actions",
)

UNTRUSTED_RUN_EXPR_RE = re.compile(
    r"\$\{\{\s*(github\.event\.|github\.head_ref|inputs\.)",
    re.IGNORECASE,
)

COMMIT_SHA_ACTION_RE = re.compile(r"@[0-9a-f]{40}\s*$")

MERMAID_HTML_TAG_RE = re.compile(r"</?(?:br|div|span|b|i)\b[^>]*>", re.IGNORECASE)

STRUCTURAL_LEAK_REGEXES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "internal_vn_host",
        re.compile(r"\binternal\.[a-z0-9.-]+\.vn\b", re.IGNORECASE),
    ),
    (
        "openai_like_key",
        re.compile(r"(?<![A-Za-z0-9_-])sk-(?:proj-)?[A-Za-z0-9_-]{16,}"),
    ),
    (
        "github_pat",
        re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{12,}"),
    ),
    (
        "google_api_key",
        re.compile(r"(?<![A-Za-z0-9_])AIza[0-9A-Za-z_-]{16,}"),
    ),
    (
        "private_key_block",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    ),
)

SLOP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "todo_fix_later",
        re.compile(re.escape(": ".join(("TODO", "fix later"))), re.IGNORECASE),
    ),
    (
        "js_do_not_remove",
        re.compile(re.escape(" ".join(("//", "do", "not", "remove"))), re.IGNORECASE),
    ),
    (
        "py_do_not_remove",
        re.compile(re.escape(" ".join(("#", "do", "not", "remove"))), re.IGNORECASE),
    ),
    (
        "ts_ignore",
        re.compile(re.escape("-".join(("@ts", "ignore"))), re.IGNORECASE),
    ),
)

DISALLOWED_DASHES: tuple[tuple[str, str], ...] = (
    ("em_dash", "\u2014"),
    ("en_dash", "\u2013"),
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _detect_needs_cycles(jobs: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    graph: dict[str, list[str]] = {}
    for job_name, job_cfg in jobs.items():
        if not isinstance(job_cfg, dict):
            continue
        raw_needs = job_cfg.get("needs", [])
        if isinstance(raw_needs, str):
            needs_list = [raw_needs]
        elif isinstance(raw_needs, list):
            needs_list = [str(item) for item in raw_needs]
        else:
            needs_list = []
        for dep in needs_list:
            if dep not in jobs:
                errors.append(f"job '{job_name}' depends on unknown job '{dep}'")
        graph[job_name] = [dep for dep in needs_list if dep in jobs]

    state: dict[str, int] = {}

    def dfs(node: str, stack: list[str]) -> None:
        state[node] = 1
        for dep in graph.get(node, []):
            dep_state = state.get(dep, 0)
            if dep_state == 1:
                cycle_start = stack.index(dep) if dep in stack else 0
                cycle_path = " -> ".join(stack[cycle_start:] + [dep])
                errors.append(f"cycle detected in needs DAG: {cycle_path}")
            elif dep_state == 0:
                dfs(dep, stack + [dep])
        state[node] = 2

    for node in graph:
        if state.get(node, 0) == 0:
            dfs(node, [node])

    return errors


def check_workflows_and_security(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    wf_dir = repo_root / ".github" / "workflows"
    checked_workflows: list[str] = []
    sha_pinned_uses = 0

    for req_name in REQUIRED_WORKFLOWS:
        if not (wf_dir / req_name).is_file():
            errors.append(f"missing required workflow: .github/workflows/{req_name}")

    if not (repo_root / "scripts" / "ci" / "release_gate.py").is_file():
        errors.append("missing scripts/ci/release_gate.py")

    dependabot_path = repo_root / ".github" / "dependabot.yml"
    if not dependabot_path.is_file():
        errors.append("missing .github/dependabot.yml")
    else:
        try:
            dep_doc = yaml.safe_load(dependabot_path.read_text(encoding="utf-8"))
            if not isinstance(dep_doc, dict) or dep_doc.get("version") != 2:
                errors.append(".github/dependabot.yml must declare version: 2")
        except Exception as exc:
            errors.append(f".github/dependabot.yml invalid YAML: {exc}")

    codeowners_path = repo_root / ".github" / "CODEOWNERS"
    if not codeowners_path.is_file() or codeowners_path.stat().st_size == 0:
        errors.append("missing or empty .github/CODEOWNERS")

    wf_files = (
        sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
        if wf_dir.is_dir()
        else []
    )

    for wf_path in wf_files:
        rel = wf_path.relative_to(repo_root).as_posix()
        checked_workflows.append(rel)
        raw_text = wf_path.read_text(encoding="utf-8")
        try:
            doc = yaml.safe_load(raw_text)
        except Exception as exc:
            errors.append(f"{rel}: YAML parse failed: {exc}")
            continue

        if not isinstance(doc, dict):
            errors.append(f"{rel}: top-level YAML document must be a mapping")
            continue

        if "on" not in doc and True not in doc:
            errors.append(f"{rel}: missing trigger block ('on')")
        elif True in doc and "on" not in doc:
            errors.append(f"{rel}: unquoted on: key parsed as boolean True; quote as '\"on\":'")

        if wf_path.name == "deploy.yml" and isinstance(doc.get("on"), dict):
            push_cfg = doc["on"].get("push")
            if isinstance(push_cfg, dict) and isinstance(push_cfg.get("tags"), list):
                tag_patterns = [str(t) for t in push_cfg["tags"]]
                if "v*.*.*" in tag_patterns and "!v*-*" not in tag_patterns:
                    errors.append(
                        f"{rel}: push.tags includes 'v*.*.*' without '!v*-*' exclusion for milestone/pre-release tags"
                    )

        perms = doc.get("permissions")
        if not isinstance(perms, dict) or not perms:
            errors.append(f"{rel}: missing explicit top-level permissions mapping")
        elif perms.get("contents") != "read":
            errors.append(f"{rel}: top-level permissions.contents must be 'read'")

        concurrency = doc.get("concurrency")
        if not isinstance(concurrency, dict) or not concurrency.get("group"):
            errors.append(f"{rel}: missing explicit top-level concurrency.group")

        jobs = doc.get("jobs")
        if not isinstance(jobs, dict) or not jobs:
            errors.append(f"{rel}: missing non-empty jobs mapping")
            continue

        for cycle_err in _detect_needs_cycles(jobs):
            errors.append(f"{rel}: {cycle_err}")

        for job_name, job_cfg in jobs.items():
            if not isinstance(job_cfg, dict):
                errors.append(f"{rel}: job '{job_name}' must be a mapping")
                continue

            timeout = job_cfg.get("timeout-minutes")
            if not isinstance(timeout, int) or timeout <= 0:
                errors.append(f"{rel}: job '{job_name}' missing positive integer timeout-minutes")

            job_uses = job_cfg.get("uses")
            if isinstance(job_uses, str) and not job_uses.startswith("./"):
                if not COMMIT_SHA_ACTION_RE.search(job_uses):
                    errors.append(
                        f"{rel}: job '{job_name}' uses '{job_uses}' not pinned to a 40-char commit SHA"
                    )
                else:
                    sha_pinned_uses += 1

            steps = job_cfg.get("steps", [])
            if not isinstance(steps, list):
                continue

            for idx, step in enumerate(steps):
                if not isinstance(step, dict):
                    continue
                step_label = step.get("name") or f"step[{idx}]"
                uses = step.get("uses")
                if isinstance(uses, str) and not uses.startswith("./"):
                    if not COMMIT_SHA_ACTION_RE.search(uses):
                        errors.append(
                            f"{rel}: job '{job_name}' {step_label} uses '{uses}' not pinned to a 40-char commit SHA"
                        )
                    else:
                        sha_pinned_uses += 1

                run_cmd = step.get("run")
                if isinstance(run_cmd, str):
                    match = UNTRUSTED_RUN_EXPR_RE.search(run_cmd)
                    if match:
                        errors.append(
                            f"{rel}: job '{job_name}' {step_label} interpolates untrusted expression "
                            f"'{match.group(0)}' inside run:"
                        )

    return {
        "id": "check_1_workflows_security",
        "name": "Workflow YAML & Security Gate",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "workflows_checked": checked_workflows,
            "sha_pinned_action_refs": sha_pinned_uses,
        },
        "errors": errors,
    }


def _run_python_script(
    script_path: Path,
    args: list[str],
    env_overrides: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    env = os.environ.copy()
    for key in ("GITHUB_REPOSITORY", "PR_HEAD_REPO", "GITHUB_EVENT_NAME", "GITHUB_EVENT_ACTION", "EVENT_ACTION"):
        env.pop(key, None)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        [sys.executable, str(script_path), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    parsed: dict[str, Any] | None = None
    if proc.stdout.strip():
        try:
            parsed = json.loads(proc.stdout)
        except json.JSONDecodeError:
            parsed = None
    return proc.returncode, parsed, proc.stderr.strip()


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def check_preflight_self_test(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    preflight_script = repo_root / "scripts" / "ci" / "preflight.py"
    release_gate_script = repo_root / "scripts" / "ci" / "release_gate.py"
    if not preflight_script.is_file():
        return {
            "id": "check_2_preflight_selftest",
            "name": "Preflight & Release Gate Self-Test",
            "status": "FAIL",
            "details": {},
            "errors": ["missing scripts/ci/preflight.py"],
        }

    normal_rc, normal_json, normal_err = _run_python_script(
        preflight_script, ["--repo-root", str(repo_root)]
    )
    if normal_rc != 0 or not isinstance(normal_json, dict):
        errors.append(f"preflight.py normal run failed (rc={normal_rc}): {normal_err}")
        normal_json = {}
    else:
        required_keys = (
            "run_plan_ci_gate",
            "run_contracts",
            "run_core_go",
            "run_ai_python",
            "run_web_node",
            "run_integration",
            "run_e2e",
            "run_eval_smoke",
            "has_eval_data",
            "has_eval_smoke",
            "has_eval_full",
            "has_verify_skill_doc",
            "has_verify_skill",
            "verify_skill_full_ready",
            "verify_skill_scope",
            "docs_only",
            "candidate_trust",
            "short_circuit_reason",
            "activation_errors",
        )
        missing_keys = [k for k in required_keys if k not in normal_json]
        if missing_keys:
            errors.append(f"preflight.py JSON missing keys: {', '.join(missing_keys)}")

    strict_rc, _, _ = _run_python_script(
        preflight_script, ["--repo-root", str(repo_root), "--strict-release"]
    )
    repo_has_all_release_manifests = bool(normal_json.get("strict_release_ok", False))
    if not repo_has_all_release_manifests and strict_rc == 0:
        errors.append(
            "preflight.py --strict-release returned 0 despite missing release prerequisites in repo"
        )
    elif repo_has_all_release_manifests and strict_rc != 0:
        errors.append(
            "preflight.py --strict-release failed even though strict_release_ok is True"
        )

    with tempfile.TemporaryDirectory(prefix="pharmamatch_preflight_selftest_") as tmp_dir:
        tmp = Path(tmp_dir)
        empty_strict_rc, _, _ = _run_python_script(
            preflight_script, ["--repo-root", str(tmp), "--strict-release"]
        )
        if empty_strict_rc == 0:
            errors.append(
                "preflight.py --strict-release returned 0 on an empty workspace (must fail closed)"
            )

        placeholder_dir = tmp / "placeholders"
        for rel in (
            "services/core/go.mod",
            "services/ai/pyproject.toml",
            "apps/web/package.json",
            "contracts/openapi/core.yaml",
            "db/migrations/0001_init.sql",
        ):
            _write_text(placeholder_dir / rel, "placeholder\n")
        ph_rc, ph_json, _ = _run_python_script(
            preflight_script, ["--repo-root", str(placeholder_dir), "--strict-release"]
        )
        if ph_rc == 0 or not ph_json or ph_json.get("strict_release_ok") is not False:
            errors.append(
                "H5 regression: preflight.py --strict-release passed with only 5 placeholder files and no eval/E2E/fault/verify harnesses"
            )

        m3_eval_dir = tmp / "m3_eval"
        _write_text(m3_eval_dir / "services/ai/pyproject.toml", "[project]\nname='ai'\n")
        _write_text(m3_eval_dir / "datasets/manifests/seed.sha256", "abc123  seed.jsonl\n")
        rc1, j1, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_eval_dir)])
        if (
            rc1 != 0
            or not j1
            or j1.get("has_eval_data") is not True
            or j1.get("has_eval_smoke") is not False
            or j1.get("has_eval_full") is not False
            or j1.get("run_eval_smoke") is not False
        ):
            errors.append(
                "M3 eval data-only state failed: manifest checksum alone must not enable has_eval_smoke or run_eval_smoke"
            )

        _write_text(m3_eval_dir / "Makefile", "eval:\n\t@echo eval\n")
        _write_text(m3_eval_dir / "evaluation/configs/smoke.yaml", "suite: smoke\n")
        _write_text(m3_eval_dir / "evaluation/scripts/run_eval.py", "print('ok')\n")
        rc2, j2, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_eval_dir)])
        if (
            rc2 != 0
            or not j2
            or j2.get("has_eval_smoke") is not True
            or j2.get("has_eval_full") is not False
            or j2.get("run_eval_smoke") is not True
        ):
            errors.append("M3 eval smoke-runnable state failed to activate run_eval_smoke")

        _write_text(m3_eval_dir / "Makefile", "dataset:\n\t@echo ds\neval:\n\t@echo eval\n")
        _write_text(m3_eval_dir / "evaluation/configs/release.yaml", "suite: all\n")
        _write_text(m3_eval_dir / "datasets/manifests/frozen-test.sha256", "a" * 64 + "  test.jsonl\n")
        rc3, j3, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_eval_dir)])
        if rc3 == 0 or not j3 or j3.get("has_eval_full") is not False:
            errors.append("M3 eval release markers alone enabled the smoke-only runner")
        _write_text(m3_eval_dir / "evaluation/scripts/run_sealed.py", "print('sealed fixture')\n")
        _write_text(m3_eval_dir / "Makefile", "dataset:\n\t@echo ds\neval:\n\t@echo eval\neval-sealed:\n\t@echo sealed\n")
        rc3, j3, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_eval_dir)])
        if rc3 != 0 or not j3 or j3.get("has_eval_full") is not True:
            errors.append("M3 eval full-ready state failed to set has_eval_full=True")

        (m3_eval_dir / "evaluation/scripts/run_eval.py").unlink()
        _write_text(m3_eval_dir / "evaluation/scripts/metrics.py", "print(1)\n")
        rc4, j4, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_eval_dir)])
        if rc4 == 0 or not j4 or not j4.get("activation_errors"):
            errors.append(
                "M3 deletion-after-activation check failed: deleting evaluation runner must fail preflight closed"
            )

        m3_verify_dir = tmp / "m3_verify"
        skill_root = m3_verify_dir / ".agents/skills/verify-pharmamatch"
        _write_text(skill_root / "SKILL.md", "# verify-pharmamatch\n")
        vrc1, vj1, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_verify_dir)])
        if (
            vrc1 != 0
            or not vj1
            or vj1.get("has_verify_skill_doc") is not True
            or vj1.get("has_verify_skill") is not False
        ):
            errors.append(
                "M3 verify-skill doc-only state failed: SKILL.md alone must not activate verification-factory runner"
            )

        _write_text(
            m3_verify_dir / "Makefile",
            "up:\n\t@echo up\nmigrate:\n\t@echo m\nseed:\n\t@echo s\ndown:\n\t@echo d\n",
        )
        _write_text(
            skill_root / "package.json",
            json.dumps({"name": "verify-pharmamatch", "scripts": {"verify": "tsx scripts/verify.ts"}}),
        )
        _write_text(
            skill_root / "manifest.json",
            json.dumps({"enabled_features": ["auth-and-tenant-isolation"], "full_ready": False, "scopes": {"auth-and-tenant-isolation": "wp01-foundation"}}),
        )
        _write_text(skill_root / "features/01-auth-and-tenant-isolation.md", "# Foundation\n")
        _write_text(skill_root / "scripts/verify.ts", "console.log('ok');\n")
        vrc2, vj2, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_verify_dir)])
        if (
            vrc2 != 0
            or not vj2
            or vj2.get("has_verify_skill") is not True
            or vj2.get("verify_skill_full_ready") is not False
            or vj2.get("verify_skill_scope") != "enabled"
        ):
            errors.append(
                "M3 verify-skill partial WP01 state failed: expected has_verify_skill=True, full_ready=False, scope='enabled'"
            )

        (skill_root / "scripts/verify.ts").unlink()
        vrc3, vj3, _ = _run_python_script(preflight_script, ["--repo-root", str(m3_verify_dir)])
        if vrc3 == 0 or not vj3 or not vj3.get("activation_errors"):
            errors.append(
                "M3 verify-skill deletion-after-activation check failed: deleting scripts/verify.ts must fail preflight closed"
            )

        fork_rc, fork_json, _ = _run_python_script(
            preflight_script,
            ["--repo-root", str(repo_root), "--event-name", "pull_request"],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "ext/repo",
            },
        )
        if fork_rc != 0 or not fork_json or fork_json.get("candidate_trust") != "fork" or fork_json.get("cache_write_allowed") is not False:
            errors.append("preflight.py fork PR trust check failed (expected fork + cache_write_allowed=False)")

        del_fork_rc, del_fork_json, _ = _run_python_script(
            preflight_script,
            ["--repo-root", str(repo_root), "--event-name", "pull_request"],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "",
            },
        )
        if del_fork_rc != 0 or not del_fork_json or del_fork_json.get("candidate_trust") != "fork" or del_fork_json.get("cache_write_allowed") is not False:
            errors.append("preflight.py deleted-fork PR failed to fail closed (empty PR_HEAD_REPO must be fork)")

        same_rc, same_json, _ = _run_python_script(
            preflight_script,
            ["--repo-root", str(repo_root), "--event-name", "pull_request"],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "org/pharmamatch-ai",
            },
        )
        if same_rc != 0 or not same_json or same_json.get("candidate_trust") != "trusted" or same_json.get("cache_write_allowed") is not True:
            errors.append("preflight.py same-repo PR trust check failed (expected trusted + cache_write_allowed=True)")

        gh_out_path = tmp / "github_output.txt"
        draft_rc, draft_json, _ = _run_python_script(
            preflight_script,
            [
                "--repo-root",
                str(repo_root),
                "--event-name",
                "pull_request",
                "--event-action",
                "converted_to_draft",
                "--github-output",
                str(gh_out_path),
            ],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "org/pharmamatch-ai",
            },
        )
        run_lane_keys = (
            "run_plan_ci_gate",
            "run_contracts",
            "run_core_go",
            "run_ai_python",
            "run_web_node",
            "run_integration",
            "run_e2e",
            "run_eval_smoke",
        )
        if (
            draft_rc != 0
            or not draft_json
            or draft_json.get("short_circuit_reason") != "converted_to_draft"
            or any(draft_json.get(k) is not False for k in run_lane_keys)
            or any(draft_json.get(k) != value for k, value in normal_json.items()
                   if k.startswith(("has_", "verify_skill_")))
        ):
            errors.append("preflight.py converted_to_draft short-circuit failed to disable all run_* lanes")

        if not gh_out_path.is_file():
            errors.append("preflight.py --github-output failed to create output file")
        else:
            gh_text = gh_out_path.read_text(encoding="utf-8")
            for expected_line in (
                "short_circuit_reason=converted_to_draft",
                "candidate_trust=trusted",
                "run_plan_ci_gate=false",
                *(f"{k}={str(normal_json.get(k)).lower()}"
                  for k in ("has_eval_smoke", "has_eval_full", "verify_skill_full_ready")),
            ):
                if expected_line not in gh_text.splitlines():
                    errors.append(f"preflight.py --github-output missing expected entry '{expected_line}'")

    if release_gate_script.is_file():
        rg_rc, rg_json, rg_err = _run_python_script(release_gate_script, ["self-test"])
        if rg_rc != 0 or not isinstance(rg_json, dict) or rg_json.get("status") != "PASS":
            errors.append(f"release_gate.py self-test failed (rc={rg_rc}): {rg_err or rg_json}")
    else:
        errors.append("missing scripts/ci/release_gate.py for H5/M2/H6 self-test")

    return {
        "id": "check_2_preflight_selftest",
        "name": "Preflight & Release Gate Self-Test",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "normal_exit": normal_rc,
            "repo_strict_exit": strict_rc,
            "repo_has_all_release_manifests": repo_has_all_release_manifests,
            "run_plan_ci_gate": normal_json.get("run_plan_ci_gate"),
            "candidate_trust": normal_json.get("candidate_trust"),
            "sub_assertions_verified": [
                "normal",
                "strict_release_empty",
                "strict_release_five_placeholders_blocked",
                "m3_eval_data_only_inactive",
                "m3_eval_smoke_runnable",
                "m3_eval_full_ready",
                "m3_eval_deleted_runner_fail_closed",
                "m3_verify_doc_only_inactive",
                "m3_verify_partial_wp01_enabled_scope",
                "m3_verify_deleted_runner_fail_closed",
                "fork_pr",
                "deleted_fork_pr",
                "same_repo_pr",
                "converted_to_draft_short_circuit",
                "github_output",
                "release_gate_h5_m2_h6_self_test",
            ],
        },
        "errors": errors,
    }


def _extract_mermaid_blocks(text: str) -> tuple[list[tuple[int, str]], list[str]]:
    blocks: list[tuple[int, str]] = []
    errors: list[str] = []
    lines = text.splitlines()
    in_mermaid = False
    start_line = 0
    buf: list[str] = []

    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not in_mermaid:
            if re.match(r"^`{3,}\s*mermaid\b", stripped, re.IGNORECASE):
                in_mermaid = True
                start_line = lineno
                buf = []
        else:
            if re.match(r"^`{3,}\s*$", stripped):
                blocks.append((start_line, "\n".join(buf)))
                in_mermaid = False
                buf = []
            else:
                buf.append(line)

    if in_mermaid:
        errors.append(f"unclosed mermaid code fence starting at line {start_line}")

    return blocks, errors


def _find_unquoted_mermaid_bracket_parens(block_body: str, start_line: int) -> list[str]:
    issues: list[str] = []
    for offset, line in enumerate(block_body.splitlines(), start=1):
        stripped = line.strip()
        if (
            not stripped
            or stripped.startswith("%%")
            or stripped.startswith(("classDef ", "style ", "linkStyle ", "click "))
        ):
            continue
        i = 0
        n = len(line)
        while i < n:
            if line[i] != "[":
                i += 1
                continue
            if i > 0 and line[i - 1] in ("(", "{"):
                i += 1
                continue
            start_idx = i + 1
            if start_idx < n and line[start_idx] == "[":
                start_idx += 1
            if start_idx < n and line[start_idx] == "(":
                i += 1
                continue
            if start_idx < n and line[start_idx] == '"':
                close_q = line.find('"', start_idx + 1)
                if close_q != -1:
                    close_b = line.find("]", close_q + 1)
                    i = close_b + 1 if close_b != -1 else close_q + 1
                    continue
            close_b = line.find("]", start_idx)
            if close_b == -1:
                i += 1
                continue
            inner = line[start_idx:close_b].strip()
            if inner and not (inner.startswith('"') and inner.endswith('"')):
                if "(" in inner or ")" in inner:
                    issues.append(
                        f"line {start_line + offset}: unquoted parentheses inside Mermaid node label '[{inner}]'"
                    )
            i = close_b + 1
    return issues


def _strip_code_fences(text: str) -> str:
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        stripped = line.lstrip()
        if not in_fence:
            match = re.match(r"^(`{3,}|~{3,})", stripped)
            if match:
                in_fence = True
                fence_char = match.group(1)[0]
                fence_len = len(match.group(1))
                out.append("")
            else:
                out.append(line)
        else:
            if re.match(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$", stripped):
                in_fence = False
            out.append("")
    return "\n".join(out)


def _extract_markdown_links(text: str) -> list[tuple[int, str]]:
    cleaned = _strip_code_fences(text)
    links: list[tuple[int, str]] = []
    open_re = re.compile(r"!?\[[^\]]*\]\(")
    for lineno, line in enumerate(cleaned.splitlines(), start=1):
        inline_scrubbed = re.sub(r"`[^`]*`", "", line)
        pos = 0
        while True:
            match = open_re.search(inline_scrubbed, pos)
            if not match:
                break
            idx = match.end()
            if idx >= len(inline_scrubbed):
                break
            if inline_scrubbed[idx] == "<":
                end_angle = inline_scrubbed.find(">", idx + 1)
                if end_angle == -1:
                    pos = idx
                    continue
                target = inline_scrubbed[idx + 1 : end_angle].strip()
                close_paren = inline_scrubbed.find(")", end_angle + 1)
                pos = close_paren + 1 if close_paren != -1 else end_angle + 1
                links.append((lineno, target))
                continue

            depth = 1
            end = idx
            while end < len(inline_scrubbed) and depth > 0:
                ch = inline_scrubbed[end]
                if ch == "\\" and end + 1 < len(inline_scrubbed):
                    end += 2
                    continue
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        break
                end += 1

            if depth == 0:
                raw_dest = inline_scrubbed[idx:end].strip()
                target = re.split(r'\s+["\']', raw_dest, maxsplit=1)[0].strip()
                links.append((lineno, target))
                pos = end + 1
            else:
                pos = idx
    return links


def check_plan_completeness_mermaid_links(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    plan_dir = repo_root / "docs" / "plan"
    present_files: list[str] = []
    mermaid_count = 0
    links_checked = 0

    for filename in REQUIRED_PLAN_FILES:
        file_path = plan_dir / filename
        if not file_path.is_file():
            errors.append(f"missing required plan document: docs/plan/{filename}")
        elif file_path.stat().st_size == 0:
            errors.append(f"empty plan document: docs/plan/{filename}")
        else:
            present_files.append(filename)

    plan_md_files = sorted(plan_dir.glob("*.md")) if plan_dir.is_dir() else []
    for md_path in plan_md_files:
        rel = md_path.relative_to(repo_root).as_posix()
        text = md_path.read_text(encoding="utf-8")

        blocks, fence_errors = _extract_mermaid_blocks(text)
        for ferr in fence_errors:
            errors.append(f"{rel}: {ferr}")

        for start_line, block_body in blocks:
            mermaid_count += 1
            first_directive = ""
            for body_line in block_body.splitlines():
                candidate = body_line.strip()
                if not candidate or candidate.startswith("%%"):
                    continue
                first_directive = candidate
                break
            if not first_directive:
                errors.append(f"{rel}:{start_line}: empty mermaid block")
                continue
            header_token = first_directive.split()[0]
            if header_token not in SUPPORTED_MERMAID_HEADERS:
                errors.append(
                    f"{rel}:{start_line}: unsupported mermaid diagram type '{header_token}'"
                )

            for offset, body_line in enumerate(block_body.splitlines(), start=1):
                html_match = MERMAID_HTML_TAG_RE.search(body_line)
                if html_match:
                    errors.append(
                        f"{rel}:{start_line + offset}: disallowed HTML tag '{html_match.group(0)}' inside Mermaid block"
                    )

            if header_token in ("flowchart", "graph"):
                for paren_issue in _find_unquoted_mermaid_bracket_parens(block_body, start_line):
                    errors.append(f"{rel}: {paren_issue}")

        for lineno, target in _extract_markdown_links(text):
            if not target or target.startswith("#"):
                continue
            lower_target = target.lower()
            if lower_target.startswith(
                ("http://", "https://", "mailto:", "tel:", "file://", "conversation://")
            ):
                continue
            path_part = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not path_part:
                continue
            links_checked += 1
            resolved = (md_path.parent / path_part).resolve()
            if not resolved.exists():
                errors.append(f"{rel}:{lineno}: broken relative link '{target}'")

    return {
        "id": "check_3_plan_mermaid_links",
        "name": "Plan Completeness, Mermaid & Relative Links",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "required_files_present": len(present_files),
            "required_files_total": len(REQUIRED_PLAN_FILES),
            "mermaid_blocks_checked": mermaid_count,
            "relative_links_checked": links_checked,
        },
        "errors": errors,
    }


def _read_plan_file(plan_dir: Path, filename: str, errors: list[str]) -> str:
    path = plan_dir / filename
    if not path.is_file():
        errors.append(f"missing authoritative traceability document: docs/plan/{filename}")
        return ""
    return path.read_text(encoding="utf-8")


def _check_tokens_in_text(
    text: str,
    tokens: list[str],
    pattern_builder: Any,
    label: str,
    errors: list[str],
) -> str:
    missing: list[str] = []
    for token in tokens:
        if not pattern_builder(token).search(text):
            missing.append(token)
    found = len(tokens) - len(missing)
    if missing:
        errors.append(f"{label} missing: {', '.join(missing)}")
    return f"{found}/{len(tokens)}"


def check_traceability_matrix(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    plan_dir = repo_root / "docs" / "plan"
    all_plan_md = sorted(p.name for p in plan_dir.glob("*.md")) if plan_dir.is_dir() else []
    excluded_reports = [name for name in all_plan_md if name not in AUTHORITATIVE_PLAN_FILES]

    doc00 = _read_plan_file(plan_dir, "00-master-executive-plan.md", errors)
    doc01 = _read_plan_file(plan_dir, "01-buymed-company-and-jd-alignment.md", errors)
    doc02 = _read_plan_file(plan_dir, "02-poteto-agentic-architecture.md", errors)
    doc03 = _read_plan_file(plan_dir, "03-work-packages-execution-roadmap.md", errors)
    doc04 = _read_plan_file(plan_dir, "04-ui-ux-design-and-feature-map.md", errors)
    doc05 = _read_plan_file(plan_dir, "05-verification-and-recheck-loop.md", errors)

    modules = [f"M{i:02d}" for i in range(1, 11)] + ["X01"]
    invariants = [f"INV-{i:02d}" for i in range(1, 15)]
    work_packages = [f"WP{i:02d}" for i in range(1, 13)]
    adrs = [f"ADR-{i:04d}" for i in range(1, 13)]
    acceptance_tests = [f"AT-{i:02d}" for i in range(1, 41)]
    poteto_layers = [f"Layer {i:02d}" for i in range(1, 6)]

    coverage: dict[str, str] = {}
    coverage["doc00_modules_rows"] = _check_tokens_in_text(
        doc00,
        modules,
        lambda t: re.compile(rf"^\|\s*`{re.escape(t)}`\s*\|", re.MULTILINE),
        "00-master-executive-plan.md module inventory rows",
        errors,
    )
    coverage["doc02_modules_rows"] = _check_tokens_in_text(
        doc02,
        modules,
        lambda t: re.compile(rf"^\|\s*\*\*{re.escape(t)}:", re.MULTILINE),
        "02-poteto-agentic-architecture.md module traceability rows",
        errors,
    )
    coverage["doc00_invariants_rows"] = _check_tokens_in_text(
        doc00,
        invariants,
        lambda t: re.compile(rf"^\|\s*`{re.escape(t)}`\s*\|", re.MULTILINE),
        "00-master-executive-plan.md invariant rows",
        errors,
    )
    coverage["doc03_invariants_rows"] = _check_tokens_in_text(
        doc03,
        invariants,
        lambda t: re.compile(rf"^\|\s*`{re.escape(t)}`", re.MULTILINE),
        "03-work-packages-execution-roadmap.md invariant rows",
        errors,
    )
    coverage["doc05_invariants_rows"] = _check_tokens_in_text(
        doc05,
        invariants,
        lambda t: re.compile(rf"^\|\s*\*\*{re.escape(t)}\*\*:", re.MULTILINE),
        "05-verification-and-recheck-loop.md invariant matrix rows",
        errors,
    )
    coverage["doc03_wp_sections"] = _check_tokens_in_text(
        doc03,
        work_packages,
        lambda t: re.compile(rf"^###\s+{re.escape(t)}:", re.MULTILINE),
        "03-work-packages-execution-roadmap.md WP specification sections",
        errors,
    )
    coverage["doc00_adr_rows"] = _check_tokens_in_text(
        doc00,
        adrs,
        lambda t: re.compile(rf"^\|\s*`{re.escape(t)}`\s*\|", re.MULTILINE),
        "00-master-executive-plan.md ADR registry rows",
        errors,
    )
    coverage["doc02_adr_rows"] = _check_tokens_in_text(
        doc02,
        adrs,
        lambda t: re.compile(rf"^\|\s*\*\*{re.escape(t)}\*\*\s*\|", re.MULTILINE),
        "02-poteto-agentic-architecture.md ADR traceability rows",
        errors,
    )
    coverage["doc03_at_rows"] = _check_tokens_in_text(
        doc03,
        acceptance_tests,
        lambda t: re.compile(rf"^\|\s*`{re.escape(t)}`\s*\|", re.MULTILINE),
        "03-work-packages-execution-roadmap.md authoritative AT-01..AT-40 rows",
        errors,
    )
    coverage["doc05_at_mapping"] = _check_tokens_in_text(
        doc05,
        acceptance_tests,
        lambda t: re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![0-9])"),
        "05-verification-and-recheck-loop.md AT-01..AT-40 verification coverage",
        errors,
    )
    coverage["doc02_poteto_layers"] = _check_tokens_in_text(
        doc02,
        poteto_layers,
        lambda t: re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![0-9])", re.IGNORECASE),
        "02-poteto-agentic-architecture.md Poteto layers",
        errors,
    )
    coverage["doc04_verify_skill"] = _check_tokens_in_text(
        doc04,
        ["verify-pharmamatch"],
        lambda t: re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])", re.IGNORECASE),
        "04-ui-ux-design-and-feature-map.md verify-pharmamatch spec",
        errors,
    )
    coverage["doc01_jd_keywords"] = _check_tokens_in_text(
        doc01,
        list(JD_TECH_KEYWORDS),
        lambda t: re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])", re.IGNORECASE),
        "01-buymed-company-and-jd-alignment.md JD stack keywords",
        errors,
    )

    return {
        "id": "check_4_traceability",
        "name": "Authoritative Traceability Matrix",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "authoritative_files_checked": list(AUTHORITATIVE_PLAN_FILES),
            "excluded_review_audit_files": excluded_reports,
            "coverage": coverage,
        },
        "errors": errors,
    }


def _iter_text_files(roots: list[Path]) -> list[Path]:
    files: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        if root.is_file():
            files.append(root)
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix.lower() in (
                ".pyc",
                ".pyo",
                ".png",
                ".jpg",
                ".jpeg",
                ".gif",
                ".ico",
            ):
                continue
            files.append(path)
    return files


def _load_runtime_denylist() -> tuple[list[tuple[str, re.Pattern[str]]], list[str]]:
    errors: list[str] = []
    patterns: list[tuple[str, re.Pattern[str]]] = []
    denylist_env = os.environ.get("PRIVACY_DENYLIST_PATH", "").strip()
    if not denylist_env:
        return patterns, errors

    denylist_path = Path(denylist_env)
    if not denylist_path.is_file():
        errors.append(f"PRIVACY_DENYLIST_PATH set but file not found: {denylist_path}")
        return patterns, errors

    for idx, raw_line in enumerate(denylist_path.read_text(encoding="utf-8").splitlines(), start=1):
        cleaned = raw_line.strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        try:
            if cleaned.startswith("re:"):
                compiled = re.compile(cleaned[3:], re.IGNORECASE)
            else:
                compiled = re.compile(re.escape(cleaned), re.IGNORECASE)
            patterns.append((f"runtime_denylist_rule_{idx}", compiled))
        except re.error as exc:
            errors.append(f"invalid regex in PRIVACY_DENYLIST_PATH line {idx}: {exc}")

    return patterns, errors


def check_privacy_and_secrets(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    runtime_patterns, denylist_errors = _load_runtime_denylist()
    errors.extend(denylist_errors)

    scan_roots: list[Path] = [
        repo_root / "docs" / "plan",
        repo_root / ".github",
        repo_root / "scripts",
    ]
    gitignore_path = repo_root / ".gitignore"
    if gitignore_path.is_file():
        scan_roots.append(gitignore_path)
    for root_md in sorted(repo_root.glob("*.md")):
        if root_md.is_file():
            scan_roots.append(root_md)

    scanned_files = _iter_text_files(scan_roots)

    for path in scanned_files:
        rel = path.relative_to(repo_root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            for rule_name, regex in STRUCTURAL_LEAK_REGEXES:
                if regex.search(line):
                    errors.append(f"{rel}:{lineno}: matched structural leak rule '{rule_name}'")
            for rule_name, regex in runtime_patterns:
                if regex.search(line):
                    errors.append(f"{rel}:{lineno}: matched runtime privacy denylist '{rule_name}'")

    return {
        "id": "check_5_privacy_secrets",
        "name": "Privacy, Brand & Secret Hygiene Gate",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "files_scanned": len(scanned_files),
            "runtime_denylist_loaded": len(runtime_patterns) > 0,
            "runtime_denylist_rules": len(runtime_patterns),
        },
        "errors": errors,
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_original_user_files(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    checksum_manifest = repo_root / "scripts" / "ci" / "original-inputs.sha256"
    verified: dict[str, dict[str, Any]] = {}

    if not checksum_manifest.is_file() or checksum_manifest.stat().st_size == 0:
        return {
            "id": "check_6_original_user_files",
            "name": "Original User Files SHA256 Integrity",
            "status": "FAIL",
            "details": {},
            "errors": ["missing or empty trusted checksum manifest: scripts/ci/original-inputs.sha256"],
        }

    entries: list[tuple[str, str]] = []
    for lineno, raw_line in enumerate(checksum_manifest.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2 or not re.match(r"^[0-9a-f]{64}$", parts[0]):
            errors.append(f"scripts/ci/original-inputs.sha256:{lineno}: malformed SHA256 entry")
            continue
        entries.append((parts[0], parts[1].strip()))

    required = {
        "docs/spec (5).md",
        "docs/design (2).md",
        "docs/Buymed_Applied_AI_Engineer_JD.md",
        "1YwEmhLEZESVcxyY6HRAYLUugR5FgqN2I83mkVp9IrgcFq4qqWBPPEynOvlmZDrnP0lKR9PfNxtTEFFrHZDDXjPjbA_sEYkQA4OHhsPNSvcRVyVHkJVtmMHWdOh5QuBj-uCnyOpUoeewkrH0-Gd6JV-btB2-IapiM3dC31LQwMW4B0Ht-AhpMSoq6ut5PsXf.jpg",
    }
    if len(entries) != len(required) or {path for _, path in entries} != required:
        errors.append("checksum manifest must contain exactly the four original paths once each")

    for expected_sha, rel in entries:
        if rel not in required:
            continue
        path = repo_root / rel
        if not path.is_file():
            errors.append(f"missing original user file: {rel}")
            continue
        actual_sha = _sha256_file(path)
        size_bytes = path.stat().st_size
        if size_bytes == 0:
            errors.append(f"empty original user file: {rel}")
        elif actual_sha != expected_sha:
            errors.append(
                f"SHA256 mismatch for original user file '{rel}': actual={actual_sha}, expected={expected_sha}"
            )
        else:
            verified[rel] = {"bytes": size_bytes, "sha256": actual_sha}

    return {
        "id": "check_6_original_user_files",
        "name": "Original User Files SHA256 Integrity",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "checksum_manifest": "scripts/ci/original-inputs.sha256",
            "verified_files": verified,
        },
        "errors": errors,
    }


def check_anti_slop_comments(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    code_roots = [
        repo_root / "scripts" / "ci",
        repo_root / ".github",
    ]
    scanned_code = _iter_text_files(code_roots)

    for path in scanned_code:
        rel = path.relative_to(repo_root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for rule_name, regex in SLOP_PATTERNS:
                if regex.search(line):
                    errors.append(f"{rel}:{lineno}: banned slop marker '{rule_name}'")

    plan_dir = repo_root / "docs" / "plan"
    plan_md_files = sorted(plan_dir.glob("*.md")) if plan_dir.is_dir() else []
    for md_path in plan_md_files:
        rel = md_path.relative_to(repo_root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for dash_name, dash_char in DISALLOWED_DASHES:
                if dash_char in line:
                    errors.append(f"{rel}:{lineno}: disallowed {dash_name} character found")

    return {
        "id": "check_7_anti_slop",
        "name": "Anti-Slop Script, Workflow & Dash Hygiene",
        "status": "PASS" if not errors else "FAIL",
        "details": {
            "code_files_scanned": len(scanned_code),
            "plan_files_checked_for_dashes": len(plan_md_files),
        },
        "errors": errors,
    }


def _print_summary(report: dict[str, Any]) -> None:
    print("PharmaMatch AI Plan & CI/CD Verification Summary")
    print("=" * 72)
    print(f"{'Check':<46} {'Status':<8} {'Errors'}")
    print("-" * 72)
    for item in report["checks"]:
        print(f"{item['name']:<46} {item['status']:<8} {len(item['errors'])}")
    print("-" * 72)
    summary = report["summary"]
    print(
        f"Overall: {report['overall_status']} "
        f"({summary['passed']}/{summary['total']} passed)"
    )

    failing = [c for c in report["checks"] if c["status"] != "PASS"]
    if failing:
        print("\nFailure Diagnostics:")
        for item in failing:
            print(f"\n[{item['name']}]")
            for err in item["errors"]:
                print(f"  - {err}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deterministic 7-gate validator for PharmaMatch AI plans and CI/CD."
    )
    parser.add_argument("--repo-root", default=".", help="Repository root path.")
    parser.add_argument(
        "--report-path",
        default="artifacts/ci/plan-verification-report.json",
        help="Path for JSON verification report relative to repo root unless absolute.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    repo_root = Path(args.repo_root).resolve()

    report_path = Path(args.report_path)
    if not report_path.is_absolute():
        report_path = repo_root / report_path

    checks = [
        check_workflows_and_security(repo_root),
        check_preflight_self_test(repo_root),
        check_plan_completeness_mermaid_links(repo_root),
        check_traceability_matrix(repo_root),
        check_privacy_and_secrets(repo_root),
        check_original_user_files(repo_root),
        check_anti_slop_comments(repo_root),
    ]

    passed_count = sum(1 for c in checks if c["status"] == "PASS")
    failed_count = len(checks) - passed_count
    report: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "overall_status": "PASS" if failed_count == 0 else "FAIL",
        "summary": {
            "passed": passed_count,
            "failed": failed_count,
            "total": len(checks),
        },
        "checks": checks,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    _print_summary(report)
    print(f"\nReport written: {report_path}")
    return 0 if failed_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
