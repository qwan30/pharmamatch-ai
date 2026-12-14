import io
from zipfile import ZipFile

import pytest
from pypdf import PdfReader

from scripts.load.documents import fixture, verify_extraction


def test_worker_fixtures_are_complete_without_embedded_answers():
    with ZipFile(io.BytesIO(fixture("xlsx", "synthetic"))) as book:
        assert book.read("xl/worksheets/sheet1.xml").count(b"<row ") == 101
    pdf = PdfReader(io.BytesIO(fixture("pdf", "synthetic")))
    assert len(pdf.pages) == 5
    assert all(
        not page.extract_text().strip() and len(page.images) == 1 for page in pdf.pages
    )


def test_blank_or_incomplete_scans_do_not_pass_silently():
    data = {
        "pages": [{"routing": "PDF_OCR"}] * 5,
        "extractionSummary": {"issues": [{"code": "OCR_LOW_QUALITY"}]},
        "extractedRows": [],
        "evidenceAnchors": [],
    }
    verify_extraction("pdf", "NEEDS_REVIEW", data, "digest")
    with pytest.raises(ValueError):
        verify_extraction("pdf", "READY", data, "digest")
    data["pages"].pop()
    with pytest.raises(ValueError):
        verify_extraction("pdf", "NEEDS_REVIEW", data, "digest")
    with pytest.raises(ValueError):
        verify_extraction("xlsx", "NEEDS_REVIEW", data, "digest")
