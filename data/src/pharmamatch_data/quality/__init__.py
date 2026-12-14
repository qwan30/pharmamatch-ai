"""Logical row fingerprints deliberately exclude transient receipt IDs."""

import hashlib
import json
from collections import Counter


def digest(fields: dict | list) -> str:
    body = json.dumps(
        fields, sort_keys=True, default=str, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def describe(
    rows: list[dict], rejected: list[dict], duplicates: list[dict], counts: Counter
) -> dict:
    if sum(counts.values()) != len(rows) + len(rejected) + len(duplicates):
        raise ValueError("row accounting mismatch")
    ids = {(row["business_key"], row["revision"]) for row in rows}
    if len(ids) != len(rows):
        raise ValueError("revision key is not unique")
    if not all(row["evidence_refs"] for row in rows):
        raise ValueError("missing source evidence")
    columns = {}
    for column in sorted({key for row in rows for key in row} - {"acquisition_id", "raw_json"}):
        values = [row[column] for row in rows if row.get(column) is not None]
        columns[column] = {
            "nulls": len(rows) - len(values),
            "unknown": values.count("UNKNOWN"),
            "distinct": len(set(values)),
        }
        if column in {"quantity", "unit_price", "decision_date", "observed_at"} and values:
            columns[column].update(min=str(min(values)), max=str(max(values)))
    return {
        "input_rows": sum(counts.values()),
        "input_by_source": dict(counts),
        "accepted": len(rows),
        "rejected": len(rejected),
        "duplicates": len(duplicates),
        "distinct_business_keys": len({key for key, _ in ids}),
        "identity": dict(Counter(row["identity_status"] for row in rows)),
        "status": dict(Counter(row["status"] for row in rows)),
        "units": dict(Counter(row["unit"] or "unknown" for row in rows)),
        "reason_counts": dict(Counter(row["error_code"] for row in rejected)),
        "freshness": "manual",
        "logical_sha256": digest(sorted(row["record_hash"] for row in rows)),
        "columns": columns,
    }
