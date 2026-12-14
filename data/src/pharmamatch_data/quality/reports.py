"""Emit scoped fixture evidence. No external-source gate is certified by these results."""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from pharmamatch_data.acquisition import Receipt
from pharmamatch_data.normalization import SilverBatch
from pharmamatch_data.normalization.csv_rows import iter_rows
from pharmamatch_data.quality import describe, digest
from pharmamatch_data.sources import ACTION_NAMES, ROOT, authorize, load_registry


def _write(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def write_source_reports(out: Path, receipts: list[Receipt], batch: SilverBatch) -> None:
    sources = load_registry()
    ids = {r.acquisition_id: r for r in receipts}
    if not ids or len(ids) != len(receipts):
        raise ValueError("distinct receipts required")
    expected = set()
    for receipt in receipts:
        source = sources[receipt.source_id]
        authorize(source, "local_process")
        kind = source.source_id.removeprefix("synthetic_")
        raw = (ROOT / "data/tests/fixtures" / f"{kind}.csv").read_bytes()
        if (
            receipt.content_sha256 != source.fixture_sha256
            or source.registry_version != receipt.registry_version
            or hashlib.sha256(raw).hexdigest() != receipt.content_sha256
        ):
            raise ValueError("stale report source")
        for number, _ in iter_rows(raw.decode("utf-8-sig"), kind):
            expected.add((receipt.acquisition_id, f"csv:{number}"))
    occurred = batch.rows + batch.duplicates + batch.rejected
    by_source = Counter(row["source_id"] for row in occurred)
    locators = {(r["acquisition_id"], r["source_record_key"]) for r in occurred}
    if (
        locators != expected
        or len(occurred) != len(locators)
        or describe(batch.rows, batch.rejected, batch.duplicates, by_source) != batch.profile
    ):
        raise ValueError("report accounting inconsistent with observed inputs")
    for row in occurred:
        receipt = ids[row["acquisition_id"]]
        if (
            row["source_id"] != receipt.source_id
            or row["content_sha256"] != receipt.content_sha256
            or row["evidence_refs"]
            != f"sha256:{receipt.content_sha256}#row={row['source_record_key'][4:]}"
        ):
            raise ValueError("row evidence mismatch")
    inventory = []
    rights = {}
    for name, source in sorted(sources.items()):
        inventory.append(
            {
                "source_id": name,
                "registry_version": source.registry_version,
                "status": source.status,
                "classification": source.sensitivity,
                "input_rows": by_source[name],
            }
        )
        rights[name] = {}
        for action in ACTION_NAMES:
            try:
                authorize(source, action)
            except PermissionError:
                rights[name][action] = "denied"
            else:
                rights[name][action] = "allowed"
    snapshot = batch.profile["logical_sha256"]
    timestamp = datetime.now(UTC).isoformat()
    run = digest(sorted(ids))
    checks = []
    authorized = sum(rights[r.source_id]["local_process"] == "allowed" for r in receipts)
    keys = {(r["business_key"], r["revision"]) for r in batch.rows}
    linked = sum(bool(row["evidence_refs"]) for row in batch.rows)
    for rule, count, total, owner in (
        ("DQ-01", authorized, len(receipts), "DP01"),
        ("DQ-04", len(occurred), len(expected), "DP03"),
        ("DQ-05", len(keys), len(batch.rows), "DP03"),
        ("DQ-07", linked, len(batch.rows), "DP03"),
    ):
        if not total or count != total:
            raise ValueError(f"{rule} source quality check failed")
        checks.append(
            {
                "rule_id": rule,
                "owner": owner,
                "scope": "synthetic_csv",
                "run_id": run,
                "snapshot": snapshot,
                "timestamp": timestamp,
                "numerator": count,
                "denominator": total,
                "threshold": 1,
                "severity": "hard",
                "result": "pass",
                "sample_ref": "dp01/acquisition-receipts.jsonl",
            }
        )
    dp01, dp03 = out / "dp01", out / "dp03"
    dp01.mkdir(parents=True, exist_ok=True)
    dp03.mkdir(parents=True, exist_ok=True)
    _write(dp01 / "source-inventory.json", inventory)
    _write(dp01 / "rights-review.json", rights)
    _write(dp01 / "source-profile.json", batch.profile)
    _write(dp03 / "profile.json", batch.profile)
    _write(dp03 / "quality-results.json", checks)
    _write(
        dp01 / "receipt-replay.json",
        {
            "receipts": len(ids),
            "unique_objects": len({r.raw_object_uri for r in receipts}),
            "duplicate_occurrences": len(batch.duplicates),
            "logical_sha256": snapshot,
        },
    )
    (dp01 / "acquisition-receipts.jsonl").write_text(
        "".join(r.model_dump_json() + "\n" for r in receipts),
        encoding="utf-8",
        newline="\n",
    )
    (dp01 / "real-source-proof.md").write_text(
        "# DAT-02\n\nblocked_permission. Synthetic CSV fixtures only. "
        "No real registration or procurement files acquired. "
        "A permitted registry and independent procurement source are required.\n",
        encoding="utf-8",
    )
