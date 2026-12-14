"""Synthetic evidence-linked observations. No operational SKU or offer writes."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pyarrow as pa

from pharmamatch_data.acquisition import Receipt, read_verified
from pharmamatch_data.normalization.csv_rows import iter_rows, parse_record
from pharmamatch_data.quality import describe, digest

_REQUIRED = [
    "kind",
    "business_key",
    "status",
    "decision_id",
    "line_id",
    "registration_id",
    "product_name",
    "manufacturer_id",
    "manufacturer_name",
    "identity_status",
    "source_id",
    "acquisition_id",
    "content_sha256",
    "source_record_key",
    "record_hash",
    "evidence_refs",
    "schema_version",
    "parser_version",
    "data_classification",
    "raw_json",
]
_OPTIONAL = [
    "buyer_id",
    "supplier_id",
    "region",
    "sku_id",
    "unit",
    "currency",
    "tax_basis",
    "form",
    "route",
    "release_type",
    "ingredient",
    "strength",
    "pack_text",
    "country",
    "registrant",
]
SILVER_SCHEMA = pa.schema(
    [
        *(pa.field(key, pa.string(), nullable=False) for key in _REQUIRED),
        *(pa.field(key, pa.string()) for key in _OPTIONAL),
        pa.field("revision", pa.int32(), nullable=False),
        pa.field("pack_size", pa.int32()),
        pa.field("observed_at", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("decision_date", pa.date32()),
        pa.field("effective_date", pa.date32()),
        *(
            pa.field(key, pa.decimal128(38, 6))
            for key in ("quantity", "unit_price", "reported_value")
        ),
    ]
)
_COMMERCIAL = (
    "product_name",
    "ingredient",
    "strength",
    "form",
    "route",
    "release_type",
    "manufacturer_id",
    "manufacturer_name",
    "pack_text",
    "pack_size",
    "unit",
)


@dataclass(frozen=True)
class SilverBatch:
    rows: list[dict]
    rejected: list[dict]
    duplicates: list[dict]
    profile: dict


def _fixture_identity(row, registrations, events):
    """Join only the fixed synthetic catalog for analytics, never a WP05 decision."""
    if row["kind"] == "correction" or row["effective_date"] is None:
        return None, "NEEDS_REVIEW"
    candidates = [
        ref
        for ref in registrations[row["registration_id"]]
        if ref["observed_at"] <= row["observed_at"]
        and ref["effective_date"]
        and ref["effective_date"] <= row["effective_date"]
    ]
    if len(candidates) != 1 or any(
        event["observed_at"] <= row["observed_at"] for event in events[row["registration_id"]]
    ):
        return None, "NEEDS_REVIEW"
    reference = candidates[0]
    if any(not reference.get(k) or not row.get(k) for k in _COMMERCIAL):
        return None, "NEEDS_REVIEW"
    if any(row[k] != reference[k] for k in _COMMERCIAL):
        return None, "REJECTED_CONFLICT"
    if not reference["sku_id"]:
        return None, "NEEDS_REVIEW"
    return reference["sku_id"], "VERIFIED"


def record_digest(row: dict) -> str:
    transient = {
        "acquisition_id",
        "content_sha256",
        "evidence_refs",
        "source_record_key",
        "record_hash",
        "raw_json",
    }
    fields = {}
    for name in SILVER_SCHEMA.names:
        if name in transient:
            continue
        value = row[name]
        if isinstance(value, Decimal):
            value = format(value, ".6f")
        elif isinstance(value, datetime):
            value = value.astimezone(UTC)
        fields[name] = value
    return digest(fields)


def normalize(receipts: Iterable[Receipt], store: Path) -> SilverBatch:
    indexed = {}
    rejected, duplicates = [], []
    counts = Counter()
    ordered = sorted(receipts, key=lambda r: (r.source_id, r.content_sha256, r.acquisition_id))
    if not ordered:
        raise ValueError("no source receipts")
    for receipt in ordered:
        text = read_verified(receipt, store)
        kind = receipt.source_id.removeprefix("synthetic_")
        for number, raw in iter_rows(text, kind):
            counts[receipt.source_id] += 1
            evidence = {
                "source_id": receipt.source_id,
                "acquisition_id": receipt.acquisition_id,
                "content_sha256": receipt.content_sha256,
                "source_record_key": f"csv:{number}",
                "evidence_refs": f"sha256:{receipt.content_sha256}#row={number}",
                "schema_version": receipt.schema_version,
                "parser_version": "fixture-csv-v1",
                "data_classification": receipt.data_classification,
            }
            try:
                row = parse_record(kind, raw)
            except ValueError as exc:
                rejected.append({**evidence, "error_code": str(exc)})
                continue
            key = row["business_key"], row["revision"]
            if key in indexed:
                if indexed[key]["raw_json"] != row["raw_json"]:
                    raise ValueError("conflicting observations for identical revision")
                duplicates.append({**evidence, "duplicate_of": indexed[key]["evidence_refs"]})
                continue
            indexed[key] = {**row, **evidence}
    registrations, events = defaultdict(list), defaultdict(list)
    for row in indexed.values():
        if row["kind"] == "registration":
            registrations[row["registration_id"]].append(row)
        if row["kind"] == "correction":
            events[row["registration_id"]].append(row)
    rows = []
    for key in sorted(indexed):
        row = indexed[key]
        sku_id, status = _fixture_identity(row, registrations, events)
        normalized = {name: row.get(name) for name in SILVER_SCHEMA.names}
        normalized.update(sku_id=sku_id, identity_status=status)
        normalized["record_hash"] = record_digest(normalized)
        rows.append(normalized)
    return SilverBatch(rows, rejected, duplicates, describe(rows, rejected, duplicates, counts))
