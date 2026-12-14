"""Rehearse recovery to an empty local directory, leaving the live pointer intact."""

import argparse
import json
import platform
import tempfile
from pathlib import Path
from time import perf_counter_ns
from uuid import UUID, uuid4

import duckdb
from pharmamatch_data.catalog import propose
from pharmamatch_data.control import ROOT, Control, safe_path, sha
from pharmamatch_data.history import lineage, recover
from pharmamatch_data.warehouse.audit import audit
from pharmamatch_data.warehouse.build import logical_hash


def materialize(client, manifest, dest):
    for name, digest in manifest["files"].items():
        target = dest / safe_path(name)
        content = client.read(name, manifest["release_id"])
        if sha(content) != digest:
            raise ValueError("restore digest mismatch")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)
        if sha(target.read_bytes()) != digest:
            raise ValueError("restore disk digest mismatch")


def drill(client, release, out: Path):
    before = client.current()
    start = perf_counter_ns()
    manifest = json.loads(client.read("manifest.json", release))
    meta = manifest["metadata"]
    batch = recover(client, manifest)
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        dest = Path(tmp)
        materialize(client, manifest, dest)
        restored_at = perf_counter_ns()
        warehouse = json.loads((dest / "warehouse-manifest.json").read_bytes())
        if (
            warehouse["release_id"] != release
            or warehouse["snapshot_id"] != meta["snapshot_id"]
        ):
            raise ValueError("warehouse release mismatch")
        with duckdb.connect(str(dest / "warehouse.duckdb"), read_only=True) as db:
            if logical_hash(db) != meta["logical_sha256"]:
                raise ValueError("restored logical hash changed")
            sql_count = db.execute(
                "select count(*) from silver.observations"
            ).fetchall()[0][0]
            if sql_count != len(batch.rows):
                raise ValueError("input row count mismatch")
            audit(db, dest)
        for name in (
            "bi-metric-check.json",
            "metric-reconciliation.json",
            "lineage-report.json",
        ):
            raw = (dest / name).read_bytes()
            if sha(raw) != manifest["files"][name]:
                raise ValueError("restored audit differs")
            (out / name).write_bytes(raw)
        (out / "benchmark.json").write_bytes(
            (dest / "query-benchmark.json").read_bytes()
        )
        records = json.loads((dest / "lineage-report.json").read_bytes())["records"]
        if not records:
            raise ValueError("empty history")
        for record in records:
            lineage(client, release, record["award_key"])
        proposal = propose(client, release, "synthetic-local", dest / "drafts")
        if proposal["submitted"] or proposal["approved"]:
            raise ValueError("unsafe restore")
    if client.current() != before:
        raise RuntimeError("pointer moved during drill, repeat on stable release")
    result = {
        "profile": "local-synthetic",
        "release_eligible": False,
        "release_id": release,
        "snapshot_id": meta["snapshot_id"],
        "revision": meta["revision"],
        "config_sha256": meta["config_sha256"],
        "host": platform.system(),
        "gold_files": len(manifest["files"]),
        "rows": sql_count,
        "lineage_records": len(records),
        "drafts": len(proposal["proposals"]),
        "published": False,
        "pointer_version": before["version"],
        "copy_ns": restored_at - start,
        "total_ns": perf_counter_ns() - start,
        "scope": "reconstruct from surviving Bronze, Silver, Gold and metadata",
        "pending": [
            "loss of primary storage",
            "remote backup",
            "RPO",
            "Go import",
            "alerts",
        ],
    }
    (out / "restore-drill.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=UUID, required=True)
    folder = ROOT / "artifacts/data/runs" / uuid4().hex / "dp06"
    print(
        json.dumps(
            {
                "evidence": str(folder),
                **drill(Control(), str(parser.parse_args().release), folder),
            },
            indent=2,
        )
    )
