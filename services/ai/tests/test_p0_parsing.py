from __future__ import annotations

import io

import pytest
from openpyxl import Workbook  # type: ignore[import-untyped]
from test_document_pipeline import pdf_with_pages

from pharmamatch.contracts.document_ir import ExtractionOutput
from pharmamatch.extraction.pipeline import run_extraction_pipeline
from pharmamatch.parsers.money_and_fields import parse_positive_qty, parse_vnd_money


def _extract(
    text: str, filename: str = "quote.csv", *, merge: str | None = None
) -> ExtractionOutput:
    data = text.encode()
    if filename.endswith(".pdf"):
        data = pdf_with_pages(text.replace(";", "|").split("\f"))
    if filename.endswith(".xlsx"):
        book = Workbook()
        sheet = book.active
        assert sheet is not None
        for line in text.splitlines():
            sheet.append(line.split(";"))
        if merge:
            sheet.merge_cells(merge)
        buf = io.BytesIO()
        book.save(buf)
        book.close()
        data = buf.getvalue()

    return run_extraction_pipeline(
        data=data,
        filename=filename,
        declared_mime="",
        document_id="synthetic",
        run_id="run",
        tenant_id="demo",
        job_id=None,
        request_id="test",
        traceparent="",
    )


@pytest.mark.parametrize("first", ["Name", "SKU"])
def test_final_merged_identity_may_be_a_sparse_product(first: str) -> None:
    out = _extract(
        f"{first};Pack;Manufacturer;Qty;Price\nItem-A;Box;Demo;2;12300\nItem-B",
        "quote.xlsx",
        merge="A3:C3",
    )
    clean, held = out.rows
    assert clean.unit_price_vnd == "12300" and not clean.issues
    identity = held.raw_name if first == "Name" else held.supplier_sku
    assert identity == "Item-B" and held.unit_price_vnd is None
    assert "MISSING_REQUIRED_FIELD" in held.issues
    assert out.extraction_status == "NEEDS_REVIEW"
    assert any(
        a.evidence_id in held.evidence_ids and a.raw_text == "Item-B"
        for a in out.evidence_anchors
    )


@pytest.mark.parametrize(
    "raw", ["1.5", 1.5, "1 5", "１", "2²", "٠٢", 0, True, 2**31, "8" * 5000]
)
def test_invalid_quantity_is_never_coerced(raw: object) -> None:
    assert parse_positive_qty(raw) == (None, "INVALID_QUANTITY")


@pytest.mark.parametrize(
    "raw",
    [
        "1 23",
        "1  000",
        "1.20",
        "1.000 000",
        "12,345",
        "０１２",
        "²",
        "1e3",
        "VND 12 VND",
        2**63,
        str(2**63),
        float(2**53),
        "8" * 5000,
    ],
)
def test_unsafe_money_is_never_coerced(raw: object) -> None:
    amount, error = parse_vnd_money(raw)
    assert amount is None and error


def test_numeric_bounds_and_valid_groups() -> None:
    assert parse_positive_qty("2.147.483.647") == (2**31 - 1, None)
    assert parse_vnd_money("9.223.372.036.854.775.807đ") == (str(2**63 - 1), None)
    assert parse_vnd_money("0") == ("0", None)
    assert parse_vnd_money("1 000 000") == ("1000000", None)


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_total_check_preserves_values_and_source(filename: str) -> None:
    out = _extract(
        "Name;Qty;Unit Price;Line Total\nDemo;2;VND 12,000;24.000\nExample;2;12000;25000",
        filename,
    )
    clean, conflict = out.rows
    assert not clean.issues
    assert (clean.unit_price_vnd, clean.qty_packs, clean.line_total_vnd) == (
        "12000",
        2,
        "24000",
    )
    assert conflict.line_total_vnd == "25000"
    assert conflict.issues == ["LINE_TOTAL_MISMATCH"]
    assert out.extraction_status == "NEEDS_REVIEW"
    assert any(
        a.evidence_id in conflict.evidence_ids and "25000" in a.raw_text
        for a in out.evidence_anchors
    )
    assert [(i.code, i.scope, i.severity) for i in out.issues] == [
        ("LINE_TOTAL_MISMATCH", "row:2:lineTotalVnd", "BLOCKING")
    ]


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Name;Qty;Price;Unit Price\nDemo;2;12000;25000", "AMBIGUOUS_COLUMNS"),
        ("Name;Qty;Price\nDemo;2;12;000", "COLUMN_COUNT_MISMATCH"),
        ("Name;Qty;Price\nDemo;2;12  000", "AMBIGUOUS_LOCALE"),
    ],
)
def test_ambiguous_row_keeps_anchor_without_price(
    filename: str, text: str, code: str
) -> None:
    out = _extract(text, filename)
    (row,) = out.rows
    assert row.unit_price_vnd is None and code in row.issues
    assert any(
        a.evidence_id in row.evidence_ids and "Demo" in a.raw_text
        for a in out.evidence_anchors
    )


