import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pytest

from pharmamatch_data.acquisition import intake
from pharmamatch_data.normalization import SILVER_SCHEMA, normalize
from pharmamatch_data.normalization.csv_rows import iter_rows, parse_decimal
from pharmamatch_data.sources import load_registry

FIX = Path(__file__).parents[1] / "fixtures"


@pytest.fixture(scope="module")
def batch(tmp_path_factory):
    store = tmp_path_factory.mktemp("silver")
    registry = load_registry()
    inputs = [
        intake(registry["synthetic_" + kind], FIX / f"{kind}.csv", store)
        for kind in ("registration", "correction", "award", "rfq", "award")
    ]
    return inputs, store


def test_preserve_identity_and_temporal_uncertainty(batch):
    inputs, store = batch
    output = normalize(inputs, store)
    pa.Table.from_pylist(output.rows, schema=SILVER_SCHEMA).validate(full=True)
    by_kind = {row["kind"]: row for row in output.rows}
    assert set(by_kind) == {"registration", "award", "rfq", "correction"}
    assert by_kind["registration"]["registration_id"].startswith("00")
    assert by_kind["correction"]["effective_date"] is None
    assert by_kind["rfq"]["unit_price"] is None
    assert by_kind["rfq"]["supplier_id"] is None
    assert all(row["evidence_refs"] for row in output.rows)
    awards = [row for row in output.rows if row["kind"] == "award"]
    assert {row["identity_status"] for row in awards} >= {
        "VERIFIED",
        "NEEDS_REVIEW",
        "REJECTED_CONFLICT",
    }
    assert all(row["sku_id"] is None for row in awards if row["identity_status"] != "VERIFIED")
    assert all(isinstance(row["decision_date"], date) for row in awards)
    assert {row["unit_price"] for row in awards} >= {Decimal(95000), Decimal(98000)}


def test_reconcile_repeat_input_and_order_independence(batch):
    inputs, store = batch
    before = normalize(inputs[:4], store)
    result = normalize(inputs, store)
    assert result.rows == normalize(reversed(inputs), store).rows
    assert result.profile["logical_sha256"] == before.profile["logical_sha256"]
    p = result.profile
    assert p["input_rows"] == p["accepted"] + p["rejected"] + p["duplicates"]
    assert p["duplicates"] > 0
    assert p["accepted"] == len(result.rows)
    assert p["rejected"] == len(result.rejected)


def test_tamper_and_schema_drift_block_before_processing(batch):
    inputs, store = batch
    with pytest.raises(ValueError):
        normalize([inputs[0].model_copy(update={"raw_object_uri": "../invalid"})], store)
    text = (FIX / "award.csv").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        list(iter_rows(text.replace("unit_price", "unreviewed", 1), "award"))


def test_exact_decimal_no_guesses():
    assert parse_decimal("95000.125000") == Decimal("95000.125")
    assert parse_decimal("") is None
    for invalid in ("95,000", "00123", "2.0000001", "-1", "1e3", "NaN", " 0", "1" * 33):
        with pytest.raises(ValueError):
            parse_decimal(invalid)


def test_source_evidence_is_synthetic_and_reports_missing_external_gates(batch, tmp_path):
    from pharmamatch_data.quality.reports import write_source_reports

    receipts, store = batch
    result = normalize(receipts, store)
    write_source_reports(tmp_path, receipts, result)
    dp01 = tmp_path / "dp01"
    assert "blocked_permission" in (dp01 / "real-source-proof.md").read_text(encoding="utf-8")
    proof = json.loads((dp01 / "receipt-replay.json").read_bytes())
    assert proof["receipts"] == 5 and proof["unique_objects"] == 4
    quality = json.loads((tmp_path / "dp03/quality-results.json").read_bytes())
    assert {r["rule_id"] for r in quality} >= {"DQ-04", "DQ-05", "DQ-07"}
    assert all(r["scope"] == "synthetic_csv" for r in quality)
    assert all(r["result"] == "pass" for r in quality)
    result.profile["accepted"] += 1
    with pytest.raises(ValueError, match="accounting"):
        write_source_reports(tmp_path / "tamper", receipts, result)


def test_authoritative_reference_is_required_for_fixture_join(batch):
    receipts, store = batch
    result = normalize([r for r in receipts if r.source_id == "synthetic_award"], store)
    assert all(row["identity_status"] == "NEEDS_REVIEW" for row in result.rows)
    assert all(row["sku_id"] is None for row in result.rows)
