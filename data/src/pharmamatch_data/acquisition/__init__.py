"""Offline source intake using immutable, scoped Bronze objects."""

import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import AwareDatetime, Field

from pharmamatch_data.acquisition.transport import MAX_BYTES
from pharmamatch_data.sources import ROOT, Contract, Source, authorize, load_registry


class Receipt(Contract):
    acquisition_id: str = Field(pattern="^[a-f0-9]{32}$")
    source_id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    registry_version: int = Field(ge=1)
    source_url: str
    observed_at: AwareDatetime
    acquisition_method: Literal["fixture"] = "fixture"
    operator: Literal["synthetic_runner"] = "synthetic_runner"
    content_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    size_bytes: int = Field(gt=0, le=MAX_BYTES)
    raw_object_uri: str
    scanner_version: str
    media_type: Literal["text/csv"] = "text/csv"
    schema_version: Literal["v1"] = "v1"
    data_classification: Literal["SYNTHETIC"] = "SYNTHETIC"


def plan_acquisition(source: Source, interval: str) -> dict:
    start, end = (date.fromisoformat(part) for part in interval.split("/"))
    if end < start or (end - start).days > 365:
        raise ValueError("expected a bounded, ordered date interval")
    try:
        authorize(source, "fetch")
        authorize(source, "local_process")
    except PermissionError:
        allowed = False
    else:
        allowed = True
    return {
        "source_id": source.source_id,
        "interval": interval,
        "allowed": allowed,
        "reason": "fixture_only" if allowed else "blocked_permission",
        "mode": "dry_run",
        "network_requests": 0,
        "cost_vnd": 0,
    }


def _scan(raw: bytes, digest: str) -> str:
    with tempfile.TemporaryDirectory(prefix="source-scan-") as tmp:
        env = {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "TEMP": tmp,
            "TMP": tmp,
            "TMPDIR": tmp,
        }
        for name in ("SYSTEMROOT", "WINDIR"):
            if os.getenv(name):
                env[name] = os.environ[name]
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pharmamatch.security.sandbox_scanner",
                    "--stdin",
                    "--filename",
                    "input.csv",
                    "--declared-mime",
                    "text/csv",
                ],
                input=raw,
                cwd=ROOT / "services/ai",
                env=env,
                capture_output=True,
                timeout=60,
                check=True,
            )
            outcome = json.loads(proc.stdout)
        except (subprocess.SubprocessError, OSError, ValueError):
            raise RuntimeError("WP03 scanner unavailable, input quarantined") from None
        if (
            outcome.get("verdict") != "CLEAN"
            or outcome.get("detectedMime") != "text/csv"
            or outcome.get("serverSha256") != digest
        ):
            raise ValueError("quarantined by WP03 scanner")
    return outcome["scannerVersion"]


_SENSITIVE = re.compile(
    r"@|://|\b(?:patient|bệnh nhân|secret|password|token|api[_-]?key)\b"
    r"|(?:\+84|0)(?:[ .-]?\d){9,10}\b",
    re.IGNORECASE,
)


def _check_text(raw: bytes) -> None:
    try:
        for row in csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True):
            if any(
                _SENSITIVE.search(cell) or cell.lstrip().startswith(("=", "+", "-", "@"))
                for cell in row
            ):
                raise ValueError("quarantined pending privacy or formula review")
    except (csv.Error, UnicodeError):
        raise ValueError("invalid CSV encoding or syntax") from None


def _scoped(store: Path, relative: str) -> Path:
    store_path = Path(store)
    current_store = Path(os.path.abspath(store_path))
    while True:
        if current_store.is_symlink() or current_store.is_junction():
            raise ValueError("untrusted storage path")
        if current_store.parent == current_store:
            break
        current_store = current_store.parent
    root = store_path.resolve()
    relative_path = Path(relative)
    if (
        not relative_path.parts
        or relative_path.is_absolute()
        or relative_path.drive
        or any(
            part in {"", ".", ".."} for part in relative_path.parts
        )
    ):
        raise ValueError("untrusted storage path")
    candidate = root.joinpath(*relative_path.parts)
    if not candidate.is_relative_to(root):
        raise ValueError("untrusted storage path")
    current = candidate
    while True:
        if current.is_symlink() or current.is_junction():
            raise ValueError("untrusted storage path")
        if current == root:
            break
        current = current.parent
    return candidate


def _put_immutable(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        tmp = Path(temporary.name)
        temporary.write(raw)
        temporary.flush()
        os.fsync(temporary.fileno())
    try:
        os.link(tmp, path)
    except FileExistsError:
        if path.stat().st_size != len(raw) or path.read_bytes() != raw:
            raise ValueError("immutable object integrity mismatch") from None
    finally:
        tmp.unlink()


def intake(source: Source, path: Path, store: Path, *, source_url: str | None = None) -> Receipt:
    authorize(source, "fetch")
    authorize(source, "local_process")
    expected = "fixture://" + source.source_id
    if source.landing_url != expected or source_url not in (None, expected):
        raise PermissionError("source URL is not authorized")
    if path.suffix.lower() != ".csv" or path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular CSV fixture")
    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("invalid intake size")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("invalid intake size")
    digest = hashlib.sha256(raw).hexdigest()
    scanner = _scan(raw, digest)
    _check_text(raw)
    if digest != source.fixture_sha256:
        raise ValueError("unapproved fixture checksum")
    receipt = Receipt(
        acquisition_id=uuid4().hex,
        source_id=source.source_id,
        registry_version=source.registry_version,
        source_url=expected,
        observed_at=datetime.now(UTC),
        content_sha256=digest,
        size_bytes=len(raw),
        raw_object_uri=f"bronze/{source.source_id}/{digest}/original.csv",
        scanner_version=scanner,
    )
    authorize(source, "local_process")
    _put_immutable(_scoped(store, receipt.raw_object_uri), raw)
    _put_immutable(
        _scoped(store, f"receipts/{receipt.source_id}/{receipt.acquisition_id}.json"),
        receipt.model_dump_json().encode(),
    )
    return receipt


def read_verified(receipt: Receipt, store: Path) -> str:
    source = load_registry().get(receipt.source_id)
    if source is None:
        raise PermissionError("unknown source")
    authorize(source, "local_process")
    if (
        receipt.registry_version != source.registry_version
        or receipt.source_url != source.landing_url
        or receipt.content_sha256 != source.fixture_sha256
        or receipt.raw_object_uri
        != f"bronze/{source.source_id}/{source.fixture_sha256}/original.csv"
    ):
        raise ValueError("source provenance mismatch")
    path = _scoped(store, f"receipts/{source.source_id}/{receipt.acquisition_id}.json")
    if Receipt.model_validate_json(path.read_bytes()) != receipt:
        raise ValueError("receipt integrity mismatch")
    obj = _scoped(store, receipt.raw_object_uri)
    with obj.open("rb") as stream:
        raw = stream.read(receipt.size_bytes + 1)
    if len(raw) != receipt.size_bytes or hashlib.sha256(raw).hexdigest() != receipt.content_sha256:
        raise ValueError("source integrity mismatch")
    return raw.decode("utf-8-sig")
