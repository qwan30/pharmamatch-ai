from __future__ import annotations

import hashlib
import io

import pytest
from openpyxl import Workbook
from pypdf import PageObject, PdfWriter

from pharmamatch.parsers.pdf_and_image import parse_pdf
from pharmamatch.parsers.spreadsheet import parse_xlsx


@pytest.mark.parametrize("delimiter", [" | ", "\t"])
def test_native_table_headers_and_empty_fields(
    monkeypatch: pytest.MonkeyPatch, delimiter: str
) -> None:
    lines = [
        ["Nhà sản xuất", "Tên thuốc", "Mã hàng", "Quy cách", "Số lượng", "Đơn giá"],
        ["Demo A", "Sample 500 mg", "X-1", "Hộp 10 viên", "", "91.500đ"],
        ["Price Labs", "Product 2", "SKU-002", "Box 2", "3", ""],
        ["Manufacturer", "Pack", "Product", "SKU", "Qty", "Unit Price"],
        ["", "Box 5", "Sample 3", "X-3", "4", "92000"],
    ]
    text = "\n".join(delimiter.join(row) for row in lines)

    def read_text(_page: PageObject) -> str:
        return text

    monkeypatch.setattr(PageObject, "extract_text", read_text)
    doc = PdfWriter()
    doc.add_blank_page(width=800, height=600)
    buf = io.BytesIO()
    doc.write(buf)
    raw = buf.getvalue()
    _, header, _, rows, anchors, issues, *_ = parse_pdf(
        data=raw, artifact_sha256=hashlib.sha256(raw).hexdigest(), filename="test.pdf"
    )
    assert [issue.code for issue in issues] == ["MISSING_REQUIRED_FIELD"]
    assert header.reference_no is None
    assert [
        (
            r.manufacturer,
            r.raw_name,
            r.supplier_sku,
            r.pack_raw,
            r.qty_packs,
            r.unit_price_vnd,
        )
        for r in rows
    ] == [
        ("Demo A", "Sample 500 mg", "X-1", "Hộp 10 viên", None, "91500"),
        ("Price Labs", "Product 2", "SKU-002", "Box 2", 3, None),
        (None, "Sample 3", "X-3", "Box 5", 4, "92000"),
    ]
    assert [r.source_row_key for r in rows] == ["P1!L2", "P1!L3", "P1!L5"]
    assert {r.evidence_ids[0] for r in rows} <= {a.evidence_id for a in anchors}
    assert anchors and all(anchor.bbox_milli == [] for anchor in anchors)


def test_merged_footer_is_evidence_and_keeps_sparse_product_rows() -> None:
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.append(["Manufacturer", "Name", "SKU", "Qty", "Unit Price"])
    sheet.append(["Demo", "Sample 1", "X-1", 4, 92000])
    sheet.append([None, "Sample 2"])
    sheet.append([None, "Sample 3"])
    sheet.merge_cells("B4:C4")
    sheet.append(["Supplier: archived copy"])
    sheet.merge_cells("A5:C5")
    buf = io.BytesIO()
    book.save(buf)
    book.close()
    raw = buf.getvalue()
    header, _, rows, anchors, *_ = parse_xlsx(
        data=raw, artifact_sha256=hashlib.sha256(raw).hexdigest(), filename="test.xlsx"
    )
    assert [r.raw_name for r in rows] == ["Sample 1", "Sample 2", "Sample 3"]
    assert rows[0].pack_raw is None and rows[0].unit_price_vnd == "92000"
    assert header.supplier_name is None
    footer = next(a for a in anchors if a.cell_ref == "A5:C5")
    assert footer.raw_text == "Supplier: archived copy"
    assert all(footer.evidence_id not in row.evidence_ids for row in rows)