def test_unquoted_csv_fragment_and_empty_trailing_cells() -> None:
    out = _extract("Name,Qty,Price\nDemo,2,12,000\nExample,2,12000,,")
    shifted, clean = out.rows
    assert "COLUMN_COUNT_MISMATCH" in shifted.issues
    assert shifted.unit_price_vnd is None
    assert clean.unit_price_vnd == "12000" and not clean.issues


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_summary_hold_with_source_is_not_an_extra_item(filename: str) -> None:
    out = _extract("Name;Qty;Price\nDemo;2;12000\nGrand Total;;26000", filename)
    assert len(out.rows) == 1
    assert any(
        i.code == "UNSUPPORTED_TOTAL" and i.scope == "document" for i in out.issues
    )
    assert any("26000" in a.raw_text for a in out.evidence_anchors)
    assert out.extraction_status == "NEEDS_REVIEW"


@pytest.mark.parametrize("label", ["VAT", "Discount", "Chiết khấu", "Tax (%)"])
def test_uncertain_basis_is_not_a_net_total(label: str) -> None:
    (row,) = _extract(f"Name;Qty;Price;{label};Total\nDemo;2;12000;5%;25200").rows
    assert row.issues == ["UNKNOWN_PRICE_BASIS"]
    assert row.price_basis is None and row.line_total_vnd == "25200"


def test_doc_type_required_fields_and_checked_multiplication() -> None:
    quote = _extract("Name;Price\nDemo;12000")
    assert (
        quote.extraction_status == "QUEUED_FOR_MATCH"
        and quote.rows[0].qty_packs is None
    )
    order = _extract("Name;Qty\nDemo;3", "purchase-list.csv")
    assert (
        order.extraction_status == "QUEUED_FOR_MATCH"
        and order.rows[0].unit_price_vnd is None
    )
    for filename in ("quote.csv", "invoice.csv"):
        out = _extract("Name;Qty;Price\nDemo;3;", filename)
        assert "MISSING_REQUIRED_FIELD" in out.rows[0].issues
    assert (
        "LINE_TOTAL_MISMATCH"
        in _extract(f"Name;Qty;Price\nDemo;2;{2**63 - 1}").rows[0].issues
    )


def test_pdf_continuation_preserves_amount_columns() -> None:
    out = _extract(
        "Supplier: Synthetic Corp\nName;Qty;Price;Total\nSynthetic;2;12300;24600\fExample synthetic;2;12300;25000",
        "quote.pdf",
    )
    first, second = out.rows
    assert not first.issues
    assert (
        second.raw_name,
        second.qty_packs,
        second.unit_price_vnd,
        second.line_total_vnd,
    ) == ("Example synthetic", 2, "12300", "25000")
    assert "LINE_TOTAL_MISMATCH" in second.issues


