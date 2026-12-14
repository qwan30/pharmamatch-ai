import json
import os
from uuid import uuid4

import pytest

from pharmamatch_data.control import Control
from pharmamatch_data.pipeline import execute, silver, take_inputs


def test_offline_reproduction(tmp_path):
    first = take_inputs(tmp_path)
    second = take_inputs(tmp_path)
    assert len({r.acquisition_id for r in first + second}) == 8
    assert len(list(tmp_path.glob("bronze/*/*/original.csv"))) == 4
    a = silver(first, tmp_path, tmp_path / "one")
    b = silver(second, tmp_path, tmp_path / "two")
    assert a["logical_sha256"] == b["logical_sha256"]
    assert a["row_count"] > 0
    assert a["profile"]["accepted"] == a["row_count"]
    with pytest.raises(ValueError):
        silver(first[:-1], tmp_path, tmp_path / "missing")


@pytest.mark.skipif(os.environ.get("DP_INTEGRATION") != "1", reason="requires data stack")
def test_pipeline_replay(tmp_path):
    client = Control("test-" + uuid4().hex)
    first = execute(tmp_path, client)
    second = execute(tmp_path, client)
    assert second["release_id"] == first["release_id"]
    assert second["replayed"]
    assert client.current()["version"] == 1
    warehouse = json.loads(client.read("warehouse-manifest.json"))
    assert warehouse["release_id"] == first["release_id"]
    assert warehouse["snapshot_id"] == first["snapshot_id"]
    assert client.read("warehouse.duckdb")
    assert client.read("bi/export-manifest.json")
    from datetime import date

    from pharmamatch_data.history import backfill, lineage, replay

    pinned = tmp_path / "pin.json"
    pinned.write_bytes(client.read("manifest.json"))
    assert replay(client, pinned)["row_count"] == first["row_count"]
    window = backfill(client, pinned, "synthetic_award", date(2025, 3, 3), date(2025, 3, 4))
    assert window["count"] == 6
    assert all(entry["revision"] == 1 for entry in window["records"])
    assert client.current()["version"] == 1
    with pytest.raises(ValueError):
        backfill(client, pinned, "synthetic_award", date(2025, 1, 1), date(2027, 1, 1))
    award = json.loads(client.read("lineage-report.json"))["records"][0]
    record = lineage(client, first["release_id"], award["award_key"])
    assert record["record_hash"] == award["record_hash"]
    assert "raw_json" not in record
    with pytest.raises(LookupError):
        lineage(client, first["release_id"], "f" * 64)
    pinned.write_bytes(pinned.read_bytes() + b" ")
    with pytest.raises(ValueError, match="pin"):
        replay(client, pinned)
    with client.connect() as conn:
        assert (
            conn.execute(
                "SELECT state FROM data_run WHERE run_key=%s", (first["run_key"],)
            ).fetchone()["state"]
            == "PUBLISHED"
        )
    client.withdraw(first["release_id"], "denied on replay")
    with pytest.raises(PermissionError):
        execute(tmp_path, client)
