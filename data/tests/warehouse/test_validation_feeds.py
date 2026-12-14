import json
from collections import Counter

import pytest

from pharmamatch_data import validation_feeds as demo


def test_project_only_validation_scenarios():
    rows = demo.events()
    assert len({r["event_id"] for r in rows}) == len(rows)
    assert {r["tenant_id"] for r in rows} == {"synthetic-local"}
    assert Counter(r["event_type"] for r in rows) == {
        "PO": 6,
        "RECEIPT": 6,
        "STOCK_IN": 6,
        "INVOICE": 3,
    }
    summary = demo.measure(rows)
    assert summary["po_vnd"] == 6 * 20 * 51500
    assert summary["received_packs"] == 84
    assert summary["stock_base_units"] == 8400
    assert summary["invoice_exceptions"] == 1


@pytest.mark.parametrize("field,value", [("tenant_id", "foreign"), ("qty", -1), ("amount_vnd", 1)])
def test_reject_tampered_events(field, value):
    rows = demo.events()
    rows[0][field] = value
    with pytest.raises(ValueError):
        demo.measure(rows)


def test_reject_forged_smoke(tmp_path, monkeypatch):
    run = demo.run_eval.run

    def forge(out):
        result = run(out)
        result["metrics"]["accepted"] = 24
        case = out / result["run_id"]
        (case / "metrics.json").write_text(json.dumps(result["metrics"]))
        (case / "manifest.json").write_text(json.dumps(result))
        return result

    monkeypatch.setattr(demo.run_eval, "run", forge)
    with pytest.raises(ValueError, match="smoke"):
        demo.score(tmp_path)


def test_real_dbt_build_keeps_tenders_isolated(tmp_path):
    out = tmp_path / "result"
    result = demo.run(out)
    assert result["release_eligible"] is False
    assert result["baseline"]["tenders"] == result["enriched"]["tenders"]
    assert result["baseline"]["tenders"]["lines"] == 5
    assert result["baseline"]["simulation_rows"] == 0
    assert result["enriched"]["simulation_rows"] == 21
    assert result["metrics"]["eligible_coverage"] == "0.500000000000"
    assert result["metrics"]["verified_precision"] == "1.000000000000"
    assert result["metrics"]["unsafe_share"] == "0E-12"
    assert json.loads((out / "reconciliation.json").read_bytes()) == result
    with pytest.raises(FileExistsError):
        demo.run(out)