@pytest.mark.parametrize("filename", ["quote.pdf", "quote.csv", "quote.xlsx"])
def test_financial_headers_and_summary_currency(filename: str) -> None:
    out = _extract(
        "Name;Qty;Price;Total Amount\nSynthetic Demo;2;12300;25000", filename
    )
    assert "LINE_TOTAL_MISMATCH" in out.rows[0].issues
    for summary in ("Grand Total (VND);25000", "Grand Total (VND): 90000"):
        out = _extract("Name;Price\nSynthetic Demo;12300\n" + summary, filename)
        assert len(out.rows) == 1
        assert any(i.code == "UNSUPPORTED_TOTAL" for i in out.issues)
    out = _extract("Name;Qty;Price (USD)\nSynthetic Demo;1;30", filename)
    assert (
        "UNSUPPORTED_CURRENCY" in out.rows[0].issues
        and out.rows[0].unit_price_vnd is None
    )
    out = _extract("Name;Qty;Price\nSynthetic Demo;;12300", filename)
    assert out.rows[0].qty_packs is None and not out.rows[0].issues
    out = _extract("Name;Qty;Price\nSynthetic Demo;1;0", filename)
    assert (
        out.rows[0].unit_price_vnd == "0"
        and "ZERO_PRICE_UNVERIFIED" in out.rows[0].issues
    )


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_summary_like_product_name_preserves_explicit_item(filename: str) -> None:
    out = _extract(
        "Name;SKU;Qty;Price\nTotal 100;SYN-001;2;12000\nGrand Total;-;2;24000",
        filename,
    )

    (row,) = out.rows
    assert (row.raw_name, row.supplier_sku, row.qty_packs, row.unit_price_vnd) == (
        "Total 100",
        "SYN-001",
        2,
        "12000",
    )
    assert not row.issues
    (summary,) = [i for i in out.issues if i.code == "UNSUPPORTED_TOTAL"]
    assert summary.scope == "document"
    assert any("Grand Total" in a.raw_text for a in out.evidence_anchors)


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_summary_like_product_name_preserves_supported_quote_shape(
    filename: str,
) -> None:
    out = _extract(
        "Name;SKU;Price\nTotal 100;SYN-001;12000\nGrand Total;;24000", filename
    )

    (row,) = out.rows
    assert row.raw_name == "Total 100"
    assert row.unit_price_vnd == "12000"
    assert not row.issues
    assert [issue.code for issue in out.issues] == ["UNSUPPORTED_TOTAL"]


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_numbered_summary_without_sku_stays_in_review(filename: str) -> None:
    out = _extract("Name;Qty;Price\nDemo;2;12000\nTotal 24000;2;24000", filename)

    (item,) = out.rows
    assert item.raw_name == "Demo"
    assert out.extraction_status == "NEEDS_REVIEW"
    assert [issue.code for issue in out.issues] == ["UNSUPPORTED_TOTAL"]
    assert any("Total 24000" in anchor.raw_text for anchor in out.evidence_anchors)


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_numbered_summary_with_sku_placeholder_stays_in_review(filename: str) -> None:
    out = _extract(
        "Name;SKU;Price\nDemo;SYN-001;12000\nTotal 24000;N/A;24000", filename
    )

    (item,) = out.rows
    assert item.raw_name == "Demo"
    assert out.extraction_status == "NEEDS_REVIEW"
    assert [issue.code for issue in out.issues] == ["UNSUPPORTED_TOTAL"]


@pytest.mark.parametrize("filename", ["quote.csv", "quote.xlsx", "quote.pdf"])
def test_ambiguous_numbered_row_remains_visible_for_source_review(
    filename: str,
) -> None:
    out = _extract("Name;Qty;Price\nTotal 100;2;12000\nTotal 24000;2;12000", filename)

    (item,) = out.rows
    assert (item.raw_name, item.qty_packs, item.unit_price_vnd) == (
        "Total 100",
        2,
        "12000",
    )
    assert item.issues == ["UNSUPPORTED_TOTAL"]
    assert out.extraction_status == "NEEDS_REVIEW"
    assert len(out.issues) == 2
    assert all(issue.code == "UNSUPPORTED_TOTAL" for issue in out.issues)
    assert any(
        anchor.evidence_id in item.evidence_ids and "Total 100" in anchor.raw_text
        for anchor in out.evidence_anchors
    )
