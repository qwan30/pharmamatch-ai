import hashlib
import json
import re
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from ..normalization import SILVER_SCHEMA, record_digest
from ..quality import digest as logical_digest

FEEDS = {
    "document_extraction": """
        attempt_id varchar primary key, document_id varchar not null, row_id varchar not null,
        layout_id varchar not null, format varchar not null, parser_version varchar not null,
        route varchar, accepted boolean, evidence_id varchar, latency_ms bigint, cost decimal(20,6)
    """,
    "pipeline_run": """
        run_id varchar primary key, dag varchar not null, status varchar not null,
        started_at timestamptz, ended_at timestamptz, input_rows bigint, accepted_rows bigint,
        rejected_rows bigint, retries bigint, input_bytes bigint, snapshot_id varchar, trace_id varchar
    """,
    "procurement_sim": """
        tenant_id varchar not null, export_id varchar not null, event_id varchar not null,
        event_type varchar not null, amount_vnd bigint, qty bigint, state varchar, event_at timestamptz,
        primary key(tenant_id, event_id)
    """,
    "ai_evaluation": """
        run_id varchar not null, config_id varchar not null, model_mode varchar not null check(model_mode='stub'),
        policy_version varchar, index_generation varchar, dataset_version varchar, suite varchar not null,
        cohort varchar not null, corpus_class varchar not null check(corpus_class='SYNTHETIC'),
        metric varchar not null, numerator bigint, denominator bigint check(denominator > 0),
        metric_value decimal(24,12), confidence_low decimal(24,12), confidence_high decimal(24,12),
        latency_p95_ms bigint, cost decimal(20,6), verdict varchar,
        primary key(run_id, config_id, suite, cohort, corpus_class, metric)
    """,
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_report(path: Path, report: dict) -> None:
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False, default=str) + "\n",
        encoding="utf-8",
    )


def _observations(table: pa.Table, manifest: dict) -> None:
    if table.schema != SILVER_SCHEMA:
        raise ValueError("Input schema mismatch")
    table.validate(full=True)
    if not len(table) or len(table) != manifest["row_count"]:
        raise ValueError("Input count mismatch")
    required = [field.name for field in SILVER_SCHEMA if not field.nullable]
    hashes = []
    revisions = {}
    for batch in table.to_batches(max_chunksize=4096):
        for row in batch.to_pylist():
            if row["data_classification"] != "SYNTHETIC":
                raise ValueError("Input classification mismatch")
            locator = re.fullmatch(r"csv:([1-9][0-9]*)", row["source_record_key"] or "")
            content = row["content_sha256"] or ""
            if (
                not locator
                or locator[1] == "1"
                or not re.fullmatch(r"[0-9a-f]{64}", content)
                or row["evidence_refs"] != f"sha256:{content}#row={locator[1]}"
            ):
                raise ValueError("Invalid source evidence")
            if any(row[key] is None or row[key] == "" for key in required):
                raise ValueError("Missing required observation field")
            fingerprint = record_digest(row)
            if fingerprint != row["record_hash"]:
                raise ValueError("Invalid record digest")
            hashes.append(fingerprint)
            key = row["kind"], row["business_key"], row["revision"]
            # A repost can change source, but never the facts at an existing revision.
            facts = record_digest({**row, "source_id": ""})
            if revisions.setdefault(key, facts) != facts:
                raise ValueError("Conflicting revision")
    if logical_digest(sorted(hashes)) != manifest["logical_sha256"]:
        raise ValueError("Logical digest mismatch")


def _read(path: Path, checksum: str) -> pa.Table:
    if path.is_symlink():
        raise ValueError("Unsupported input link")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != checksum:
        raise ValueError("Input digest mismatch")
    return pq.ParquetFile(pa.BufferReader(payload)).read()


def stage_inputs(db: duckdb.DuckDBPyConnection, silver: Path) -> dict:
    manifest = json.loads((silver / "manifest.json").read_text(encoding="utf-8"))
    if manifest["classification"] != "SYNTHETIC" or manifest["schema_version"] != 1:
        raise ValueError("Unsupported classification or schema version")
    files = manifest["files"]
    if "observations.parquet" not in files:
        raise ValueError("Missing observations")
    if set(files) - {"observations.parquet", *(name + ".parquet" for name in FEEDS)}:
        raise ValueError("Unsupported input file")
    checksum = files["observations.parquet"]
    if manifest["snapshot_id"] != (checksum if len(files) == 1 else logical_digest(files)):
        raise ValueError("Snapshot digest mismatch")
    observations = _read(silver / "observations.parquet", checksum)
    _observations(observations, manifest)
    has_prior = db.execute(
        "select count(*) from information_schema.tables "
        "where table_schema='silver' and table_name='observations'"
    ).fetchall()[0][0]
    db.begin()
    try:
        db.register("input_batch", observations)
        if (
            has_prior
            and db.execute(
                "select kind, business_key, revision, record_hash from silver.observations "
                "except select kind, business_key, revision, record_hash from input_batch limit 1"
            ).fetchall()
        ):
            raise ValueError("Missing or modified revision in incremental history")
        db.execute("drop schema if exists silver cascade")
        db.execute("create schema silver")
        db.execute(
            "create table silver.observations as select * exclude(raw_json) from input_batch"
        )
        db.unregister("input_batch")
        for name, ddl in FEEDS.items():
            db.execute(f"create table silver.{name} ({ddl})")
            key = name + ".parquet"
            if key in files:
                db.register("input_batch", _read(silver / key, files[key]))
                db.execute(f"insert into silver.{name} by name select * from input_batch")
                db.unregister("input_batch")
        db.commit()
    except Exception:
        db.rollback()
        raise
    return manifest
