import json
import os

import pytest
from scripts.data import parity


def test_fixture_gate_coverage_and_results():
    vectors = parity.VECTORS.read_bytes()
    report = parity.compare(vectors, parity.python_results(vectors))
    assert report["vectors"] >= 200
    assert set(report["verdicts"]) == {"PASS", "UNKNOWN", "CONFLICT", "NOT_APPLICABLE"}
    assert sum(report["verdicts"].values()) == 11 * report["vectors"]
    assert report["release_eligible"] is False


def test_noncanonical_bytes_and_semantic_drift_block():
    vectors = parity.VECTORS.read_bytes()
    output = parity.python_results(vectors)
    with pytest.raises(ValueError, match="byte mismatch"):
        parity.compare(vectors, output.replace(b":", b": ", 1))
    with pytest.raises(ValueError, match="byte mismatch"):
        parity.compare(vectors, output.replace(b"PASS", b"UNKNOWN", 1))


def test_wrong_expectations_or_duplicate_vectors_block():
    vectors = parity.VECTORS.read_bytes()
    first, rest = vectors.split(b"\n", 1)
    parsed = json.loads(first)
    parsed["expected"]["eligibleForAuto"] = not parsed["expected"]["eligibleForAuto"]
    with pytest.raises(ValueError, match="expectation"):
        parity.python_results(json.dumps(parsed).encode() + b"\n" + rest)
    with pytest.raises(ValueError, match="duplicate"):
        parity.python_results(vectors + b"\n" + first)


def test_explicit_verification_requires_go(monkeypatch):
    monkeypatch.setattr(parity.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="Go"):
        parity.verify()


@pytest.mark.skipif(os.getenv("DP_GO_PARITY") != "1", reason="requires WP05 Go toolchain")
def test_go_gate_results_on_current_vectors():
    report = parity.verify()
    assert report["go_sha256"] == report["python_sha256"]
