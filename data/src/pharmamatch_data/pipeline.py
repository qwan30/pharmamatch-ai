"""Run the locked structured-source batch. Never submits product mutations."""

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq

from .acquisition import intake
from .control import ROOT, Conflict, Control, IntegrityError, canonical, sha
from .normalization import SILVER_SCHEMA, normalize
from .sources import KINDS, REGISTRY_PATH, check_rights, load_registry
from .warehouse import build

FIXTURES = ROOT / "data/tests/fixtures"


def take_inputs(store):
    registry = load_registry()
    return [
        intake(registry["synthetic_" + kind], FIXTURES / f"{kind}.csv", store) for kind in KINDS
    ]


def silver(receipts, store: Path, out: Path):
    if {r.source_id for r in receipts} != {"synthetic_" + kind for kind in KINDS}:
        raise ValueError("missing or unexpected mandatory source")
    result = normalize(receipts, store)
    profile = result.profile
    if (
        result.rejected
        or not result.rows
        or len(result.rows) + profile["duplicates"] != profile["input_rows"]
    ):
        raise ValueError("incomplete fixture reconciliation")
    table = pa.Table.from_pylist(result.rows, schema=SILVER_SCHEMA)
    table.validate(full=True)
    out.mkdir(parents=True, exist_ok=False)
    path = out / "observations.parquet"
    pq.write_table(table, path, compression="zstd")
    digest = sha(path.read_bytes())
    manifest = {
        "schema_version": 1,
        "snapshot_id": digest,
        "classification": "SYNTHETIC",
        "row_count": len(table),
        "files": {path.name: digest},
        "logical_sha256": profile["logical_sha256"],
        "profile": profile,
        "receipts": [r.model_dump(mode="json") for r in receipts],
    }
    (out / "manifest.json").write_bytes(canonical(manifest))
    return manifest


def provenance():
    files = [REGISTRY_PATH, ROOT / "data/uv.lock", ROOT / "data/pyproject.toml"]
    for directory in (
        "data/src",
        "data/dbt",
        "data/migrations",
        "services/ai/pharmamatch/security",
    ):
        files.extend(
            p
            for p in (ROOT / directory).rglob("*")
            if p.suffix in {".py", ".sql", ".yml", ".yaml"}
            and not {"target", "logs", "dbt_packages"}.intersection(p.parts)
        )
    return {
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, cwd=ROOT
        ).strip(),
        "config_sha256": sha(
            canonical({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in files})
        ),
        "rights_sha256": sha(REGISTRY_PATH.read_bytes()),
        "environment": "local",
        "mode": "stub",
    }


@dataclass
class Run:
    key: str
    run_id: str
    fence: int
    state: str

    def transition(self, conn, state, release=None):
        expected = {
            "PLANNED": "ACQUIRING",
            "ACQUIRING": "VALIDATING",
            "VALIDATING": "TRANSFORMING",
            "TRANSFORMING": "QUALITY_CHECK",
            "QUALITY_CHECK": "READY_TO_PUBLISH",
            "READY_TO_PUBLISH": "PUBLISHED",
        }
        if expected.get(self.state) != state and state not in {"BLOCKED", "RETRYABLE_FAILURE"}:
            raise Conflict("invalid state transition")
        result = conn.execute(
            """UPDATE data_run SET state=%s,updated_at=clock_timestamp(),release_id=%s
               WHERE run_key=%s AND state=%s AND fence=%s AND state!='PUBLISHED'""",
            (state, release, self.key, self.state, self.fence),
        )
        if result.rowcount != 1:
            raise Conflict("stale run fence")
        conn.execute(
            "INSERT INTO data_run_step(run_id,fence,step) VALUES (%s,%s,%s)",
            (self.run_id, self.fence, state),
        )
        self.state = state


