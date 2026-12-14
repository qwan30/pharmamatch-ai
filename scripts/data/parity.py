"""Compare WP05 JSONL decisions from both production gate functions, offline."""

import argparse
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VECTORS = ROOT / "contracts/identity-rules/gate-test-vectors.jsonl"
CORE = ROOT / "services/core"
GO_SOURCES = (
    "internal/matching/gates.go",
    "internal/platform/identity/identity.go",
    "go.mod",
)
PY_SOURCE = ROOT / "services/ai/pharmamatch/matching/gates.py"
GATES = tuple(f"G{i:02d}" for i in range(1, 12))
VERDICTS = {"PASS", "UNKNOWN", "CONFLICT", "NOT_APPLICABLE"}

HARNESS = r"""package main

import (
    "encoding/json"
    "io"
    "os"
    m "pharmamatch/core/internal/matching"
)

type input struct {
    ID string
    Observed m.ObservedIdentity
    Candidate m.CandidateIdentity
}

type result struct {
    m.GateEvaluations
    AllPassed bool `json:"allPassed"`
    EligibleForAuto bool `json:"eligibleForAuto"`
    HasConflict bool `json:"hasConflict"`
    HasUnknown bool `json:"hasUnknown"`
    ID string `json:"id"`
}

func main() {
    dec := json.NewDecoder(os.Stdin)
    enc := json.NewEncoder(os.Stdout)
    for {
        var row input
        err := dec.Decode(&row)
        if err == io.EOF { return }
        if err != nil { os.Exit(2) }
        s, proof := m.VerifyAllGates(row.Observed, row.Candidate)
        if proof.Valid() != s.AllPassed { os.Exit(3) }
        if enc.Encode(result{s.Gates, s.AllPassed, s.EligibleForAuto,
            s.HasConflict, s.HasUnknown, row.ID}) != nil { os.Exit(4) }
    }
}
"""


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def python_results(vectors):
    evaluate_gates_from_dict = runpy.run_path(str(PY_SOURCE))["evaluate_gates_from_dict"]

    seen = set()
    results = []
    for line in vectors.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = row["id"]
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("empty or duplicate vector identifier")
        seen.add(key)
        result = evaluate_gates_from_dict(row["observed"], row["candidate"])
        if canonical(result) != canonical(row["expected"]):
            raise ValueError(f"WP05 expectation mismatch at vector {len(seen)}")
        results.append(canonical({**result, "id": key}) + b"\n")
    if len(seen) < 200:
        raise ValueError("at least 200 identity vectors required")
    return b"".join(results)


def compare(vectors, go_results):
    expected = python_results(vectors)
    if go_results != expected:
        raise ValueError("Go/Python canonical JSONL byte mismatch")
    rows = [json.loads(line) for line in expected.splitlines()]
    counts = Counter(row[g] for row in rows for g in GATES)
    if set(counts) != VERDICTS:
        raise ValueError("missing or unknown verdict")
    return {
        "scenario": "DAT-16",
        "profile": "local-synthetic",
        "release_eligible": False,
        "vectors": len(rows),
        "verdicts": dict(counts),
        "per_gate": {g: dict(Counter(row[g] for row in rows)) for g in GATES},
        "vector_sha256": digest(vectors),
        "python_sha256": digest(expected),
        "go_sha256": digest(go_results),
    }


def verify():
    go = shutil.which("go")
    if not go:
        raise RuntimeError("Go toolchain required on PATH")
    vectors = VECTORS.read_bytes()
    files = {name: (CORE / name).read_bytes() for name in GO_SOURCES}
    py_hash = digest(PY_SOURCE.read_bytes())
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "PATH",
            "SYSTEMROOT",
            "TEMP",
            "TMP",
            "HOME",
            "USERPROFILE",
            "GOCACHE",
            "LOCALAPPDATA",
        }
    }
    env.update(
        GOTOOLCHAIN="local",
        GOPROXY="off",
        GOSUMDB="off",
        GOWORK="off",
        GOENV="off",
        CGO_ENABLED="0",
        GOMAXPROCS="2",
    )
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name, raw in files.items():
            destination = work / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        (work / "main.go").write_text(HARNESS, encoding="utf-8")
        run = subprocess.run(
            [go, "run", "-mod=readonly", "."],
            cwd=work,
            env=env,
            input=vectors,
            capture_output=True,
            check=False,
            timeout=420,
        )
    if run.returncode:
        raise RuntimeError(f"Go gate harness failed with exit {run.returncode}")
    report = compare(vectors, run.stdout)
    if (
        any((CORE / name).read_bytes() != raw for name, raw in files.items())
        or digest(PY_SOURCE.read_bytes()) != py_hash
        or VECTORS.read_bytes() != vectors
    ):
        raise RuntimeError("identity inputs changed during comparison")
    return {
        **report,
        "python_source_sha256": py_hash,
        "go_sources": {k: digest(v) for k, v in files.items()},
        "harness_sha256": digest(HARNESS.encode()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        report = verify()
    except (
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        subprocess.TimeoutExpired,
    ) as exc:
        print(f"BLOCK: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
