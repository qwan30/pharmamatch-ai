"""Type contract for synthetic CSV v1. Header drift invalidates the whole input."""

import csv
import io
import json
import re
import unicodedata
from datetime import UTC, date, datetime
from decimal import Decimal

HEAD = (
    "registration_id,revision,status,decision_id,decision_date,effective_date,observed_at,"
    "line_id,product_name,"
)
BASE = HEAD + "ingredient,strength,form,route,release_type,manufacturer_id,manufacturer_name,"
COLUMNS = {
    "registration": BASE + "country,registrant,pack_text,pack_size,unit,sku_id",
    "award": BASE + "buyer_id,supplier_id,region,pack_text,pack_size,unit,quantity,"
    "unit_price,reported_value,currency,tax_basis",
    "rfq": BASE + "buyer_id,region,pack_text,pack_size,unit,quantity",
    "correction": HEAD + "manufacturer_id,manufacturer_name",
}
ALLOWED_STATUS = {
    "registration": {"GRANTED"},
    "correction": {"WITHDRAWN", "CORRECTED", "RENEWED"},
    "award": {"AWARDED", "CANCELLED"},
    "rfq": {"REQUESTED"},
}


def iter_rows(text: str, kind: str):
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        columns = COLUMNS[kind].split(",")
        if next(reader, None) != columns:
            raise ValueError("schema mismatch")
        for number, cells in enumerate(reader, 2):
            if len(cells) != len(columns):
                raise ValueError("schema column count mismatch")
            yield number, dict(zip(columns, cells, strict=True))
    except csv.Error:
        raise ValueError("malformed CSV") from None


def parse_decimal(text: str) -> Decimal | None:
    if not text:
        return None
    if not re.fullmatch(r"(0|[1-9][0-9]{0,31})(\.[0-9]{1,6})?", text):
        raise ValueError("invalid_decimal")
    return Decimal(text)


def _positive(text: str) -> int:
    if not re.fullmatch("[1-9][0-9]{0,9}", text) or int(text) > 1_000_000_000:
        raise ValueError("invalid_integer")
    return int(text)


def _date(text: str) -> date | None:
    if not text:
        return None
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise ValueError("invalid_date") from None
    if day.isoformat() != text:
        raise ValueError("invalid_date")
    return day


def parse_record(kind: str, raw: dict[str, str]) -> dict:
    for key in ("registration_id", "decision_id", "line_id", "manufacturer_id"):
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", raw[key]):
            raise ValueError("invalid_identifier")
    if raw["status"] not in ALLOWED_STATUS[kind]:
        raise ValueError("unknown_status")
    if kind in ("award", "rfq") and not re.fullmatch(r"[A-Za-z0-9_.-]+", raw["buyer_id"]):
        raise ValueError("missing_buyer")
    row = {name: unicodedata.normalize("NFC", value.strip()) or None for name, value in raw.items()}
    for key in ("product_name", "manufacturer_name"):
        if not row[key]:
            raise ValueError("missing_name")
    try:
        timestamp = datetime.fromisoformat(raw["observed_at"])
    except ValueError:
        raise ValueError("invalid_observation_time") from None
    if not timestamp.tzinfo:
        raise ValueError("missing_timezone")
    row.update(
        kind=kind,
        business_key=":".join(
            (kind, raw.get("buyer_id", "REGISTRY"), raw["decision_id"], raw["line_id"])
        ),
        revision=_positive(raw["revision"]),
        decision_date=_date(raw["decision_date"]),
        effective_date=_date(raw["effective_date"]),
        observed_at=timestamp.astimezone(UTC),
        pack_size=_positive(raw["pack_size"]) if raw.get("pack_size") else None,
        raw_json=json.dumps(raw, sort_keys=True, ensure_ascii=False, separators=(",", ":")),
    )
    if row.get("unit") not in (None, "BOX"):
        raise ValueError("unapproved_unit")
    if kind in ("award", "rfq"):
        row["quantity"] = parse_decimal(raw["quantity"])
        if row["quantity"] is not None and row["quantity"] <= 0:
            raise ValueError("invalid_quantity")
    if kind == "award":
        if row["currency"] not in ("VND", "USD") or row["tax_basis"] not in (
            "NET",
            "GROSS",
            "UNKNOWN",
        ):
            raise ValueError("unsupported_price_basis")
        row["unit_price"] = parse_decimal(raw["unit_price"])
        row["reported_value"] = parse_decimal(raw["reported_value"])
        if row["unit_price"] == 0:
            raise ValueError("invalid_price")
    return row
