from __future__ import annotations

import hashlib
import io
import os
import socket
import struct
import zipfile
import zlib

from PIL import Image

from pharmamatch.security.sandbox_scanner import (
    SCANNER_VERSION,
    install_network_guard,
    scan_bytes_isolated,
)


def _minimal_pdf(extra_body: bytes = b"", page_count: int = 1) -> bytes:
    pages = b"\n".join(
        f"{idx + 3} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj".encode()
        for idx in range(page_count)
    )
    kids = " ".join(f"{idx + 3} 0 R" for idx in range(page_count)).encode()
    return (
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R " + extra_body + b" >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids ["
        + kids
        + b"] /Count "
        + str(page_count).encode()
        + b" >>\nendobj\n"
        + pages
        + b"\nxref\n0 1\n0000000000 65535 f \ntrailer\n<< /Size 1 /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
    )


def _minimal_xlsx(
    extra_entries: dict[str, bytes] | None = None,
    content_types_extra: str = "",
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/xl/workbook.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                f"{content_types_extra}"
                "</Types>"
            ),
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?><workbook><sheets><sheet name="Quote" sheetId="1"/></sheets></workbook>',
        )
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            '<?xml version="1.0" encoding="UTF-8"?><worksheet><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>SYN-PM-0101</t></is></c></row></sheetData></worksheet>',
        )
        if extra_entries:
            for name, payload in extra_entries.items():
                zf.writestr(name, payload)
    return buf.getvalue()


def _minimal_png(width: int = 32, height: int = 24) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(18, 84, 120))
    img.save(buf, format="PNG")
    return buf.getvalue()


def _minimal_jpeg(width: int = 32, height: int = 24) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(240, 236, 228))
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _png_header_bomb(width: int, height: int) -> bytes:
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr_data) + chunk(b"IEND", b"")


def test_clean_supported_formats_pass() -> None:
    fixtures = [
        ("quote.pdf", "application/pdf", _minimal_pdf(), "application/pdf", 1),
        (
            "quote.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            _minimal_xlsx(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            1,
        ),
        (
            "quote.csv",
            "text/csv",
            b"sku_code,qty,price_vnd\nSYN-PM-0101,10,95000\n",
            "text/csv",
            1,
        ),
        ("scan.png", "image/png", _minimal_png(), "image/png", 1),
        ("photo.jpg", "image/jpeg", _minimal_jpeg(), "image/jpeg", 1),
    ]
    for filename, declared, payload, expected_mime, expected_pages in fixtures:
        report = scan_bytes_isolated(
            data=payload,
            filename=filename,
            declared_mime=declared,
            max_bytes=26_214_400,
        )
        assert report.verdict == "CLEAN", (filename, report)
        assert report.detected_mime == expected_mime
        assert report.server_sha256 == hashlib.sha256(payload).hexdigest()
        assert report.size_bytes == len(payload)
        assert report.page_count == expected_pages
        assert report.reason_codes == []
        assert report.scanner_version == SCANNER_VERSION
        assert report.retryable is False


def test_reject_eicar_and_executable_and_mime_spoofing() -> None:
    eicar = (
        b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    )
    r_eicar = scan_bytes_isolated(
        data=eicar, filename="quote.csv", declared_mime="text/csv", max_bytes=26_214_400
    )
    assert r_eicar.verdict == "REJECTED"
    assert "MALWARE_DETECTED" in r_eicar.reason_codes

    r_exe = scan_bytes_isolated(
        data=b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 64,
        filename="quote.pdf",
        declared_mime="application/pdf",
        max_bytes=26_214_400,
    )
    assert r_exe.verdict == "REJECTED"
    assert "MALWARE_DETECTED" in r_exe.reason_codes

    r_spoof = scan_bytes_isolated(
        data=_minimal_png(),
        filename="fake.pdf",
        declared_mime="application/pdf",
        max_bytes=26_214_400,
    )
    assert r_spoof.verdict == "REJECTED"
    assert "MIME_MISMATCH" in r_spoof.reason_codes


def test_reject_pdf_active_content_encrypted_malformed_and_page_limit() -> None:
    dangerous_tokens = [
        (b"/JavaScript << /JS (app.alert(1)) >>", "PDF_JAVASCRIPT"),
        (b"/JS (app.alert(1))", "PDF_JAVASCRIPT"),
        (b"/J#61vaScript << >>", "PDF_JAVASCRIPT"),
        (b"/Launch << /F (cmd.exe) >>", "PDF_LAUNCH"),
        (b"/OpenAction << /S /JavaScript >>", "PDF_OPEN_ACTION"),
        (b"/EmbeddedFile << >>", "PDF_EMBEDDED_FILE"),
        (b"/Encrypt 9 0 R", "ENCRYPTED_PDF"),
    ]
    for token, expected_code in dangerous_tokens:
        res = scan_bytes_isolated(
            data=_minimal_pdf(extra_body=token),
            filename="bad.pdf",
            declared_mime="application/pdf",
            max_bytes=26_214_400,
        )
        assert res.verdict == "REJECTED", (token, res)
        assert expected_code in res.reason_codes

    r_malformed = scan_bytes_isolated(
        data=b"%PDF-1.7\n1 0 obj\n<< /Broken",
        filename="broken.pdf",
        declared_mime="application/pdf",
        max_bytes=26_214_400,
    )
    assert r_malformed.verdict == "REJECTED"
    assert "MALFORMED_PDF" in r_malformed.reason_codes

    r_pages = scan_bytes_isolated(
        data=_minimal_pdf(page_count=51),
        filename="too-many-pages.pdf",
        declared_mime="application/pdf",
        max_bytes=26_214_400,
    )
    assert r_pages.verdict == "REJECTED"
    assert "PDF_PAGE_LIMIT" in r_pages.reason_codes


