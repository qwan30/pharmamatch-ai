import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from scripts.data import ocr_check


def test_validation_paths_only():
    docs = list(ocr_check.validation_files())
    assert len(set(docs)) == 39
    assert {kind for _, kind in docs} == {"csv", "xlsx", "native", "mixed", "scan", "photo"}
    assert sum(len(ocr_check.ROUTES[kind]) for _, kind in docs) == 60


@pytest.mark.parametrize(
    "env,setting", [("MODEL_MODE", "real"), ("CALIBRATED_AUTO_ENABLED", "true")]
)
def test_modes_block_before_read(monkeypatch, env, setting):
    monkeypatch.setenv(env, setting)
    with pytest.raises(PermissionError):
        ocr_check.run("0" * 64)


def test_tampered_file_rejected_without_opening_labels(tmp_path, monkeypatch):
    name, _ = next(ocr_check.validation_files())
    target = tmp_path / name
    target.parent.mkdir()
    target.write_bytes(b"tamper")
    raw = json.dumps(
        {
            "classification": "SYNTHETIC",
            "profile": "development",
            "holdout_status": "development_only",
            "release_eligible": False,
            "files": {name: "a" * 64},
        }
    ).encode()
    (tmp_path / "manifest.json").write_bytes(raw)
    old = Path.read_bytes

    def read(path):
        assert path in {target, tmp_path / "manifest.json"}
        return old(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    with pytest.raises(ValueError, match="manifest"):
        ocr_check.inventory(tmp_path, "b" * 64)
    inventory = ocr_check.inventory(tmp_path, hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="checksum"):
        ocr_check.checked_bytes(tmp_path, name, inventory)


@pytest.mark.parametrize("verdict", ["REJECTED", "FAILED"])
def test_unclean_never_reaches_parser(verdict):
    scan = Mock(return_value=SimpleNamespace(verdict=verdict, reason_codes=["MALFORMED_PDF"]))
    parse = Mock()
    with pytest.raises(ValueError, match="scan"):
        ocr_check.inspect_file(b"bad", "bad.pdf", "native", scan, parse)
    parse.assert_not_called()


@pytest.mark.parametrize("problem", ["page", "fallback", "locator", "checksum", "row"])
def test_wrong_route_or_unbound_evidence_is_blocking(problem):
    payload = b"x"
    sha = hashlib.sha256(payload).hexdigest()
    receipt = SimpleNamespace(
        verdict="CLEAN", page_count=1, size_bytes=1, server_sha256=sha, detected_mime="text/csv"
    )
    anchor = SimpleNamespace(
        evidence_id="e", artifact_sha256=sha, page_no=1, source_type="SHEET", cell_ref="A1:A2"
    )
    result = SimpleNamespace(
        pages=[SimpleNamespace(page_no=1, routing="SHEET")],
        fallback_used=False,
        evidence_anchors=[anchor],
        rows=[SimpleNamespace(evidence_ids=["e"])],
    )
    if problem == "page":
        result.pages[0].routing = "PDF_NATIVE"
    elif problem == "fallback":
        result.fallback_used = True
    elif problem == "locator":
        anchor.cell_ref = ""
    elif problem == "checksum":
        anchor.artifact_sha256 = "0" * 64
    elif problem == "row":
        result.rows[0].evidence_ids = ["foreign"]
    with pytest.raises(ValueError):
        ocr_check.inspect_file(
            payload, "sample.csv", "csv", Mock(return_value=receipt), Mock(return_value=result)
        )
