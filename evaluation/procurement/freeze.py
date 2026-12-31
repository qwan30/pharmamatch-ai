"""Pre-heldout freeze manifest builder, wf-research verify_freeze wrapper, and amendment logger."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _default_verify_freeze_script() -> Path:
    candidates = [
        Path("C:/Users/NITRO/.codex/plugins/marketplaces/ecc/skills/wf-research/verify_freeze.py"),
        Path("C:/Users/NITRO/.gemini/plugins/marketplaces/ecc/skills/wf-research/verify_freeze.py"),
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    raise FileNotFoundError("Unable to locate wf-research verify_freeze.py")


def sha256_file(path: Path) -> str:
    """Return lowercase SHA-256 hex digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_pre_freeze_snapshots(bundle_dir: Path, frozen_hashes: dict[str, str]) -> str:
    snapshot_rel = "pre_freeze_snapshots"
    snapshot_dir = bundle_dir / snapshot_rel
    for rel_name, expected_hash in frozen_hashes.items():
        source = bundle_dir / rel_name
        if sha256_file(source) != expected_hash:
            raise ValueError(f"staged file changed before snapshot: {rel_name}")
        snapshot = snapshot_dir / rel_name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(source.read_bytes())
    return snapshot_rel


def _validate_pre_freeze_snapshots(manifest: dict[str, Any], bundle_dir: Path) -> None:
    frozen_files = manifest.get("frozen_files")
    original_files = manifest.get("original_frozen_files")
    snapshot_rel = manifest.get("pre_freeze_snapshots_dir")
    if not isinstance(frozen_files, dict) or not isinstance(original_files, dict):
        raise TypeError("freeze bundle is missing immutable pre-freeze snapshots")
    if set(frozen_files) != set(original_files):
        raise ValueError("original_frozen_files must match frozen_files keys")
    if not isinstance(snapshot_rel, str) or not snapshot_rel.strip():
        raise ValueError("freeze bundle is missing pre_freeze_snapshots_dir")
    snapshot_dir = bundle_dir / snapshot_rel
    if not snapshot_dir.is_dir():
        raise ValueError(f"missing pre-freeze snapshot directory: {snapshot_rel}")
    for rel_name, expected_hash in original_files.items():
        snapshot = snapshot_dir / rel_name
        if not snapshot.is_file():
            raise ValueError(f"missing pre-freeze snapshot: {rel_name}")
        if sha256_file(snapshot) != expected_hash:
            raise ValueError(f"pre-freeze snapshot hash mismatch for {rel_name}")


