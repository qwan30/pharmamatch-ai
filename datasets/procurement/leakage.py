"""Anti-leakage checks across public inputs, inspected dev IDs, future quotes, and splits."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from datasets.generator.groups import AXES, SPLITS

from .schema import VN_TZ

FORBIDDEN_INPUT_KEYS = frozenset(
    {
        "stratum",
        "scenario_tag",
        "gold_status",
        "oracle",
        "clarify_missing",
        "forbidden_reason",
        *(a for a in AXES if a != "supplier_id"),
    }
)


def _walk_forbidden_keys(obj: object, prefix: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            if k in FORBIDDEN_INPUT_KEYS:
                hits.append(path)
            hits.extend(_walk_forbidden_keys(v, path))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            hits.extend(_walk_forbidden_keys(item, f"{prefix}[{i}]"))
    return hits


def check_corpus_leakage(corpus_dir: Path) -> list[str]:
    """Return list of leakage findings (empty list means zero detected leakage)."""
    findings: list[str] = []
    inputs = [json.loads(line) for line in (corpus_dir / "inputs.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    labels = [json.loads(line) for line in (corpus_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    dev_inspected = set(json.loads((corpus_dir / "dev_inspected_ids.json").read_text(encoding="utf-8")))

    label_by_id = {row["case_id"]: row for row in labels}
    for row in inputs:
        cid = row["case_id"]
        bad_keys = _walk_forbidden_keys(row)
        if "supplier_id" in row:
            bad_keys.append("supplier_id")
        if bad_keys:
            findings.append(f"{cid}: forbidden key(s) leaked into public input: {bad_keys}")
        if row["split"] == "test" and cid in dev_inspected:
            findings.append(f"{cid}: dev_inspected ID present in test split")
        if row["split"] not in SPLITS or cid not in label_by_id:
            findings.append(f"{cid}: missing matching label or unexpected split {row['split']}")

        as_of_utc = datetime.fromisoformat(row["as_of_utc"])
        as_of_vn = as_of_utc.astimezone(VN_TZ).date()
        lbl = label_by_id.get(cid, {})
        oracle = lbl.get("oracle", {})
        alloc_rev_ids = {a["offer_revision_id"] for a in oracle.get("allocations", [])}
        doc_by_id = {d["document_id"]: d for d in row["quote_documents"]}
        for offer in row["offers"]:
            if offer["offer_revision_id"] not in alloc_rev_ids:
                continue
            src = offer.get("source_document_id")
            if src and src in doc_by_id:
                doc = doc_by_id[src]
                if datetime.fromisoformat(doc["recorded_at"]) > as_of_utc:
                    findings.append(f"{cid}: oracle used future recorded_at doc {src}")
                if doc.get("issue_date") and datetime.fromisoformat(doc["issue_date"]).date() > as_of_vn:
                    findings.append(f"{cid}: oracle used future issue_date doc {src}")

    return findings
