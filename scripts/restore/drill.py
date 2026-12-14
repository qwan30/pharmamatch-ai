"""Restore and validate SQL and objects in a fresh private Compose project."""

from __future__ import annotations

import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from scripts.backup.run import (
    BASELINE,
    OBJECT_CONCURRENCY,
    ROOT,
    check_key,
    file_sha,
    minio,
    object_inventory,
    run,
)

ROLES = """
CREATE ROLE pharmamatch_app NOLOGIN NOINHERIT NOBYPASSRLS;
CREATE ROLE pharmamatch_login LOGIN NOINHERIT NOBYPASSRLS;
GRANT pharmamatch_app TO pharmamatch_login;
"""


def validate_backup(folder: Path) -> dict:
    paths = (
        folder,
        folder / "manifest.json",
        folder / "database.dump",
        folder / "objects",
    )
    if any(path.is_symlink() or path.is_junction() for path in paths):
        raise ValueError("links are not valid backup files")
    _, document, dump, root = paths
    manifest = json.loads(document.read_text(encoding="utf-8"))
    if manifest["profile"] != "local-synthetic" or manifest["schema_version"] != 2:
        raise ValueError("unsupported backup profile")
    if file_sha(dump) != manifest["database_sha256"]:
        raise ValueError("database dump checksum mismatch")
    seen = set()
    for key, digest in manifest["objects"].items():
        check_key(key)
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("invalid object digest")
        file = root / digest
        if (
            file.is_symlink()
            or file.is_junction()
            or (digest not in seen and file_sha(file) != digest)
        ):
            raise ValueError("object checksum mismatch")
        seen.add(digest)
    return manifest


