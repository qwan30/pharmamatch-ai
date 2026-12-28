import json

import pytest

from datasets.generator.groups import AXES
from evaluation.scripts import comparison


def test_comparison_pins_rendered_inventory_and_consumed_tables(tmp_path, monkeypatch):
    table = tmp_path / "catalog.jsonl"
    table.write_bytes(b"{}\n")
    files = {table.name: comparison.sha(table.read_bytes())}
    inventory = {**files, "documents/sample.pdf": "a" * 64}
    digest = comparison.sha(comparison.encode(inventory))
    pins = tmp_path / "pins.json"
    pins.write_text(
        json.dumps(
            {
                "release_eligible": False,
                "files": files,
                "dataset_by_font_sha256": {"font-a": "0" * 64, "font-b": digest},
            }
        )
    )
    monkeypatch.setattr(comparison, "PINS", pins)
    manifest = {
        "profile": "development",
        "holdout_status": "development_only",
        "release_eligible": False,
        "renderer": {"font_sha256": "font-b"},
        "files": inventory,
        "dataset_sha256": digest,
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    loaded, tables = comparison.load_corpus(tmp_path)
    assert loaded["dataset_sha256"] == digest
    assert tables == {table.name: [{}]}

    for change in (
        {"renderer": {"font_sha256": "font-a"}},
        {"dataset_sha256": "0" * 64},
        {"files": files},
    ):
        path.write_text(json.dumps({**manifest, **change}))
        with pytest.raises(ValueError, match="manifest changed"):
            comparison.load_corpus(tmp_path)

    path.write_text(json.dumps(manifest))
    table.write_bytes(b'{"tampered":true}\n')
    with pytest.raises(ValueError, match="checksum changed"):
        comparison.load_corpus(tmp_path)


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.syspath_prepend(str(comparison.ROOT / "services" / "ai"))
    from pharmamatch.matching import engine

    return engine


def sku(key, brand, manufacturer):
    return {
        "sku_id": key,
        "active": True,
        "brand": brand,
        "components": [
            {
                "ingredientCode": "PARACETAMOL",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        "manufacturer": manufacturer,
        "dosage_form": "TABLET",
        "route": "ORAL",
        "release_type": "IMMEDIATE",
        "pack": {
            "orderUnit": "BOX",
            "baseUnit": "TABLET",
            "baseUnitsPerOrderPack": 100,
        },
    }


def test_fuzzy_uses_name_and_strength_instead_of_matching_manufacturer(engine):
    catalog = [sku(f"d{i:03}", "Other", "Alpha 500mg") for i in range(40)]
    catalog.append(sku("target", "Alpha", "MFR-1"))
    for ordering in (catalog, list(reversed(catalog))):
        index = comparison.RetrievalIndex(ordering, engine)
        fuzzy, _, _ = index.rank("Alpha 500 mg")
        assert fuzzy[0] == "target"


def test_text_only_gates_abstain_when_clean_fields_exist_only_in_oracle(
    tmp_path, monkeypatch, engine
):
    target = sku("target", "Alpha", "MFR-1")
    labels = [
        {
            "row_id": "case",
            "expected_sku_id": "target",
            "auto_eligible": False,
            "expected_disposition": "NEEDS_REVIEW",
            "case_type": "noisy",
            "language": "en",
            "noise": "typo",
        }
    ]
    row = {
        **target,
        "row_id": "case",
        "supplier_id": "supplier",
        "supplier_code": None,
        "description": "Alpa 500 mg",
    }
    tables = {
        "catalog.jsonl": [target],
        "mappings.jsonl": [],
        "membership.jsonl": [
            {"row_id": "case", "split": "test", **dict.fromkeys(AXES, "scope")}
        ],
        "test/inputs.jsonl": [row],
        "test/labels.jsonl": labels,
    }
    pins = {"dataset_sha256": "0" * 64, "files": {}}
    monkeypatch.setattr(comparison, "load_corpus", lambda _: (pins, tables))
    original_rank = comparison.RetrievalIndex.rank
    ranked_text = []

    def record_rank(self, description):
        ranked_text.append(description)
        return original_rank(self, description)

    monkeypatch.setattr(comparison.RetrievalIndex, "rank", record_rank)

    clean_oracle = comparison.run(tmp_path, tmp_path / "clean-oracle")
    assert clean_oracle["variants"]["hybrid_rerank"]["overall"]["top_1"] == 1
    assert clean_oracle["variants"]["hybrid_rerank_gates"]["overall"]["top_1"] == 0
    metrics = json.loads((tmp_path / "clean-oracle" / "metrics.json").read_bytes())
    assert metrics["oracle_structured_gates"]["overall"]["top_1"] == 1

    tables["test/inputs.jsonl"] = [
        {**row, "brand": "Different", "manufacturer": None, "components": []}
    ]
    dirty_oracle = comparison.run(tmp_path, tmp_path / "dirty-oracle")
    assert clean_oracle["variants"] == dirty_oracle["variants"]
    assert ranked_text == ["Alpa 500 mg", "Alpa 500 mg"]
    metrics = json.loads((tmp_path / "dirty-oracle" / "metrics.json").read_bytes())
    assert metrics["oracle_structured_gates"]["overall"]["top_1"] == 0
    report = (tmp_path / "clean-oracle" / "report.md").read_text(encoding="utf-8")
    assert "End-to-End Extraction + Matching" in report
    assert "Oracle-Structured Gates" in report

    tables["test/inputs.jsonl"] = [
        {**row, "description": "Other Drug 650 mg/tablet", "supplier_code": "S-1"}
    ]
    tables["mappings.jsonl"] = [
        {
            "supplier_id": "supplier",
            "supplier_code": "S-1",
            "sku_id": "target",
            "active": True,
            "verified": True,
        }
    ]
    exact_conflict = comparison.run(tmp_path, tmp_path / "exact-conflict")
    assert exact_conflict["decision_paths"]["VERIFIED_IDENTIFIER"]["decisions"] == 0


def test_parse_text_row_ignores_semicolons_and_tabs_in_description(monkeypatch):
    monkeypatch.syspath_prepend(str(comparison.ROOT / "services" / "ai"))
    from evaluation.scripts.comparison_inputs import parse_text_row

    for description in (
        "Alpha; Beta; Gamma; Delta 500mg",
        "Alpha\tBeta\tGamma\t500mg",
    ):
        parsed = parse_text_row(description, "SUP-1")
        assert parsed["rawName"] == " ".join(description.split())
        assert parsed["supplierSku"] == "SUP-1"
