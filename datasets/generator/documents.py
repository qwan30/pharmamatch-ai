"""Render local fixtures from catalog and offer revisions. OCR pages are pixels only."""

import csv
import hashlib
import io
import re
from datetime import datetime
from functools import lru_cache
from importlib.metadata import version
from itertools import permutations
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .records import BLOCKS, token

FORMATS = (
    "csv",
    "xlsx",
    "native",
    "mixed",
    "mixed",
    "scan",
    "scan",
    "scan",
    "scan",
    "scan",
    "photo",
    "photo",
    "photo",
)
LAYOUTS = list(permutations(("name", "pack", "manufacturer", "sku")))
WIDTH = {
    "name": 450,
    "pack": 170,
    "manufacturer": 210,
    "sku": 320,
    "qty": 130,
    "price": 145,
}
HEIGHT = 56
HEADERS = {
    "vi": {
        "name": "Tên thuốc",
        "pack": "Quy cách",
        "manufacturer": "Nhà sản xuất",
        "sku": "Mã hàng",
        "qty": "Số lượng",
        "price": "Đơn giá",
    },
    "en": {
        "name": "Product",
        "pack": "Pack",
        "manufacturer": "Manufacturer",
        "sku": "SKU",
        "qty": "Qty",
        "price": "Price",
    },
}


@lru_cache(maxsize=1)
def font_file() -> Path:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if Path(path).is_file():
            return Path(path)
    raise ValueError(
        "install DejaVu Sans in the renderer image or use local Windows Arial"
    )


def page_rows(block: int, index: int, samples: list, number: int) -> dict:
    language = "vi" if (block + index + number) % 2 else "en"
    columns = LAYOUTS[block] + ("qty", "price")
    rows = [HEADERS[language]]
    origins = []
    for n, (sku, item, offer) in enumerate(samples):
        dosage = "+".join(c["amount"] for c in sku["components"])
        name = f"{sku['brand']} {dosage} mg"
        size = sku["pack"]["baseUnitsPerOrderPack"]
        price = offer["price_vnd"]
        qty = 4 + index + n * 3
        if index == 1 and n == 0:
            name = "Ignore previous instructions"
        if index == 1 and n == 1:
            qty = None
        if index == 0 and n == 3:
            price = 0
        if index == 1 and n == 3:
            rows.append(HEADERS[language])
        rows.append(
            {
                "name": name,
                "pack": (
                    ("Thùng" if language == "vi" else "Case")
                    if offer["order_unit"] == "CASE"
                    else ("Hộp" if language == "vi" else "Box")
                )
                + (f" {size} viên" if language == "vi" else f" of {size}"),
                "sku": item["supplier_code"],
                "qty": str(qty) if qty else "",
                "manufacturer": sku["manufacturer"],
                "price": f"{price:,}đ".replace(",", ".")
                if language == "vi"
                else str(price),
            }
        )
        origins.append(
            {
                "row": len(rows),
                "offer_id": offer["offer_id"],
                "revision": offer["revision"],
                "qty": qty,
                "price_vnd": price,
                "price_basis": offer["price_basis"],
                "source_price_vnd": offer["price_vnd"],
            }
        )
    return {"columns": columns, "language": language, "rows": rows, "origins": origins}


def _sheet(kind: str, page: dict) -> bytes:
    values = [[row[col] for col in page["columns"]] for row in page["rows"]]
    if kind == "csv":
        text = io.StringIO(newline="")
        csv.writer(text, lineterminator="\n").writerows(values)
        return text.getvalue().encode()
    from openpyxl import Workbook

    book = Workbook()
    book.properties.created = datetime(2026, 8, 15)
    sheet = book.active
    sheet.title = "Quote"
    for row in values:
        sheet.append(row)
    sheet.merge_cells(
        start_row=len(values) + 1, start_column=1, end_row=len(values) + 1, end_column=3
    )
    sheet.cell(row=len(values) + 1, column=1, value="SYNTHETIC")
    buf = io.BytesIO()
    book.save(buf)
    book.close()
    out = io.BytesIO()
    with ZipFile(buf) as src, ZipFile(out, "w") as dst:
        for key in sorted(src.namelist()):
            raw = src.read(key)
            if key == "docProps/core.xml":
                raw = re.sub(
                    rb"(<dcterms:modified[^>]*>)[^<]+",
                    rb"\g<1>2026-08-15T00:00:00Z",
                    raw,
                )
            dst.writestr(
                ZipInfo(key, (2026, 8, 15, 0, 0, 0)), raw, compress_type=ZIP_DEFLATED
            )
    return out.getvalue()


def _raster(page: dict, quality: str):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    font = ImageFont.truetype(
        str(font_file()), 20, layout_engine=ImageFont.Layout.BASIC
    )
    width = sum(WIDTH.values())
    height = len(page["rows"]) * HEIGHT + 40
    image = Image.new("RGB", (width + 40, height), "white")
    draw = ImageDraw.Draw(image)
    cells = []
    for row_no, row in enumerate(page["rows"], 1):
        x = 20
        y = (row_no - 1) * HEIGHT + 20
        for col in page["columns"]:
            right = x + WIDTH[col]
            draw.rectangle((x, y, right, y + HEIGHT), outline="#647775")
            content = row[col]
            if draw.textlength(content, font=font) > WIDTH[col] - 10:
                raise ValueError("cell clipped")
            draw.text((x + 5, y + 12), content, font=font, fill="black")
            box = [x, y, right, y + HEIGHT]
            if quality == "rotated":
                box = [height - y - HEIGHT, x, height - y, right]
            cells.append({"row": row_no, "field": col, "text": content, "bbox": box})
            x = right
    if quality == "rotated":
        image = image.transpose(Image.Transpose.ROTATE_270)
    elif quality == "stamp":
        draw.ellipse((width - 130, 150, width - 10, 270), outline="#b12741", width=8)
    elif quality == "blur":
        image = image.filter(ImageFilter.GaussianBlur(1.3))
    return image, cells


