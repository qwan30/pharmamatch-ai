from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import posixpath
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

from pharmamatch.clients.core_internal import StaleFenceError

SCANNER_VERSION = "pm-sandbox-scanner-1.0.0"

HARD_MAX_FILE_BYTES = 26_214_400
MAX_ZIP_ENTRIES = 5_000
MAX_ZIP_UNCOMPRESSED_BYTES = 157_286_400
MAX_ZIP_RATIO = 100.0
ZIP_RATIO_MIN_BYTES = 1_048_576
MAX_PDF_PAGES = 50
MAX_CSV_ROWS = 5_000
MAX_IMAGE_PIXELS = 20_000_000
MAX_IMAGE_DECODED_BYTES = 20_971_520

EICAR_SIGNATURE = (
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
)
POLYGLOT_MARKERS = (b"%PDF-", b"PK\x03\x04", b"<script", EICAR_SIGNATURE)

PDF_MIME = "application/pdf"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CSV_MIME = "text/csv"
PNG_MIME = "image/png"
JPEG_MIME = "image/jpeg"

EXTENSION_TO_MIME = {
    ".pdf": PDF_MIME,
    ".xlsx": XLSX_MIME,
    ".csv": CSV_MIME,
    ".png": PNG_MIME,
    ".jpg": JPEG_MIME,
    ".jpeg": JPEG_MIME,
}
MACRO_EXTENSIONS = frozenset({".xlsm", ".xlsb", ".docm", ".pptm"})
SERVICE_ROOT = Path(__file__).resolve().parents[2]

PDF_DANGEROUS_PATTERNS: tuple[tuple[re.Pattern[bytes], str], ...] = (
    (re.compile(rb"/JavaScript(?![A-Za-z0-9])", re.IGNORECASE), "PDF_JAVASCRIPT"),
    (re.compile(rb"/JS(?![A-Za-z0-9])"), "PDF_JAVASCRIPT"),
    (re.compile(rb"/Launch(?![A-Za-z0-9])"), "PDF_LAUNCH"),
    (re.compile(rb"/OpenAction(?![A-Za-z0-9])"), "PDF_OPEN_ACTION"),
    (re.compile(rb"/AA(?![A-Za-z0-9])"), "PDF_ADDITIONAL_ACTION"),
    (re.compile(rb"/EmbeddedFile(?![A-Za-z0-9])"), "PDF_EMBEDDED_FILE"),
    (re.compile(rb"/RichMedia(?![A-Za-z0-9])"), "PDF_RICH_MEDIA"),
    (re.compile(rb"/XFA(?![A-Za-z0-9])"), "PDF_XFA"),
    (
        re.compile(rb"/(?:GoToR|SubmitForm|ImportData)(?![A-Za-z0-9])"),
        "PDF_EXTERNAL_ACTION",
    ),
)

PDF_HEX_ESCAPE_RE = re.compile(rb"#([0-9A-Fa-f]{2})")
PDF_PAGE_RE = re.compile(rb"/Type\s*/Page(?![sA-Za-z])")
PDF_COUNT_RE = re.compile(rb"/Count\s+(\d+)")
EXTERNAL_REL_RE = re.compile(
    rb'TargetMode\s*=\s*["\']External["\']|Target\s*=\s*["\'](?:https?://|file://|\\\\)',
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ScanOutcome:
    verdict: str
    detected_mime: str
    server_sha256: str
    size_bytes: int
    page_count: int | None
    reason_codes: list[str]
    scanner_version: str
    retryable: bool

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "detectedMime": self.detected_mime,
            "serverSha256": self.server_sha256,
            "sizeBytes": self.size_bytes,
            "pageCount": self.page_count,
            "reasonCodes": list(self.reason_codes),
            "scannerVersion": self.scanner_version,
            "retryable": self.retryable,
        }


def install_network_guard() -> None:
    def _blocked(*_args: Any, **_kwargs: Any) -> Any:
        raise PermissionError("Network access is disabled inside scanner sandbox")

    socket.socket = _blocked  # type: ignore[assignment,misc]
    socket.create_connection = _blocked  # type: ignore[assignment]
    if hasattr(socket, "socketpair"):
        socket.socketpair = _blocked  # type: ignore[assignment]


def _apply_posix_rlimits() -> None:
    if os.name == "nt":
        return
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (45, 60))
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024, 32 * 1024 * 1024))
    except (ImportError, OSError, ValueError):
        pass


