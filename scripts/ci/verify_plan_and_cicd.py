#!/usr/bin/env python3
from __future__ import annotations

import argparse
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

REQUIRED_PLAN_FILES: tuple[str, ...] = (
    "README.md",
    "00-master-executive-plan.md",
    "01-buymed-company-and-jd-alignment.md",
    "02-poteto-agentic-architecture.md",
    "03-work-packages-execution-roadmap.md",
    "04-ui-ux-design-and-feature-map.md",
    "05-verification-and-recheck-loop.md",
    "06-cicd-and-devops-blueprint.md",
    "07-career-portfolio-execution-playbook.md",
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

UNPINNED_ACTION_RE = re.compile(r"@(latest|main|master|HEAD)\s*$", re.IGNORECASE)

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

    for req_name in REQUIRED_WORKFLOWS:
        if not (wf_dir / req_name).is_file():
            errors.append(f"missing required workflow: .github/workflows/{req_name}")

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
                if "@" not in job_uses or UNPINNED_ACTION_RE.search(job_uses):
                    errors.append(f"{rel}: job '{job_name}' uses unpinned ref '{job_uses}'")

            steps = job_cfg.get("steps", [])
            if not isinstance(steps, list):
                continue

            for idx, step in enumerate(steps):
                if not isinstance(step, dict):
                    continue
                step_label = step.get("name") or f"step[{idx}]"
                uses = step.get("uses")
                if isinstance(uses, str) and not uses.startswith("./"):
                    if "@" not in uses or UNPINNED_ACTION_RE.search(uses):
                        errors.append(
                            f"{rel}: job '{job_name}' {step_label} uses unpinned action '{uses}'"
                        )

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
        "details": {"workflows_checked": checked_workflows},
        "errors": errors,
    }


