import pytest

from datasets.generator.documents import page_rows, render
from datasets.generator.records import mapping, offer_revisions, product


def sample():
    sku = product(2, 1)
    item = mapping(2, 1, 0, sku)
    return sku, item, offer_revisions(item, 1)[0]


@pytest.mark.parametrize("kind", ["csv", "xlsx", "native", "mixed", "scan", "photo"])
def test_document_metadata_and_replay(kind):
    pytest.importorskip("reportlab")
    import io

    from PIL import Image

    pages = [
        page_rows(2, 0, [sample()] * 5, 0)
        for _ in range(2 if kind in ("mixed", "scan") else 1)
    ]
    data, refs = render(kind, pages, "rotated" if kind == "photo" else "clean")
    assert (data, refs) == render(
        kind, pages, "rotated" if kind == "photo" else "clean"
    )
    assert b"expected_sku_id" not in data
    if kind in ("mixed", "scan"):
        import hashlib
        import re
        import zlib

        pixels = {
            hashlib.sha256(zlib.decompress(bytes.fromhex(raw.decode("ascii")))).hexdigest()
            for raw in re.findall(rb"stream\r?\n([0-9a-f]+)>", data)
        }
        assert pixels == {r["pixel_sha256"] for r in refs if r["route"] == "ocr"}
    if kind == "photo":
        img = Image.open(io.BytesIO(data))
        assert not {"Description", "Comment", "ocr_text"}.intersection(img.info)
        for cell in refs[0]["cells"]:
            left, top, right, bottom = cell["bbox"]
            assert 0 <= left < right <= img.width and 0 <= top < bottom <= img.height
    if kind == "xlsx":
        from openpyxl import load_workbook

        book = load_workbook(io.BytesIO(data), read_only=True)
        assert book.active["A1"].value
        book.close()
    if kind in ("mixed", "scan", "native"):
        assert data.startswith(b"%PDF-")
        assert len(refs) == len(pages)
        if kind == "mixed":
            assert [p["route"] for p in refs] == ["native", "ocr"]