def _unique_codes(codes: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for code in codes:
        if code not in seen:
            seen.add(code)
            ordered.append(code)
    return ordered


def _reject(
    *,
    detected_mime: str,
    digest: str,
    size_bytes: int,
    reasons: list[str],
    page_count: int | None = None,
) -> ScanOutcome:
    return ScanOutcome(
        verdict="REJECTED",
        detected_mime=detected_mime,
        server_sha256=digest,
        size_bytes=size_bytes,
        page_count=page_count,
        reason_codes=_unique_codes(reasons),
        scanner_version=SCANNER_VERSION,
        retryable=False,
    )


def _normalize_mime(mime: str) -> str:
    base = mime.split(";", 1)[0].strip().lower()
    if base == "image/jpg":
        return JPEG_MIME
    return base


def _mime_compatible(declared_mime: str, detected_mime: str, ext: str) -> bool:
    norm = _normalize_mime(declared_mime)
    if not norm or norm == "application/octet-stream":
        return True
    if norm == detected_mime:
        return True
    if detected_mime == CSV_MIME and ext == ".csv":
        return norm in {
            CSV_MIME,
            "application/csv",
            "text/plain",
            "application/vnd.ms-excel",
        }
    return False


def _decode_pdf_names(data: bytes) -> bytes:
    return PDF_HEX_ESCAPE_RE.sub(lambda m: bytes([int(m.group(1), 16)]), data)


def _scan_pdf(data: bytes, digest: str) -> ScanOutcome:
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        return _reject(
            detected_mime=PDF_MIME,
            digest=digest,
            size_bytes=len(data),
            reasons=["MALFORMED_PDF", "FILE_INVALID"],
        )
    if b"xref" not in data and b"/XRef" not in data:
        return _reject(
            detected_mime=PDF_MIME,
            digest=digest,
            size_bytes=len(data),
            reasons=["MALFORMED_PDF", "FILE_INVALID"],
        )

    decoded = _decode_pdf_names(data)
    reasons: list[str] = []
    if re.search(rb"/Encrypt(?![A-Za-z0-9])", decoded):
        reasons.append("ENCRYPTED_PDF")

    for pattern, code in PDF_DANGEROUS_PATTERNS:
        if pattern.search(decoded):
            reasons.append(code)

    explicit_pages = len(PDF_PAGE_RE.findall(decoded))
    declared_counts = [int(m.group(1)) for m in PDF_COUNT_RE.finditer(decoded)]
    page_count = max([explicit_pages, *declared_counts, 1])
    if page_count > MAX_PDF_PAGES:
        reasons.extend(["LIMIT_EXCEEDED", "PDF_PAGE_LIMIT"])

    if reasons:
        return _reject(
            detected_mime=PDF_MIME,
            digest=digest,
            size_bytes=len(data),
            reasons=reasons,
            page_count=page_count,
        )
    return ScanOutcome(
        verdict="CLEAN",
        detected_mime=PDF_MIME,
        server_sha256=digest,
        size_bytes=len(data),
        page_count=page_count,
        reason_codes=[],
        scanner_version=SCANNER_VERSION,
        retryable=False,
    )


def _is_unsafe_zip_path(name: str) -> bool:
    if not name or name.startswith(("/", "\\")) or ":" in name:
        return True
    normalized = posixpath.normpath(name.replace("\\", "/"))
    parts = normalized.split("/")
    return any(part == ".." for part in parts) or normalized.startswith("/")


def _scan_zip_or_xlsx(data: bytes, digest: str) -> ScanOutcome:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data), mode="r")
    except zipfile.BadZipFile:
        return _reject(
            detected_mime="application/zip",
            digest=digest,
            size_bytes=len(data),
            reasons=["MALFORMED_XLSX", "FILE_INVALID"],
        )

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            return _reject(
                detected_mime="application/zip",
                digest=digest,
                size_bytes=len(data),
                reasons=["LIMIT_EXCEEDED", "ZIP_BOMB_ENTRIES"],
            )

        names_lower = {info.filename.lower() for info in infos}
        is_ooxml = (
            "[content_types].xml" in names_lower and "xl/workbook.xml" in names_lower
        )
        detected_mime = XLSX_MIME if is_ooxml else "application/zip"

        reasons: list[str] = []
        if not is_ooxml:
            reasons.extend(["UNSUPPORTED_ARCHIVE", "UNSUPPORTED_MIME"])

        total_uncompressed = 0
        sheet_count = 0
        compressed_total = max(len(data), 1)

        for info in infos:
            member_name = info.filename
            lower_name = member_name.lower()
            if _is_unsafe_zip_path(member_name):
                reasons.extend(["PATH_TRAVERSAL", "FILE_INVALID"])
                continue
            if lower_name.startswith("xl/worksheets/sheet") and lower_name.endswith(
                ".xml"
            ):
                sheet_count += 1
            if (
                "vbaproject" in lower_name
                or "vbadata" in lower_name
                or (lower_name.startswith("xl/") and lower_name.endswith(".bin"))
            ):
                reasons.append("MACRO_DETECTED")
            if lower_name.startswith("xl/externallinks/"):
                reasons.append("EXTERNAL_LINK_DETECTED")

            entry_bytes = 0
            chunks: list[bytes] = []
            collect_text = lower_name.endswith((".xml", ".rels"))
            try:
                with zf.open(info, "r") as stream:
                    while True:
                        chunk = stream.read(65_536)
                        if not chunk:
                            break
                        entry_bytes += len(chunk)
                        total_uncompressed += len(chunk)
                        if EICAR_SIGNATURE in chunk:
                            reasons.extend(["MALWARE_DETECTED", "EICAR_SIGNATURE"])
                        if collect_text and entry_bytes <= 4 * 1024 * 1024:
                            chunks.append(chunk)
                        if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                            return _reject(
                                detected_mime=detected_mime,
                                digest=digest,
                                size_bytes=len(data),
                                reasons=["LIMIT_EXCEEDED", "ZIP_BOMB_SIZE"],
                            )
                        if entry_bytes > ZIP_RATIO_MIN_BYTES:
                            entry_ratio = entry_bytes / max(info.compress_size, 1)
                            if entry_ratio > MAX_ZIP_RATIO:
                                return _reject(
                                    detected_mime=detected_mime,
                                    digest=digest,
                                    size_bytes=len(data),
                                    reasons=["LIMIT_EXCEEDED", "ZIP_BOMB_RATIO"],
                                )
            except (zipfile.BadZipFile, RuntimeError, OSError):
                return _reject(
                    detected_mime=detected_mime,
                    digest=digest,
                    size_bytes=len(data),
                    reasons=["MALFORMED_XLSX", "FILE_INVALID"],
                )

            if collect_text and chunks:
                body = b"".join(chunks)
                lower_body = body.lower()
                if b"<!doctype" in lower_body or b"<!entity" in lower_body:
                    reasons.append("XML_BOMB_OR_XXE")
                if (
                    lower_name == "[content_types].xml"
                    and b"macroenabled" in lower_body
                ):
                    reasons.append("MACRO_DETECTED")
                if lower_name.endswith(".rels") and EXTERNAL_REL_RE.search(body):
                    reasons.append("EXTERNAL_LINK_DETECTED")

        if (
            total_uncompressed > ZIP_RATIO_MIN_BYTES
            and (total_uncompressed / compressed_total) > MAX_ZIP_RATIO
        ):
            reasons.extend(["LIMIT_EXCEEDED", "ZIP_BOMB_RATIO"])

        if reasons:
            return _reject(
                detected_mime=detected_mime,
                digest=digest,
                size_bytes=len(data),
                reasons=reasons,
                page_count=max(sheet_count, 1) if is_ooxml else None,
            )

        return ScanOutcome(
            verdict="CLEAN",
            detected_mime=XLSX_MIME,
            server_sha256=digest,
            size_bytes=len(data),
            page_count=max(sheet_count, 1),
            reason_codes=[],
            scanner_version=SCANNER_VERSION,
            retryable=False,
        )


