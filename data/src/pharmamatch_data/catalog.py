"""Offline catalog preflight for pinned synthetic evidence. No operational client."""

import csv
import io
import json
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from .control import IntegrityError, canonical, sha
from .history import recover
from .normalization import record_digest

SANDBOX = "synthetic-local"
MAX_BYTES = 2 << 20
MAX_ROWS = 5000


def _csv(fields):
    buf = io.StringIO(newline="")
    csv.writer(buf).writerow(fields)
    return buf.getvalue().encode("utf-8")


HEADER = _csv(
    (
        "skuCode",
        "brand",
        "genericName",
        "familyCode",
        "manufacturerCode",
        "dosageForm",
        "route",
        "releaseType",
        "provenance",
        "status",
        "components",
        "pack",
        "identifiers",
    )
)


def parts(rows):
    chunk = []
    size = len(HEADER)
    for row in rows:
        if len(row) + len(HEADER) > MAX_BYTES:
            raise ValueError("single draft exceeds Go import limit")
        if size + len(row) > MAX_BYTES or len(chunk) == MAX_ROWS:
            yield chunk
            chunk = []
            size = len(HEADER)
        chunk.append(row)
        size += len(row)
    if chunk:
        yield chunk


def _safe_text(value):
    if not isinstance(value, str) or not 0 < len(value) <= 160:
        return False
    normalized = unicodedata.normalize("NFKC", value).strip().upper()
    return (
        normalized not in {"", "UNKNOWN", "NOT_APPLICABLE"}
        and normalized[0] not in "=+-@"
        and not any(unicodedata.category(c).startswith("C") for c in value)
    )


def _draft(row):
    fields = (
        "sku_id",
        "product_name",
        "manufacturer_id",
        "manufacturer_name",
        "ingredient",
        "strength",
        "form",
        "route",
        "release_type",
        "pack_text",
        "registration_id",
    )
    if not all(_safe_text(row[k]) for k in fields):
        return None
    if not (
        row["status"] == "GRANTED"
        and row["identity_status"] == "VERIFIED"
        and row["decision_date"]
        and row["effective_date"]
        and row["observed_at"]
        and row["decision_date"] <= row["effective_date"] <= row["observed_at"].date()
        and row["source_id"] == "synthetic_registration"
        and row["record_hash"] == record_digest(row)
        and re.fullmatch(r"SYN-[A-Z0-9._/-]{1,76}", row["sku_id"])
        and re.fullmatch(r"[A-Z0-9][A-Z0-9._/-]{0,79}", row["manufacturer_id"])
        and row["unit"] == "BOX"
        and row["form"] == "tablet"
        and row["route"] == "oral"
        and row["release_type"] == "immediate"
    ):
        return None
    ingredient = re.fullmatch(r"Example ([A-C])", row["ingredient"])
    dose = re.fullmatch(r"([1-9][0-9]{0,11}) mg", row["strength"])
    shape = re.fullmatch(r"([1-9][0-9]{0,8}) x ([1-9][0-9]{0,8})", row["pack_text"])
    if not ingredient or not dose or not shape:
        return None
    outer, inner = map(int, shape.groups())
    if outer * inner != row["pack_size"] or row["pack_size"] > 10**9:
        return None
    component = {
        "ingredientCode": "SYN-EXAMPLE-" + ingredient[1],
        "amount": dose[1],
        "unit": "mg",
        "denominatorAmount": "1",
        "denominatorUnit": "TABLET",
    }
    pack = {
        "baseUnit": "TABLET",
        "orderUnit": "BOX",
        "baseUnitsPerOrderPack": row["pack_size"],
        "levels": [{"unit": "BOX", "count": row["pack_size"], "child": "TABLET"}],
    }
    return _csv(
        (
            row["sku_id"],
            row["product_name"],
            row["ingredient"],
            row["sku_id"],
            row["manufacturer_id"],
            row["form"],
            row["route"],
            row["release_type"],
            "synthetic-local:" + row["record_hash"],
            "DRAFT",
            canonical([component]).decode(),
            canonical(pack).decode(),
            "[]",
        )
    )


