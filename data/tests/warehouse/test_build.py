import hashlib
import json
import subprocess
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pharmamatch_data.normalization import SILVER_SCHEMA, record_digest
from pharmamatch_data.quality import digest as logical_digest
from pharmamatch_data.warehouse import build
from pharmamatch_data.warehouse.build import _dbt
from pharmamatch_data.warehouse.feeds import stage_inputs


def award(key, price, revision=1, day=1, **overrides):
    when = date(2025, 1, day)
    record = {
        "kind": "award",
        "business_key": key,
        "revision": revision,
        "status": "AWARDED",
        "decision_id": key,
        "decision_date": when,
        "effective_date": when,
        "observed_at": datetime(2025, 2, 1, tzinfo=UTC),
        "line_id": "1",
        "registration_id": "R1",
        "product_name": "Example",
        "manufacturer_id": "M1",
        "manufacturer_name": "V1",
        "buyer_id": "B1",
        "supplier_id": "S" + key,
        "region": "West",
        "sku_id": "p11",
        "identity_status": "VERIFIED",
        "pack_size": 100,
        "unit": "BOX",
        "quantity": Decimal(1),
        "unit_price": Decimal(price),
        "reported_value": None,
        "currency": "VND",
        "tax_basis": "NET",
        "source_id": "fixture",
        "acquisition_id": "a1",
        "content_sha256": logical_digest([key, revision]),
        "source_record_key": "csv:2",
        "schema_version": "1",
        "parser_version": "1",
        "data_classification": "SYNTHETIC",
        "form": "TAB",
        "route": "ORAL",
        "release_type": "X",
        "ingredient": "Fiction",
        "strength": "500",
        "pack_text": "100",
        "country": "VN",
        "registrant": "Reg",
        "raw_json": "{}",
    }
    record.update(overrides)
    record.setdefault("evidence_refs", f"sha256:{record['content_sha256']}#row=2")
    record["record_hash"] = record_digest(record)
    return record


def silver(path: Path, rows, schema=SILVER_SCHEMA, **overrides):
    path.mkdir()
    src = path / "observations.parquet"
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), src)
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    manifest = {
        "classification": "SYNTHETIC",
        "schema_version": 1,
        "row_count": len(rows),
        "snapshot_id": digest,
        "logical_sha256": logical_digest(sorted(row["record_hash"] for row in rows)),
        "files": {src.name: digest},
        **overrides,
    }
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


@pytest.mark.parametrize("column", ["evidence_refs", "pack_text"])
def test_missing_column_is_rejected(tmp_path, column):
    schema = SILVER_SCHEMA.remove(SILVER_SCHEMA.get_field_index(column))
    src = silver(tmp_path / "src", [award("a", 10)], schema=schema)
    with duckdb.connect() as db, pytest.raises(ValueError, match="schema"):
        stage_inputs(db, src)


@pytest.mark.parametrize("field", ["snapshot_id", "logical_sha256"])
def test_unrelated_snapshot_is_rejected(tmp_path, field):
    src = silver(tmp_path / "src", [award("a", 10)], **{field: "f" * 64})
    with duckdb.connect() as db, pytest.raises(ValueError, match="digest"):
        stage_inputs(db, src)


@pytest.mark.parametrize("evidence", ["", "sha256:" + "3" * 64 + "#row=5"])
def test_unlinked_evidence_is_rejected(tmp_path, evidence):
    src = silver(tmp_path / "src", [award("a", 10, evidence_refs=evidence)])
    with duckdb.connect() as db, pytest.raises(ValueError, match="evidence"):
        stage_inputs(db, src)


def test_stale_row_hash_is_rejected(tmp_path):
    row = award("a", 95000)
    row["unit_price"] = Decimal(77777)
    src = silver(tmp_path / "src", [row])
    with duckdb.connect() as db, pytest.raises(ValueError, match="record digest"):
        stage_inputs(db, src)


def test_incremental_rejects_rehashed_changes_and_retains_prior(tmp_path):
    original = award("a", 95000)
    with duckdb.connect() as db:
        stage_inputs(db, silver(tmp_path / "original", [original]))
        for case, rows in [
            ("mutated", [award("a", 77777)]),
            ("missing", [award("b", 77777)]),
            ("conflicting", [original, award("a", 77777, source_id="reposted")]),
        ]:
            with pytest.raises(ValueError, match="revision"):
                stage_inputs(db, silver(tmp_path / case, rows))
            assert db.execute("select unit_price from silver.observations").fetchall() == [(95000,)]
        stage_inputs(db, silver(tmp_path / "replay", [award("a", 95000, acquisition_id="new")]))


