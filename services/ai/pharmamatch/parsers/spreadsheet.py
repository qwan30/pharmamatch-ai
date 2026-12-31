from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal
from xml.etree import ElementTree

from openpyxl import load_workbook  # type: ignore[import-untyped]

from pharmamatch.contracts.document_ir import (
    EvidenceAnchorData,
    ExtractedHeaderData,
    ExtractedPageData,
    ExtractedRowData,
    ExtractionIssueData,
)
from pharmamatch.parsers.money_and_fields import (
    MAX_VND,
    classify_document_type,
    detect_prompt_injections,
    extract_pharma_attributes,
    normalize_text,
    parse_positive_qty,
    parse_vnd_money,
)

HEADER_SYNONYMS: dict[str, tuple[str, ...]] = {
    "sku": (
        "sku",
        "sku code",
        "mã",
        "ma hang",
        "mã hàng",
        "mã thuốc",
        "code",
        "supplier sku",
        "supplier sku code",
        "item code",
    ),
    "name": (
        "tên",
        "ten thuoc",
        "tên thuốc",
        "product",
        "product name",
        "tên sản phẩm",
        "tên hàng",
        "name",
        "mô tả",
        "description",
    ),
    "pack": ("quy cách", "quy cach", "pack", "đóng gói", "unit", "đơn vị"),
    "qty": ("số lượng", "so luong", "qty", "qty packs", "quantity", "sl"),
    "price": ("đơn giá", "don gia", "unit price", "price", "giá"),
    "total": (
        "thành tiền",
        "thanh tien",
        "line total",
        "line amount",
        "total amount",
        "total",
        "tổng",
    ),
    "manufacturer": ("nhà sản xuất", "nsx", "manufacturer", "hãng"),
    "lot": ("lô", "số lô", "lot", "lot number", "batch"),
    "expiry": ("hsd", "hạn dùng", "expiry", "expiry date", "exp"),
}