def _run_preflight_case(
    preflight_script: Path,
    args: list[str],
    env_overrides: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    env = os.environ.copy()
    for key in ("GITHUB_REPOSITORY", "PR_HEAD_REPO", "GITHUB_EVENT_NAME", "GITHUB_EVENT_ACTION", "EVENT_ACTION"):
        env.pop(key, None)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        [sys.executable, str(preflight_script), *args],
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


def check_preflight_self_test(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    preflight_script = repo_root / "scripts" / "ci" / "preflight.py"
    if not preflight_script.is_file():
        return {
            "id": "check_2_preflight_selftest",
            "name": "Preflight Self-Test",
            "status": "FAIL",
            "details": {},
            "errors": ["missing scripts/ci/preflight.py"],
        }

    normal_rc, normal_json, normal_err = _run_preflight_case(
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
            "docs_only",
            "candidate_trust",
            "short_circuit_reason",
        )
        missing_keys = [k for k in required_keys if k not in normal_json]
        if missing_keys:
            errors.append(f"preflight.py JSON missing keys: {', '.join(missing_keys)}")

    strict_rc, _, _ = _run_preflight_case(
        preflight_script, ["--repo-root", str(repo_root), "--strict-release"]
    )
    repo_has_all_release_manifests = bool(normal_json.get("strict_release_ok", False))
    if not repo_has_all_release_manifests and strict_rc == 0:
        errors.append(
            "preflight.py --strict-release returned 0 despite missing release manifests in repo"
        )
    elif repo_has_all_release_manifests and strict_rc != 0:
        errors.append(
            "preflight.py --strict-release failed even though all release manifests are present"
        )

    with tempfile.TemporaryDirectory(prefix="pharmamatch_preflight_selftest_") as tmp_dir:
        empty_strict_rc, _, _ = _run_preflight_case(
            preflight_script, ["--repo-root", tmp_dir, "--strict-release"]
        )
        if empty_strict_rc == 0:
            errors.append(
                "preflight.py --strict-release returned 0 on an empty workspace (must fail closed)"
            )

        fork_rc, fork_json, _ = _run_preflight_case(
            preflight_script,
            ["--repo-root", str(repo_root), "--event-name", "pull_request"],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "ext/repo",
            },
        )
        if fork_rc != 0 or not fork_json or fork_json.get("candidate_trust") != "fork" or fork_json.get("cache_write_allowed") is not False:
            errors.append("preflight.py fork PR trust check failed (expected fork + cache_write_allowed=False)")

        del_fork_rc, del_fork_json, _ = _run_preflight_case(
            preflight_script,
            ["--repo-root", str(repo_root), "--event-name", "pull_request"],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "",
            },
        )
        if del_fork_rc != 0 or not del_fork_json or del_fork_json.get("candidate_trust") != "fork" or del_fork_json.get("cache_write_allowed") is not False:
            errors.append("preflight.py deleted-fork PR failed to fail closed (empty PR_HEAD_REPO must be fork)")

        same_rc, same_json, _ = _run_preflight_case(
            preflight_script,
            ["--repo-root", str(repo_root), "--event-name", "pull_request"],
            env_overrides={
                "GITHUB_REPOSITORY": "org/pharmamatch-ai",
                "PR_HEAD_REPO": "org/pharmamatch-ai",
            },
        )
        if same_rc != 0 or not same_json or same_json.get("candidate_trust") != "trusted" or same_json.get("cache_write_allowed") is not True:
            errors.append("preflight.py same-repo PR trust check failed (expected trusted + cache_write_allowed=True)")

        gh_out_path = Path(tmp_dir) / "github_output.txt"
        draft_rc, draft_json, _ = _run_preflight_case(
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
            ):
                if expected_line not in gh_text.splitlines():
                    errors.append(f"preflight.py --github-output missing expected entry '{expected_line}'")

    return {
        "id": "check_2_preflight_selftest",
        "name": "Preflight Self-Test",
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
                "fork_pr",
                "deleted_fork_pr",
                "same_repo_pr",
                "converted_to_draft_short_circuit",
                "github_output",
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


def check_traceability_matrix(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    plan_dir = repo_root / "docs" / "plan"
    md_files = sorted(plan_dir.glob("*.md")) if plan_dir.is_dir() else []
    corpus = "\n".join(p.read_text(encoding="utf-8") for p in md_files)

    expected_groups: list[tuple[str, list[str]]] = [
        ("modules", [f"M{i:02d}" for i in range(1, 11)] + ["X01"]),
        ("invariants", [f"INV-{i:02d}" for i in range(1, 15)]),
        ("work_packages", [f"WP{i:02d}" for i in range(1, 13)]),
        ("adrs", [f"ADR-{i:04d}" for i in range(1, 13)]),
        ("acceptance_tests", [f"AT-{i:02d}" for i in range(1, 41)]),
        ("poteto_layers", [f"Layer {i:02d}" for i in range(1, 6)]),
        ("verify_skill", ["verify-pharmamatch"]),
        ("jd_keywords", list(JD_TECH_KEYWORDS)),
    ]

    coverage: dict[str, str] = {}
    for group_name, tokens in expected_groups:
        missing: list[str] = []
        for token in tokens:
            if group_name == "poteto_layers":
                pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![0-9])", re.IGNORECASE)
            elif group_name in ("jd_keywords", "verify_skill"):
                pattern = re.compile(
                    rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])",
                    re.IGNORECASE,
                )
            else:
                pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![0-9])")
            if not pattern.search(corpus):
                missing.append(token)
        found_count = len(tokens) - len(missing)
        coverage[group_name] = f"{found_count}/{len(tokens)}"
        if missing:
            errors.append(f"missing {group_name}: {', '.join(missing)}")

    return {
        "id": "check_4_traceability",
        "name": "Full Traceability Matrix",
        "status": "PASS" if not errors else "FAIL",
        "details": coverage,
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


def check_original_user_files(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    expected_docs = (
        "docs/spec (5).md",
        "docs/design (2).md",
        "docs/Buymed_Applied_AI_Engineer_JD.md",
    )
    verified: dict[str, int] = {}

    for rel in expected_docs:
        path = repo_root / rel
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"missing or empty original user file: {rel}")
        else:
            verified[rel] = path.stat().st_size

    root_jpgs = [
        p for p in sorted(repo_root.glob("*.jpg")) if p.is_file() and p.stat().st_size > 0
    ]
    if not root_jpgs:
        errors.append("missing non-empty root .jpg reference screenshot")
    else:
        verified[root_jpgs[0].name] = root_jpgs[0].stat().st_size

    return {
        "id": "check_6_original_user_files",
        "name": "Original User Files Integrity",
        "status": "PASS" if not errors else "FAIL",
        "details": {"verified_sizes_bytes": verified},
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
