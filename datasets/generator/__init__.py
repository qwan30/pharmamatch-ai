"""Development-only, reproducible synthetic corpus. No operational database access."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .checks import validate_documents, validate_tables
from .groups import SPLITS
from .records import SEED, corpus, encode

PROFILE = "synthetic_regression_v1"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _manifest(
    tables: dict, counts: dict, small: bool, renderer: dict, files: dict
) -> dict:
    split_summary = {}
    for split in SPLITS:
        rows = tables[f"{split}/labels"]
        split_summary[split] = {
            "matching": len(rows),
            "case_counts": {
                key: sum(r["case_type"] == key for r in rows)
                for key in ("exact", "noisy", "no_match", "hard_negative", "ambiguous")
            },
        }
    counts = {
        **counts,
        "documents": len(tables.get("documents", [])),
        "ocr_pages": len(tables.get("ocr", [])),
    }
    return {
        "schema_version": 1,
        "corpus": PROFILE,
        "profile": "smoke" if small else "development",
        "classification": "SYNTHETIC",
        "release_eligible": False,
        "holdout_status": "development_only",
        "human_reviewed": False,
        "annotation_provenance": "seeded_latent_records",
        "source_rights": "synthetic_local_only",
        "group_policy": "connected_components_v1",
        "seed": SEED,
        "as_of": "2026-08-15",
        "counts": counts,
        "splits": split_summary,
        "renderer": renderer,
        "files": files,
        "split_membership_sha256": files["membership.jsonl"],
        "dataset_sha256": digest(encode(files)),
    }


def _build(root: Path, small: bool, check: bool) -> dict:
    tables, counts = corpus(small)
    validate_tables(tables, counts, small)
    files = {}
    renderer = {}
    if not small:
        from .documents import documents

        docs, ocr, renderer = documents(root, tables, check)
        validate_documents(docs, ocr, tables["membership"])
        tables["documents"] = docs
        tables["ocr"] = ocr
        files.update({d["file"]: d["sha256"] for d in docs})
    for name, records in tables.items():
        rel = f"{name}.jsonl"
        contents = b"".join(encode(r) for r in records)
        files[rel] = digest(contents)
        target = root / rel
        if check:
            if not target.is_file() or target.read_bytes() != contents:
                raise ValueError(f"invalid synthetic data: {rel}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents)
    return _manifest(tables, counts, small, renderer, files)


def verify(path: Path) -> dict:
    """Recompute from latent inputs, never trust manifest-supplied paths or counts."""
    root = Path(path)
    if (
        root.is_symlink()
        or root.is_junction()
        or not (root / "manifest.json").is_file()
    ):
        raise ValueError("missing development manifest")
    for file in root.rglob("*"):
        if file.is_symlink() or file.is_junction():
            raise ValueError("links not allowed in dataset")
    raw = (root / "manifest.json").read_bytes()
    metadata = json.loads(raw)
    if not isinstance(metadata, dict) or metadata.get("profile") not in (
        "development",
        "smoke",
    ):
        raise ValueError("unsupported development profile")
    expected = _build(root, metadata["profile"] == "smoke", True)
    actual = {
        file.relative_to(root).as_posix() for file in root.rglob("*") if file.is_file()
    }
    if actual != set(expected["files"]) | {"manifest.json"} or raw != encode(expected):
        raise ValueError("development manifest or inventory differs from generator")
    return expected


def generate(path: Path, small: bool = False) -> dict:
    """Publish only a complete local directory. A replay checks existing bytes in place."""
    root = Path(path)
    if root.exists():
        result = verify(root)
        if (result["profile"] == "smoke") != small:
            raise ValueError("existing profile differs, use a new directory")
        return result
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        candidate = Path(tmp) / "corpus"
        candidate.mkdir()
        metadata = _build(candidate, small, False)
        (candidate / "manifest.json").write_bytes(encode(metadata))
        candidate.rename(root)
    return metadata
