"""Normalize public DAV/MC-OCR payloads into SILVER_SCHEMA Parquet batches."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unicodedata
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from pharmamatch_data.normalization import SILVER_SCHEMA, record_digest

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ID_SAFE_RE = re.compile(r"[^A-Za-z0-9_.-]+")


class _TableHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        t = tag.lower()
        if t == "table":
            self._table = []
        elif t == "tr" and self._table is not None:
            self._row = []
        elif t in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif t == "tr" and self._row is not None and self._table is not None:
            if any(self._row):
                self._table.append(self._row)
            self._row = None
        elif t == "table" and self._table is not None:
            if self._table:
                self.tables.append(self._table)
            self._table = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def _clean_text(val: object) -> str | None:
    if val is None:
        return None
    s = unicodedata.normalize("NFC", " ".join(str(val).split())).strip()
    if not s:
        return None
    return _EMAIL_RE.sub("[redacted]", s)


def _safe_id(val: object, fallback: str) -> str:
    cleaned = _ID_SAFE_RE.sub("_", str(val or "").strip()).strip("_")
    return cleaned[:120] if cleaned else fallback


def _parse_decimal_str(raw: object) -> Decimal | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float, Decimal)):
        try:
            d = Decimal(str(raw))
        except InvalidOperation:
            return None
        return d.quantize(Decimal("0.000001")) if d >= 0 else None
    text = re.sub(r"[^\d.,]", "", str(raw).strip())
    if not text:
        return None
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1 or (text.count(".") == 1 and len(text.split(".")[1]) == 3):
        text = text.replace(".", "")
    elif "," in text and len(text.split(",")[1]) == 3:
        text = text.replace(",", "")
    else:
        text = text.replace(",", ".")
    try:
        d = Decimal(text)
    except InvalidOperation:
        return None
    return d.quantize(Decimal("0.000001")) if d >= 0 else None


def _pick(rec: dict[str, Any], *keys: str) -> Any:
    lowered = {k.lower(): v for k, v in rec.items()}
    for k in keys:
        if k in rec and rec[k] not in (None, ""):
            return rec[k]
        lk = k.lower()
        if lk in lowered and lowered[lk] not in (None, ""):
            return lowered[lk]
    return None


def _extract_raw_records(payload: bytes, fmt: str) -> list[dict[str, Any]]:
    text = payload.decode("utf-8", errors="replace")
    if fmt == "json":
        obj = json.loads(text)
        if isinstance(obj, list):
            return [r for r in obj if isinstance(r, dict)]
        if isinstance(obj, dict):
            for key in ("data", "items", "results", "result", "records", "danhMucThuoc"):
                inner = obj.get(key)
                if isinstance(inner, list):
                    return [r for r in inner if isinstance(r, dict)]
            return [obj]
        return []
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(text, newline=""))
        return [dict(r) for r in reader if any(str(v or "").strip() for v in r.values())]
    if fmt == "html":
        parser = _TableHTMLParser()
        parser.feed(text)
        records: list[dict[str, Any]] = []
        for table in parser.tables:
            if len(table) < 2:
                continue
            headers = [h or f"col_{i}" for i, h in enumerate(table[0])]
            for row in table[1:]:
                padded = row + [""] * max(0, len(headers) - len(row))
                records.append(dict(zip(headers, padded[: len(headers)], strict=True)))
        return records
    return []


def _to_silver_row(
    *,
    receipt: dict[str, Any],
    idx: int,
    raw_rec: dict[str, Any],
    now: datetime,
) -> dict[str, Any]:
    source_id = str(receipt["source_id"])
    digest = str(receipt["content_sha256"])
    acq_id = str(receipt["acquisition_id"])

    kind = (
        "award"
        if source_id == "vn_dav_tender"
        else (
            "correction"
            if source_id == "vn_dav_changes"
            else ("mcocr_receipt" if source_id == "vn_mcocr" else "registration")
        )
    )
    reg_id = _safe_id(
        _pick(raw_rec, "registration_id", "soDangKy", "sdk", "reg_no", "img_id"),
        f"{source_id}_{digest[:8]}_{idx}",
    )
    decision_id = _safe_id(
        _pick(raw_rec, "decision_id", "soQuyetDinh", "quyetDinh", "tender_id", "img_id"),
        f"dec_{digest[:8]}_{idx}",
    )
    line_id = _safe_id(_pick(raw_rec, "line_id", "stt", "id", "row"), f"L{idx}")
    product_name = (
        _clean_text(
            _pick(
                raw_rec,
                "product_name",
                "tenThuoc",
                "drug_name",
                "tieuDe",
                "title",
                "anno_texts",
                "text",
            )
        )
        or f"{source_id} item {idx}"
    )
    mfr_name = (
        _clean_text(
            _pick(
                raw_rec, "manufacturer_name", "congTySx", "nhaSanXuat", "congTyTrungThau", "seller"
            )
        )
        or _clean_text(receipt.get("source_url"))
        or "PUBLIC_UNKNOWN"
    )
    mfr_id = _safe_id(_pick(raw_rec, "manufacturer_id", "maCongTy"), "PUB_MFR")
    unit_price = _parse_decimal_str(
        _pick(raw_rec, "unit_price", "donGia", "giaTrungThau", "giaKeKhai", "total_cost")
    )
    quantity = _parse_decimal_str(_pick(raw_rec, "quantity", "soLuong"))

    row: dict[str, Any] = {name: None for name in SILVER_SCHEMA.names}
    row.update(
        {
            "kind": kind,
            "business_key": f"{kind}:{source_id}:{decision_id}:{line_id}",
            "status": str(_clean_text(_pick(raw_rec, "status", "trangThai")) or "PUBLIC_OBSERVED"),
            "decision_id": decision_id,
            "line_id": line_id,
            "registration_id": reg_id,
            "product_name": product_name,
            "manufacturer_id": mfr_id,
            "manufacturer_name": mfr_name,
            "identity_status": "NEEDS_REVIEW",
            "source_id": source_id,
            "acquisition_id": acq_id,
            "content_sha256": digest,
            "source_record_key": f"row:{idx}",
            "evidence_refs": f"sha256:{digest}#row={idx}",
            "schema_version": "public-real-v1",
            "parser_version": str(receipt.get("adapter_version") or "public-http-v1"),
            "data_classification": str(receipt.get("data_classification") or "PUBLIC_CATALOG"),
            "raw_json": json.dumps(
                raw_rec, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ),
            "ingredient": _clean_text(_pick(raw_rec, "ingredient", "hoatChat")),
            "strength": _clean_text(_pick(raw_rec, "strength", "nongDo", "hamLuong")),
            "form": _clean_text(_pick(raw_rec, "form", "dangBaoChe")),
            "pack_text": _clean_text(_pick(raw_rec, "pack_text", "quyCachDongGoi", "quyCach")),
            "country": _clean_text(_pick(raw_rec, "country", "nuocSx")),
            "registrant": _clean_text(_pick(raw_rec, "registrant", "congTyDk")),
            "unit": _clean_text(_pick(raw_rec, "unit", "donViTinh", "dvt")),
            "currency": "VND" if unit_price is not None else None,
            "buyer_id": _clean_text(_pick(raw_rec, "buyer_id", "benhVien", "donViMua")),
            "supplier_id": _clean_text(_pick(raw_rec, "supplier_id", "congTyTrungThau")),
            "revision": 1,
            "observed_at": now,
            "quantity": quantity,
            "unit_price": unit_price,
        }
    )
    row["record_hash"] = record_digest(row)
    return row


def normalize_real_receipts(
    receipts: list[dict[str, Any]],
    *,
    store_dir: Path,
    silver_out_path: Path | None = None,
) -> dict[str, Any]:
    """Normalize real raw artifacts into SILVER_SCHEMA rows and write Silver Parquet."""
    now = datetime.now(UTC)
    rows: list[dict[str, Any]] = []
    for receipt in receipts:
        fmt = str(receipt.get("format") or "").lower()
        if fmt not in ("json", "csv", "html"):
            continue
        raw_path = (store_dir / str(receipt["raw_rel_path"])).resolve()
        payload = raw_path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != receipt["content_sha256"]:
            raise ValueError("raw artifact SHA-256 verification failed")
        extracted = _extract_raw_records(payload, fmt)
        for idx, raw_rec in enumerate(extracted, start=1):
            rows.append(_to_silver_row(receipt=receipt, idx=idx, raw_rec=raw_rec, now=now))

    parquet_path: Path | None = None
    if rows and silver_out_path is not None:
        silver_out_path.parent.mkdir(parents=True, exist_ok=True)
        table = pa.Table.from_pylist(rows, schema=SILVER_SCHEMA)
        pq.write_table(table, silver_out_path)
        parquet_path = silver_out_path

    return {
        "row_count": len(rows),
        "silver_parquet": str(parquet_path) if parquet_path else None,
        "rows_preview": [
            {
                "source_id": r["source_id"],
                "product_name": r["product_name"],
                "identity_status": r["identity_status"],
            }
            for r in rows[:5]
        ],
    }
