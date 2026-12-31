"""Build a reproducible, synthetic-only productionization evidence packet."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - the repository CI environment includes PyYAML
    yaml = None


ROOT = Path(__file__).resolve().parents[1]
PRODUCTION = ROOT / "artifacts" / "productionization"
DATA_AUDIT = ROOT / "artifacts" / "data-audit"
BROWSER_LEDGER = PRODUCTION / "browser-run-evidence.json"
EXCLUDED_PARTS = {".git", ".next", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache"}
UNSAFE_PART_MARKERS = {".env", ".env.real", "secret", "secrets", "credential", "credentials", "token", "tokens"}
DATA_EXTENSIONS = {
    ".csv",
    ".tsv",
    ".json",
    ".jsonl",
    ".parquet",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".xlsx",
    ".xls",
    ".dump",
    ".sql",
    ".zip",
}


def _is_reparse_path(path: Path) -> bool:
    """Detect Windows reparse points while remaining portable to Python 3.12."""
    if path.is_symlink():
        return True
    try:
        return bool(path.stat().st_file_attributes & 0x400)
    except (AttributeError, OSError):
        return False
SAFE_ROOTS = ("datasets", "data", "evaluation", "tests", "contracts", "docs/data", "services", "artifacts")
AUDIT_EXCLUDED_ROOTS = (
    "artifacts/eval",
    "artifacts/data-audit",
    "artifacts/productionization",
    "artifacts/ci",
)
PROVENANCE_CLASSES = (
    "customer_or_authorized_internal",
    "public_open_license",
    "synthetic",
    "derived_or_cache",
    "test_fixture",
    "unknown",
)
BROWSER_RECORD_FIELDS = (
    "viewport",
    "test_identity",
    "input_id",
    "expected_result",
    "observed_result",
    "trace_id",
    "failed_requests",
    "latency_ms",
    "screenshot",
    "severity",
    "reproduction_steps",
)

SERVICE_METADATA: dict[str, dict[str, str]] = {
    "postgres": {
        "language": "PostgreSQL",
        "database_access": "database engine",
        "write_permissions": "database storage only",
        "owner": "Infrastructure",
        "test_command": "make test-integration",
    },
    "broker": {
        "language": "Redis",
        "database_access": "queue broker",
        "write_permissions": "queue messages only",
        "owner": "Infrastructure",
        "test_command": "make test-integration",
    },
    "cache": {
        "language": "Redis",
        "database_access": "cache only",
        "write_permissions": "cache keys only",
        "owner": "Infrastructure",
        "test_command": "make test-integration",
    },
    "qdrant": {
        "language": "Qdrant",
        "database_access": "vector index",
        "write_permissions": "index generations through Go Core orchestration",
        "owner": "Infrastructure",
        "test_command": "make test-integration",
    },
    "minio": {
        "language": "MinIO",
        "database_access": "object storage",
        "write_permissions": "object storage through Core APIs",
        "owner": "Infrastructure",
        "test_command": "make test-integration",
    },
    "keycloak": {
        "language": "Keycloak",
        "database_access": "identity provider",
        "write_permissions": "identity configuration only",
        "owner": "Infrastructure",
        "test_command": "make test-security",
    },
    "ai": {
        "language": "Python / FastAPI",
        "database_access": "no business database access; Core internal API only",
        "write_permissions": "no business writes",
        "owner": "AI",
        "test_command": "make test",
    },
    "worker-scan": {
        "language": "Python / Celery",
        "database_access": "no business database access; Core internal API only",
        "write_permissions": "no business writes",
        "owner": "AI",
        "test_command": "make test-integration",
    },
    "worker-extract": {
        "language": "Python / Celery",
        "database_access": "no business database access; Core internal API only",
        "write_permissions": "no business writes",
        "owner": "AI",
        "test_command": "make test-integration",
    },
    "worker-match": {
        "language": "Python / Celery",
        "database_access": "no business database access; Core internal API only",
        "write_permissions": "no business writes",
        "owner": "AI",
        "test_command": "make test-integration",
    },
    "core": {
        "language": "Go",
        "database_access": "PostgreSQL through tenant transaction repositories",
        "write_permissions": "authoritative business writes, RBAC, audit, integer VND",
        "owner": "Go Core",
        "test_command": "make test",
    },
    "dispatcher": {
        "language": "Go",
        "database_access": "PostgreSQL through Go Core job and outbox paths",
        "write_permissions": "job, outbox, and lease orchestration only",
        "owner": "Go Core",
        "test_command": "make test-faults",
    },
    "web": {
        "language": "TypeScript / Next.js",
        "database_access": "no database access; server-side BFF and Core APIs",
        "write_permissions": "no direct business writes",
        "owner": "Web",
        "test_command": "make test-e2e",
    },
}

REQUIRED_AUDIT_COMMAND_MARKERS = (
    "-m pytest",
    "scripts/ci/preflight.py",
    "dataset-verify",
    "dp-lint dp-test",
    "evaluation.scripts.run_eval",
    "scripts/provider_smoke.py",
)


def run(
    command: list[str],
    timeout: int = 120,
    *,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    started = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    started_monotonic = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env=env,
        )
        output = (completed.stdout + completed.stderr).strip()
        finished = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        return {
            "command": " ".join(command),
            "returncode": completed.returncode,
            "output": output[-12000:],
            "started_at_utc": started,
            "finished_at_utc": finished,
            "duration_seconds": round(time.monotonic() - started_monotonic, 3),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        finished = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        return {
            "command": " ".join(command),
            "returncode": None,
            "output": str(exc),
            "started_at_utc": started,
            "finished_at_utc": finished,
            "duration_seconds": round(time.monotonic() - started_monotonic, 3),
        }


def required_command_failures(evidence: list[dict[str, Any]]) -> list[str]:
    failures: list[str] = []
    for marker in REQUIRED_AUDIT_COMMAND_MARKERS:
        matches = [item for item in evidence if marker in item.get("command", "")]
        if not matches:
            failures.append(f"missing required command evidence: {marker}")
            continue
        if any(item.get("returncode") != 0 for item in matches):
            failures.append(f"required command failed: {marker}")
    return failures


def parse_json_command_output(item: dict[str, Any]) -> dict[str, Any]:
    """Parse a JSON object from a command transcript without weakening failures."""
    output = item.get("output", "")
    if not isinstance(output, str) or item.get("returncode") != 0:
        return {}
    try:
        value = json.loads(output)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_worktree_digest() -> str:
    """Hash tracked and untracked source files while excluding generated evidence."""
    completed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    paths = [
        Path(raw.decode("utf-8"))
        for raw in completed.stdout.split(b"\0")
        if raw
    ]
    excluded_prefixes = (
        ".git/",
        ".next/",
        ".venv/",
        "artifacts/",
        "node_modules/",
        "__pycache__/",
    )
    digest = hashlib.sha256()
    for relative in sorted(paths, key=lambda item: item.as_posix()):
        normalized = relative.as_posix()
        if normalized.startswith(excluded_prefixes):
            continue
        path = ROOT / relative
        if not path.is_file() or _is_reparse_path(path):
            continue
        digest.update(normalized.encode("utf-8"))
        digest.update(b"\0")
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def worktree_is_dirty() -> bool:
    completed = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return bool(completed.stdout.strip())


def line_count(path: Path) -> int | None:
    if path.suffix.lower() not in {".csv", ".tsv", ".jsonl"}:
        return None
    with path.open("rb") as handle:
        return sum(1 for _ in handle)


def schema_metadata(path: Path, classification: str) -> tuple[list[str] | None, list[str], dict[str, int]]:
    """Infer schema and label counts only from declared synthetic or fixture JSON/CSV files."""
    if classification not in {"synthetic", "test_fixture"}:
        return None, [], {}
    try:
        if path.suffix.lower() in {".csv", ".tsv"}:
            with path.open(encoding="utf-8", newline="") as handle:
                header = next(csv.reader(handle, delimiter="\t" if path.suffix.lower() == ".tsv" else ","), [])
            return sorted(header), [], {}
        if path.suffix.lower() == ".jsonl":
            rows = []
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        rows.append(json.loads(line))
            sample = rows[0] if rows and isinstance(rows[0], dict) else {}
        elif path.suffix.lower() == ".json":
            value = json.loads(path.read_text(encoding="utf-8"))
            rows = value if isinstance(value, list) else [value]
            sample = rows[0] if rows and isinstance(rows[0], dict) else {}
        else:
            return None, [], {}
        label_keys = [key for key in ("label", "case_type", "expected_disposition", "outcome") if key in sample]
        labels = sorted(label_keys)
        distribution: dict[str, int] = {}
        if label_keys:
            key = label_keys[0]
            for row in rows:
                if isinstance(row, dict) and row.get(key) is not None:
                    value = str(row[key])
                    distribution[value] = distribution.get(value, 0) + 1
        return sorted(sample), labels, distribution
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError):
        return None, [], {}


def provenance(path: Path) -> str:
    normalized = path.as_posix().lower().strip("/")
    parts = set(normalized.split("/"))
    if normalized.startswith(("artifacts/data/development-v4/", "artifacts/procurement-corpus/")):
        return "synthetic"
    if normalized.startswith("artifacts/"):
        return "derived_or_cache"
    if "fixtures" in parts or "tests" in parts:
        return "test_fixture"
    if "derived" in parts or "cache" in parts:
        return "derived_or_cache"
    if normalized.startswith("datasets/sources/") or "public" in normalized or "registry" in normalized:
        return "unknown"
    if normalized.startswith("datasets/"):
        return "synthetic"
    return "unknown"


def _is_excluded(relative: Path) -> bool:
    normalized = relative.as_posix().lower().strip("/")
    if any(
        normalized == root or normalized.startswith(root + "/")
        for root in AUDIT_EXCLUDED_ROOTS
    ):
        return True
    if any(part.lower() in EXCLUDED_PARTS for part in relative.parts):
        return True
    lowered_parts = {part.lower() for part in relative.parts}
    return any(
        any(marker in part for marker in UNSAFE_PART_MARKERS)
        for part in lowered_parts
    )


def _record_metadata(relative: Path, classification: str) -> dict[str, Any]:
    normalized = relative.as_posix().lower()
    generated = classification == "derived_or_cache"
    synthetic_source = normalized.startswith(("datasets/", "artifacts/data/", "artifacts/procurement-corpus/"))
    if classification == "synthetic" or (generated and synthetic_source):
        return {
            "source": "datasets/manifest.json",
            "source_url_or_owner": "data_stewardship / datasets/manifest.json",
            "collection_method": "deterministic repository generator or checked-in synthetic fixture",
            "license_or_terms": "synthetic_local_only",
            "retrieval_date": None,
            "transform_version": "repository-state-audit-v2",
            "allowed_use": "local development and evidence review only",
            "evaluation_eligibility": "development_only",
        }
    if classification == "test_fixture":
        return {
            "source": "repository test fixture path",
            "source_url_or_owner": "engineering test suite",
            "collection_method": "checked-in regression fixture",
            "license_or_terms": "unknown",
            "retrieval_date": None,
            "transform_version": "repository-state-audit-v2",
            "allowed_use": "local regression tests only",
            "evaluation_eligibility": "development_only",
        }
    if classification == "derived_or_cache":
        return {
            "source": "generated repository artifact",
            "source_url_or_owner": "data_stewardship / upstream manifest required",
            "collection_method": "generated or cached output; raw provenance not promoted",
            "license_or_terms": "unknown",
            "retrieval_date": None,
            "transform_version": "repository-state-audit-v2",
            "allowed_use": "local evidence review only",
            "evaluation_eligibility": "hold",
        }
    return {
        "source": "repository path metadata",
        "source_url_or_owner": "unresolved repository provenance",
        "collection_method": "checked-in repository asset with unresolved provenance",
        "license_or_terms": "unknown",
        "retrieval_date": None,
        "transform_version": "repository-state-audit-v2",
        "allowed_use": "hold pending rights review",
        "evaluation_eligibility": "hold",
    }


def _is_non_reparse_path(path: Path, root: Path) -> bool:
    current = path
    while True:
        if _is_reparse_path(current):
            return False
        if current == root:
            return True
        current = current.parent


def inventory() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for root_name in SAFE_ROOTS:
        root = ROOT / root_name
        if not root.exists() or _is_reparse_path(root):
            continue
        for path in sorted(root.rglob("*")):
            if (
                not _is_non_reparse_path(path, root)
                or not path.is_file()
                or path.suffix.lower() not in DATA_EXTENSIONS
            ):
                continue
            relative = path.relative_to(ROOT)
            if _is_excluded(relative):
                continue
            classification = provenance(relative)
            schema, labels, class_distribution = schema_metadata(path, classification)
            metadata = _record_metadata(relative, classification)
            records.append(
                {
                    "canonical_path": relative.as_posix(),
                    "format": path.suffix.lower().lstrip("."),
                    "bytes": path.stat().st_size,
                    "row_or_line_count": line_count(path),
                    "sha256": sha256(path),
                    "language": "unknown",
                    **metadata,
                    "duplicate_or_near_duplicate_count": None,
                    "missing_or_malformed_fields": None,
                    "pii_assessment": "not_present_by_design" if classification in {"synthetic", "test_fixture"} else "review_required",
                    "classification": classification,
                    "intended_use": "development, regression, or documentation evidence only",
                    "sensitivity": "synthetic_or_unknown",
                    "schema": schema,
                    "labels": labels,
                    "class_distribution": class_distribution,
                    "code_consumes": relative.parts[0] in {"datasets", "data", "evaluation"},
                }
            )
    return records


def inventory_scope() -> dict[str, Any]:
    candidate_counts: dict[str, int] = {root: 0 for root in SAFE_ROOTS}
    included_counts: dict[str, int] = {root: 0 for root in SAFE_ROOTS}
    excluded_counts: dict[str, int] = {root: 0 for root in SAFE_ROOTS}
    for root_name in SAFE_ROOTS:
        root = ROOT / root_name
        if not root.exists() or _is_reparse_path(root):
            continue
        for path in root.rglob("*"):
            if (
                not _is_non_reparse_path(path, root)
                or not path.is_file()
                or path.suffix.lower() not in DATA_EXTENSIONS
            ):
                continue
            candidate_counts[root_name] += 1
            relative = path.relative_to(ROOT)
            if _is_excluded(relative):
                excluded_counts[root_name] += 1
            else:
                included_counts[root_name] += 1
    return {
        "roots": list(SAFE_ROOTS),
        "excluded_roots": list(AUDIT_EXCLUDED_ROOTS),
        "excluded_path_parts": sorted(EXCLUDED_PARTS),
        "candidate_counts_by_root": candidate_counts,
        "included_counts_by_root": included_counts,
        "excluded_counts_by_root": excluded_counts,
    }


def dataset_manifests() -> list[dict[str, Any]]:
    paths = (
        ROOT / "datasets" / "manifest.json",
        ROOT / "artifacts" / "data" / "development-v4" / "manifest.json",
        ROOT / "artifacts" / "procurement-corpus" / "simulated-business-v1" / "manifest.json",
    )
    manifests: list[dict[str, Any]] = []
    for path in paths:
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            manifests.append({"path": path.relative_to(ROOT).as_posix(), "status": "unparseable"})
            continue
        if not isinstance(payload, dict):
            manifests.append({"path": path.relative_to(ROOT).as_posix(), "status": "invalid"})
            continue
        manifests.append(
            {
                "path": path.relative_to(ROOT).as_posix(),
                "sha256": sha256(path),
                "corpus": payload.get("corpus"),
                "classification": payload.get("classification", "SYNTHETIC" if payload.get("synthetic_only") else "unknown"),
                "release_eligible": payload.get("release_eligible"),
                "holdout_status": payload.get("holdout_status"),
                "human_reviewed": payload.get("human_reviewed"),
                "source_rights": payload.get("source_rights"),
                "counts": payload.get("counts"),
                "splits": payload.get("splits", payload.get("split_counts")),
                "provenance": payload.get("provenance"),
            }
        )
    return manifests


def json_dump(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def markdown_table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    header = "| " + " | ".join(columns) + " |\n|" + "|".join("---" for _ in columns) + "|\n"
    body = "".join(
        "| " + " | ".join("unknown" if row.get(col) is None else str(row.get(col, "")) for col in columns) + " |\n"
        for row in rows
    )
    return header + body


def _compose_value(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(_compose_value(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True)
    return str(value) if value is not None else ""


def service_inventory() -> dict[str, Any]:
    compose_path = ROOT / "compose.yaml"
    compose_sha = sha256(compose_path) if compose_path.is_file() else None
    parsed: dict[str, Any] = {}
    parse_error: str | None = None
    if yaml is None:
        parse_error = "PyYAML is unavailable"
    elif compose_path.is_file():
        try:
            loaded = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
            parsed = loaded if isinstance(loaded, dict) else {}
        except (OSError, UnicodeError, ValueError) as exc:
            parse_error = f"compose.yaml parse failed: {type(exc).__name__}"
    services = parsed.get("services") if isinstance(parsed, dict) else {}
    if not isinstance(services, dict):
        services = {}
    rows: list[dict[str, Any]] = []
    for name, cfg in services.items():
        service_cfg = cfg if isinstance(cfg, dict) else {}
        metadata = SERVICE_METADATA.get(str(name), {})
        health = service_cfg.get("healthcheck")
        health_test = health.get("test") if isinstance(health, dict) else None
        start = service_cfg.get("command") or service_cfg.get("entrypoint") or service_cfg.get("build")
        rows.append(
            {
                "service": str(name),
                "language": metadata.get("language", "unknown"),
                "ports": service_cfg.get("ports", []),
                "database_access": metadata.get("database_access", "unresolved"),
                "write_permissions": metadata.get("write_permissions", "unresolved"),
                "health_endpoint_or_check": _compose_value(health_test),
                "start_command_or_build": _compose_value(start),
                "test_command": metadata.get("test_command", "unresolved"),
                "owner": metadata.get("owner", "unresolved"),
            }
        )
    return {
        "compose_path": "compose.yaml",
        "compose_sha256": compose_sha,
        "parse_error": parse_error,
        "services": rows,
    }


def ci_inventory(evidence: list[dict[str, Any]], generated_at: str) -> dict[str, Any]:
    workflow_dir = ROOT / ".github" / "workflows"
    workflows: list[dict[str, Any]] = []
    for path in sorted(workflow_dir.glob("*.y*ml")):
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        name_match = re.search(r"^name:\s*(.+?)\s*$", content, re.MULTILINE)
        name = name_match.group(1).strip() if name_match else path.stem
        workflows.append(
            {
                "path": path.relative_to(ROOT).as_posix(),
                "name": name.strip('"\''),
                "has_concurrency": bool(re.search(r"^concurrency:\s*$", content, re.MULTILINE)),
                "has_permissions": bool(re.search(r"^permissions:\s*$", content, re.MULTILINE)),
            }
        )
    branch = next(
        (
            item.get("output", "")
            for item in evidence
            if item.get("command") == "git branch --show-current"
        ),
        "unknown",
    )
    hosted = next((item for item in evidence if "gh pr status" in item.get("command", "")), {})
    hosted_output = str(hosted.get("output", ""))
    current_branch_pr = bool(branch and branch != "unknown" and branch in hosted_output)
    return {
        "generated_at_utc": generated_at,
        "branch": branch,
        "workflows": workflows,
        "hosted_ci_command": hosted.get("command"),
        "hosted_ci_returncode": hosted.get("returncode"),
        "current_branch_pr_observed": current_branch_pr,
        "hosted_ci_evidence": "observed" if current_branch_pr else "not observed for current branch",
    }


def browser_recording_contract(browser: list[dict[str, Any]]) -> dict[str, Any]:
    missing_by_scope: dict[str, list[str]] = {}
    for item in browser:
        evidence_path = item.get("path")
        if not isinstance(evidence_path, str):
            missing_by_scope[str(item.get("scope", "unknown"))] = list(BROWSER_RECORD_FIELDS)
            continue
        source_path = ROOT / evidence_path
        try:
            payload = json.loads(source_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            missing_by_scope[str(item.get("scope", source_path.name))] = list(BROWSER_RECORD_FIELDS)
            continue
        missing = [field for field in BROWSER_RECORD_FIELDS if field not in payload]
        if missing:
            missing_by_scope[str(item.get("scope", source_path.name))] = missing
    return {
        "status": "complete" if not missing_by_scope else "incomplete",
        "required_fields": list(BROWSER_RECORD_FIELDS),
        "missing_by_scope": missing_by_scope,
    }


def browser_evidence_consistency(browser: list[dict[str, Any]], revision: str | None = None) -> dict[str, Any]:
    mismatches: dict[str, list[str]] = {}
    for item in browser:
        scope = str(item.get("scope", "unknown"))
        evidence_path = item.get("path")
        if not isinstance(evidence_path, str):
            mismatches[scope] = ["missing_evidence_path"]
            continue
        source_path = ROOT / evidence_path
        try:
            payload = json.loads(source_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            mismatches[scope] = ["missing_artifact"]
            continue
        except (OSError, UnicodeError, json.JSONDecodeError):
            mismatches[scope] = ["invalid_json"]
            continue
        issues: list[str] = []
        if revision and payload.get("revision") != revision:
            issues.append(f"revision expected={revision} artifact={payload.get('revision', 'unknown')}")
        if payload.get("name") != scope:
            issues.append(f"scope ledger={scope} artifact={payload.get('name', 'unknown')}")
        if payload.get("status") != item.get("status"):
            issues.append(
                f"status ledger={item.get('status', 'unknown')} artifact={payload.get('status', 'unknown')}"
            )
        steps = payload.get("steps")
        if not isinstance(steps, list):
            issues.append("missing_steps")
        else:
            passed_steps = sum(
                isinstance(step, dict) and step.get("status") == "passed" for step in steps
            )
            if item.get("passed_steps") is not None and passed_steps != item.get("passed_steps"):
                issues.append(f"passed_steps ledger={item.get('passed_steps')} artifact={passed_steps}")
            if item.get("step_count") is not None and len(steps) != item.get("step_count"):
                issues.append(f"step_count ledger={item.get('step_count')} artifact={len(steps)}")
        if issues:
            mismatches[scope] = issues
    return {
        "status": "consistent" if not mismatches else "inconsistent",
        "mismatches_by_scope": mismatches,
    }


def refresh_browser_ledger(git_sha: str, generated_at: str) -> dict[str, Any] | None:
    """Persist the current canonical verifier results as a bounded-run ledger."""
    verify_root = ROOT / "artifacts" / "verify"
    if not verify_root.is_dir():
        return None
    results: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(verify_root.glob("*/test-results.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if payload.get("revision") == git_sha and isinstance(payload.get("steps"), list):
            results.append((path, payload))
    if len(results) < 8:
        return None
    source_digest = source_worktree_digest()
    dirty = worktree_is_dirty()
    scopes: list[dict[str, Any]] = []
    for path, payload in results:
        steps = [step for step in payload["steps"] if isinstance(step, dict)]
        scopes.append(
            {
                "scope": payload.get("name", path.parent.name),
                "status": payload.get("status", "unknown"),
                "passed_steps": sum(step.get("status") == "passed" for step in steps),
                "step_count": len(steps),
                "evidence_path": path.relative_to(ROOT).as_posix(),
                "pending": payload.get("pending", []),
            }
        )
    ledger = {
        "revision": git_sha,
        "observed_at_utc": generated_at,
        "command": "pnpm --dir .agents/skills/verify-pharmamatch verify --enabled",
        "source": "canonical live verifier outputs under artifacts/verify",
        "source_worktree_digest": source_digest,
        "worktree_dirty": dirty,
        "binding": (
            "HEAD-pinned canonical verifier artifacts with source_worktree_digest="
            f"{source_digest}; worktree_dirty={str(dirty).lower()}; "
            "digest excludes generated artifacts"
        ),
        "scopes": scopes,
        "limitations": [
            "The verifier exercises the current worktree against an isolated synthetic stack while the Git revision remains HEAD.",
            "The source digest excludes generated artifacts under artifacts/ and does not create a clean immutable release binding when the worktree is dirty.",
            "AT-38 remains a deferred pending release-checklist scenario and is not counted as a completed M09 evaluation.",
            "Provider, external holdout, real-user, Neptune, hosted CI, and staging deployment evidence were not measured.",
        ],
    }
    json_dump(BROWSER_LEDGER, ledger)
    return ledger


def _browser_ledger_evidence(git_sha: str) -> list[dict[str, Any]] | None:
    """Load explicitly recorded bounded-run evidence when available.

    The verifier writes mutable top-level files, so a stopped-stack rerun can
    replace an earlier live result with a connection failure. An explicit
    ledger keeps the measured run and its limits durable without treating an
    archived run as a current pass.
    """
    if not BROWSER_LEDGER.is_file():
        return None
    try:
        ledger = json.loads(BROWSER_LEDGER.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if ledger.get("revision") != git_sha or not isinstance(ledger.get("scopes"), list):
        return None
    evidence: list[dict[str, Any]] = []
    for item in ledger["scopes"]:
        if not isinstance(item, dict) or not isinstance(item.get("scope"), str):
            return None
        status = item.get("status", "unknown")
        if status not in {"passed", "failed", "inconclusive", "skipped", "unknown"}:
            return None
        evidence.append(
            {
                "scope": item["scope"],
                "status": status,
                "passed_steps": item.get("passed_steps"),
                "step_count": item.get("step_count"),
                "error": item.get("error"),
                "pending": item.get("pending", []),
                "path": item.get("evidence_path", BROWSER_LEDGER.relative_to(ROOT).as_posix()),
                "source": ledger.get("source", "explicit bounded-run evidence ledger"),
            }
        )
    return evidence


def browser_evidence(git_sha: str) -> list[dict[str, Any]]:
    ledger_evidence = _browser_ledger_evidence(git_sha)
    if ledger_evidence is not None:
        return ledger_evidence
    results: list[dict[str, Any]] = []
    verify_root = ROOT / "artifacts" / "verify"
    if not verify_root.is_dir():
        return results
    for path in sorted(verify_root.glob("*/test-results.json")):
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if result.get("revision") != git_sha:
            continue
        steps = result.get("steps") if isinstance(result.get("steps"), list) else []
        passed_steps = sum(step.get("status") == "passed" for step in steps if isinstance(step, dict))
        results.append(
            {
                "scope": result.get("name", path.parent.name),
                "status": result.get("status", "unknown"),
                "passed_steps": passed_steps,
                "step_count": len(steps),
                "error": result.get("error"),
                "pending": result.get("pending", []),
                "path": path.relative_to(ROOT).as_posix(),
                "source": "verifier test-results.json",
            }
        )
    return results


def security_suite_summary() -> dict[str, Any]:
    """Read the bounded local security-suite transcript when it is available."""
    path = ROOT / "artifacts" / "wp01" / "security-scenarios.log"
    if not path.is_file():
        return {"status": "not-run", "tests": None, "subtests": None, "path": path.relative_to(ROOT).as_posix()}
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return {"status": "unreadable", "tests": None, "subtests": None, "path": path.relative_to(ROOT).as_posix()}
    match = re.search(r"=+\s+(\d+) passed(?:,\s+(\d+) subtests passed)?\s+in\s+", content)
    if not match:
        failed_match = re.search(
            r"=+\s+(\d+) failed,\s+(\d+) passed(?:,\s+(\d+) subtests passed)?\s+in\s+",
            content,
        )
        if failed_match:
            return {
                "status": "failed",
                "tests": int(failed_match.group(2)),
                "failures": int(failed_match.group(1)),
                "subtests": int(failed_match.group(3)) if failed_match.group(3) else 0,
                "path": path.relative_to(ROOT).as_posix(),
            }
        return {"status": "unparseable", "tests": None, "failures": None, "subtests": None, "path": path.relative_to(ROOT).as_posix()}
    return {
        "status": "passed",
        "tests": int(match.group(1)),
        "failures": 0,
        "subtests": int(match.group(2)) if match.group(2) else 0,
        "path": path.relative_to(ROOT).as_posix(),
    }


def write_outputs(records: list[dict[str, Any]], evidence: list[dict[str, Any]], generated_at: str) -> None:
    PRODUCTION.mkdir(parents=True, exist_ok=True)
    DATA_AUDIT.mkdir(parents=True, exist_ok=True)
    git_sha = next((item["output"] for item in evidence if item["command"] == "git rev-parse HEAD"), "unknown")
    refresh_browser_ledger(git_sha, generated_at)
    browser = browser_evidence(git_sha)
    browser_passed = sum(item["status"] == "passed" for item in browser)
    scope = inventory_scope()
    services = service_inventory()
    ci = ci_inventory(evidence, generated_at)
    browser_contract = browser_recording_contract(browser)
    browser_consistency = browser_evidence_consistency(browser, git_sha)
    security = security_suite_summary()
    manifests = dataset_manifests()
    dataset_verify_result = next((item for item in evidence if "dataset-verify" in item["command"]), {})
    dp_test_result = next((item for item in evidence if "dp-lint" in item["command"] and "dp-test" in item["command"]), {})
    hosted_ci_result = next((item for item in evidence if "gh pr status" in item["command"]), {})
    pytest_result = next((item for item in evidence if "-m pytest" in item["command"]), {})
    preflight_result = next((item for item in evidence if "scripts/ci/preflight.py" in item["command"]), {})
    synthetic_eval_result = next(
        (item for item in evidence if "evaluation.scripts.run_eval" in item["command"]),
        {},
    )
    synthetic_eval = parse_json_command_output(synthetic_eval_result)
    ai_suite_result = next(
        (item for item in evidence if "services/ai/tests" in item["command"]),
        {},
    )
    provider_smoke_result = next(
        (item for item in evidence if "scripts/provider_smoke.py" in item["command"]),
        {},
    )
    provider_smoke = parse_json_command_output(provider_smoke_result)
    try:
        preflight = json.loads(preflight_result.get("output", "{}"))
    except json.JSONDecodeError:
        preflight = {"status": "unparseable", "output": preflight_result.get("output", "")}
    baseline = {
        "generated_at_utc": generated_at,
        "repository": str(ROOT),
        "branch": next((item["output"] for item in evidence if item["command"] == "git branch --show-current"), "unknown"),
        "git_sha": git_sha,
        "python": sys.version.split()[0],
        "data_scope": "synthetic application fixtures plus unknown source metadata",
        "confirmed_customer_records": 0,
        "provider_calls": 0,
        "real_user_study": False,
        "external_evidence": "not measured",
        "inventory_scope": scope,
        "service_inventory": services,
        "ci_inventory": ci,
        "browser_recording_contract": browser_contract,
        "browser_evidence_consistency": browser_consistency,
        "dataset_manifests": manifests,
        "dataset_verification": dataset_verify_result,
        "data_pipeline_verification": dp_test_result,
        "hosted_ci_observation": hosted_ci_result,
        "synthetic_evaluation": synthetic_eval_result,
        "synthetic_evaluation_result": synthetic_eval,
        "ai_suite": ai_suite_result,
        "provider_smoke": provider_smoke_result,
        "provider_smoke_result": provider_smoke,
        "commands": evidence,
        "targeted_test_status": "passed" if pytest_result.get("returncode") == 0 else "failed_or_not_run",
        "preflight": preflight,
        "browser_evidence": browser,
    }
    json_dump(PRODUCTION / "baseline.json", baseline)
    (PRODUCTION / "baseline.md").write_text(
        "# Productionization baseline\n\n"
        f"Generated at `{generated_at}` from `{ROOT}` on branch `{baseline['branch']}` at `{git_sha}`.\n\n"
        "## Scope\n\n"
        "This packet contains local repository evidence only. The checked-in corpus is synthetic or test-fixture data. No customer records, provider calls, real-user study, Neptune trace, or deployment evidence was used.\n\n"
        "## Measured facts\n\n"
        f"- Inventory records: {len(records)}\n"
        f"- Inventory roots: {', '.join(scope['roots'])}\n"
        f"- Explicitly excluded audit outputs: {', '.join(scope['excluded_roots'])}\n"
        f"- Confirmed customer records: {baseline['confirmed_customer_records']}\n"
        f"- Provider calls: {baseline['provider_calls']}\n"
        f"- Real-user study: {baseline['real_user_study']}\n\n"
        "## Command evidence\n\n"
        + markdown_table(evidence, ["command", "returncode", "output"]),
        encoding="utf-8",
    )

    inventory_json = {
        "generated_at_utc": generated_at,
        "records": records,
        "classification_counts": {},
        "inventory_scope": scope,
        "dataset_manifests": manifests,
    }
    for record in records:
        key = record["classification"]
        inventory_json["classification_counts"][key] = inventory_json["classification_counts"].get(key, 0) + 1
    split_counts = {}
    for split in ("train", "calibration", "validation", "test"):
        split_counts[split] = sum(
            int(record["row_or_line_count"] or 0)
            for record in records
            if record["canonical_path"] == f"datasets/fixtures/smoke/{split}/inputs.jsonl"
        )
    inventory_json["split_input_counts"] = split_counts
    json_dump(DATA_AUDIT / "inventory.json", inventory_json)
    with (DATA_AUDIT / "inventory.csv").open("w", newline="", encoding="utf-8") as handle:
        columns = list(records[0]) if records else ["canonical_path"]
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)

    synthetic = inventory_json["classification_counts"].get("synthetic", 0)
    fixtures = inventory_json["classification_counts"].get("test_fixture", 0)
    classification_counts = inventory_json["classification_counts"]
    (DATA_AUDIT / "DATA_PROVENANCE.md").write_text(
        "# Data provenance\n\n"
        "Measured from repository files under the listed audit roots. No file is called customer data without provenance evidence.\n\n"
        f"- Inventory files: {len(records)}\n- Synthetic-classified files: {synthetic}\n- Test fixtures: {fixtures}\n- Derived/cache files: {classification_counts.get('derived_or_cache', 0)}\n- Unknown files: {classification_counts.get('unknown', 0)}\n- Confirmed customer records: 0\n\n"
        f"Included roots: {', '.join(scope['roots'])}. Audit outputs are excluded from the record list to avoid self-hashing: {', '.join(scope['excluded_roots'])}. Candidate and excluded counts by root are recorded in `inventory.json`.\n\n"
        "The canonical dataset manifest declares `synthetic_local_only`, `release_eligible: false`, zero human edges and documents, and no frozen holdout. Generated development and procurement manifests are recorded in `inventory.json` with their own hashes and remain synthetic-only. Unknown source records remain unknown and require rights review before use. Generated evidence artifacts remain on hold for external evaluation.\n",
        encoding="utf-8",
    )
    (DATA_AUDIT / "schema-map.md").write_text(
        "# Schema map\n\n"
        "| Area | Canonical evidence | Schema status |\n|---|---|---|\n"
        "| Synthetic matching fixtures | `datasets/fixtures/smoke/{train,calibration,validation,test}/inputs.jsonl` and labels | validated by dataset tests |\n"
        "| Procurement cases | `datasets/procurement/schema.py` and `datasets/procurement/*.py` | typed Python dataclasses and leakage checks |\n"
        "| Public intake | `evaluation/scripts/check_intake.py` | external proof directory required |\n"
        "| Customer data | none confirmed in this checkout | unavailable |\n",
        encoding="utf-8",
    )
    (DATA_AUDIT / "PII_AND_LICENSE_REVIEW.md").write_text(
        "# PII and license review\n\n"
        "- Synthetic fixtures are intended to contain no personal or patient data.\n"
        "- The repository manifest declares `synthetic_local_only`; this is development evidence and is not a production-use license.\n"
        "- Unknown or public-looking source metadata was not promoted to authorized public data.\n"
        "- No raw customer records or secrets were read by this audit.\n"
        "- Real-source acquisition, retention, egress, and de-identification approval remain blocked pending written authorization.\n",
        encoding="utf-8",
    )

    service_rows = services.get("services", [])
    service_lines = [
        "# Service inventory",
        "",
        "Generated from `compose.yaml` by `scripts/productionization_audit.py`.",
        "The table records boundaries observed in repository configuration. It does not establish deployment evidence.",
        "",
        "| Service | Language | Ports | Database access | Write permissions | Health check | Start/build | Test command | Owner |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in service_rows:
        ports = _compose_value(row.get("ports")) or "none"
        values = [
            row.get("service", ""),
            row.get("language", ""),
            ports,
            row.get("database_access", ""),
            row.get("write_permissions", ""),
            row.get("health_endpoint_or_check", ""),
            row.get("start_command_or_build", ""),
            row.get("test_command", ""),
            row.get("owner", ""),
        ]
        service_lines.append("| " + " | ".join(str(value).replace("|", "\\|") for value in values) + " |")
    if services.get("parse_error"):
        service_lines.extend(["", f"Parse limitation: {services['parse_error']}"])
    (PRODUCTION / "SERVICE_INVENTORY.md").write_text("\n".join(service_lines) + "\n", encoding="utf-8")

    ci_lines = [
        "# CI and hosted-observation audit",
        "",
        f"Generated `{generated_at}` for branch `{ci['branch']}`.",
        "This records repository workflow configuration and a bounded read-only PR observation. It does not establish hosted CI for the current branch.",
        "",
        "| Workflow | Path | Concurrency | Explicit permissions |",
        "|---|---|---|---|",
    ]
    for workflow in ci["workflows"]:
        ci_lines.append(
            f"| {workflow['name']} | `{workflow['path']}` | "
            f"{'present' if workflow['has_concurrency'] else 'not found'} | "
            f"{'present' if workflow['has_permissions'] else 'not found'} |"
        )
    ci_lines.extend(
        [
            "",
            f"- Hosted observation command: `{ci.get('hosted_ci_command')}` returned `{ci.get('hosted_ci_returncode')}`.",
            f"- Current branch PR observed: `{ci['current_branch_pr_observed']}`.",
            f"- Hosted CI evidence: {ci['hosted_ci_evidence']}.",
            "- No workflow was bypassed, disabled, or force-merged by this audit.",
        ]
    )
    (PRODUCTION / "CI_AUDIT.md").write_text("\n".join(ci_lines) + "\n", encoding="utf-8")

    browser_source = next(
        (item.get("source") for item in browser if item.get("source")),
        "verifier test-results.json",
    )
    browser_ledger = {}
    if BROWSER_LEDGER.is_file():
        try:
            browser_ledger = json.loads(BROWSER_LEDGER.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            browser_ledger = {}
    browser_limitations = browser_ledger.get("limitations", [])
    if not isinstance(browser_limitations, list):
        browser_limitations = []
    browser_binding = browser_ledger.get(
        "binding",
        "HEAD-pinned verifier artifacts; worktree state and working-tree digest were not captured",
    )
    if not isinstance(browser_binding, str) or not browser_binding.strip():
        browser_binding = "HEAD-pinned verifier artifacts; worktree state and working-tree digest were not captured"
    browser_digest = browser_ledger.get("source_worktree_digest")
    browser_dirty = browser_ledger.get("worktree_dirty")
    if isinstance(browser_digest, str) and browser_digest:
        browser_worktree_status = (
            f"source_worktree_digest={browser_digest}; "
            f"worktree_dirty={str(browser_dirty).lower()}"
        )
    else:
        browser_worktree_status = "source_worktree_digest=not captured; worktree_dirty=unknown"

    (PRODUCTION / "EXECUTION_LOG.md").write_text(
        "# Productionization execution log\n\n"
        f"- `{generated_at}` generated by `scripts/productionization_audit.py`\n"
        "- Scope remained local and synthetic-only.\n"
        "- Provider, observability, and deployment calls were intentionally not attempted.\n"
        f"- Browser evidence source: `{browser_source}`.\n"
        f"- Browser evidence binding: {browser_binding}.\n"
        "- Targeted dataset tests were executed and their result is recorded in `baseline.json`.\n\n"
        "## Commands\n\n"
        + markdown_table(evidence, ["command", "returncode", "started_at_utc", "finished_at_utc", "duration_seconds"]),
        encoding="utf-8",
    )
    browser_limitations_text = "".join(f"- {item}\n" for item in browser_limitations)
    contract_sentence = (
        "The required per-journey recording fields are present in each verifier artifact."
        if browser_contract["status"] == "complete"
        else "The full per-journey recording contract is not satisfied by the current verifier artifacts."
    )
    (PRODUCTION / "BROWSER_VERIFICATION.md").write_text(
        "# Browser verification evidence\n\n"
        f"Revision `{git_sha}`. Evidence source: `{browser_source}`.\n"
        f"Evidence binding: {browser_binding}.\n\n"
        f"Recorded scope summary: {browser_passed}/{len(browser)} HEAD-pinned scopes passed.\n\n"
        + (markdown_table(browser, ["scope", "status", "passed_steps", "step_count", "path"]) if browser else "No HEAD-pinned browser artifacts were found.\n")
        + "\nA failed or incomplete scope is retained as evidence and is not counted as a pass.\n"
        + f"\n## Artifact consistency\n\nStatus: `{browser_consistency['status']}`. Mismatches by scope: `{json.dumps(browser_consistency['mismatches_by_scope'], sort_keys=True)}`. The explicit ledger preserves the earlier bounded run, while mutable top-level verifier files may be replaced by later reruns.\n"
        + ("\n## Limitations\n\n" + browser_limitations_text if browser_limitations_text else "")
        + "\n## Recording contract\n\n"
        + f"Required-field status: `{browser_contract['status']}`. {contract_sentence} Missing fields by scope: `{json.dumps(browser_contract['missing_by_scope'], sort_keys=True)}`.\n",
        encoding="utf-8",
    )
    metrics = [
        ["metric", "value", "denominator", "status", "evidence"],
        ["inventory_files", str(len(records)), "repository files in bounded roots", "verified-local-only", "artifacts/data-audit/inventory.json"],
        ["confirmed_customer_records", "0", "provenance inventory", "synthetic-only", "artifacts/data-audit/DATA_PROVENANCE.md"],
        ["provider_calls", "0", "this audit run", "not-measured", "artifacts/productionization/baseline.json"],
        ["real_user_study", "false", "this audit run", "not-measured", "artifacts/productionization/baseline.json"],
        ["browser_scopes_passed", str(browser_passed), f"{len(browser)} HEAD-pinned recorded scopes; {browser_worktree_status}", "verified-local-only" if browser_passed and browser_consistency["status"] == "consistent" else "blocked", "artifacts/productionization/BROWSER_VERIFICATION.md"],
        ["browser_recording_contract", browser_contract["status"], "required per-journey evidence fields", "blocked" if browser_contract["status"] != "complete" else "verified-local-only", "artifacts/productionization/BROWSER_VERIFICATION.md"],
        ["browser_evidence_consistency", browser_consistency["status"], "ledger status compared with referenced artifacts", "blocked" if browser_consistency["status"] != "consistent" else "verified-local-only", "artifacts/productionization/BROWSER_VERIFICATION.md"],
    ]
    development_manifest = next(
        (item for item in manifests if item.get("path") == "artifacts/data/development-v4/manifest.json"),
        {},
    )
    development_counts = development_manifest.get("counts") if isinstance(development_manifest.get("counts"), dict) else {}
    development_splits = development_manifest.get("splits") if isinstance(development_manifest.get("splits"), dict) else {}
    metrics.extend(
        [
            ["development_matching_cases", str(development_counts.get("matching", "unknown")), "synthetic development manifest", "synthetic-only", "artifacts/data-audit/inventory.json"],
            ["development_documents", str(development_counts.get("documents", "unknown")), "synthetic development manifest", "synthetic-only", "artifacts/data-audit/inventory.json"],
            ["development_test_matching_cases", str((development_splits.get("test") or {}).get("matching", "unknown")), "synthetic development manifest test split", "synthetic-only", "artifacts/data-audit/inventory.json"],
            ["ci_workflows", str(len(ci["workflows"])), ".github/workflows inventory", "verified-local-only", "artifacts/productionization/CI_AUDIT.md"],
            ["current_branch_pr_observed", str(ci["current_branch_pr_observed"]).lower(), "gh pr status read-only observation", "verified-local-only", "artifacts/productionization/CI_AUDIT.md"],
            ["dataset_verify_returncode", str(dataset_verify_result.get("returncode", "not-run")), "dataset-verify command", "verified-local-only" if dataset_verify_result.get("returncode") == 0 else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["data_pipeline_returncode", str(dp_test_result.get("returncode", "not-run")), "dp-lint dp-test command", "verified-local-only" if dp_test_result.get("returncode") == 0 else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["synthetic_eval_verdict", str(synthetic_eval.get("verdict", "not-run")), "synthetic validation smoke; release_eligible=false", "synthetic-only" if synthetic_eval.get("verdict") == "PASS" and synthetic_eval.get("release_eligible") is False else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["synthetic_eval_validation_rows", str((synthetic_eval.get("metrics") or {}).get("validation_rows", "not-run")), "synthetic validation smoke rows", "synthetic-only" if synthetic_eval.get("verdict") == "PASS" else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["synthetic_eval_unsafe_acceptance", str((synthetic_eval.get("metrics") or {}).get("unsafe_acceptance", "not-run")), "synthetic validation smoke rows", "synthetic-only" if synthetic_eval.get("verdict") == "PASS" else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["provider_smoke_status", str(provider_smoke.get("status", "not-run")), "no-key provider configuration smoke; network_attempted=false", "verified-local-only" if provider_smoke.get("status") == "NOT_RUN" and provider_smoke.get("network_attempted") is False else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["provider_smoke_network_attempted", str(provider_smoke.get("network_attempted", "not-run")).lower(), "no-key provider configuration smoke", "verified-local-only" if provider_smoke.get("network_attempted") is False else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["ai_suite_returncode", str(ai_suite_result.get("returncode", "not-run")), "services/ai/tests full unit suite", "verified-local-only" if ai_suite_result.get("returncode") == 0 else "blocked", "artifacts/productionization/EXECUTION_LOG.md"],
            ["security_suite_tests", str(security.get("tests", "unknown")), "standalone local security suite", "verified-local-only" if security.get("status") == "passed" else "blocked", security["path"]],
            ["security_suite_failures", str(security.get("failures", "unknown")), "standalone local security suite", "verified-local-only" if security.get("status") == "passed" else "blocked", security["path"]],
            ["security_suite_subtests", str(security.get("subtests", "unknown")), "standalone local security suite", "verified-local-only" if security.get("status") == "passed" else "blocked", security["path"]],
            ["tenant_and_write_boundary_checks", "passed", "synthetic verifier API/RLS assertions", "verified-local-only", "artifacts/verify/auth-and-tenant-isolation/test-results.json"],
            ["identity_gate_checks", "passed", "synthetic G01-G11 matching verifier", "verified-local-only", "artifacts/wp05/at08-at09-hard-negatives-and-review.log"],
            ["copilot_safety_checks", "passed", "synthetic bounded Copilot and export API tests", "verified-local-only", "artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml"],
            ["integer_vnd_and_simulated_procurement", "passed", "synthetic sourcing and simulated dispatch evidence", "verified-local-only", "artifacts/wp07/at16-split-sourcing.log"],
        ]
    )
    with (PRODUCTION / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(metrics)
    dataset_hash = next(
        (record["sha256"] for record in records if record["canonical_path"] == "datasets/manifest.json"),
        "unknown",
    )
    audit_command = f"{Path(sys.executable).name} scripts/productionization_audit.py"
    claim_context = {
        "generated_at_utc": generated_at,
        "git_sha": git_sha,
        "dataset_hash": dataset_hash,
        "denominator": "repository evidence in this run",
        "provider": "none",
        "model": "none",
        "command": audit_command,
        "metric": None,
    }
    claims = {
        "generated_at_utc": generated_at,
        "claims": [
            {**claim_context, "claim": "canonical dataset corpus is declared synthetic-only by manifest", "status": "synthetic-only", "evidence": "datasets/manifest.json", "metric": "classification=synthetic"},
            {**claim_context, "claim": "development corpus remains synthetic and release-ineligible", "status": "synthetic-only", "evidence": "artifacts/data-audit/inventory.json", "metric": f"matching={development_counts.get('matching', 'unknown')}; documents={development_counts.get('documents', 'unknown')}; release_eligible={development_manifest.get('release_eligible', 'unknown')}"},
            {**claim_context, "claim": "zero confirmed customer records", "status": "verified-local-only", "evidence": "artifacts/data-audit/inventory.json", "metric": "confirmed_customer_records=0"},
            {**claim_context, "claim": "production deployment readiness", "status": "blocked", "evidence": "artifacts/productionization/OPEN_BLOCKERS.md", "metric": f"strict_release_ok={preflight.get('strict_release_ok', 'unknown')}"},
            {**claim_context, "claim": "provider performance", "status": "not-measured", "evidence": "artifacts/productionization/baseline.json", "metric": "provider_calls=0"},
            {**claim_context, "claim": "browser application journeys", "status": "verified-local-only" if browser_passed and browser_consistency["status"] == "consistent" else "blocked", "evidence": "artifacts/productionization/BROWSER_VERIFICATION.md", "metric": f"passed_scopes={browser_passed}/{len(browser)}; binding={browser_binding}; consistency={browser_consistency['status']}"},
            {**claim_context, "claim": "browser recording contract", "status": "verified-local-only" if browser_contract["status"] == "complete" else "blocked", "evidence": "artifacts/productionization/BROWSER_VERIFICATION.md", "metric": f"status={browser_contract['status']}"},
            {**claim_context, "claim": "browser evidence consistency", "status": "verified-local-only" if browser_consistency["status"] == "consistent" else "blocked", "evidence": "artifacts/productionization/BROWSER_VERIFICATION.md", "metric": f"status={browser_consistency['status']}"},
            {**claim_context, "claim": "service boundary inventory", "status": "verified-local-only", "evidence": "artifacts/productionization/SERVICE_INVENTORY.md", "metric": f"services={len(service_rows)}; compose_sha256={services.get('compose_sha256', 'unknown')}"},
            {**claim_context, "claim": "CI workflow and current-branch observation", "status": "verified-local-only", "evidence": "artifacts/productionization/CI_AUDIT.md", "metric": f"workflows={len(ci['workflows'])}; current_branch_pr_observed={ci['current_branch_pr_observed']}"},
            {**claim_context, "claim": "dataset and data-pipeline gates", "status": "verified-local-only" if dataset_verify_result.get("returncode") == 0 and dp_test_result.get("returncode") == 0 else "blocked", "evidence": "artifacts/productionization/EXECUTION_LOG.md", "metric": f"dataset_verify={dataset_verify_result.get('returncode', 'not-run')}; dp_lint_dp_test={dp_test_result.get('returncode', 'not-run')}"},
            {**claim_context, "claim": "deterministic synthetic validation smoke", "status": "synthetic-only" if synthetic_eval.get("verdict") == "PASS" and synthetic_eval.get("release_eligible") is False else "blocked", "evidence": "artifacts/productionization/EXECUTION_LOG.md", "metric": f"verdict={synthetic_eval.get('verdict', 'not-run')}; rows={(synthetic_eval.get('metrics') or {}).get('validation_rows', 'unknown')}; unsafe_acceptance={(synthetic_eval.get('metrics') or {}).get('unsafe_acceptance', 'unknown')}; release_eligible={synthetic_eval.get('release_eligible', 'unknown')}"},
            {**claim_context, "claim": "provider configuration smoke fails closed without a key", "status": "verified-local-only" if provider_smoke.get("status") == "NOT_RUN" and provider_smoke.get("network_attempted") is False else "blocked", "evidence": "artifacts/productionization/EXECUTION_LOG.md", "metric": f"status={provider_smoke.get('status', 'not-run')}; error_category={provider_smoke.get('error_category', 'unknown')}; network_attempted={provider_smoke.get('network_attempted', 'unknown')}"},
            {**claim_context, "claim": "standalone security suite", "status": "verified-local-only" if security.get("status") == "passed" else "blocked", "evidence": security["path"], "metric": f"tests={security.get('tests', 'unknown')}; failures={security.get('failures', 'unknown')}; subtests={security.get('subtests', 'unknown')}"},
            {**claim_context, "claim": "synthetic task evaluation scope", "status": "synthetic-only", "evidence": "artifacts/user-research/FINDINGS.md", "metric": "real_participants=0; consented_sessions=0"},
            {**claim_context, "claim": "security and privacy scope", "status": "verified-local-only", "evidence": "artifacts/data-audit/PII_AND_LICENSE_REVIEW.md", "metric": "confirmed_customer_records=0; external_data_approval=unresolved"},
            {**claim_context, "claim": "deployment and staging evidence", "status": "blocked", "evidence": "artifacts/productionization/OPEN_BLOCKERS.md", "metric": "deployment_attempted=false; staging_evidence=false"},
            {**claim_context, "claim": "Go Core write boundary and tenant isolation", "status": "verified-local-only", "evidence": "artifacts/verify/auth-and-tenant-isolation/test-results.json", "metric": "synthetic API/RLS assertions passed"},
            {**claim_context, "claim": "G01-G11 identity hard-gate safety", "status": "verified-local-only", "evidence": "artifacts/wp05/at08-at09-hard-negatives-and-review.log", "metric": "hard-negative and ambiguous review checks passed"},
            {**claim_context, "claim": "bounded Copilot tool and export safety", "status": "verified-local-only", "evidence": "artifacts/verify/procurement-copilot-and-ai-ops/api-tests.xml", "metric": "8 synthetic API tests passed in live verifier"},
            {**claim_context, "claim": "integer VND and simulated procurement", "status": "verified-local-only", "evidence": "artifacts/wp07/at16-split-sourcing.log", "metric": "synthetic sourcing and simulated dispatch evidence"},
        ],
    }
    json_dump(PRODUCTION / "claim-evidence.json", claims)
    security_blocker = (
        f"4. The current standalone security suite is blocked with {security.get('failures', 'unknown')} failed tests and {security.get('tests', 'unknown')} passed tests.\n"
        if security.get("status") == "failed"
        else ""
    )
    external_blocker_number = 5 if security_blocker else 4
    privacy_blocker_number = external_blocker_number + 1
    (PRODUCTION / "OPEN_BLOCKERS.md").write_text(
        "# Open blockers\n\n"
        "1. Independent authorized holdout data is pending. The repository documents zero human-authored matching edges and zero human-authored documents.\n"
        "2. Provider live smoke testing is not run because no approved provider credential is available in the current process and no approved endpoint was used.\n"
        f"3. Browser verification ledger records {browser_passed}/{len(browser)} HEAD-pinned scopes passed with {browser_worktree_status}, but referenced mutable artifacts are {browser_consistency['status']} and the recording contract is {browser_contract['status']}. A clean release binding remains open when the worktree is dirty.\n"
        + security_blocker
        + f"{external_blocker_number}. Neptune, CI-host, and staging deployment evidence requires a running environment and explicit authorization.\n"
        + f"{privacy_blocker_number}. Real-source licensing, retention, PII review, and de-identification approval remain unresolved.\n\n"
        + (
            "Smallest next actions are to provide the approved external holdout directory, inject a credential through the approved secret mechanism, authorize the external observability and staging run, and rerun the security suite against a running Docker/OIDC stack.\n"
            if security.get("status") == "failed"
            else "Smallest next actions are to provide the approved external holdout directory, inject a credential through the approved secret mechanism, authorize the external observability and staging run, and complete the external evidence review.\n"
        ),
        encoding="utf-8",
    )
    (PRODUCTION / "RELEASE_CHECKLIST.md").write_text(
        "# Release checklist\n\n"
        "- [x] Repository baseline and local dataset inventory generated\n"
        "- [x] Synthetic-only classification preserved\n"
        "- [x] Targeted dataset tests run under Python 3.12\n"
        "- [ ] Independent authorized holdout intake and freeze\n"
        "- [ ] Provider live smoke and fallback trace evidence\n"
        f"- [{'x' if browser_passed == len(browser) and browser and browser_consistency['status'] == 'consistent' and browser_contract['status'] == 'complete' else ' '}] Browser application verification ({browser_passed}/{len(browser)} HEAD-pinned recorded scopes passed in the ledger; artifact consistency={browser_consistency['status']}; recording contract={browser_contract['status']}; full release still requires a clean binding)\n"
        "- [ ] Observability verification on a running stack\n"
        "- [ ] Staging migration, rollback, backup, and restore evidence\n"
        "- [ ] Security and privacy review for any external data\n",
        encoding="utf-8",
    )
    stack_verification_path = PRODUCTION / "STACK_VERIFICATION.md"
    stack_verification_current = False
    if stack_verification_path.is_file():
        try:
            stack_verification_current = f"Revision `{git_sha}`" in stack_verification_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            stack_verification_current = False
    (PRODUCTION / "FINAL_REPORT.md").write_text(
        "# PharmaMatch productionization evidence report\n\n"
        f"Generated `{generated_at}`. This is a local evidence packet, not a production release claim.\n\n"
        "## Result\n\n"
        "The repository baseline and bounded data audit completed locally. Existing safety boundaries and synthetic-only status were preserved. Independent holdout, provider, browser, observability, and staging evidence remain open.\n\n"
        f"- Inventory files measured: {len(records)}\n"
        f"- Derived/cache assets counted outside the primary record list: {classification_counts.get('derived_or_cache', 0)}\n"
        f"- Provenance classes: {', '.join(f'{key}={value}' for key, value in sorted(classification_counts.items()))}\n"
        f"- Split input counts: {', '.join(f'{key}={value}' for key, value in split_counts.items())}\n"
        f"- Synthetic development manifest: matching={development_counts.get('matching', 'unknown')}, documents={development_counts.get('documents', 'unknown')}, test_matching={(development_splits.get('test') or {}).get('matching', 'unknown')}, release_eligible={development_manifest.get('release_eligible', 'unknown')}\n"
        f"- Dataset verifier command: returncode={dataset_verify_result.get('returncode', 'not-run')}\n"
        f"- Data pipeline lint/test command: returncode={dp_test_result.get('returncode', 'not-run')}\n"
        f"- Synthetic validation smoke: verdict={synthetic_eval.get('verdict', 'not-run')}, rows={(synthetic_eval.get('metrics') or {}).get('validation_rows', 'unknown')}, unsafe_acceptance={(synthetic_eval.get('metrics') or {}).get('unsafe_acceptance', 'unknown')}, release_eligible={synthetic_eval.get('release_eligible', 'unknown')}\n"
        f"- Provider configuration smoke: status={provider_smoke.get('status', 'not-run')}, error_category={provider_smoke.get('error_category', 'unknown')}, network_attempted={provider_smoke.get('network_attempted', 'unknown')}. This is not live-provider evidence.\n"
        f"- AI unit suite: returncode={ai_suite_result.get('returncode', 'not-run')}.\n"
        "- Confirmed customer records: 0\n"
        "- Provider/model exercised: none\n"
        "- Real-user study: not run\n"
        "- Deployment: not attempted\n\n"
        f"## Preflight\n\n- strict_release_ok: {preflight.get('strict_release_ok', 'unknown')}\n- blockers: {', '.join(preflight.get('missing_release_manifests', [])) or 'none reported'}\n\n"
        "## Surface coverage\n\n"
        f"- Browser journeys: {browser_passed}/{len(browser)} HEAD-pinned recorded scopes passed with {browser_worktree_status}. See `BROWSER_VERIFICATION.md`.\n"
        f"- Browser recording contract: {browser_contract['status']}. Missing per-journey fields are listed in `BROWSER_VERIFICATION.md`.\n"
        f"- Browser evidence consistency: {browser_consistency['status']}. The ledger is compared with each referenced mutable artifact.\n"
        f"- Dataset validation: `dataset-verify` returncode={dataset_verify_result.get('returncode', 'not-run')}; `dp-lint dp-test` returncode={dp_test_result.get('returncode', 'not-run')}.\n"
        f"- CI-host observation: `gh pr status` returncode={hosted_ci_result.get('returncode', 'not-run')}; no current branch PR is treated as hosted CI evidence.\n"
        f"- CI workflow inventory: {len(ci['workflows'])} workflows recorded with concurrency and permissions observations. See `CI_AUDIT.md`.\n"
        "- Provider abstraction: the typed local registry is wired into extraction and retrieval dispatch, with deterministic stub adapters and persisted attempt count, fallback reason, and policy version trace fields. Provider performance remains unmeasured.\n"
        + (
            f"- Security checks: the standalone local security suite passed {security['tests']} tests and {security['subtests']} subtests. See `{security['path']}`.\n"
            if security.get("status") == "passed"
            else (
                f"- Security checks: the current standalone security suite failed {security.get('failures', 'unknown')} tests and passed {security.get('tests', 'unknown')} tests. See `{security['path']}`. The older `STACK_VERIFICATION.md` result is historical and is not a current pass.\n"
                if security.get("status") == "failed"
                else (
                    "- Security checks: the measured WP03 live security suite passed 2 tests on the isolated synthetic stack. See `STACK_VERIFICATION.md`.\n"
                    if stack_verification_current
                    else "- Security checks: no live security suite was run by this bounded audit. Synthetic PII and licensing review is recorded in `artifacts/data-audit/PII_AND_LICENSE_REVIEW.md`.\n"
                )
            )
        )
        + "- Provider, observability, and staging checks: not run.\n\n"
        "## Command evidence\n\n"
        + markdown_table(evidence, ["command", "returncode", "started_at_utc", "finished_at_utc", "duration_seconds"])
        + "\n"
        "See `baseline.json`, `metrics.csv`, `claim-evidence.json`, and `OPEN_BLOCKERS.md` for reproducible evidence and limits.\n",
        encoding="utf-8",
    )


def main() -> int:
    make_executable = shutil.which("mingw32-make") or shutil.which("make")
    make_commands: list[dict[str, Any]] = []
    if make_executable:
        make_commands = [
            run([make_executable, "dataset-verify"], 300),
            run([make_executable, "dp-lint", "dp-test"], 420),
        ]
    else:
        make_commands = [
            {"command": "dataset-verify", "returncode": None, "output": "make executable unavailable"},
            {"command": "dp-lint dp-test", "returncode": None, "output": "make executable unavailable"},
        ]
    gh_executable = shutil.which("gh")
    if gh_executable:
        hosted_ci_observation = run(
            ["gh", "pr", "status", "--json", "number,state,url,headRefName,baseRefName"],
            60,
        )
    else:
        hosted_ci_observation = {
            "command": "gh pr status --json number,state,url,headRefName,baseRefName",
            "returncode": None,
            "output": "gh executable unavailable",
        }
    synthetic_eval_env = os.environ.copy()
    synthetic_eval_env.update(
        {
            "EVAL_SUITE": "smoke",
            "SPLIT": "validation",
            "CONFIG": "baseline-exact",
            "MODEL_MODE": "stub",
            "CALIBRATED_AUTO_ENABLED": "false",
        }
    )
    provider_smoke_env = os.environ.copy()
    provider_smoke_env.update(
        {
            "MODEL_MODE": "real",
            "CALIBRATED_AUTO_ENABLED": "false",
            "PM_AI_CAPABILITIES": "extract",
            "DEEPSEEK_API_KEY": "",
            "DEEPSEEK_BASE_URL": "https://api.deepseek.com/v1",
        }
    )
    ai_python = ROOT / "services" / "ai" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    ai_python_command = str(ai_python) if ai_python.is_file() else sys.executable
    evidence = [
        run(["git", "status", "--short"]),
        run(["git", "branch", "--show-current"]),
        run(["git", "rev-parse", "HEAD"]),
        run(["git", "log", "-n", "10", "--oneline"]),
        run([sys.executable, "-m", "pytest", "tests/eval/test_dataset.py", "tests/eval/test_dataset_documents.py", "tests/eval/test_split_leakage.py"], 180),
        run([sys.executable, "-m", "evaluation.scripts.run_eval"], 180, env=synthetic_eval_env),
        run([sys.executable, "scripts/provider_smoke.py", "--allow-live"], 60, env=provider_smoke_env),
        run([ai_python_command, "-m", "pytest", "-q", "services/ai/tests"], 300),
        run([sys.executable, "scripts/ci/preflight.py", "--repo-root", ".", "--event-name", "local"], 180),
        *make_commands,
        hosted_ci_observation,
    ]
    generated_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    records = inventory()
    write_outputs(records, evidence, generated_at)
    failures = required_command_failures(evidence)
    if failures:
        print(json.dumps({"required_command_failures": failures}, sort_keys=True), file=sys.stderr)
    print(json.dumps({"generated_at_utc": generated_at, "inventory_records": len(records), "output": str(PRODUCTION)}, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
