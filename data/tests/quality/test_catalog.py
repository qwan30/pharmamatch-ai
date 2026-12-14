import csv
import io
import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from pharmamatch_data import catalog
from pharmamatch_data.control import IntegrityError, canonical, sha
from pharmamatch_data.normalization import normalize
from pharmamatch_data.pipeline import take_inputs
from pharmamatch_data.sources import REGISTRY_PATH

TENANT = "synthetic-local"


@pytest.fixture(scope="module")
def silver(tmp_path_factory):
    root = tmp_path_factory.mktemp("catalog")
    return normalize(take_inputs(root), root)


@pytest.fixture
def request_data(monkeypatch, silver):
    release = str(uuid4())
    manifest = {
        "product": "synthetic-warehouse",
        "release_id": release,
        "classification": "SYNTHETIC",
        "metadata": {
            "rights_sha256": sha(REGISTRY_PATH.read_bytes()),
            "row_count": len(silver.rows),
        },
    }
    client = Mock()
    client.current.return_value = {"release_id": release, "version": 1}
    client.read.return_value = canonical(manifest)
    recovered = Mock(return_value=silver)
    monkeypatch.setattr(catalog, "recover", recovered)
    return client, release, recovered


def test_local_draft_is_a_replay_safe_go_shaped_file(request_data, tmp_path):
    client, release, recovered = request_data
    report = catalog.propose(client, release, TENANT, tmp_path)
    assert report["approved"] is False and report["submitted"] is False
    assert len(report["proposals"]) == 1 and len(report["excluded"]) == 12
    proposal = report["proposals"][0]
    assert proposal["go_receipt"] is None and proposal["expected_sku_revision"] is None
    assert proposal["source_evidence_id"].endswith("#row=2")
    assert proposal["operation"] == "CREATE_DRAFT"
    assert proposal["file_row"] == 2
    folder = tmp_path / TENANT / release
    assert json.loads((folder / "manifest.json").read_bytes()) == report
    csv_path = folder / proposal["file"]
    raw = csv_path.read_bytes()
    assert sha(raw) == report["files"][csv_path.name]["sha256"]
    header, row = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
    root = Path(__file__).resolve().parents[3]
    template = (root / "services/core/internal/catalog/bulk_file.go").read_text()
    assert "var catalogColumns = []string{" + json.dumps(header)[1:-1] + "}" in template
    entry = dict(zip(header, row, strict=True))
    assert entry["skuCode"] == "SYN-A" and entry["status"] == "DRAFT"
    assert json.loads(entry["pack"])["baseUnitsPerOrderPack"] == 100
    assert json.loads(entry["components"])[0]["amount"] == "500"
    assert json.loads(entry["identifiers"]) == []
    assert "95000" not in entry.values()
    assert catalog.propose(client, release, TENANT, tmp_path) == report
    assert recovered.call_count == 2
    csv_path.write_bytes(raw + b"edited")
    with pytest.raises(IntegrityError):
        catalog.propose(client, release, TENANT, tmp_path)
    assert csv_path.read_bytes() == raw + b"edited"


@pytest.mark.parametrize("tenant", ["../other", "production", str(uuid4())])
def test_no_tenant_selection(request_data, tenant, tmp_path):
    client, release, recovered = request_data
    with pytest.raises(PermissionError):
        catalog.propose(client, release, tenant, tmp_path)
    client.read.assert_not_called()
    recovered.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_stale_release_blocked(request_data, tmp_path):
    client, release, _ = request_data
    client.current.return_value = {"release_id": str(uuid4()), "version": 2}
    with pytest.raises(PermissionError):
        catalog.propose(client, release, TENANT, tmp_path)


def test_pointer_changed_during_prepare(request_data, tmp_path):
    client, release, _ = request_data
    client.current.side_effect = [
        {"release_id": release, "version": 1},
        {"release_id": str(uuid4()), "version": 2},
    ]
    with pytest.raises(PermissionError):
        catalog.propose(client, release, TENANT, tmp_path)
    assert not (tmp_path / TENANT / release).exists()


