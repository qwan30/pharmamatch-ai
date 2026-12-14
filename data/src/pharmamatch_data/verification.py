"""Record executed checks separately from product acceptance and independent approval."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree

from .control import ROOT, canonical, sha
from .pipeline import provenance

SCOPES = {
    "dp01": ["data/tests/acquisition"],
    "dp02": ["data/tests/recovery", "data/tests/orchestration"],
    "dp03": ["data/tests/quality"],
    "dp04": ["data/tests/warehouse"],
    "dp05": ["data/tests/serving"],
    "dp06": ["tests/eval"],
}

PENDING = {
    "DAT-02": "blocked_permission",
    "DAT-06": "blocked_environment",
    "DAT-25": "blocked_environment",
    "DAT-28": "blocked_review",
    "DAT-30": "blocked_permission",
    "DAT-36": "blocked_review",
}


def requirements():
    path = ROOT / "docs/plan/data-pipeline-acceptance.md"
    matches = re.findall(
        r"^\| (DAT-\d\d|DQ-\d\d) \| (DP\d\d)[^|]*\|", path.read_text("utf-8"), re.MULTILINE
    )
    rows = {
        key: {"scope": owner.lower(), "status": PENDING.get(key, "pending_dependency")}
        for key, owner in matches
    }
    expected = {
        f"{group}-{i:02}" for group, n in [("DAT", 36), ("DQ", 17)] for i in range(1, n + 1)
    }
    if len(matches) != len(expected) or set(rows) != expected:
        raise ValueError("acceptance matrix is incomplete or ambiguous")
    return rows


def summarize(xml: Path):
    names = {"failed": [], "skipped": [], "passed": []}
    for case in ElementTree.parse(xml).iter("testcase"):
        status = "passed"
        if case.find("failure") is not None or case.find("error") is not None:
            status = "failed"
        elif case.find("skipped") is not None:
            status = "skipped"
        names[status].append(case.attrib["name"].split("[", 1)[0])
    return {**{key: len(value) for key, value in names.items()}, "checks": names}


def release_blockers(payload):
    problems = []
    if payload.get("profile") != "release" or payload.get("scope") != "all":
        problems.append("release scope and profile required")
    if payload.get("revision") != provenance()["revision"]:
        problems.append("unbound revision")
    reported = payload.get("requirements", {})
    for key in requirements():
        row = reported.get(key) if isinstance(reported, dict) else None
        if not isinstance(row, dict) or row.get("status") != "release_verified":
            problems.append(key)
    # An unsigned local report cannot prove real rights, adjudication or hosted execution.
    problems.append("independent producer, rights, hosted evidence and approval required")
    return problems


def _suite(scope, dest):
    dest.mkdir()
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", *SCOPES[scope]]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        DP_INTEGRATION="1",
        DP_GO_PREFLIGHT="1",
        DP_GO_PARITY="1",
    )
    with tempfile.TemporaryDirectory() as temp:
        xml = Path(temp) / "results.xml"
        result = subprocess.run(
            [*cmd, f"--junitxml={xml}"],
            cwd=ROOT,
            check=False,
            timeout=1200,
            env=env,
        )
        if not xml.is_file():
            stats = {"passed": 0, "skipped": 0, "failed": 1, "checks": {}}
        else:
            stats = summarize(xml)
    ok = result.returncode == 0 and stats["passed"] and not stats["failed"] and not stats["skipped"]
    log = canonical({"command": cmd, "exit": result.returncode, **stats})
    (dest / "checks.json").write_bytes(log)
    return {
        "exit": result.returncode,
        "verified": bool(ok),
        "passed": stats["passed"],
        "skipped": stats["skipped"],
        "failed": stats["failed"],
        "sha256": sha(log),
    }


def verify(scope):
    if scope not in {*SCOPES, "all"}:
        raise ValueError("unknown scope")
    report_dir = ROOT / "artifacts/data/runs" / uuid4().hex
    report_dir.mkdir(parents=True)
    info = provenance()
    matrix = requirements()
    results = {key: _suite(key, report_dir / key) for key in SCOPES if scope in ("all", key)}
    for row in matrix.values():
        owner = row["scope"]
        if owner in results:
            row["suite_evidence"] = owner + "/checks.json"
    summary = {
        **info,
        "scope": scope,
        "profile": "local-synthetic",
        "release_eligible": False,
        "results": results,
        "evidence": str(report_dir),
        "requirements": matrix,
        "unchanged": info == provenance(),
    }
    (report_dir / "verification.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if not summary["unchanged"] or any(not r["verified"] for r in results.values()):
        raise RuntimeError(f"failed, skipped or changed during verification, see {report_dir}")
    return summary
