import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

from .audit import audit
from .feeds import digest, stage_inputs, write_report

PROJECT = Path(__file__).resolve().parents[3] / "dbt"


def _dbt(database: Path, work: Path, out: Path) -> None:
    target = work / "target"
    program = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    allowed = {
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "SYSTEMDRIVE",
        "COMSPEC",
        "PATHEXT",
        "LANG",
        "LC_ALL",
    }
    env = dict(
        {key: os.environ[key] for key in allowed if key in os.environ},
        HOME=str(work),
        USERPROFILE=str(work),
        TEMP=str(work),
        TMP=str(work),
        TMPDIR=str(work),
        PYTHONUTF8="1",
        PYTHONNOUSERSITE="1",
        PM_WAREHOUSE_PATH=database.as_posix(),
        DBT_SEND_ANONYMOUS_USAGE_STATS="false",
        DBT_LOG_PATH=str(work / "logs"),
        DBT_TARGET_PATH=str(target),
        DBT_USE_COLORS="false",
        DBT_LOG_LEVEL_FILE="none",
    )
    command = [
        str(program),
        "build",
        "--project-dir",
        str(PROJECT),
        "--profiles-dir",
        str(PROJECT),
        "--no-partial-parse",
        "--fail-fast",
    ]
    result = subprocess.run(
        command, check=False, cwd=work, env=env, capture_output=True, timeout=300
    )
    if result.returncode:
        raise RuntimeError(
            (result.stdout + result.stderr).decode("utf-8", errors="replace")[-3200:]
        )
    for name in ("manifest", "run_results"):
        shutil.copyfile(target / f"{name}.json", out / ("dbt-" + name.replace("_", "-") + ".json"))


def logical_hash(db: duckdb.DuckDBPyConnection) -> str:
    h = hashlib.sha256()
    for (name,) in db.execute(
        "select table_name from information_schema.tables "
        "where table_schema='main' order by table_name"
    ).fetchall():
        if not re.fullmatch(r"[a-z_]+", name):
            raise ValueError("Bad warehouse relation")
        h.update(name.encode())
        if name in {"mart_pipeline_operations", "fact_pipeline_run"}:
            continue
        columns = db.execute(
            "select column_name from information_schema.columns where "
            "table_schema='main' and table_name=? order by ordinal_position",
            [name],
        ).fetchall()
        if not all(re.fullmatch(r"[a-z_0-9]+", c) for (c,) in columns):
            raise ValueError("Invalid column")
        keep = ", ".join(f'"{c}"' for (c,) in columns if c != "acquisition_id")
        result = db.execute(f"select {keep} from {name} order by all")
        while batch := result.fetchmany(4096):
            for row in batch:
                h.update((json.dumps(row, default=str) + "\n").encode())
    return h.hexdigest()


def build(silver_dir: Path, out: Path, release_id: str, *, prior: Path | None = None) -> dict:
    from ..serving.analytics import export

    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", release_id):
        raise ValueError("Invalid release id")
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Output is not empty")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as workdir:
        work = Path(workdir).resolve()
        candidate = work / "candidate"
        candidate.mkdir()
        database = candidate / "warehouse.duckdb"
        if prior:
            prior_manifest = json.loads(
                (prior / "warehouse-manifest.json").read_text(encoding="utf-8")
            )
            old = prior / "warehouse.duckdb"
            if digest(old) != prior_manifest["files"][old.name]:
                raise ValueError("Prior warehouse digest mismatch")
            shutil.copyfile(old, database)
        with duckdb.connect(str(database)) as db:
            db.execute("set timezone = 'UTC'")
            source = stage_inputs(db, silver_dir)
        _dbt(database, work, candidate)
        with duckdb.connect(str(database), read_only=True) as db:
            logical = logical_hash(db)
            export(db, candidate / "bi", release_id, source["snapshot_id"])
            audit(db, candidate)
        files = {
            p.relative_to(candidate).as_posix(): digest(p)
            for p in candidate.rglob("*")
            if p.is_file()
        }
        report = {
            "release_id": release_id,
            "classification": "SYNTHETIC",
            "snapshot_id": source["snapshot_id"],
            "logical_sha256": logical,
            "files": files,
            "schema_version": 1,
        }
        write_report(candidate / "warehouse-manifest.json", report)
        if out.exists():
            out.rmdir()
        candidate.rename(out)
        return report
