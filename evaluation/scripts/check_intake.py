"""Read a private synthetic holdout before scoring. Never publish labels or approve a freeze."""

import hashlib
import json
import os
from pathlib import Path

from scripts.ci import component_proof as proof

FILES = {
    "split_membership_sha256": "membership.jsonl",
    "test_labels_sha256": "labels.jsonl",
    "independent_review_sha256": "reviews.jsonl",
    "document_inventory_sha256": "documents.jsonl",
}


def check(root: Path) -> dict:
    if (
        not root.is_absolute()
        or root.is_symlink()
        or root.resolve().is_relative_to(proof.ROOT.resolve())
    ):
        raise ValueError("use a separate private directory")
    pins = {}
    for name, filename in FILES.items():
        path = root / filename
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_size > 256 * 1024**2
        ):
            raise ValueError("invalid input")
        with path.open("rb") as data:
            pins[name] = hashlib.file_digest(data, "sha256").hexdigest()
    members, labels, groups = proof.verify_inputs(root, pins, require_scale=True)
    return {
        "scope": "inventory_only",
        "matching_inputs": len(members),
        "test_rows": len(labels),
        "test_components": len({groups[key] for key in labels}),
        "pins": pins,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(check(Path(os.environ["PM_EVAL_PROOF_DIR"])), indent=2))
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        raise SystemExit(
            "Invalid or incomplete private inventory. See evaluation/README.md."
        ) from None