def test_withdrawn_release_blocks_replay(request_data, tmp_path):
    client, release, _ = request_data
    catalog.propose(client, release, TENANT, tmp_path)
    client.read.side_effect = PermissionError()
    with pytest.raises(PermissionError):
        catalog.propose(client, release, TENANT, tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        {"effective_date": None},
        {"status": "UNKNOWN"},
        {"identity_status": "REJECTED_CONFLICT"},
        {"identity_status": "NEEDS_REVIEW"},
        {"pack_size": 10},
        {"product_name": "\ufeff=1+1"},
        {"strength": "100 mg"},
        {"ingredient": "Example B"},
        {"sku_id": None},
    ],
)
def test_incomplete_or_conflicting_registration_never_staged(request_data, change, tmp_path):
    client, release, recovered = request_data
    batch = recovered.return_value
    recovered.return_value = replace(
        batch,
        rows=[{**row, **change} if row["kind"] == "registration" else row for row in batch.rows],
    )
    report = catalog.propose(client, release, TENANT, tmp_path)
    assert report["proposals"] == [] and report["files"] == {}


@pytest.mark.parametrize("status", ["CORRECTED", "WITHDRAWN"])
def test_later_event_overrules_earlier_registration(request_data, status, tmp_path):
    client, release, recovered = request_data
    batch = recovered.return_value
    event = next(row for row in batch.rows if row["status"] == status)
    recovered.return_value = replace(
        batch,
        rows=[
            {**event, "registration_id": "001-DEMO"} if row["kind"] == "rfq" else row
            for row in batch.rows
        ],
    )
    report = catalog.propose(client, release, TENANT, tmp_path)
    assert report["proposals"] == [] and report["files"] == {}


def test_chunks_are_bounded_on_utf8_bytes_and_rows():
    small = b"SYN\r\n"
    parts = list(catalog.parts([small] * 5001))
    assert [len(rows) for rows in parts] == [5000, 1]
    wide = ("ộ" * 1000 + "\r\n").encode()
    parts = list(catalog.parts([wide] * 1000))
    assert len(parts) == 2 and sum(map(len, parts)) == 1000
    assert all(len(catalog.HEADER + b"".join(part)) <= 2**21 for part in parts)
    exact = b"x" * (2**21 - len(catalog.HEADER))
    assert list(catalog.parts([exact, small])) == [[exact], [small]]
    with pytest.raises(ValueError):
        list(catalog.parts([exact + b"x"]))


@pytest.mark.skipif(
    os.getenv("DP_GO_PREFLIGHT") != "1", reason="requires offline WP02 Go toolchain"
)
def test_wp02_go_preflight(request_data, tmp_path):
    client, release, _ = request_data
    report = catalog.propose(client, release, TENANT, tmp_path)
    path = tmp_path / TENANT / release / report["proposals"][0]["file"]
    core = Path(__file__).resolve().parents[3] / "services/core"
    ghost = core / "internal/catalog/offline_dp03_test.go"
    overlay = tmp_path / "overlay.json"
    test = tmp_path / ghost.name
    test.write_text(
        """package catalog
import ("os";"testing")
func TestDP03OfflinePreview(t *testing.T) {
 b, err := os.ReadFile(os.Getenv("DP_PREVIEW_PATH"))
 if err != nil { t.Fatal(err) }
 source, err := readSpreadsheet("draft.csv",b)
 if err != nil { t.Fatal(err) }
 rows := previewRows(source)
 if len(rows)!=1 || rows[0].Status!="VALID" || rows[0].Snapshot.Status!="DRAFT" ||
    rows[0].Snapshot.SKUCode!="SYN-A" || rows[0].Snapshot.Pack.BaseUnitsPerOrderPack!=100 ||
    rows[0].Snapshot.IdentitySignature!="" {
   t.Fatalf("unexpected draft result: %+v", rows)
 }
}
""",
        encoding="utf-8",
    )
    overlay.write_text(json.dumps({"Replace": {str(ghost): str(test)}}), encoding="utf-8")
    names = (
        "SYSTEMROOT",
        "WINDIR",
        "TEMP",
        "TMP",
        "HOME",
        "USERPROFILE",
        "LOCALAPPDATA",
        "PATH",
        "GOPATH",
        "GOCACHE",
        "GOMODCACHE",
        "GOMAXPROCS",
        "GOTMPDIR",
        "GOROOT",
    )
    env = {key: os.environ[key] for key in names if key in os.environ}
    result = subprocess.run(
        [
            "go",
            "test",
            "-mod=readonly",
            "-count=1",
            "-overlay",
            str(overlay),
            "./internal/catalog",
            "-run",
            "^TestDP03OfflinePreview$",
            "-v",
        ],
        cwd=core,
        env={**env, "DP_PREVIEW_PATH": str(path), "GOPROXY": "off", "GOTOOLCHAIN": "local"},
        check=True,
        capture_output=True,
        timeout=240,
    )
    assert b"--- PASS: TestDP03OfflinePreview" in result.stdout
