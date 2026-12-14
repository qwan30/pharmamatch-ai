import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from pharmamatch_data.control import Conflict, Control, IntegrityError
from pharmamatch_data.pipeline import provenance


@pytest.fixture
def metadata():
    return provenance()


@pytest.fixture
def ledger():
    if os.environ.get("DP_INTEGRATION") != "1":
        pytest.skip("requires make dp-up and dp-test-integration")
    return Control("test-" + uuid4().hex)


def test_stale_source_permissions_deny_publication_and_reads(ledger):
    info = provenance()
    release = ledger.stage({"rows.json": b"ok"}, info)
    ledger.publish(release, 0)
    from unittest.mock import patch

    with patch("pharmamatch_data.sources.REGISTRY_PATH") as registry:
        registry.read_bytes.return_value = b"revocation"
        for name, pin in (("manifest.json", release), ("rows.json", None)):
            with pytest.raises(PermissionError):
                ledger.read(name, pin)
        with pytest.raises(PermissionError):
            ledger.publish(ledger.stage({"rows.json": b"bad"}, info), 1)


def test_immutable_lake_and_missing_upstream(ledger, metadata):
    key = f"test/{uuid4().hex}/row"
    ref = ledger.put_once("dp-bronze", key, b"v1")
    assert ref == ledger.put_once("dp-bronze", key, b"v1")
    with pytest.raises(IntegrityError):
        ledger.put_once("dp-bronze", key, b"v2")
    release = ledger.stage({"out": b"ok"}, {**metadata, "upstream": [ref]})
    ledger.publish(release, 0)
    missing = {**ref, "key": key + "-missing"}
    bad = ledger.stage({"out": b"ok"}, {**metadata, "upstream": [missing]})
    with pytest.raises(IntegrityError):
        ledger.publish(bad, 1)
    assert ledger.current()["version"] == 1


def test_runtime_cannot_delete(ledger):
    from minio.error import S3Error

    with pytest.raises(S3Error) as exc:
        ledger.store.remove_object(ledger.bucket, ledger.key(uuid4(), "nonexistent"))
    assert exc.value.code == "AccessDenied"


def test_crash_and_replay(ledger, metadata):
    first = ledger.stage({"rows.json": b"[1]"}, metadata)
    assert ledger.current() is None
    assert ledger.publish(first, 0) == 1
    assert ledger.publish(first, 0) == 1
    assert ledger.read("rows.json") == b"[1]"
    second = ledger.stage({"rows.json": b"[2]"}, metadata)
    with pytest.raises(RuntimeError):
        ledger.publish(second, 1, before_commit=lambda: (_ for _ in ()).throw(RuntimeError()))
    assert ledger.read("rows.json") == b"[1]"
    assert ledger.publish(second, 1) == 2
    with pytest.raises(Conflict):
        ledger.publish(first, 0)
    assert ledger.read("rows.json") == b"[2]"


def test_concurrent_publishers(ledger, metadata):
    versions = [ledger.stage({"rows.json": bytes([n])}, metadata) for n in range(2)]

    def try_publish(v):
        try:
            return ledger.publish(v, 0)
        except Conflict:
            return -1

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(try_publish, versions)) == [-1, 1]
    assert ledger.current()["version"] == 1


def test_corruption_and_revocation(ledger, metadata):
    good = ledger.stage({"rows.json": b"ok"}, metadata)
    ledger.publish(good, 0)
    bad = ledger.stage({"rows.json": b"fail"}, metadata)
    import io

    ledger.store.put_object(ledger.bucket, ledger.key(bad, "rows.json"), io.BytesIO(b"X"), 1)
    with pytest.raises(IntegrityError):
        ledger.publish(bad, 1)
    assert ledger.read("rows.json") == b"ok"
    ledger.withdraw(good, "rights withdrawn")
    with pytest.raises(PermissionError):
        ledger.read("rows.json")
    with pytest.raises(PermissionError):
        ledger.publish(good, 1)
