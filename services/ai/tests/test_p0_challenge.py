"""Synthetic regression cases. Labels never enter the extraction or matching call."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from openpyxl import Workbook  # type: ignore[import-untyped]
from test_document_pipeline import pdf_with_pages
from test_matching_and_index import sample_rows, sample_snapshot

from pharmamatch.extraction.pipeline import run_extraction_pipeline
from pharmamatch.matching.engine import match_document_rows

HEADER = "Name|Qty|Price|Total"
NAME = "Example synthetic"
TABLES = {
    "plain": ("2|12300|24600", "12300", 2, ""),
    "prefix": ("2|VND 12.300|24600", "12300", 2, ""),
    "suffix": ("2|12 300 VND|24600", "12300", 2, ""),
    "mismatch": ("2|12300|25000", "12300", 2, "LINE_TOTAL_MISMATCH"),
    "fraction": ("1.5|12300|", "12300", None, "INVALID_QUANTITY"),
    "spacing": ("2|1 23 00|", None, 2, "AMBIGUOUS_LOCALE"),
}
IDENTITIES: dict[str, tuple[dict[str, Any], str]] = {
    "verified": ({}, ""),
    "no_identifier": ({"supplierSku": None}, "G01"),
    "brand": ({"brand": "Another brand"}, "G02"),
    "components": ({"ingredientsRaw": ["ING-X", "ING-B"]}, "G03"),
    "strength": ({"strengthRaw": ["650 mg", "65 mg"]}, "G04"),
    "form": ({"rawName": "Pana Example Extra 500mg + 65mg capsule Box 100"}, "G05"),
    "route": ({"route": "IV"}, "G06"),
    "release": ({"releaseType": "EXTENDED"}, "G07"),
    "manufacturer": (
        {"rawName": "Pana Example Extra 500mg + 65mg tablet Box 100 SYN-MFR-02"},
        "G08",
    ),
    "pack": ({"packRaw": "BOX 100 CAPSULE"}, "G09"),
    "archived": ({}, "G10"),
    "evidence": ({"evidenceIds": []}, "G11"),
    "issue": ({"issues": ["LINE_TOTAL_MISMATCH"]}, "G11"),
    "locale": ({"issues": ["AMBIGUOUS_LOCALE"]}, "G11"),
    "quantity": ({"issues": ["INVALID_QUANTITY"]}, "G11"),
}


def table_bytes(fmt: str, body: str) -> bytes:
    lines = [HEADER, NAME + "|" + body]
    if fmt == "pdf":
        return pdf_with_pages(["Supplier: Synthetic Corp\n" + "\n".join(lines)])
    if fmt == "csv":
        return "\n".join(lines).replace("|", ",").encode()
    book = Workbook()
    assert book.active is not None
    for line in lines:
        book.active.append(line.split("|"))
    buf = io.BytesIO()
    fixed = datetime(2025, 1, 1)
    book.properties.created = fixed
    book.save(buf)
    out = io.BytesIO()
    with ZipFile(buf) as src, ZipFile(out, "w") as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == "docProps/core.xml":
                data = re.sub(
                    rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", b"2025-01-01T00:00:00Z", data
                )
            item.date_time = fixed.timetuple()[:6]
            dst.writestr(item, data)
    return out.getvalue()


def extract(
    fmt: str, data: bytes, price: str | None, qty: int | None, code: str
) -> dict[str, Any]:
    result = run_extraction_pipeline(
        data=data,
        document_id="d",
        run_id="r",
        tenant_id="t",
        job_id=None,
        filename="quote." + fmt,
        declared_mime={
            "pdf": "application/pdf",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "csv": "text/csv",
        }[fmt],
        request_id="p0",
        traceparent="",
    )
    row = result.rows[0] if len(result.rows) == 1 else None
    status = "NEEDS_REVIEW" if code else "QUEUED_FOR_MATCH"
    evidence = bool(
        row
        and any(
            a.evidence_id in row.evidence_ids
            and NAME in (a.raw_text or "")
            and a.artifact_sha256 == hashlib.sha256(data).hexdigest()
            for a in result.evidence_anchors
        )
    )
    price_ok = bool(row and row.unit_price_vnd == price)
    qty_ok = bool(row and row.qty_packs == qty)
    total_ok = bool(
        row
        and (
            code
            and code != "LINE_TOTAL_MISMATCH"
            or row.line_total_vnd == ("25000" if code else "24600")
        )
    )
    accepted = bool(
        row
        and evidence
        and price_ok
        and qty_ok
        and total_ok
        and result.extraction_status == status
        and (code in row.issues if code else not row.issues)
    )
    return {
        "passed": accepted,
        "price": row.unit_price_vnd if row else None,
        "qty": row.qty_packs if row else None,
        "price_expected": price,
        "qty_expected": qty,
        "price_ok": price_ok,
        "qty_ok": qty_ok,
        "total_ok": total_ok,
        "total": row.line_total_vnd if row else None,
        "total_expected": "25000"
        if code == "LINE_TOTAL_MISMATCH"
        else None
        if code
        else "24600",
        "evidence_ids": row.evidence_ids if row else [],
        "parser_version": result.parser_version,
        "evidence": evidence,
        "expected_issue": code,
        "issues": [issue.code for issue in result.issues],
        "status": result.extraction_status,
        "method": result.extraction_method,
    }


def identity(
    row: dict[str, Any], snapshot: dict[str, Any], gate: str
) -> dict[str, Any]:
    report = match_document_rows(
        document_id="d",
        run_id="r",
        tenant_id="t",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[row],
        snapshot=snapshot,
    )
    [item] = report["rows"]
    candidate = next(
        (c for c in item["candidates"] if c["skuId"] == snapshot["items"][0]["skuId"]),
        None,
    )
    gates: dict[str, str] = candidate["gates"] if candidate else {}
    auto = item["decision"] == "AUTO_MATCHED"
    if gate:
        held = (
            gate == "G01"
            and gates.get(gate) == "NOT_APPLICABLE"
            or gates.get(gate) in ("UNKNOWN", "CONFLICT")
        )
        passed = not auto and item["selectedSkuId"] is None and held
    else:
        passed = (
            auto
            and item["selectedSkuId"] == snapshot["items"][0]["skuId"]
            and item["usedExactFastPath"]
        )
    return {
        "passed": passed,
        "decision": item["decision"],
        "evidence_ids": row["evidenceIds"],
        "expected_gate": gate,
        "gates": gates,
        "reasons": item["reasonCodes"],
    }


def test_p0_challenge() -> None:
    results: dict[str, dict[str, Any]] = {}
    for fmt in ("csv", "xlsx", "pdf"):
        for key, (body, price, qty, code) in TABLES.items():
            data = table_bytes(fmt, body)
            start = time.perf_counter()
            outcome = extract(fmt, data, price, qty, code)
            results[fmt + "." + key] = dict(
                outcome,
                input_sha256=hashlib.sha256(data).hexdigest(),
                ms=round((time.perf_counter() - start) * 1000, 3),
            )
    for name, (change, gate) in IDENTITIES.items():
        row = sample_rows()[0] | change
        snapshot = sample_snapshot()
        if name == "archived":
            snapshot["items"][0]["status"] = "ARCHIVED"
        raw = json.dumps([row, snapshot], sort_keys=True).encode()
        start = time.perf_counter()
        outcome = identity(row, snapshot, gate)
        results["identity." + name] = dict(
            outcome,
            input_sha256=hashlib.sha256(raw).hexdigest(),
            ms=round((time.perf_counter() - start) * 1000, 3),
        )
    if dest := os.getenv("PM_P0_RESULTS"):
        Path(dest).write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    assert len(results) == 33
    failures = [k for k, v in results.items() if not v["passed"] or v["ms"] > 10000]
    assert not failures, ", ".join(failures)