def _png_trailing_bytes(data: bytes) -> bytes | None:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    pos = 8
    length = len(data)
    while pos + 12 <= length:
        chunk_len = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        next_pos = pos + 12 + chunk_len
        if next_pos > length:
            return None
        if chunk_type == b"IEND":
            return data[next_pos:]
        pos = next_pos
    return None


def _jpeg_trailing_bytes(data: bytes) -> bytes | None:
    idx = data.rfind(b"\xff\xd9")
    if idx == -1:
        return None
    return data[idx + 2 :]


def _has_polyglot_tail(tail: bytes) -> bool:
    if not tail:
        return False
    lower = tail.lower()
    if any(marker.lower() in lower for marker in POLYGLOT_MARKERS):
        return True
    return len(tail.strip(b"\x00\r\n ")) > 16


def _scan_image(data: bytes, detected_mime: str, digest: str) -> ScanOutcome:
    tail = (
        _png_trailing_bytes(data)
        if detected_mime == PNG_MIME
        else _jpeg_trailing_bytes(data)
    )
    if tail is None:
        return _reject(
            detected_mime=detected_mime,
            digest=digest,
            size_bytes=len(data),
            reasons=["MALFORMED_IMAGE", "FILE_INVALID"],
        )
    if _has_polyglot_tail(tail):
        return _reject(
            detected_mime=detected_mime,
            digest=digest,
            size_bytes=len(data),
            reasons=["POLYGLOT_DETECTED", "FILE_INVALID"],
        )

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            if width <= 0 or height <= 0:
                return _reject(
                    detected_mime=detected_mime,
                    digest=digest,
                    size_bytes=len(data),
                    reasons=["MALFORMED_IMAGE", "FILE_INVALID"],
                )
            pixels = width * height
            if pixels > MAX_IMAGE_PIXELS:
                return _reject(
                    detected_mime=detected_mime,
                    digest=digest,
                    size_bytes=len(data),
                    reasons=["LIMIT_EXCEEDED", "IMAGE_PIXEL_BOMB"],
                )
            channels = len(img.getbands()) or 3
            if pixels * channels > MAX_IMAGE_DECODED_BYTES:
                return _reject(
                    detected_mime=detected_mime,
                    digest=digest,
                    size_bytes=len(data),
                    reasons=["LIMIT_EXCEEDED", "IMAGE_DECODED_BUDGET"],
                )
            clean_mode = "RGB" if img.mode != "L" else "L"
            converted = img.convert(clean_mode)
            reencoded = io.BytesIO()
            save_fmt = "PNG" if detected_mime == PNG_MIME else "JPEG"
            converted.save(reencoded, format=save_fmt)
            if reencoded.tell() == 0:
                return _reject(
                    detected_mime=detected_mime,
                    digest=digest,
                    size_bytes=len(data),
                    reasons=["MALFORMED_IMAGE", "FILE_INVALID"],
                )
    except Image.DecompressionBombError:
        return _reject(
            detected_mime=detected_mime,
            digest=digest,
            size_bytes=len(data),
            reasons=["LIMIT_EXCEEDED", "IMAGE_PIXEL_BOMB"],
        )
    except (UnidentifiedImageError, OSError, ValueError):
        return _reject(
            detected_mime=detected_mime,
            digest=digest,
            size_bytes=len(data),
            reasons=["MALFORMED_IMAGE", "FILE_INVALID"],
        )

    return ScanOutcome(
        verdict="CLEAN",
        detected_mime=detected_mime,
        server_sha256=digest,
        size_bytes=len(data),
        page_count=1,
        reason_codes=[],
        scanner_version=SCANNER_VERSION,
        retryable=False,
    )