def verify_services(compose, sql):
    def probe(mode):
        return json.loads(
            run(
                *compose,
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "smoke",
                mode,
                capture_output=True,
            ).stdout
        )

    def wait_for(query, condition, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            result = json.loads(sql(query))
            if condition(result):
                return result
            time.sleep(2)
        raise TimeoutError("recovery job state did not converge: " + str(result))

    run(
        *compose,
        "up",
        "--no-build",
        "-d",
        "--wait",
        "--wait-timeout",
        "140",
        "dispatcher",
        "web",
    )
    jobs = probe("enqueue")
    if set(jobs) != {"admin", "south"} or len(set(jobs.values())) != 2:
        raise ValueError("expected two isolated index jobs")
    ids = ",".join("'" + str(UUID(value)) + "'" for value in jobs.values())
    redrives = wait_for(
        f"""
        SELECT count(DISTINCT job_id) FROM outbox_events WHERE job_id IN ({ids})
         AND event_type='job.dispatch.redrive.v1' AND status='PUBLISHED'
        """,
        lambda n: n == 2,
        70,
    )
    run(
        *compose,
        "up",
        "--no-build",
        "--no-deps",
        "-d",
        "--wait",
        "--wait-timeout",
        "70",
        "worker-scan",
        "worker-extract",
        "worker-match",
    )
    states = wait_for(
        f"""
        SELECT jsonb_object_agg(id,state) FROM jobs WHERE id IN ({ids})
        """,
        lambda rows: len(rows) == 2 and set(rows.values()) == {"SUCCEEDED"},
        140,
    )
    indexes = probe("index")
    if len({r["collection"] for r in indexes.values()}) != 2:
        raise ValueError("recovered indexes must be tenant-specific")
    for record in indexes.values():
        generation = UUID(record["generation"])
        expected = int(
            sql(
                f"SELECT expected_count FROM catalog_index_generations WHERE id='{generation}' AND status='ACTIVE'"
            )
        )
        if record["points"] != expected:
            raise ValueError("restored SQL and vector indexes differ")
    return {
        "smoke": probe("smoke"),
        "indexes": indexes,
        "jobs": states,
        "redriven_jobs": redrives,
    }


def drill(folder: Path, output: Path) -> dict:
    manifest = validate_backup(folder)
    snapshot = datetime.fromisoformat(manifest["snapshot_at"])
    if snapshot.tzinfo is None:
        raise ValueError("backup snapshot must include a timezone")
    rpo = (datetime.now(UTC) - snapshot).total_seconds()
    if rpo < 0:
        raise ValueError("backup snapshot is in the future")
    project = "pmrestore-" + uuid4().hex[:12]
    compose = (
        "docker",
        "compose",
        "--env-file",
        ".env.wp01",
        "-p",
        project,
        "-f",
        "compose.yaml",
        "-f",
        "scripts/restore/compose.yaml",
    )
    configuration = json.loads(
        run(
            *compose,
            "--profile",
            "probe",
            "config",
            "--format",
            "json",
            capture_output=True,
        ).stdout
    )
    if (
        not configuration["networks"]["default"].get("internal")
        or any(
            service.get("ports") or service.get("network_mode") == "host"
            for service in configuration["services"].values()
        )
        or any(
            not volume["name"].startswith(project + "_") or volume.get("external")
            for volume in configuration["volumes"].values()
        )
    ):
        raise RuntimeError("restore must be isolated")
    pg = (*compose, "exec", "-T", "postgres")

    def sql(query: str):
        return run(
            *pg,
            "psql",
            "-XqAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "pharmamatch",
            "-c",
            query,
            text=True,
            capture_output=True,
        ).stdout

    mark = time.monotonic()
    try:
        run(
            *compose,
            "up",
            "--no-build",
            "-d",
            "--wait",
            "--wait-timeout",
            "100",
            "postgres",
            "minio",
        )
        if sql("SELECT to_regclass('public.organizations') IS NULL;").strip() != "t":
            raise RuntimeError("refusing to restore to a nonempty cluster")
        run(
            *pg,
            "psql",
            "-XqAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "pharmamatch",
            input=ROLES
            + "\\getenv restore_password PM_RESTORE_PASSWORD\nALTER ROLE pharmamatch_login PASSWORD :'restore_password';\n",
            text=True,
        )
        with (folder / "database.dump").open("rb") as dump:
            run(
                *pg,
                "pg_restore",
                "-U",
                "postgres",
                "-d",
                "pharmamatch",
                "--single-transaction",
                "--exit-on-error",
                stdin=dump,
            )
        if (
            json.loads(sql(object_inventory(manifest["database_baseline"], snapshot)))
            != manifest["objects"]
        ):
            raise ValueError("restored PostgreSQL object inventory differs")

        def restore_object(pair: tuple[str, str]) -> None:
            key, digest = pair
            with (folder / "objects" / digest).open("rb") as source:
                minio(
                    compose,
                    'mc pipe "local/pharmamatch/$1" >/dev/null',
                    key,
                    stdin=source,
                )
            result = minio(
                compose,
                'mc cat "local/pharmamatch/$1" | sha256sum',
                key,
                capture_output=True,
            )
            if result.stdout.decode("ascii").split()[0] != digest:
                raise ValueError("restored object checksum mismatch")

        with ThreadPoolExecutor(max_workers=OBJECT_CONCURRENCY) as pool:
            for _ in pool.map(restore_object, sorted(manifest["objects"].items())):
                pass
        checks = json.loads(sql(BASELINE))
        if (
            checks["unsafe_roles"]
            or len(checks["forced_rls"]) < 63
            or checks["unbalanced_stock"]
            or checks != manifest["database_baseline"]
        ):
            raise ValueError("restored database invariant failed")
        recovered = verify_services(compose, sql)
        after = json.loads(sql(BASELINE))
        for key in (
            "forced_rls",
            "unsafe_roles",
            "unbalanced_stock",
            "balances",
            "movements",
            "documents",
        ):
            if after[key] != checks[key]:
                raise ValueError("recovery changed invariant " + key)
        elapsed = time.monotonic() - mark
        result = {
            "profile": "local-synthetic",
            "scope": "isolated SQL, objects, Qdrant, broker redrive and workspace smoke",
            "source_revision": manifest["revision"],
            "backup_manifest_sha256": file_sha(folder / "manifest.json"),
            "snapshot_age_at_drill_seconds": rpo,
            "elapsed_seconds": elapsed,
            "local_snapshot_age_under_24h": rpo <= 24 * 3600,
            "restore_under_4h": elapsed <= 4 * 3600,
            "objects_verified": len(manifest["objects"]),
            "database": checks,
            "pending": [],
            "recovery": recovered,
            "post_recovery_jobs": after["job_states"],
            "project": project,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as report:
            json.dump(result, report, indent=2)
            report.write("\n")
        return result
    finally:
        run(*compose, "down")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT / "artifacts/wp12/drills" / f"{uuid4().hex}.json",
    )
    args = parser.parse_args()
    print(json.dumps(drill(args.backup, args.report), indent=2))


if __name__ == "__main__":
    main()