def execute(store: Path, client: Control):
    if (
        os.getenv("MODEL_MODE", "stub") != "stub"
        or os.getenv("CALIBRATED_AUTO_ENABLED", "false") != "false"
    ):
        raise PermissionError("synthetic profile only")
    info = provenance()
    check_rights(info)
    inputs = {k: sha((FIXTURES / f"{k}.csv").read_bytes()) for k in KINDS}
    key = sha(canonical([client.product, info, inputs]))
    with client.connect() as conn:
        conn.autocommit = True
        if not conn.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s,1)) AS ok", (key,)
        ).fetchone()["ok"]:
            raise Conflict("run already active")
        row = conn.execute(
            """INSERT INTO data_run AS d (run_key,product,run_id,state)
               VALUES (%s,%s,%s,'PLANNED')
               ON CONFLICT(run_key) DO UPDATE SET fence=d.fence+1,state='PLANNED',release_id=NULL
               WHERE d.state!='PUBLISHED' RETURNING run_id::text,fence""",
            (key, client.product, uuid4()),
        ).fetchone()
        if row is None:
            release = conn.execute(
                "SELECT release_id::text FROM data_run WHERE run_key=%s", (key,)
            ).fetchone()["release_id"]
            manifest = json.loads(client.read("manifest.json", release))
            client.verify_upstream(manifest["metadata"])
            for name in manifest["files"]:
                client.read(name, release)
            return {**manifest["metadata"], "release_id": release, "replayed": True}
        run = Run(key, row["run_id"], row["fence"], "PLANNED")

        def advance(state, release=None):
            with conn.transaction():
                run.transition(conn, state, release)

        try:
            pointer = client.current()
            version = pointer["version"] if pointer else 0
            advance("ACQUIRING")
            receipts = take_inputs(store)
            advance("VALIDATING")
            upstream = []
            for receipt in receipts:
                if inputs[receipt.source_id.removeprefix("synthetic_")] != receipt.content_sha256:
                    raise IntegrityError("source changed")
                for obj in (
                    receipt.raw_object_uri,
                    f"receipts/{receipt.source_id}/{receipt.acquisition_id}.json",
                ):
                    upstream.append(client.put_once("dp-bronze", obj, (store / obj).read_bytes()))
            advance("TRANSFORMING")
            work = store / "runs" / run.run_id / str(run.fence)
            source = silver(receipts, store, work / "silver")
            for name in ("manifest.json", "observations.parquet"):
                upstream.append(
                    client.put_once(
                        "dp-silver",
                        source["snapshot_id"] + "/" + name,
                        (work / "silver" / name).read_bytes(),
                    )
                )
            metadata = {
                **info,
                "upstream": upstream,
                "snapshot_id": source["snapshot_id"],
                "run_key": key,
                "run_id": run.run_id,
                "input_hashes": inputs,
                "row_count": source["row_count"],
                "silver_sha256": sha(canonical(source)),
            }

            def build_files(release):
                gold = work / "gold"
                check_rights(info)
                if sha((work / "silver/manifest.json").read_bytes()) != metadata["silver_sha256"]:
                    raise IntegrityError("silver manifest changed")
                report = build(work / "silver", gold, release)
                if report["snapshot_id"] != source["snapshot_id"]:
                    raise IntegrityError("warehouse snapshot mismatch")
                advance("QUALITY_CHECK")
                files = {rel: (gold / rel).read_bytes() for rel in report["files"]}
                if {rel: sha(data) for rel, data in files.items()} != report["files"]:
                    raise IntegrityError("warehouse changed")
                files["warehouse-manifest.json"] = canonical(report)
                metadata["logical_sha256"] = report["logical_sha256"]
                return files

            release = client.stage(build_files, metadata)
            advance("READY_TO_PUBLISH", release)
            if provenance() != info:
                raise Conflict("code or config changed during run")
            check_rights(info)
            client.publish(release, version, run=run, before_commit=lambda: check_rights(info))
            return {**metadata, "release_id": release, "replayed": False}
        except Exception as exc:
            if run.state != "PUBLISHED":
                advance(
                    "BLOCKED"
                    if isinstance(exc, (ValueError, PermissionError, IntegrityError))
                    else "RETRYABLE_FAILURE"
                )
            raise
