"""Capture PostgreSQL and referenced objects from the local synthetic stack."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryFile
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
OBJECT_CONCURRENCY = 6
SOURCE = ("docker", "compose", "-p", "pmwp01", "--env-file", ".env.wp01")


def object_inventory(baseline: dict, snapshot: datetime) -> str:
    reports = ""
    if "report_exports" in baseline["forced_rls"]:
        cutoff = snapshot.astimezone(UTC).isoformat()
        reports = f"""
  UNION
  SELECT object_key, sha256 FROM report_exports
    WHERE object_key IS NOT NULL AND expires_at > '{cutoff}'::timestamptz
"""
    return f"""
SELECT COALESCE(jsonb_object_agg(object_key, sha256), '{{}}'::jsonb)
FROM (
  SELECT object_key, sha256 FROM documents
    WHERE retention_state = 'ACTIVE' AND sha256 IS NOT NULL
  UNION
  SELECT object_key, sha256 FROM document_artifacts
  {reports}
) AS objects;
"""


BASELINE = """
SELECT jsonb_build_object(
 'forced_rls', (SELECT COALESCE(jsonb_agg(relname ORDER BY relname), '[]'::jsonb)
                 FROM pg_class WHERE relnamespace = 'public'::regnamespace
                 AND relrowsecurity AND relforcerowsecurity),
 'unsafe_roles', (SELECT count(*) FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login')
                  AND (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolinherit)),
 'audit_events', (SELECT count(*) FROM audit_events),
 'documents', (SELECT count(*) FROM documents),
 'outbox_events', (SELECT count(*) FROM outbox_events),
 'job_states', (SELECT COALESCE(jsonb_object_agg(state, total), '{}'::jsonb)
                FROM (SELECT state, count(*) total FROM jobs GROUP BY state) AS totals),
 'balances', (SELECT count(*) FROM stock_balances),
 'movements', (SELECT count(*) FROM stock_movements),
 'unbalanced_stock', (
   WITH movements AS (
     SELECT tenant_id, warehouse_id, lot_id, SUM(delta_base_units) AS units
     FROM stock_movements GROUP BY tenant_id, warehouse_id, lot_id
   )
   SELECT count(*) FROM stock_balances b FULL JOIN movements m USING (tenant_id, warehouse_id, lot_id)
   WHERE b.id IS NULL OR b.physical_base_units <> COALESCE(m.units, 0)
 )
);
"""
MC_AUTH = (
    'mc alias set local http://127.0.0.1:9000 "$MINIO_ROOT_USER" '
    '"$MINIO_ROOT_PASSWORD" >/dev/null && '
)


def check_key(key: str) -> None:
    if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_./-]{1,512}", key):
        raise ValueError("unexpected object key")
    if any(piece in {"", ".", ".."} for piece in key.split("/")):
        raise ValueError("noncanonical object key")


def file_sha(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def run(*args: str, **options):
    return subprocess.run(args, cwd=ROOT, check=True, timeout=180, **options)


def minio(project: tuple[str, ...], command: str, *arguments: str, **options):
    return run(
        *project,
        "exec",
        "-T",
        "minio",
        "sh",
        "-ec",
        MC_AUTH + command,
        "mc",
        *arguments,
        **options,
    )


def database_snapshot(out: Path, started: datetime) -> tuple[dict, dict]:
    with subprocess.Popen(
        (
            *SOURCE,
            "exec",
            "-T",
            "postgres",
            "psql",
            "-XqAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "pharmamatch",
        ),
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as session:
        assert session.stdin is not None and session.stdout is not None
        replies = ThreadPoolExecutor(max_workers=1)
        try:
            session.stdin.write(
                "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
                "SET idle_in_transaction_session_timeout = '3min';\n"
                "SET statement_timeout = '20s';\n"
                "SELECT pg_export_snapshot();\n" + BASELINE + "\n"
            )
            session.stdin.flush()
            snapshot = (
                replies.submit(session.stdout.readline).result(timeout=30).strip()
            )
            if not re.fullmatch(r"[A-Fa-f0-9-]+", snapshot):
                raise RuntimeError("could not export PostgreSQL snapshot")
            baseline = json.loads(
                replies.submit(session.stdout.readline).result(timeout=30)
            )
            if baseline["unsafe_roles"] or baseline["unbalanced_stock"]:
                raise ValueError("source database invariant failed")
            session.stdin.write(object_inventory(baseline, started) + "\n")
            session.stdin.flush()
            objects = json.loads(
                replies.submit(session.stdout.readline).result(timeout=30)
            )
            with (out / "database.dump").open("xb") as target:
                run(
                    *SOURCE,
                    "exec",
                    "-T",
                    "postgres",
                    "pg_dump",
                    "-U",
                    "postgres",
                    "-d",
                    "pharmamatch",
                    "--format=custom",
                    "--snapshot=" + snapshot,
                    stdout=target,
                )
        finally:
            replies.shutdown(wait=False, cancel_futures=True)
            session.stdin.close()
            try:
                session.wait(timeout=10)
            except subprocess.TimeoutExpired:
                session.terminate()
                session.wait(timeout=10)
    if session.returncode:
        raise RuntimeError("could not capture PostgreSQL object references")
    return objects, baseline


def capture(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=False)
    (out / "objects").mkdir()
    started = datetime.now(UTC)
    objects, baseline = database_snapshot(out, started)
    key_groups = defaultdict(list)
    for key, digest in sorted(objects.items()):
        check_key(key)
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("invalid object digest")
        key_groups[digest].append(key)

    def capture_group(group: tuple[str, list[str]]) -> None:
        digest, keys = group
        path = out / "objects" / digest
        with path.open("xb") as target:
            minio(SOURCE, 'mc cat "local/pharmamatch/$1"', keys[0], stdout=target)
        if file_sha(path) != digest:
            raise ValueError("object bytes differ from database snapshot")
        for key in keys[1:]:
            with TemporaryFile(dir=out) as verification:
                minio(SOURCE, 'mc cat "local/pharmamatch/$1"', key, stdout=verification)
                verification.seek(0)
                if hashlib.file_digest(verification, "sha256").hexdigest() != digest:
                    raise ValueError("object bytes differ from database snapshot")

    with ThreadPoolExecutor(max_workers=OBJECT_CONCURRENCY) as pool:
        for _ in pool.map(capture_group, sorted(key_groups.items())):
            pass
    manifest = {
        "schema_version": 2,
        "profile": "local-synthetic",
        "snapshot_at": started.isoformat(),
        "revision": run(
            "git", "rev-parse", "HEAD", capture_output=True, text=True
        ).stdout.strip(),
        "database_sha256": file_sha(out / "database.dump"),
        "database_baseline": baseline,
        "objects": objects,
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "path": str(out),
        "objects": len(objects),
        "database_sha256": manifest["database_sha256"],
    }


def capture_with_status(out: Path, directory: Path) -> dict:
    started = int(datetime.now(UTC).timestamp())
    status = 0
    try:
        result = capture(out)
        status = started
        return result
    finally:
        try:
            directory.mkdir(parents=True, exist_ok=True)
            pending = directory / uuid4().hex
            with pending.open("x", encoding="ascii") as stream:
                stream.write(str(status))
            pending.replace(directory / "backup")
        except OSError:
            print("Unable to publish backup status", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "artifacts/wp12/backups" / uuid4().hex
    )
    args = parser.parse_args()
    print(
        json.dumps(
            capture_with_status(args.output.resolve(), ROOT / "artifacts/wp12/metrics"),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
