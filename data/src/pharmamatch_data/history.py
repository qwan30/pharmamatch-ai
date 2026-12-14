"""Read only pinned synthetic releases. Historical windows never advance the pointer."""

import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from .acquisition import Receipt
from .control import IntegrityError, safe_path, sha
from .normalization import normalize
from .sources import KINDS, check_rights


def _pin(client, path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError("invalid manifest pin")
    raw = path.read_bytes()
    obj = json.loads(raw)
    release = str(UUID(obj["release_id"]))
    if client.read("manifest.json", release) != raw:
        raise ValueError("release pin mismatch")
    return obj


def recover(client, manifest):
    meta = manifest["metadata"]
    check_rights(meta)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        receipts = []
        silver = {}
        for ref in meta["upstream"]:
            data = client.verified_bytes(ref)
            if ref["bucket"] == "dp-silver":
                silver[ref["key"]] = data
                continue
            if ref["bucket"] != "dp-bronze":
                raise IntegrityError("unexpected origin")
            key = safe_path(ref["key"])
            target = root / key
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
            if key.startswith("receipts/"):
                receipts.append(Receipt.model_validate_json(data))
        snapshot = meta["snapshot_id"]
        if (
            len(receipts) != len(KINDS)
            or {r.source_id for r in receipts} != {"synthetic_" + k for k in KINDS}
            or sha(silver[snapshot + "/manifest.json"]) != meta["silver_sha256"]
            or sha(silver[snapshot + "/observations.parquet"]) != snapshot
        ):
            raise IntegrityError("incomplete archive")
        source = json.loads(silver[snapshot + "/manifest.json"])
        batch = normalize(receipts, root)
        if (
            batch.rejected
            or len(batch.rows) != meta["row_count"]
            or batch.profile["logical_sha256"] != source["logical_sha256"]
        ):
            raise IntegrityError("recovered rows differ from pinned Silver")
    check_rights(meta)
    return batch


def replay(client, path):
    manifest = _pin(client, path)
    batch = recover(client, manifest)
    for name in manifest["files"]:
        client.read(name, manifest["release_id"])
    return {
        "dry_run": True,
        "release_id": manifest["release_id"],
        "row_count": len(batch.rows),
        "logical_sha256": batch.profile["logical_sha256"],
        "verified_files": len(manifest["files"]),
    }


def backfill(client, path, source, start, end):
    if not timedelta(0) < end - start <= timedelta(days=31):
        raise ValueError("require a 1 to 31 day half-open observation window")
    if source not in {"synthetic_" + kind for kind in KINDS}:
        raise PermissionError("unapproved source")
    manifest = _pin(client, path)
    batch = recover(client, manifest)
    fields = (
        "business_key",
        "revision",
        "observed_at",
        "effective_date",
        "record_hash",
        "status",
        "source_record_key",
        "evidence_refs",
        "identity_status",
    )
    rows = [
        {k: row[k] for k in fields}
        for row in batch.rows
        if row["source_id"] == source and start <= row["observed_at"].date() < end
    ]
    return {
        "release_id": manifest["release_id"],
        "published": False,
        "source": source,
        "from": start,
        "to_exclusive": end,
        "count": len(rows),
        "records": rows,
    }


def lineage(client, release, record_key):
    manifest = json.loads(client.read("manifest.json", release))
    records = json.loads(client.read("lineage-report.json", release))["records"]
    hits = [r for r in records if r["award_key"] == record_key]
    if len(hits) != 1:
        raise LookupError("record absent or ambiguous")
    hit = hits[0]
    originals = [
        row
        for row in recover(client, manifest).rows
        if all(row[key] == value for key, value in hit.items() if key != "award_key")
    ]
    if len(originals) != 1:
        raise IntegrityError("lineage mismatch")
    return {
        **hit,
        "release_id": release,
        "snapshot_id": manifest["metadata"]["snapshot_id"],
        "business_key": originals[0]["business_key"],
        "observed_at": originals[0]["observed_at"],
        "effective_date": originals[0]["effective_date"],
    }