def _prepare(rows, tenant, release):
    events = {r["registration_id"] for r in rows if r["kind"] == "correction"}
    registrations = [r for r in rows if r["kind"] == "registration"]
    by_id = Counter(r["registration_id"] for r in registrations)
    by_sku = Counter(r["sku_id"] for r in registrations)
    proposals, excluded, encoded = [], [], []
    for row in rows:
        if row["data_classification"] != "SYNTHETIC":
            raise PermissionError("invalid source classification")
        evidence = {"source_evidence_id": row["evidence_refs"], "record_hash": row["record_hash"]}
        if row["kind"] != "registration":
            reason = "NOT_REGISTRATION"
        elif row["registration_id"] in events:
            reason = "REGISTRATION_EVENT_REQUIRES_REVIEW"
        elif by_id[row["registration_id"]] != 1 or by_sku[row["sku_id"]] != 1:
            reason = "AMBIGUOUS_REFERENCE"
        elif (draft := _draft(row)) is None:
            reason = "INCOMPLETE_OR_CONFLICTING_REFERENCE"
        else:
            key = sha(canonical([tenant, release, row["sku_id"], "CREATE_DRAFT"]))
            proposals.append(
                {
                    **evidence,
                    "tenant_id": tenant,
                    "release_id": release,
                    "proposal_key": key,
                    "sku_code": row["sku_id"],
                    "operation": "CREATE_DRAFT",
                    "expected_sku_revision": None,
                    "request_sha256": sha(canonical([key, sha(draft)])),
                    "go_receipt": None,
                }
            )
            encoded.append(draft)
            continue
        excluded.append({**evidence, "reason": reason})
    files = {}
    index = 0
    for n, chunk in enumerate(parts(encoded), 1):
        name = f"draft-{n:04d}.csv"
        files[name] = HEADER + b"".join(chunk)
        for number in range(2, len(chunk) + 2):
            proposals[index].update(file=name, file_row=number)
            index += 1
    return files, {
        "schema_version": 1,
        "classification": "SYNTHETIC",
        "tenant_id": tenant,
        "release_id": release,
        "approved": False,
        "submitted": False,
        "wp05_status": "NOT_EVALUATED",
        "human_confirmation_required": True,
        "proposals": proposals,
        "excluded": excluded,
        "files": {k: {"sha256": sha(v), "bytes": len(v)} for k, v in files.items()},
    }


def _current(client, release):
    pointer = client.current()
    if not pointer or pointer["release_id"] != release:
        raise PermissionError("require the current synthetic release")
    manifest = json.loads(client.read("manifest.json", release))
    if (
        manifest["classification"] != "SYNTHETIC"
        or manifest["release_id"] != release
        or manifest["product"] != "synthetic-warehouse"
    ):
        raise PermissionError("unexpected publication")
    return manifest


def propose(client, release: str, tenant: str, out: Path) -> dict:
    if (
        tenant != SANDBOX
        or os.getenv("MODEL_MODE", "stub") != "stub"
        or os.getenv("CALIBRATED_AUTO_ENABLED", "false") != "false"
    ):
        raise PermissionError("only the synthetic-local offline sandbox is available")
    release = str(UUID(release))
    manifest = _current(client, release)
    batch = recover(client, manifest)
    if batch.rejected or batch.duplicates or len(batch.rows) != manifest["metadata"]["row_count"]:
        raise IntegrityError("unreconciled batch")
    files, report = _prepare(batch.rows, tenant, release)
    files["manifest.json"] = canonical(report)
    parent = out / tenant
    target = parent / release
    if any(p.is_symlink() or p.is_junction() for p in (out, parent, target)):
        raise PermissionError("linked output path")
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / "draft"
        stage.mkdir()
        for name, body in files.items():
            (stage / name).write_bytes(body)
        if _current(client, release) != manifest:
            raise IntegrityError("release changed during preflight")
        if not target.exists():
            stage.rename(target)
        elif {p.name for p in target.iterdir()} != set(files) or any(
            (target / k).is_symlink() or (target / k).read_bytes() != v for k, v in files.items()
        ):
            raise IntegrityError("prior draft differs, review required")
    return report
