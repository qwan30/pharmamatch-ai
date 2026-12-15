"""Nine-axis split integrity and wf-research lineage export/verification."""

from __future__ import annotations

import csv
import importlib.util
import os
import sys
from pathlib import Path

from datasets.generator.groups import SPLITS, components

RESEARCH_SPLIT_MAP = {
    "train": "train_dev",
    "calibration": "calibration_val",
    "validation": "calibration_val",
    "test": "sealed_heldout",
}
WF_SPLITS = frozenset({"train_dev", "calibration_val", "sealed_heldout"})
WF_USAGE_ROLES = frozenset({"unit", "shared_context"})


def load_jsonl(path: Path) -> list[dict]:
    import json

    rows: list[dict] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def assert_no_native_overlap(membership_rows: list[dict]) -> dict[str, str]:
    """Enforce zero missing axes and zero cross-split overlap across all 4 native splits."""
    if not membership_rows:
        raise ValueError("membership_rows must not be empty")
    split_set = {row.get("split") for row in membership_rows}
    missing = set(SPLITS) - split_set
    if missing:
        raise ValueError(f"Missing required native splits: {sorted(missing)}")
    return components(membership_rows)


def export_lineage_tsv(
    membership_rows: list[dict],
    out_path: Path,
) -> Path:
    """Verify native 4-split disjointness first, then write wf-research lineage.tsv."""
    comp_map = assert_no_native_overlap(membership_rows)
    seen_groups: dict[tuple[str, str, str], None] = {}
    lines = ["split\tblock_id\tsource_group_id\tusage_role"]
    for row in membership_rows:
        native_split = row["split"]
        if native_split not in RESEARCH_SPLIT_MAP:
            raise ValueError(f"Unsupported native split: {native_split}")
        mapped_split = RESEARCH_SPLIT_MAP[native_split]
        block_id = comp_map[row["row_id"]]
        group_id = row["derivation_root_id"]
        key = (mapped_split, block_id, group_id)
        if key not in seen_groups:
            seen_groups[key] = None
            lines.append(f"{mapped_split}\t{block_id}\t{group_id}\tunit")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def resolve_verify_freeze_path() -> Path | None:
    """Resolve wf-research verify_freeze.py from env or user plugin directory if installed."""
    env_override = os.environ.get("WF_RESEARCH_VERIFY_FREEZE")
    if env_override:
        p = Path(env_override)
        if not p.is_file():
            raise FileNotFoundError(f"WF_RESEARCH_VERIFY_FREEZE not found: {p}")
        return p
    home = Path.home()
    candidates = (
        home / ".codex/plugins/marketplaces/ecc/skills/wf-research/verify_freeze.py",
        home / ".gemini/plugins/marketplaces/ecc/skills/wf-research/verify_freeze.py",
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def _verify_lineage_structural(path: Path) -> None:
    unit_memberships: dict[str, tuple[str, str]] = {}
    block_splits: dict[str, str] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t", strict=True)
        if reader.fieldnames != ["split", "block_id", "source_group_id", "usage_role"]:
            raise ValueError("lineage TSV must have header split, block_id, source_group_id, usage_role")
        for row in reader:
            if None in row:
                raise ValueError(f"invalid lineage row {reader.line_num}")
            split = (row.get("split") or "").strip()
            block = (row.get("block_id") or "").strip()
            origin = (row.get("source_group_id") or "").strip()
            role = (row.get("usage_role") or "").strip()
            if not split or not block or not origin or split not in WF_SPLITS or role not in WF_USAGE_ROLES:
                raise ValueError(f"invalid lineage row {reader.line_num}")
            if block_splits.setdefault(block, split) != split:
                raise ValueError(f"block {block} crosses splits")
            if role == "unit":
                prev = unit_memberships.setdefault(origin, (split, block))
                if prev != (split, block):
                    raise ValueError(f"source group {origin} reused in {prev} and {(split, block)}")


def _load_verify_freeze(verify_freeze_path: Path):
    spec = importlib.util.spec_from_file_location("wf_verify_freeze", verify_freeze_path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(f"Cannot load verify_freeze module from {verify_freeze_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wf_verify_freeze"] = mod
    spec.loader.exec_module(mod)
    return mod


def verify_lineage_with_freeze(
    lineage_path: Path,
    verify_freeze_path: Path | None = None,
) -> None:
    """Validate exported lineage.tsv against wf-research verify_freeze when present or structural mirror."""
    target = verify_freeze_path if verify_freeze_path is not None else resolve_verify_freeze_path()
    if verify_freeze_path is not None and not verify_freeze_path.is_file():
        raise FileNotFoundError(f"verify_freeze.py not found: {verify_freeze_path}")
    if target is not None:
        mod = _load_verify_freeze(target)
        mod.verify_lineage(lineage_path, allow_cross_split_context=False)
        return
    _verify_lineage_structural(lineage_path)
