"""Bounded Airflow test runner with a single private host command."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data/orchestration"
LOCK = SOURCE / "requirements.txt"
CACHE = Path(os.getenv("DP_AIRFLOW_CACHE", ROOT / ".local/airflow")).resolve()
IMAGE = "python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c"
ARCHIVE = CACHE / (hashlib.sha256(LOCK.read_bytes()).hexdigest() + ".tar.gz")


def bootstrap():
    CACHE.mkdir(parents=True, exist_ok=True)
    found = subprocess.run(
        ["docker", "image", "inspect", IMAGE], capture_output=True, check=False
    )
    if found.returncode:
        subprocess.run(["docker", "pull", IMAGE], check=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        target = Path(tmp) / "lib"
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--target",
                str(target),
                "--require-hashes",
                "--no-build",
                "--python-platform",
                "x86_64-manylinux_2_36",
                "--python-version",
                "3.12",
                "--requirements",
                str(LOCK),
            ],
            check=True,
        )
        archive = Path(tmp) / ARCHIVE.name
        subprocess.run(
            ["tar", "-czf", str(archive), "-C", str(target), "."], check=True
        )
        archive.replace(ARCHIVE)


def run_fixtures():
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pharmamatch_data.cli", "run"],
            cwd=ROOT,
            capture_output=True,
            timeout=360,
            text=True,
            check=False,
            env={**os.environ, "PYTHONPATH": str(ROOT / "data/src")},
        )
        if result.returncode:
            print(
                f"Private fixture worker exited with status {result.returncode}",
                file=sys.stderr,
            )
            return "blocked"
        return str(UUID(json.loads(result.stdout)["release_id"]))
    except (KeyError, ValueError, AttributeError, TypeError):
        print("Malformed private fixture receipt", file=sys.stderr)
        return "blocked"
    except subprocess.TimeoutExpired:
        return "retry"


def check_report(report, release):
    if (
        report["state"] != "success"
        or report["xcom_count"] != 1
        or report["release_id"] != str(UUID(release))
    ):
        raise ValueError("Airflow did not confirm the released manifest")
    return report


def container(name, requests, replies):
    uid = getattr(os, "getuid", lambda: 0)() or 65534
    return [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--memory=900m",
        "--cpus=1",
        "--pids-limit=128",
        "--user",
        f"{uid}:{uid}",
        "--network=none",
        "--tmpfs",
        "/tmp:rw,exec,size=600m",
        "-v",
        f"{ARCHIVE}:/packages.tar.gz:ro",
        "-v",
        f"{SOURCE}:/runner:ro",
        "-v",
        f"{requests}:/requests",
        "-v",
        f"{replies}:/replies:ro",
        "-e",
        "HOME=/tmp",
        "-e",
        "AIRFLOW__CORE__LOAD_EXAMPLES=false",
        "-e",
        "AIRFLOW_HOME=/tmp/af",
        "-e",
        "AIRFLOW__CORE__DAGS_FOLDER=/runner/dags",
        "-e",
        "PYTHONPATH=/tmp/lib",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        IMAGE,
        "sh",
        "-ec",
        (
            "mkdir /tmp/lib; tar -xzf /packages.tar.gz -C /tmp/lib; "
            "python -m airflow db migrate; python /runner/check.py"
        ),
    ]


def serve(work, log):
    requests, replies = work / "requests", work / "replies"
    requests.mkdir()
    requests.chmod(0o733)
    replies.mkdir()
    name = "pmdata-airflow-" + uuid4().hex
    cmd = container(name, requests, replies)
    deadline = time.monotonic() + 1000
    release = None
    with (
        log.open("xb") as stream,
        subprocess.Popen(cmd, stdout=stream, stderr=subprocess.STDOUT) as process,
    ):
        try:
            attempt = 1
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Airflow exceeded its batch window")
                if attempt <= 2 and (requests / str(attempt)).is_file():
                    release = run_fixtures()
                    pending = replies / "pending"
                    pending.write_text(release, encoding="ascii")
                    pending.replace(replies / str(attempt))
                    attempt = attempt + 1 if release == "retry" else 3
                time.sleep(0.25)
        finally:
            if process.poll() is None:
                subprocess.run(["docker", "stop", "--time", "3", name], check=False)
    if process.returncode or not release:
        raise RuntimeError(f"Airflow run failed, see {log}")
    return check_report(read_report(log), release)


def read_report(log):
    lines = log.read_text("utf-8").splitlines()
    if any(
        "Exception closing connection" in line or "MissingGreenlet" in line
        for line in lines
    ):
        raise RuntimeError(f"Airflow database teardown failed, see {log}")
    (line,) = [s for s in lines if s.startswith("DAG_REPORT=")]
    return json.loads(line.removeprefix("DAG_REPORT="))


def test():
    if not ARCHIVE.is_file():
        raise RuntimeError("Run the Airflow bootstrap before the offline test")
    out = ROOT / "artifacts/data/runs" / uuid4().hex
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        report = serve(Path(tmp), out / "airflow.log")
    sys.path.insert(0, str(ROOT / "data/src"))
    from pharmamatch_data.control import Control

    client = Control()
    release = report["release_id"]
    manifest = json.loads(client.read("manifest.json", release))
    warehouse = json.loads(client.read("warehouse-manifest.json", release))
    if (
        warehouse["release_id"] != release
        or warehouse["snapshot_id"] != manifest["metadata"]["snapshot_id"]
    ):
        raise ValueError("Airflow published an inconsistent snapshot")
    report.update(
        image=IMAGE,
        dependency_sha256=ARCHIVE.name.split(".")[0],
        revision=manifest["metadata"]["revision"],
        config_sha256=manifest["metadata"]["config_sha256"],
        snapshot_id=warehouse["snapshot_id"],
        profile="local-synthetic",
        release_eligible=False,
    )
    result = out / "dag-run.json"
    result.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("bootstrap", "test"))
    if parser.parse_args().action == "bootstrap":
        bootstrap()
    else:
        test()
