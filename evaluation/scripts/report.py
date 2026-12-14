import hashlib
import json
import os
import re
from pathlib import Path


def report(run_id: str) -> str:
    if not re.fullmatch("[a-f0-9]{32}", run_id):
        raise ValueError("expected a development run id")
    folder = Path("artifacts/eval") / run_id
    comparison = folder.parent / "comparison" / run_id
    if comparison.exists():
        from evaluation.scripts.ablation_report import read_report

        if folder.exists() or comparison.is_symlink():
            raise ValueError("ambiguous comparison path")
        return read_report(comparison)
    manifest = json.loads((folder / "manifest.json").read_bytes())
    if (
        manifest["run_id"] != run_id
        or manifest["release_eligible"] is not False
        or manifest["metrics"] != json.loads((folder / "metrics.json").read_bytes())
    ):
        raise ValueError("inconsistent development report")
    text = (folder / "report.md").read_bytes()
    if hashlib.sha256(text).hexdigest() != manifest["report_sha256"]:
        raise ValueError("report digest mismatch")
    return text.decode("utf-8")


if __name__ == "__main__":
    print(report(os.getenv("RUN_ID", "")))