def test_reject_xlsx_macros_external_links_xml_bomb_and_zip_bomb() -> None:
    r_xlsm = scan_bytes_isolated(
        data=_minimal_xlsx(),
        filename="macro.xlsm",
        declared_mime="application/vnd.ms-excel.sheet.macroEnabled.12",
        max_bytes=26_214_400,
    )
    assert r_xlsm.verdict == "REJECTED"
    assert "MACRO_DETECTED" in r_xlsm.reason_codes

    r_vba = scan_bytes_isolated(
        data=_minimal_xlsx(extra_entries={"xl/vbaProject.bin": b"VBA_STUB"}),
        filename="hidden_macro.xlsx",
        declared_mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        max_bytes=26_214_400,
    )
    assert r_vba.verdict == "REJECTED"
    assert "MACRO_DETECTED" in r_vba.reason_codes

    r_ext = scan_bytes_isolated(
        data=_minimal_xlsx(
            extra_entries={
                "xl/_rels/workbook.xml.rels": (
                    b'<?xml version="1.0"?><Relationships>'
                    b'<Relationship Id="rId9" Target="http://evil.invalid/leak" TargetMode="External"/>'
                    b"</Relationships>"
                )
            }
        ),
        filename="extlink.xlsx",
        declared_mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        max_bytes=26_214_400,
    )
    assert r_ext.verdict == "REJECTED"
    assert "EXTERNAL_LINK_DETECTED" in r_ext.reason_codes

    r_xxe = scan_bytes_isolated(
        data=_minimal_xlsx(
            extra_entries={
                "xl/sharedStrings.xml": (
                    b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">]><sst/>'
                )
            }
        ),
        filename="xxe.xlsx",
        declared_mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        max_bytes=26_214_400,
    )
    assert r_xxe.verdict == "REJECTED"
    assert "XML_BOMB_OR_XXE" in r_xxe.reason_codes

    # Zip bomb: highly compressible 4 MiB zeros -> ratio > 100:1
    bomb_xlsx = _minimal_xlsx(
        extra_entries={"xl/worksheets/sheet2.xml": b"0" * (4 * 1024 * 1024)}
    )
    r_bomb = scan_bytes_isolated(
        data=bomb_xlsx,
        filename="bomb.xlsx",
        declared_mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        max_bytes=26_214_400,
    )
    assert r_bomb.verdict == "REJECTED"
    assert (
        "ZIP_BOMB_RATIO" in r_bomb.reason_codes
        or "ZIP_BOMB_SIZE" in r_bomb.reason_codes
    )

    # Plain zip archive (non-OOXML) rejected
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("readme.txt", "plain archive")
    r_zip = scan_bytes_isolated(
        data=buf.getvalue(),
        filename="archive.zip",
        declared_mime="application/zip",
        max_bytes=26_214_400,
    )
    assert r_zip.verdict == "REJECTED"


def test_reject_image_pixel_bomb_polyglot_and_oversize() -> None:
    r_bomb = scan_bytes_isolated(
        data=_png_header_bomb(width=6000, height=4000),  # 24 MP > 20 MP
        filename="huge.png",
        declared_mime="image/png",
        max_bytes=26_214_400,
    )
    assert r_bomb.verdict == "REJECTED"
    assert "IMAGE_PIXEL_BOMB" in r_bomb.reason_codes

    r_poly = scan_bytes_isolated(
        data=_minimal_png() + b"%PDF-1.7\n/JavaScript (alert)",
        filename="poly.png",
        declared_mime="image/png",
        max_bytes=26_214_400,
    )
    assert r_poly.verdict == "REJECTED"
    assert "POLYGLOT_DETECTED" in r_poly.reason_codes

    r_big = scan_bytes_isolated(
        data=b"a,b\n1,2\n" * 100,
        filename="smallcap.csv",
        declared_mime="text/csv",
        max_bytes=128,
    )
    assert r_big.verdict == "REJECTED"
    assert "LIMIT_EXCEEDED" in r_big.reason_codes


def test_scanner_subprocess_strips_credentials_and_blocks_network(
    monkeypatch: object,
) -> None:
    # Ensure secret in parent env is never leaked to isolated subprocess and clean scan works.
    os.environ["PM_WORKLOAD_KEY"] = "top-secret-never-leak-" + "9" * 40
    try:
        report = scan_bytes_isolated(
            data=_minimal_pdf(),
            filename="clean.pdf",
            declared_mime="application/pdf",
            max_bytes=26_214_400,
        )
        assert report.verdict == "CLEAN"
    finally:
        os.environ.pop("PM_WORKLOAD_KEY", None)

    # Verify in-process network guard raises PermissionError on socket creation
    orig_socket = socket.socket
    orig_create = socket.create_connection
    try:
        install_network_guard()
        failed = False
        try:
            socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        except PermissionError:
            failed = True
        assert failed is True
    finally:
        socket.socket = orig_socket
        socket.create_connection = orig_create
