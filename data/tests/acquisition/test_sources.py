import hashlib
import json
import socket
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from pharmamatch_data.acquisition import Receipt, intake, plan_acquisition
from pharmamatch_data.acquisition.transport import Reply, fetch_fixture
from pharmamatch_data.sources import authorize, load_registry

FIX = Path(__file__).parents[1] / "fixtures"


def test_authorization_denies_unreviewed_expired_unknown_and_inapplicable(tmp_path):
    registry = load_registry()
    src = registry["synthetic_award"]
    authorize(src, "local_process")
    for action in ("external_model_transfer", "public_demo", "unknown", "redistribute_raw"):
        with pytest.raises(PermissionError):
            authorize(src, action)
    for status in ("denied", "pending"):
        rights = src.rights.model_copy(update={"local_process": status})
        with pytest.raises(PermissionError):
            authorize(src.model_copy(update={"rights": rights}), "local_process")
    expired = datetime.now(UTC) - timedelta(seconds=1)
    rights = src.rights.model_copy(update={"expires_at": expired})
    with pytest.raises(PermissionError):
        authorize(src.model_copy(update={"rights": rights}), "local_process")
    with pytest.raises(PermissionError):
        intake(registry["vn_dav_registration"], tmp_path / "missing", tmp_path / "store")
    assert not (tmp_path / "store").exists()


def test_registry_rejects_duplicate_decisions_unknown_fields_or_missing_rights(tmp_path):
    src = load_registry()["synthetic_award"].model_dump(mode="json")
    path = tmp_path / "policy.json"
    for records in [[src, src], [dict(src, extra=True)], [dict(src, rights={})]]:
        path.write_text(json.dumps(records))
        with pytest.raises(ValueError):
            load_registry(path)


def test_immutable_receipts_and_replay_integrity(tmp_path):
    src = load_registry()["synthetic_award"]
    path = FIX / "award.csv"
    first, second = (intake(src, path, tmp_path) for _ in range(2))
    assert first.acquisition_id != second.acquisition_id
    assert first.raw_object_uri == second.raw_object_uri
    assert first.content_sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(list(tmp_path.rglob("original.csv"))) == 1
    assert len(list(tmp_path.rglob("*.json"))) == 2
    receipt_path = tmp_path / f"receipts/{src.source_id}/{first.acquisition_id}.json"
    assert first == Receipt.model_validate_json(receipt_path.read_bytes())
    (tmp_path / first.raw_object_uri).write_bytes(b"x")
    with pytest.raises(ValueError, match="integrity"):
        intake(src, path, tmp_path)


@pytest.mark.parametrize(
    "bad",
    [
        b"PK\x03\x04\x00",
        b"A,B\n1,=x\n",
        b"A,B\n1,patient@example.invalid\n",
        b"A,B\n1,secret=redacted\n",
        b"A,B\n1,2\n",
    ],
)
def test_rejected_input_is_never_published_or_logged(tmp_path, bad):
    path = tmp_path / "input.csv"
    path.write_bytes(bad)
    store = tmp_path / "store"
    with pytest.raises(ValueError) as exc:
        intake(load_registry()["synthetic_award"], path, store)
    assert "example.invalid" not in str(exc.value)
    assert not list(store.rglob("*"))


def test_bounds_and_url_before_read(tmp_path):
    src = load_registry()["synthetic_award"]
    path = tmp_path / "oversize.csv"
    with path.open("wb") as file:
        file.truncate(26_214_401)
    with pytest.raises(ValueError, match="size"):
        intake(src, path, tmp_path)
    with pytest.raises(PermissionError):
        intake(src, path, tmp_path, source_url="https://other.invalid/")


def test_dry_run_does_not_use_network(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *a: pytest.fail("network"))
    src = load_registry()["vn_dav_tender"]
    plan = plan_acquisition(src, "2026-01-01/2026-01-31")
    assert plan["allowed"] is False
    with pytest.raises(ValueError):
        plan_acquisition(src, "2026-01-02/2026-01-01")


def test_adapter_simulates_bounded_requests_only():
    source = load_registry()["synthetic_award"]
    ok = Reply(200, (FIX / "award.csv").read_bytes())
    waits = []
    requests = [TimeoutError(), Reply(429, retry_after=5), ok]
    assert fetch_fixture(source, requests, wait=waits.append) == ok.body
    assert len(waits) == 2 and waits[-1] >= 5
    for forbidden in (Reply(401), Reply(403), Reply(302), Reply(200, b"captcha")):
        with pytest.raises(PermissionError):
            fetch_fixture(source, [forbidden, ok], wait=pytest.fail)
    with pytest.raises(ValueError):
        fetch_fixture(source, [replace(ok, mime="application/pdf")])
    with pytest.raises(TimeoutError):
        fetch_fixture(source, [Reply(503)] * 4 + [ok], wait=lambda _: None)
    with pytest.raises(PermissionError):
        fetch_fixture(load_registry()["vn_dav_registration"], [ok])