CELL_REF_RE = re.compile(r"^([A-Z]+)(\d+)$")
QUOTE_DATE_RE = re.compile(
    r"(?:quote\s*date|issue\s*date|ng[aà]y\s*b[aá]o\s*gi[aá])\s*[:\-]\s*(\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)
HEADER_FIELDS = {
    alias: key for key, aliases in HEADER_SYNONYMS.items() for alias in aliases
}


def _col_letter(index_zero_based: int) -> str:
    n = index_zero_based + 1
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


BASIS_RE = re.compile(
    r"\b(?:tax|vat|gst|thuế|thue|gtgt|discount|chiết khấu|chiet khau|giảm giá|giam gia|ck|gross|price basis)\b",
    re.IGNORECASE,
)
SUMMARY_RE = re.compile(
    r"^(?:(?:(?:grand|invoice|net|gross|tax|sub)\s*)?total(?:\s+(?:amount|due|vnd))?|"
    r"tổng(?:\s+(?:tiền|cộng|giá trị))?|tong(?:\s+(?:tien|cong|gia tri))?|cộng tiền hàng|"
    r"vat|tax|discount|thuế(?: gtgt)?|chiết khấu)(?:\s*[:=]|\s+[0-9]|$)",
    re.IGNORECASE,
)
SUMMARY_LIKE_PRODUCT_RE = re.compile(
    r"(?:total|tổng|tong)\s+([0-9][a-z0-9-]*)", re.IGNORECASE
)


def classify_summary_row(
    cells: Sequence[object], layout: TableHeader | None
) -> Literal["DETAIL", "SUMMARY", "AMBIGUOUS"]:
    first = next(
        (str(c).strip() for c in cells if c is not None and str(c).strip()), ""
    )
    label = re.sub(
        r"\s*\(\s*(?:vn[dđ]|đ|₫|usd|eur)\s*\)", "", first, flags=re.IGNORECASE
    )
    if not SUMMARY_RE.match(label):
        return "DETAIL"
    numbered = SUMMARY_LIKE_PRODUCT_RE.fullmatch(first)
    if layout is None or numbered is None:
        return "SUMMARY"

    def cell(field: str) -> object:
        column = layout.columns.get(field)
        return cells[column] if column is not None and column < len(cells) else None

    if str(cell("name")).strip() != first:
        return "SUMMARY"
    price, _ = parse_vnd_money(cell("price"))
    if price is None:
        return "SUMMARY"
    sku = cell("sku")
    sku_key = re.sub(r"[\W_]+", "", str(sku).casefold())
    if sku_key not in {"", "na", "none", "null"}:
        return "DETAIL"
    qty, _ = parse_positive_qty(cell("qty"))
    if qty is None:
        return "SUMMARY"
    label_amount, _ = parse_vnd_money(numbered[1])
    if label_amount in {price, str(qty * int(price))}:
        return "SUMMARY"
    return "AMBIGUOUS"


def summary_issue(evidence_id: str) -> ExtractionIssueData:
    return ExtractionIssueData(
        code="UNSUPPORTED_TOTAL",
        severity="BLOCKING",
        scope="document",
        message=f"Summary amount requires source review ({evidence_id})",
    )


@dataclass(frozen=True)
class TableHeader:
    columns: dict[str, int]
    width: int
    duplicates: frozenset[str] = frozenset()
    uncertain_basis: bool = False
    foreign_currency: bool = False


def table_header(cells: Sequence[object]) -> TableHeader | None:
    mapping: dict[str, int] = {}
    duplicates: set[str] = set()
    width = 0
    uncertain_basis = False
    foreign_currency = False
    for idx, val in enumerate(cells):
        if val is None or not str(val).strip():
            continue
        width = idx + 1
        if not isinstance(val, str):
            continue
        text = (normalize_text(val.replace("_", " ")) or "").lower().rstrip(":")
        key = re.sub(r"\s*\(?(?:vn[dđ]|đ|₫)\)?$", "", text)
        if re.search(r"\b(?:usd|eur|gbp|jpy|cny)\b|[$€£¥]", text):
            foreign_currency = True
            key = re.sub(r"\s*\(?(?:usd|eur|gbp|jpy|cny|[$€£¥])\)?$", "", key)
        uncertain_basis |= bool(BASIS_RE.search(key))
        field = HEADER_FIELDS.get(key)
        if field:
            if field in mapping and field in {"price", "qty", "total"}:
                duplicates.add(field)
            mapping.setdefault(field, idx)
    if len(mapping) < 2 or not ("name" in mapping or "sku" in mapping):
        return None
    return TableHeader(
        mapping, width, frozenset(duplicates), uncertain_basis, foreign_currency
    )


def detect_header_map(cells: Sequence[object]) -> dict[str, int]:
    header = table_header(cells)
    return header.columns if header else {}


@dataclass(frozen=True)
class RowAmounts:
    qty: int | None
    price: str | None
    total: str | None
    price_basis: str | None
    issues: list[ExtractionIssueData]


def parse_row_amounts(
    header: TableHeader,
    cells: Sequence[object],
    ordinal: int,
    doc_type: str,
    *,
    formulas: frozenset[int] = frozenset(),
) -> RowAmounts:
    issues: list[ExtractionIssueData] = []

    def block(code: str, field: str = "") -> None:
        scope = f"row:{ordinal}" + (f":{field}" if field else "")
        issues.append(
            ExtractionIssueData(
                code=code,
                severity="BLOCKING",
                scope=scope,
                message=f"Row {ordinal} {field} issue: {code}",
            )
        )

    if any(c is not None and str(c).strip() for c in cells[header.width :]) or any(
        col >= header.width for col in formulas
    ):
        block("COLUMN_COUNT_MISMATCH")
        return RowAmounts(None, None, None, None, issues)

    def cell(field: str) -> object:
        idx = header.columns.get(field)
        if idx is None or idx >= len(cells) or field in header.duplicates:
            return None
        return "=" if idx in formulas and cells[idx] is None else cells[idx]

    if header.foreign_currency:
        block("UNSUPPORTED_CURRENCY")
        return RowAmounts(None, None, None, None, issues)
    if header.duplicates:
        block("AMBIGUOUS_COLUMNS")
    qty, qty_error = parse_positive_qty(cell("qty"))
    price, price_error = parse_vnd_money(cell("price"))
    total, total_error = parse_vnd_money(cell("total"))
    if (
        "qty" not in header.duplicates
        and qty_error
        and (
            qty_error != "MISSING_REQUIRED_FIELD"
            or doc_type != "SUPPLIER_QUOTE"
            or total is not None
            or ("qty" in header.columns and price_error is not None)
        )
    ):
        block(qty_error, "qtyPacks")
    if price == "0" and doc_type in {"SUPPLIER_QUOTE", "SUPPLIER_INVOICE"}:
        block("ZERO_PRICE_UNVERIFIED", "unitPriceVnd")
    if price_error:
        block(price_error, "unitPriceVnd")
    elif (
        price is None
        and "price" not in header.duplicates
        and (doc_type in {"SUPPLIER_QUOTE", "SUPPLIER_INVOICE"} or total is not None)
    ):
        block("MISSING_REQUIRED_FIELD", "unitPriceVnd")
    if total_error:
        block(total_error, "lineTotalVnd")
    if header.uncertain_basis:
        block("UNKNOWN_PRICE_BASIS", "priceBasis")
    elif qty is not None and price is not None:
        product = qty * int(price)
        if product > MAX_VND or (total is not None and int(total) != product):
            block("LINE_TOTAL_MISMATCH", "lineTotalVnd")
    basis = "NET" if price is not None and not header.uncertain_basis else None
    return RowAmounts(qty, price, total, basis, issues)


def _column_index(letters: str) -> int:
    value = 0
    for ch in letters:
        value = value * 26 + ord(ch) - 64
    return value - 1


def _sheet_metadata(
    archive: zipfile.ZipFile, path: str
) -> tuple[set[tuple[int, int]], dict[tuple[int, int], str]]:
    formulas: set[tuple[int, int]] = set()
    merges: dict[tuple[int, int], str] = {}
    with archive.open(path) as xml:
        for _, elem in ElementTree.iterparse(xml, events=("end",)):
            tag = elem.tag.rsplit("}", 1)[-1]
            if tag == "mergeCell":
                ref = elem.attrib.get("ref", "")
                start, _, end = ref.partition(":")
                first, last = CELL_REF_RE.fullmatch(start), CELL_REF_RE.fullmatch(end)
                if first and last and first[2] == last[2] and first[1] != last[1]:
                    merges[int(first[2]), _column_index(first[1])] = ref
            elif tag == "c" and any(
                child.tag.rsplit("}", 1)[-1] == "f" for child in elem
            ):
                cell = CELL_REF_RE.fullmatch(elem.attrib.get("r", ""))
                if cell:
                    formulas.add((int(cell[2]), _column_index(cell[1])))
            elem.clear()
    return formulas, merges


def _parse_tabular_rows(
    *,
    sheets: list[tuple[int, str, list[list[object]]]],
    formula_cells: dict[int, set[tuple[int, int]]],
    merged_cells: dict[int, dict[tuple[int, int], str]],
    artifact_sha256: str,
    filename: str,
) -> tuple[
    ExtractedHeaderData,
    list[ExtractedPageData],
    list[ExtractedRowData],
    list[EvidenceAnchorData],
    list[ExtractionIssueData],
    list[str],
    list[str],
]:
    pages: list[ExtractedPageData] = []
    rows: list[ExtractedRowData] = []
    anchors: list[EvidenceAnchorData] = []
    issues: list[ExtractionIssueData] = []
    warnings: list[str] = []
    doc_injections: list[str] = []
    preamble_lines: list[str] = []
    header_evidence_ids: list[str] = []
    supplier_name: str | None = None
    issue_date: str | None = None
    ordinal = 0

    for sheet_idx, sheet_name, grid in sheets:
        pages.append(
            ExtractedPageData(
                page_no=sheet_idx,
                routing="SHEET",
                width_px=None,
                height_px=None,
                rotation_deg=0,
                artifact_key=None,
                checksum=artifact_sha256,
                text_quality_bps=10000,
                preview_path=None,
            )
        )
        layout: TableHeader | None = None
        doc_type = classify_document_type(" ".join(preamble_lines), filename)
        sheet_formulas = formula_cells.get(sheet_idx, set())
        formula_rows: dict[int, set[int]] = {}
        for row_index, col_index in sheet_formulas:
            formula_rows.setdefault(row_index, set()).add(col_index)
        sheet_merges = merged_cells.get(sheet_idx, {})

        for row_num, raw_cells in enumerate(grid, start=1):
            non_empty = [
                i
                for i, c in enumerate(raw_cells)
                if c is not None and str(c).strip() != ""
            ]
            row_has_formula = row_num in formula_rows
            if not non_empty and not row_has_formula:
                continue

            joined_text = " | ".join(
                str(c).strip()
                for c in raw_cells
                if c is not None and str(c).strip() != ""
            )
            inj = detect_prompt_injections(joined_text)
            for flag in inj:
                if flag not in doc_injections:
                    doc_injections.append(flag)

            if mapping := table_header(raw_cells):
                layout = mapping
                doc_type = classify_document_type(" ".join(preamble_lines), filename)
                continue
            col_map = layout.columns if layout else {}
            summary_kind = classify_summary_row(raw_cells, layout)
            summary = summary_kind == "SUMMARY"

            footer = None
            if (
                col_map
                and row_num == len(grid)
                and len(non_empty) == 1
                and not row_has_formula
            ):
                idx = non_empty[0]
                if idx not in {
                    col_map.get(k) for k in ("name", "sku", "qty", "price", "total")
                }:
                    footer = sheet_merges.get((row_num, idx))
            if not layout or footer or summary:
                ev_id = f"ev-sheet-{sheet_idx}-h{row_num}"
                last_col = _col_letter(max(len(raw_cells) - 1, 0))
                anchors.append(
                    EvidenceAnchorData(
                        evidence_id=ev_id,
                        artifact_id=None,
                        source_type="SHEET",
                        page_no=sheet_idx,
                        bbox_milli=[],
                        sheet_name=sheet_name,
                        cell_ref=footer or f"A{row_num}:{last_col}{row_num}",
                        span_start=None,
                        span_end=None,
                        raw_text=joined_text[:2000],
                        artifact_sha256=artifact_sha256,
                    )
                )
                if summary:
                    issues.append(summary_issue(ev_id))
                    header_evidence_ids.append(ev_id)
                    continue
                if footer:
                    continue
                preamble_lines.append(joined_text)
                header_evidence_ids.append(ev_id)
                if issue_date is None and (
                    date_match := QUOTE_DATE_RE.search(joined_text)
                ):
                    issue_date = date_match.group(1)
                    continue
                if supplier_name is None and (
                    ":" in joined_text
                    or "công ty" in joined_text.lower()
                    or "supplier" in joined_text.lower()
                ):
                    supplier_name = joined_text.split(":", 1)[-1].strip() or joined_text
                continue

            ordinal += 1
            ev_id = f"ev-sheet-{sheet_idx}-r{row_num}"
            last_col = _col_letter(max(len(raw_cells) - 1, 0))
            anchors.append(
                EvidenceAnchorData(
                    evidence_id=ev_id,
                    artifact_id=None,
                    source_type="SHEET",
                    page_no=sheet_idx,
                    bbox_milli=[],
                    sheet_name=sheet_name,
                    cell_ref=f"A{row_num}:{last_col}{row_num}",
                    span_start=None,
                    span_end=None,
                    raw_text=joined_text[:2000],
                    artifact_sha256=artifact_sha256,
                )
            )

            def _cell(
                field_name: str,
                cells: list[object] = raw_cells,
                cmap: dict[str, int] = col_map,
            ) -> object:
                idx = cmap.get(field_name)
                if idx is None or idx >= len(cells):
                    return None
                return cells[idx]

            formula_columns = frozenset(formula_rows.get(row_num, set()))
            amounts = parse_row_amounts(
                layout, raw_cells, ordinal, doc_type, formulas=formula_columns
            )
            issues.extend(amounts.issues)
            row_issues = list(dict.fromkeys(issue.code for issue in amounts.issues))
            if summary_kind == "AMBIGUOUS":
                issue = summary_issue(ev_id)
                issues.append(issue)
                row_issues.append(issue.code)
            row_warnings: list[str] = []
            if col_map.get("price") in formula_columns and amounts.price is not None:
                row_warnings.append("FORMULA_CACHED_VALUE_USED")

            sku_val = (
                normalize_text(str(_cell("sku"))) if _cell("sku") is not None else None
            )
            name_val = (
                normalize_text(str(_cell("name")))
                if _cell("name") is not None
                else None
            )
            pack_cell = (
                normalize_text(str(_cell("pack")))
                if _cell("pack") is not None
                else None
            )
            mfr_val = (
                normalize_text(str(_cell("manufacturer")))
                if _cell("manufacturer") is not None
                else None
            )

            if inj:
                row_issues.append("PROMPT_INJECTION_DETECTED")
                issues.append(
                    ExtractionIssueData(
                        code="PROMPT_INJECTION_DETECTED",
                        severity="BLOCKING",
                        scope=f"row:{ordinal}",
                        message="Embedded prompt-injection text detected and neutralized as data",
                    )
                )

            attrs = extract_pharma_attributes(f"{name_val or ''} {pack_cell or ''}")
            row_conf = 9200 if not row_issues else 6200
            rows.append(
                ExtractedRowData(
                    source_row_key=f"{sheet_name}!R{row_num}",
                    ordinal=ordinal,
                    raw_name=name_val,
                    normalized_name=name_val.lower() if name_val else None,
                    supplier_sku=sku_val,
                    barcode=attrs.barcode,
                    brand=None,
                    ingredients_raw=attrs.ingredients_raw,
                    strength_raw=list(attrs.strength_raw),
                    dosage_form=attrs.dosage_form,
                    route=None,
                    release_type=None,
                    manufacturer=mfr_val,
                    pack_raw=pack_cell or attrs.pack_raw,
                    lot_number=normalize_text(str(_cell("lot")))
                    if _cell("lot") is not None
                    else None,
                    expiry_date=normalize_text(str(_cell("expiry")))
                    if _cell("expiry") is not None
                    else None,
                    qty_packs=amounts.qty,
                    order_unit="PACK" if amounts.qty is not None else None,
                    unit_price_vnd=amounts.price,
                    price_basis=amounts.price_basis,
                    tax_bps=None,
                    line_total_vnd=amounts.total,
                    notes=None,
                    provenance="DETERMINISTIC",
                    confidence_bps=row_conf,
                    evidence_ids=[ev_id],
                    warnings=row_warnings,
                    issues=row_issues,
                    prompt_injection_flags=inj,
                )
            )

    doc_type = classify_document_type(" ".join(preamble_lines), filename)
    if not header_evidence_ids and anchors:
        header_evidence_ids = [anchors[0].evidence_id]
    header = ExtractedHeaderData(
        document_type=doc_type,
        supplier_name=supplier_name,
        reference_no=None,
        issue_date=issue_date,
        valid_until=None,
        currency="VND",
        net_total_vnd=None,
        tax_total_vnd=None,
        gross_total_vnd=None,
        evidence_ids=header_evidence_ids,
        provenance="DETERMINISTIC",
        confidence_bps=9000 if doc_type != "UNKNOWN" else 7000,
    )
    return header, pages, rows, anchors, issues, warnings, doc_injections


def parse_xlsx(
    *, data: bytes, artifact_sha256: str, filename: str
) -> tuple[
    ExtractedHeaderData,
    list[ExtractedPageData],
    list[ExtractedRowData],
    list[EvidenceAnchorData],
    list[ExtractionIssueData],
    list[str],
    list[str],
]:
    formula_cells: dict[int, set[tuple[int, int]]] = {}
    merged_cells: dict[int, dict[tuple[int, int], str]] = {}
    wb: Any = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheets: list[tuple[int, str, list[list[object]]]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for idx, sheet_name in enumerate(wb.sheetnames, start=1):
                ws = wb[sheet_name]
                formula_cells[idx], merged_cells[idx] = _sheet_metadata(
                    archive, ws._worksheet_path
                )
                grid: list[list[object]] = [
                    list(row) for row in ws.iter_rows(values_only=True)
                ]
                sheets.append((idx, str(sheet_name), grid))
    finally:
        wb.close()
    return _parse_tabular_rows(
        sheets=sheets,
        formula_cells=formula_cells,
        merged_cells=merged_cells,
        artifact_sha256=artifact_sha256,
        filename=filename,
    )


def parse_csv(
    *, data: bytes, artifact_sha256: str, filename: str, delimiter: str | None = None
) -> tuple[
    ExtractedHeaderData,
    list[ExtractedPageData],
    list[ExtractedRowData],
    list[EvidenceAnchorData],
    list[ExtractionIssueData],
    list[str],
    list[str],
]:
    text = ""
    for encoding in ("utf-8-sig", "cp1258"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if delimiter is None:
        sample = text[:2048]
        header_line = next((line for line in sample.splitlines() if line.strip()), "")
        probe = (
            header_line
            if any(sep in header_line for sep in (",", ";", "\t"))
            else sample
        )
        delimiter = ","
        if probe.count(";") > probe.count(","):
            delimiter = ";"
        elif probe.count("\t") > probe.count(","):
            delimiter = "\t"
    grid: list[list[object]] = [
        list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)
    ]
    return _parse_tabular_rows(
        sheets=[(1, "CSV", grid)],
        formula_cells={},
        merged_cells={},
        artifact_sha256=artifact_sha256,
        filename=filename,
    )