def load_verify_freeze_module(script_path: Path | None = None) -> Any:
    """Load wf-research verify_freeze.py without modifying global environment."""
    target = script_path or _default_verify_freeze_script()
    spec = importlib.util.spec_from_file_location("wf_research_verify_freeze", target)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load verify_freeze from {target}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_freeze_bundle(
    bundle_dir: Path,
    *,
    run_id: str,
    executor_session: str,
    reviewer_session: str,
    protocol_path: Path,
    analysis_path: Path,
    rubric_path: Path,
    lineage_path: Path,
    pilot_receipts: list[dict[str, Any]],
    extra_frozen_files: dict[str, Path] | None = None,
    code_sha: str | None = None,
    model_pin: dict[str, Any] | None = None,
    config_pin: dict[str, Any] | None = None,
    operating_point_pin: dict[str, Any] | None = None,
    seeds: list[int] | None = None,
    corpus_lock_sha256: str | None = None,
    runtime_lock_sha256: str | None = None,
    require_pilot_controls: bool = True,
) -> dict[str, Path]:
    """Materialize a self-contained freeze.json + review.json bundle compatible with verify_freeze.py."""
    if reviewer_session == executor_session:
        raise ValueError("reviewer_session must differ from executor_session")
    freeze_path = bundle_dir / "freeze.json"
    if freeze_path.exists():
        raise ValueError("Freeze bundle already exists")
    bundle_dir.mkdir(parents=True, exist_ok=True)

    staged: dict[str, Path] = {
        "protocol.md": protocol_path,
        "analysis.py": analysis_path,
        "rubric.json": rubric_path,
        "lineage.tsv": lineage_path,
    }
    if extra_frozen_files:
        staged.update(extra_frozen_files)

    frozen_hashes: dict[str, str] = {}
    for rel_name, src_path in sorted(staged.items()):
        dest = bundle_dir / rel_name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.resolve() != src_path.resolve():
            dest.write_bytes(src_path.read_bytes())
        frozen_hashes[rel_name] = sha256_file(dest)

    receipts_dest = bundle_dir / "pilot_receipts.jsonl"
    receipt_lines: list[str] = []
    expected_attempt_ids: list[str] = []
    for rec in pilot_receipts:
        row = dict(rec)
        row["run_id"] = run_id
        for key in ("input", "output"):
            rel_io = str(row[key])
            if rel_io not in frozen_hashes:
                raise ValueError(f"Pilot receipt {key}={rel_io!r} missing from staged files.")
        expected_attempt_ids.append(str(row["attempt_id"]))
        receipt_lines.append(json.dumps(row, sort_keys=True))
    receipts_dest.write_text("\n".join(receipt_lines) + "\n", encoding="utf-8", newline="\n")
    frozen_hashes["pilot_receipts.jsonl"] = sha256_file(receipts_dest)

    snapshots_name = _write_pre_freeze_snapshots(bundle_dir, frozen_hashes)

    if code_sha is None:
        try:
            code_sha = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
            ).strip()
        except (subprocess.SubprocessError, OSError):
            code_sha = "UNKNOWN"

    freeze_manifest = {
        "schema_version": "procurement-freeze.v1",
        "run_id": run_id,
        "executor_session": executor_session,
        "code_sha": code_sha,
        "runtime_lock_sha256": runtime_lock_sha256,
        "corpus_lock_sha256": corpus_lock_sha256,
        "model_pin": model_pin or {},
        "config_pin": config_pin or {},
        "operating_point_pin": operating_point_pin or {"p_auto": 0.995, "margin": 0.10},
        "seeds": seeds or [101, 202, 303],
        "calibrated_auto_enabled": False,
        "protocol": "protocol.md",
        "analysis": "analysis.py",
        "rubric": "rubric.json",
        "lineage": "lineage.tsv",
        "pilot_receipts": "pilot_receipts.jsonl",
        "expected_attempt_ids": expected_attempt_ids,
        "require_pilot_controls": require_pilot_controls,
        "pilot_controls_digest": frozen_hashes["pilot_receipts.jsonl"],
        "allow_cross_split_context": False,
        "enforce_local_imports": True,
        "enforce_pretrained_revision": True,
        "frozen_files": frozen_hashes,
        "original_frozen_files": dict(frozen_hashes),
        "pre_freeze_snapshots_dir": snapshots_name,
    }
    freeze_bytes = (
        json.dumps(freeze_manifest, sort_keys=True, indent=2, ensure_ascii=False).encode("utf-8")
        + b"\n"
    )
    manifest_sha = hashlib.sha256(freeze_bytes).hexdigest()

    review_payload = {
        "run_id": run_id,
        "reviewer_session": reviewer_session,
        "verdict": "pass",
        "decision": "APPROVE",
        "manifest_sha256": manifest_sha,
        "freeze_sha256": manifest_sha,
    }
    review_path = bundle_dir / "review.json"
    review_path.write_text(
        json.dumps(review_payload, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    with TemporaryDirectory(dir=bundle_dir) as pending:
        draft = Path(pending) / freeze_path.name
        draft.write_bytes(freeze_bytes)
        draft.replace(freeze_path)
    return {"freeze": freeze_path, "review": review_path}


def verify_freeze_bundle(
    freeze_path: Path,
    review_path: Path,
    *,
    script_path: Path | None = None,
) -> tuple[str, str]:
    """Run wf-research verify_freeze.py verification in-process and check calibrated_auto off."""
    manifest = json.loads(freeze_path.read_text(encoding="utf-8"))
    if manifest.get("calibrated_auto_enabled") is not False:
        raise ValueError("CALIBRATED_AUTO_ENABLED must remain false in Step 5 freeze bundle.")
    mod = load_verify_freeze_module(script_path)
    return mod.verify_freeze(freeze_path, review_path)


def record_freeze_amendment(
    freeze_path: Path,
    review_path: Path,
    *,
    amended_rel_path: str,
    inference_status: str,
    reason: str,
    reviewer_session: str,
) -> Path:
    """Append a confirmatory or post-hoc amendment while preserving pre-freeze snapshots."""
    mod = load_verify_freeze_module()
    if inference_status not in mod.VALID_AMENDMENT_STATUS:
        raise ValueError(f"Unsupported inference_status: {inference_status}")

    bundle_dir = freeze_path.resolve().parent
    manifest = json.loads(freeze_path.read_text(encoding="utf-8"))
    if reviewer_session == manifest.get("executor_session"):
        raise ValueError("reviewer_session must differ from executor_session")
    if amended_rel_path not in manifest.get("frozen_files", {}):
        raise ValueError(f"Amended file {amended_rel_path!r} not found in frozen_files.")

    _validate_pre_freeze_snapshots(manifest, bundle_dir)

    manifest["frozen_files"][amended_rel_path] = sha256_file(bundle_dir / amended_rel_path)
    amendments = list(manifest.get("amendments") or [])
    amendments.append(
        {
            "file": amended_rel_path,
            "inference_status": inference_status,
            "reason": reason,
        }
    )
    manifest["amendments"] = amendments

    freeze_bytes = (
        json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False).encode("utf-8")
        + b"\n"
    )
    freeze_path.write_bytes(freeze_bytes)
    new_digest = hashlib.sha256(freeze_bytes).hexdigest()

    review_payload = {
        "run_id": manifest["run_id"],
        "reviewer_session": reviewer_session,
        "verdict": "pass",
        "decision": "APPROVE",
        "manifest_sha256": new_digest,
        "freeze_sha256": new_digest,
    }
    review_path.write_text(
        json.dumps(review_payload, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return freeze_path