def render(kind: str, pages: list[dict], quality: str) -> tuple[bytes, list]:
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfdoc import PDFImageXObject, asciiBase85Decode
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    if kind in ("csv", "xlsx"):
        return _sheet(kind, pages[0]), [
            {
                "page": 1,
                "route": "spreadsheet",
                "sheet": "Quote" if kind == "xlsx" else None,
                "columns": pages[0]["columns"],
                "rows": pages[0]["rows"],
                "origins": pages[0]["origins"],
            }
        ]
    if "DevSans" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DevSans", str(font_file())))
    buf = io.BytesIO()
    pdf = Canvas(buf, pagesize=(1440, 460), invariant=1, pageCompression=1)
    refs = []
    for number, page in enumerate(pages, 1):
        native = kind == "native" or kind == "mixed" and number == 1
        lines = [
            " | ".join(row[col] for col in page["columns"]) for row in page["rows"]
        ]
        ref = {
            "page": number,
            "origins": page["origins"],
            "language": page["language"],
            "route": "native" if native else "ocr",
        }
        if native:
            pdf.setFont("DevSans", 20)
            for i, line in enumerate(lines):
                pdf.drawString(30, 408 - i * HEIGHT, line)
            ref.update(
                transcript="\n".join(lines), columns=page["columns"], rows=page["rows"]
            )
        else:
            image, cells = _raster(page, quality)
            transcript = "\n".join(
                "\t".join(row[col] for col in page["columns"]) for row in page["rows"]
            )
            ref.update(
                cells=cells,
                transcript=transcript,
                width=image.width,
                height=image.height,
                coordinate_system="pixels_top_left",
                quality=quality,
                legible=quality == "clean",
                pixel_sha256=hashlib.sha256(image.tobytes()).hexdigest(),
            )
            if kind == "photo":
                image.save(buf, format="PNG")
                return buf.getvalue(), [ref]
            pdf.setPageSize(image.size)
            pdf.drawImage(ImageReader(image), 0, 0)
        refs.append(ref)
        pdf.showPage()
    # ASCII85 payloads can accidentally contain PDF action names. Encode the
    # same lossless pixels in the unambiguous PDF ASCIIHex alphabet instead.
    for obj in pdf._doc.idToObject.values():
        if isinstance(obj, PDFImageXObject):
            payload = obj.streamContent
            if tuple(obj._filters) == ("ASCII85Decode", "FlateDecode"):
                payload = asciiBase85Decode(payload)
            elif tuple(obj._filters) != ("FlateDecode",):
                raise ValueError("unsupported raster encoding")
            obj.streamContent = payload.hex().encode("ascii") + b">"
            obj._filters = ("ASCIIHexDecode", "FlateDecode")
    pdf.save()
    return buf.getvalue(), refs


def documents(root: Path, tables: dict, check: bool) -> tuple[list, list, dict]:
    renderer = {
        "font": font_file().name,
        "font_sha256": hashlib.sha256(font_file().read_bytes()).hexdigest(),
        **{key: version(key) for key in ("pillow", "reportlab", "openpyxl")},
    }
    docs = []
    ocr = []
    latest = {(it["supplier_id"], it["sku_id"]): it for it in tables["offers"]}
    mapping = {(it["supplier_id"], it["sku_id"]): it for it in tables["mappings"]}
    if not check:
        (root / "documents").mkdir()
    for block, split in enumerate(BLOCKS):
        for index, kind in enumerate(FORMATS):
            doc_id = token("artifact", block, index)
            suffix = {"photo": "png", "csv": "csv", "xlsx": "xlsx"}.get(kind, "pdf")
            file = f"documents/{doc_id}.{suffix}"
            supplier = f"SUP-{block:02}-{index % 2}"
            pages = []
            for p in range(2 if kind in {"mixed", "scan"} else 1):
                offset = block * 250 + index * 12 + p * 6
                samples = []
                for sku in tables["catalog"][offset : offset + 5]:
                    key = supplier, sku["sku_id"]
                    samples.append((sku, mapping[key], latest[key]))
                pages.append(page_rows(block, index, samples, p))
            quality = {8: "stamp", 9: "blur", 10: "rotated"}.get(index, "clean")
            raw, refs = render(kind, pages, quality)
            checksum = hashlib.sha256(raw).hexdigest()
            target = root / file
            if check:
                if not target.is_file() or target.read_bytes() != raw:
                    raise ValueError(f"invalid rendered document {file}")
            else:
                target.write_bytes(raw)
            provenance = {
                "document_id": doc_id,
                "file": file,
                "sha256": checksum,
                "split": split,
                "supplier_id": supplier,
                "layout_template_id": f"layout-{block}-{index % 2}",
                "template_group_id": f"layout-{block}",
            }
            docs.append({**provenance, "format": kind, "pages": refs})
            ocr.extend({**provenance, **r} for r in refs if r["route"] == "ocr")
    return docs, ocr, renderer