def _scan_csv(data: bytes, digest: str) -> ScanOutcome:
    if b"\x00" in data:
        return _reject(
            detected_mime="application/octet-stream",
            digest=digest,
            size_bytes=len(data),
            reasons=["UNSUPPORTED_MIME", "FILE_INVALID"],
        )
    text: str | None = None
    for encoding in ("utf-8-sig", "cp1258"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        return _reject(
            detected_mime="application/octet-stream",
            digest=digest,
            size_bytes=len(data),
            reasons=["UNSUPPORTED_ENCODING", "FILE_INVALID"],
        )
    lowered = text.lower()
    if "<script" in lowered or "<!doctype html" in lowered:
        return _reject(
            detected_mime="text/html",
            digest=digest,
            size_bytes=len(data),
            reasons=["ACTIVE_CONTENT", "UNSUPPORTED_MIME"],
        )
    non_empty_rows = 0
    try:
        reader = csv.reader(io.StringIO(text))
        for row in reader:
            if any(cell.strip() for cell in row):
                non_empty_rows += 1
                if non_empty_rows > MAX_CSV_ROWS:
                    return _reject(
                        detected_mime=CSV_MIME,
                        digest=digest,
                        size_bytes=len(data),
                        reasons=["LIMIT_EXCEEDED", "CSV_ROW_LIMIT"],
                    )
    except csv.Error:
        return _reject(
            detected_mime=CSV_MIME,
            digest=digest,
            size_bytes=len(data),
            reasons=["MALFORMED_CSV", "FILE_INVALID"],
        )
    return ScanOutcome(
        verdict="CLEAN",
        detected_mime=CSV_MIME,
        server_sha256=digest,
        size_bytes=len(data),
        page_count=1,
        reason_codes=[],
        scanner_version=SCANNER_VERSION,
        retryable=False,
    )


def scan_bytes(
    *,
    data: bytes,
    filename: str,
    declared_mime: str,
    max_bytes: int = HARD_MAX_FILE_BYTES,
) -> ScanOutcome:
    size_bytes = len(data)
    digest = hashlib.sha256(data).hexdigest()
    effective_max = min(max(max_bytes, 1), HARD_MAX_FILE_BYTES)

    if size_bytes == 0:
        return _reject(
            detected_mime="application/octet-stream",
            digest=digest,
            size_bytes=0,
            reasons=["EMPTY_FILE", "FILE_INVALID"],
        )
    if size_bytes > effective_max:
        return _reject(
            detected_mime="application/octet-stream",
            digest=digest,
            size_bytes=size_bytes,
            reasons=["LIMIT_EXCEEDED", "FILE_TOO_LARGE"],
        )
    if EICAR_SIGNATURE in data:
        return _reject(
            detected_mime="application/octet-stream",
            digest=digest,
            size_bytes=size_bytes,
            reasons=["MALWARE_DETECTED", "EICAR_SIGNATURE"],
        )
    if data.startswith(
        (b"MZ", b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xcf\xfa\xed\xfe", b"#!")
    ):
        return _reject(
            detected_mime="application/x-executable",
            digest=digest,
            size_bytes=size_bytes,
            reasons=["MALWARE_DETECTED", "EXECUTABLE_CONTENT"],
        )

    ext = Path(filename).suffix.lower()
    if ext in MACRO_EXTENSIONS:
        return _reject(
            detected_mime=declared_mime or "application/octet-stream",
            digest=digest,
            size_bytes=size_bytes,
            reasons=["MACRO_DETECTED", "UNSUPPORTED_EXTENSION"],
        )
    if ext and ext not in EXTENSION_TO_MIME:
        return _reject(
            detected_mime=declared_mime or "application/octet-stream",
            digest=digest,
            size_bytes=size_bytes,
            reasons=["UNSUPPORTED_EXTENSION", "FILE_INVALID"],
        )

    if data.startswith((b"Rar!", b"7z\xbc\xaf\x27\x1c", b"\x1f\x8b", b"BZh")):
        return _reject(
            detected_mime="application/octet-stream",
            digest=digest,
            size_bytes=size_bytes,
            reasons=["UNSUPPORTED_ARCHIVE", "UNSUPPORTED_MIME"],
        )

    if data.startswith(b"%PDF-"):
        outcome = _scan_pdf(data, digest)
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        outcome = _scan_image(data, PNG_MIME, digest)
    elif data.startswith(b"\xff\xd8\xff"):
        outcome = _scan_image(data, JPEG_MIME, digest)
    elif data.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        outcome = _scan_zip_or_xlsx(data, digest)
    else:
        outcome = _scan_csv(data, digest)

    mismatch_reasons: list[str] = []
    if (
        ext
        and ext in EXTENSION_TO_MIME
        and EXTENSION_TO_MIME[ext] != outcome.detected_mime
    ):
        mismatch_reasons.append("MIME_MISMATCH")
    if not _mime_compatible(declared_mime, outcome.detected_mime, ext):
        mismatch_reasons.append("MIME_MISMATCH")

    if mismatch_reasons:
        return _reject(
            detected_mime=outcome.detected_mime,
            digest=digest,
            size_bytes=size_bytes,
            reasons=[*outcome.reason_codes, *mismatch_reasons],
            page_count=outcome.page_count,
        )
    return outcome


def _scrubbed_env(temp_dir: str) -> dict[str, str]:
    env: dict[str, str] = {
        "PYTHONPATH": str(SERVICE_ROOT),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": temp_dir,
        "TEMP": temp_dir,
        "TMP": temp_dir,
    }
    if os.name == "nt":
        for key in ("SYSTEMROOT", "WINDIR"):
            value = os.environ.get(key)
            if value:
                env[key] = value
    return env


def scan_bytes_isolated(
    *,
    data: bytes,
    filename: str,
    declared_mime: str,
    max_bytes: int = HARD_MAX_FILE_BYTES,
    abort_event: threading.Event | None = None,
    timeout_seconds: float = 60.0,
) -> ScanOutcome:
    if abort_event is not None and abort_event.is_set():
        raise StaleFenceError("Scan aborted before subprocess start")

    with tempfile.TemporaryDirectory(prefix="pm-scan-") as temp_dir:
        cmd = [
            sys.executable,
            "-m",
            "pharmamatch.security.sandbox_scanner",
            "--stdin",
            "--filename",
            filename,
            "--declared-mime",
            declared_mime,
            "--max-bytes",
            str(max_bytes),
        ]
        proc = subprocess.Popen(
            cmd,
            shell=False,
            cwd=str(SERVICE_ROOT),
            env=_scrubbed_env(temp_dir),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        def _feed_stdin() -> None:
            if proc.stdin is None:
                return
            try:
                proc.stdin.write(data)
                proc.stdin.flush()
            except OSError:
                pass
            finally:
                try:
                    proc.stdin.close()
                except OSError:
                    pass

        feeder = threading.Thread(target=_feed_stdin, daemon=True)
        feeder.start()
        deadline = time.monotonic() + timeout_seconds
        try:
            while proc.poll() is None:
                if abort_event is not None and abort_event.is_set():
                    proc.kill()
                    proc.wait(timeout=5)
                    raise StaleFenceError("Scan aborted due to stale fence")
                if time.monotonic() > deadline:
                    proc.kill()
                    proc.wait(timeout=5)
                    return ScanOutcome(
                        verdict="FAILED",
                        detected_mime="application/octet-stream",
                        server_sha256=hashlib.sha256(data).hexdigest(),
                        size_bytes=len(data),
                        page_count=None,
                        reason_codes=["SCAN_TIMEOUT"],
                        scanner_version=SCANNER_VERSION,
                        retryable=True,
                    )
                time.sleep(0.02)

            feeder.join(timeout=2.0)
            stdout_bytes = proc.stdout.read() if proc.stdout is not None else b""
            if proc.stderr is not None:
                proc.stderr.read()
            if proc.returncode != 0:
                return ScanOutcome(
                    verdict="FAILED",
                    detected_mime="application/octet-stream",
                    server_sha256=hashlib.sha256(data).hexdigest(),
                    size_bytes=len(data),
                    page_count=None,
                    reason_codes=["SCAN_SANDBOX_ERROR"],
                    scanner_version=SCANNER_VERSION,
                    retryable=True,
                )
            parsed: dict[str, Any] = json.loads(stdout_bytes.decode("utf-8"))
            return ScanOutcome(
                verdict=str(parsed["verdict"]),
                detected_mime=str(parsed["detectedMime"]),
                server_sha256=str(parsed["serverSha256"]),
                size_bytes=int(parsed["sizeBytes"]),
                page_count=(
                    int(parsed["pageCount"])
                    if parsed["pageCount"] is not None
                    else None
                ),
                reason_codes=[str(x) for x in parsed["reasonCodes"]],
                scanner_version=str(parsed["scannerVersion"]),
                retryable=bool(parsed["retryable"]),
            )
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)


def _cli() -> int:
    install_network_guard()
    _apply_posix_rlimits()
    parser = argparse.ArgumentParser(prog="sandbox_scanner")
    parser.add_argument("--file")
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("--filename", required=True)
    parser.add_argument("--declared-mime", default="")
    parser.add_argument("--max-bytes", type=int, default=HARD_MAX_FILE_BYTES)
    args = parser.parse_args()
    if args.stdin:
        raw = sys.stdin.buffer.read()
    elif args.file:
        raw = Path(args.file).read_bytes()
    else:
        raise ValueError("Either --stdin or --file is required")
    outcome = scan_bytes(
        data=raw,
        filename=args.filename,
        declared_mime=args.declared_mime,
        max_bytes=args.max_bytes,
    )
    sys.stdout.write(json.dumps(outcome.to_json_dict()))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
