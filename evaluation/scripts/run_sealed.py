"""Re-score an independently pinned candidate without exposing private scorer files."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from scripts.ci import component_proof, release_gate


def rescore(commit: str, output: Path) -> dict:
    candidates = component_proof.candidates()
    if len(candidates) != 1 or candidates[0].is_symlink():
        raise ValueError("one frozen release configuration is required")
    frozen = release_gate.load_candidate_config(candidates[0])
    component_proof.check_freeze(frozen)
    if frozen["calibrated_auto_enabled"] is not False:
        raise ValueError("calibrated decisions require separate authorization")
    private = Path(os.environ["PM_EVAL_PROOF_DIR"])
    if (
        not private.is_absolute()
        or private.is_symlink()
        or private.resolve().is_relative_to(output.resolve())
        or output.resolve().is_relative_to(private.resolve())
    ):
        raise ValueError("private scorer directory must be separate")
    report = private / "release-evidence.json"
    if (
        report.is_symlink()
        or not report.is_file()
        or report.stat().st_size > 16 * 1024**2
    ):
        raise ValueError("missing sealed summary")
    data = report.read_bytes()
    if hashlib.sha256(data).hexdigest() != os.environ["PM_EVAL_REPORT_SHA256"]:
        raise ValueError("summary differs from independent pin")
    evidence = json.loads(data, object_pairs_hook=component_proof._unique)
    verdict = release_gate.validate_eval_evidence(
        evidence,
        expected_commit=commit,
        expected_config="release",
        expected_candidate_config=frozen,
    )
    if verdict["verdict"] != "PASS":
        raise ValueError("sealed evaluation failed")
    output.mkdir(parents=True, exist_ok=True)
    with (output / report.name).open("xb") as destination:
        destination.write(data)
    return verdict


def main() -> None:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if os.environ.get("COMMIT_SHA", commit) != commit:
        raise ValueError("unexpected checkout")
    if os.environ.get("CALIBRATED_AUTO_ENABLED", "false") != "false":
        raise ValueError("calibrated decisions are disabled")
    result = rescore(commit, Path("artifacts/eval"))
    print(json.dumps({"commit": commit, "verdict": result["verdict"]}))


if __name__ == "__main__":
    main()
