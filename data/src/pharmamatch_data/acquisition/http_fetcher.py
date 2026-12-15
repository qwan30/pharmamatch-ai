"""Public HTTP and manual-export acquisition adapters for DP_SOURCE_MODE=real."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import sleep
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from pharmamatch_data.sources import Source, authorize

MAX_BYTES = 25 * 1024 * 1024
USER_AGENT = "PharmaMatch-DataPipeline/1.0 (+public-catalog-research)"
_CAPTCHA_RE = re.compile(
    r"captcha|cf-turnstile|g-recaptcha|hcaptcha|verify you are human|challenge-platform",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SECRET_RE = re.compile(r"(?:api[_-]?key|password|secret|token)\s*[:=]\s*\S+", re.IGNORECASE)
_FORMAT_MIME_TOKENS: dict[str, tuple[str, ...]] = {
    "json": ("application/json", "text/json", "application/problem+json"),
    "html": ("text/html", "application/xhtml+xml"),
    "csv": ("text/csv", "text/plain", "application/csv"),
    "pdf": ("application/pdf",),
    "jpg": ("image/jpeg",),
    "png": ("image/png",),
}
_IMAGE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")


def _detect_format(payload: bytes, mime: str, source_url: str) -> str:
    clean_mime = mime.split(";", 1)[0].strip().lower()
    if payload.startswith(b"%PDF-"):
        return "pdf"
    if payload.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if payload.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if payload.startswith((b"MZ", b"PK\x03\x04")):
        raise ValueError("blocked archive or executable payload")
    for fmt, mimes in _FORMAT_MIME_TOKENS.items():
        if clean_mime in mimes:
            if fmt == "json":
                stripped = payload.lstrip()
                if stripped.startswith((b"{", b"[")):
                    return "json"
            else:
                return fmt
    stripped = payload.lstrip()
    if stripped.startswith((b"{", b"[")):
        return "json"
    if stripped[:64].lower().startswith((b"<!doctype", b"<html")):
        return "html"
    ext = Path(urlsplit(source_url).path).suffix.lstrip(".").lower()
    if ext == "jpeg":
        ext = "jpg"
    if ext in _FORMAT_MIME_TOKENS:
        return ext
    return "html" if b"<table" in payload[:8192].lower() else "csv"


def _scan_text_hygiene(payload: bytes) -> None:
    if len(payload) > MAX_BYTES or not payload:
        raise ValueError("empty or oversize payload")
    if payload.startswith((b"MZ", b"PK\x03\x04", b"%PDF-")) and not payload.startswith(b"%PDF-"):
        raise ValueError("unsupported binary format")
    if payload.startswith(_IMAGE_MAGIC) or payload.startswith(b"%PDF-"):
        return
    if b"\x00" in payload:
        raise ValueError("binary NUL byte in text payload")
    text = payload.decode("utf-8", errors="replace")
    if _CAPTCHA_RE.search(text[:16384]):
        raise PermissionError("origin returned CAPTCHA or bot verification challenge")
    if _SECRET_RE.search(text):
        raise ValueError("payload rejected due to secret-like token")


def _validate_url(source: Source, target_url: str) -> str:
    parsed = urlsplit(target_url.strip())
    host = (parsed.hostname or "").lower()
    allowed = {h.lower() for h in source.allowed_hosts}
    if parsed.scheme != "https" or not host or host not in allowed:
        raise PermissionError("target host denied by source allowlist")
    return target_url


def fetch_public_http(
    source: Source,
    *,
    url: str | None = None,
    timeout_seconds: float = 20.0,
    max_attempts: int = 3,
    wait: Callable[[float], Any] = sleep,
    transport: httpx.BaseTransport | None = None,
) -> tuple[bytes, str, str, str]:
    """Fetch a public source URL once authorized, refusing redirects, auth walls, and CAPTCHAs."""
    authorize(source, "fetch", mode="real")
    target = url or source.landing_url
    if not target:
        raise ValueError(f"source {source.source_id} has no landing_url")
    safe_url = _validate_url(source, target)

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json,text/html,text/csv,*/*"}
    last_error: Exception | None = None
    for attempt in range(max_attempts):
        try:
            with httpx.Client(
                timeout=timeout_seconds,
                follow_redirects=False,
                trust_env=False,
                transport=transport,
            ) as client:
                resp = client.get(safe_url, headers=headers)
        except httpx.TimeoutException:
            last_error = TimeoutError("public HTTP timeout")
        except httpx.HTTPError as exc:
            last_error = RuntimeError(f"public HTTP transport error: {type(exc).__name__}")
        else:
            if resp.status_code in (301, 302, 303, 307, 308):
                raise PermissionError(f"unauthorized redirect ({resp.status_code})")
            if resp.status_code in (401, 403):
                raise PermissionError(f"origin denied access ({resp.status_code})")
            if resp.status_code == 429 or 500 <= resp.status_code < 600:
                retry_hdr = resp.headers.get("Retry-After", "").strip()
                delay = (
                    min(5.0, float(retry_hdr))
                    if retry_hdr.isdigit()
                    else min(5.0, float(2**attempt))
                )
                last_error = TimeoutError(f"transient HTTP {resp.status_code}")
                if attempt < max_attempts - 1:
                    wait(delay)
                continue
            if not resp.is_success:
                raise ValueError(f"unexpected HTTP {resp.status_code}")

            body = resp.content
            _scan_text_hygiene(body)
            mime = (
                resp.headers.get("Content-Type", "application/octet-stream")
                .split(";", 1)[0]
                .strip()
            )
            fmt = _detect_format(body, mime, safe_url)
            if fmt not in source.format_allowlist:
                raise ValueError(f"format {fmt!r} not in source format_allowlist")
            return body, mime or "application/octet-stream", fmt, safe_url

        if attempt < max_attempts - 1:
            wait(min(5.0, float(2**attempt)))

    assert last_error is not None
    raise last_error


def store_real_artifact(
    source: Source,
    *,
    payload: bytes,
    mime: str,
    fmt: str,
    source_url: str,
    dest_dir: Path,
) -> dict[str, Any]:
    """Persist verified raw fetched bytes and an immutable receipt under artifacts/data/real."""
    digest = hashlib.sha256(payload).hexdigest()
    acq_id = str(uuid4())
    raw_rel = f"raw/{source.source_id}/{digest[:24]}.{fmt}"
    raw_path = (dest_dir / raw_rel).resolve()
    root_resolved = dest_dir.resolve()
    if not raw_path.is_relative_to(root_resolved):
        raise ValueError("untrusted destination path")
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if not raw_path.exists():
        raw_path.write_bytes(payload)
    elif hashlib.sha256(raw_path.read_bytes()).hexdigest() != digest:
        raise ValueError("existing raw blob integrity mismatch")

    receipt = {
        "acquisition_id": acq_id,
        "source_id": source.source_id,
        "registry_version": source.registry_version,
        "source_url": source_url,
        "content_sha256": digest,
        "byte_size": len(payload),
        "mime": mime,
        "format": fmt,
        "raw_rel_path": raw_rel,
        "acquired_at": datetime.now(UTC).isoformat(),
        "data_classification": source.sensitivity,
        "adapter_version": source.adapter_version,
    }
    receipt_path = root_resolved / "receipts" / source.source_id / f"{acq_id}.json"
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    return receipt


def ingest_manual_export(
    source: Source,
    *,
    export_dir: Path,
    dest_dir: Path,
    max_files: int = 500,
) -> list[dict[str, Any]]:
    """Verify and ingest a local manual export folder (e.g. MC-OCR) cleanly into raw storage."""
    authorize(source, "local_process", mode="real")
    base = export_dir.resolve()
    if not base.is_dir() or export_dir.is_symlink():
        raise ValueError("export_dir must be a non-symlink directory")

    receipts: list[dict[str, Any]] = []
    candidates = sorted(p for p in base.rglob("*") if p.is_file())[:max_files]
    for path in candidates:
        if path.is_symlink():
            raise ValueError(f"symlink rejected: {path.name}")
        resolved = path.resolve()
        if not resolved.is_relative_to(base):
            raise ValueError(f"path traversal rejected: {path.name}")
        size = resolved.stat().st_size
        if size <= 0 or size > MAX_BYTES:
            raise ValueError(f"invalid file size for {path.name}")
        ext = resolved.suffix.lstrip(".").lower()
        if ext == "jpeg":
            ext = "jpg"
        if ext not in source.format_allowlist:
            continue
        payload = resolved.read_bytes()
        _scan_text_hygiene(payload)
        if ext == "csv" and re.search(
            r"(?:^|,)[=+\-@]", payload.decode("utf-8", errors="replace"), re.MULTILINE
        ):
            raise ValueError(f"formula injection rejected in {path.name}")
        if ext in ("csv", "json") and _EMAIL_RE.search(payload.decode("utf-8", errors="replace")):
            raise ValueError(f"email/PII pattern rejected in {path.name}")
        mime = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
        receipts.append(
            store_real_artifact(
                source,
                payload=payload,
                mime=mime,
                fmt=ext,
                source_url=f"manual_export://{source.source_id}/{resolved.relative_to(base).as_posix()}",
                dest_dir=dest_dir,
            )
        )
    if not receipts:
        raise ValueError(f"no allowed files found under {export_dir}")
    return receipts


def default_real_store() -> Path:
    return Path(os.getenv("DP_REAL_STORE", "artifacts/data/real"))