def test_optional_feed_digest_and_atomic_rollback(tmp_path):
    src = silver(tmp_path / "src", [award("a", 95000)])
    manifest_path = src / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    feed = src / "pipeline_run.parquet"
    pq.write_table(pa.table({"run_id": ["a"], "dag": ["dbt"], "status": ["OK"]}), feed)
    manifest["files"][feed.name] = hashlib.sha256(feed.read_bytes()).hexdigest()
    with duckdb.connect() as db:
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="digest"):
            stage_inputs(db, src)
        manifest["snapshot_id"] = logical_digest(manifest["files"])
        manifest_path.write_text(json.dumps(manifest))
        stage_inputs(db, src)
        feed.write_bytes(b"tamper")
        with pytest.raises(ValueError, match="digest"):
            stage_inputs(db, src)
        assert db.execute("select run_id from silver.pipeline_run").fetchall() == [("a",)]


def test_dbt_environment_uses_allowlist(tmp_path, monkeypatch):
    for key in ("AWS_SECRET_ACCESS_KEY", "DBT_ENV_SECRET_TOKEN", "PYTHONPATH", "OTHER_VALUE"):
        monkeypatch.setenv(key, "should-not-propagate")

    def capture(command, *, env, **kwargs):
        leaked = [key for key, value in env.items() if value == "should-not-propagate"]
        assert not leaked
        assert env["DBT_SEND_ANONYMOUS_USAGE_STATS"] == "false"
        assert env["PM_WAREHOUSE_PATH"] == (tmp_path / "db").as_posix()
        raise TimeoutError

    monkeypatch.setattr(subprocess, "run", capture)
    with pytest.raises(TimeoutError):
        _dbt(tmp_path / "db", tmp_path, tmp_path)


def test_tamper_and_permissions_fail_before_build(tmp_path):
    bad = silver(tmp_path / "bad", [award("a", 95)])
    (bad / "observations.parquet").write_bytes(b"bad")
    with pytest.raises(ValueError, match="digest"):
        build(bad, tmp_path / "out", "bad")
    denied = silver(tmp_path / "denied", [award("b", 10, data_classification="QUARANTINED")])
    with pytest.raises(ValueError, match="classification"):
        build(denied, tmp_path / "out", "blocked")
    assert not (tmp_path / "out" / "warehouse-manifest.json").exists()


def test_dbt_replay_late_correction_and_full_rebuild(tmp_path):
    rows = [award("a", 95000), award("b", 98000)]
    rows += [
        award("a", 95000, source_id="reposted", content_sha256="1" * 64),
        award("tax", 100, tax_basis="UNKNOWN"),
        award("request", 400, kind="rfq", status="REQUESTED"),
        award("other", "14.01144", pack_size=3, sku_id="p12", currency="USD"),
    ]
    first = tmp_path / "first"
    manifest = build(silver(tmp_path / "src", rows), first, "r1")
    with duckdb.connect(str(first / "warehouse.duckdb"), read_only=True) as db:
        assert db.execute(
            "select median_price,sample_count from mart_price_intelligence where currency='VND'"
        ).fetchone() == (Decimal(965), 2)
        assert db.execute(
            "select sum(derived_value) from fact_drug_price where currency='VND'"
        ).fetchone() == (193000,)
        assert db.execute("select count(*) from fact_tender_award").fetchone() == (4,)
        assert db.execute("select count(*) from fact_procurement_request").fetchone() == (1,)
        assert db.execute(
            "select normalized_price from fact_drug_price where currency='USD'"
        ).fetchone()[0] == Decimal("4.670480")
        assert db.execute(
            "select count(*) from mart_data_quality where exclusion_reason='UNKNOWN_TAX'"
        ).fetchone() == (1,)
        assert manifest["release_id"] == "r1"
        assert (first / "bi" / "export-manifest.json").is_file()
        with pytest.raises(FileExistsError):
            build(tmp_path / "src", first, "r1")
        next_rows = rows + [
            award("b", 97000, revision=2, day=4, manufacturer_name="V2"),
            award(
                "b",
                97000,
                revision=3,
                day=5,
                manufacturer_name="V2",
                status="CANCELLED",
            ),
            award("new", 111, day=3),
            award("missing", 91, effective_date=None, decision_date=None),
        ]
        next_src = silver(tmp_path / "next", next_rows)
        inc = build(next_src, tmp_path / "inc", "r2", prior=first)
        assert db.execute("select count(*) from fact_tender_award").fetchone() == (4,)
    full = build(next_src, tmp_path / "full", "r2")
    assert inc["logical_sha256"] == full["logical_sha256"]
    with duckdb.connect(str(tmp_path / "inc" / "warehouse.duckdb"), read_only=True) as db:
        assert db.execute(
            "select count(*) from fact_drug_price where business_key='b'"
        ).fetchone() == (0,)
        assert db.execute(
            "select count(*) from dim_manufacturer where valid_from is not null"
        ).fetchone() == (2,)
        assert (
            db.execute(
                "select manufacturer_name from dim_manufacturer where is_current and "
                "valid_from is not null"
            ).fetchone()[0]
            == "V2"
        )
        assert db.execute(
            "select count(*) from fact_tender_award where business_key='b'"
        ).fetchone() == (3,)
