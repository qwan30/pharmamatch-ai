import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from pharmamatch_data.acquisition import Receipt, intake, read_verified
from pharmamatch_data.sources import REGISTRY_PATH, Registry, load_registry

FIX = Path(__file__).parents[1] / "fixtures"


def test_v1_contracts_have_not_drifted():
    contracts = FIX.parents[1] / "contracts"
    for filename, schema in [
        ("source.schema.json", Registry.json_schema()),
        ("acquisition-receipt.schema.json", Receipt.model_json_schema()),
    ]:
        Draft202012Validator.check_schema(schema)
        assert json.loads((contracts / filename).read_text(encoding="utf-8")) == schema


def test_repeated_permission_keys_cannot_silently_override_denials(tmp_path):
    path = tmp_path / "duplicate.json"
    source = REGISTRY_PATH.read_text(encoding="utf-8")
    path.write_text(source.replace('"fetch": "allowed"', '"fetch":"denied","fetch":"allowed"', 1))
    with pytest.raises(ValueError, match="duplicate"):
        load_registry(path)


def test_two_writers_one_blob_and_two_receipts(tmp_path):
    src = load_registry()["synthetic_award"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: intake(src, FIX / "award.csv", tmp_path), [1, 2]))
    assert len({r.acquisition_id for r in results}) == 2
    assert len(list(tmp_path.rglob("original.csv"))) == 1
    assert len(list(tmp_path.rglob("*.json"))) == 2
    for receipt in results:
        assert read_verified(receipt, tmp_path).startswith("registration_id,")
    (tmp_path / results[0].raw_object_uri).write_bytes(b"broken")
    with pytest.raises(ValueError, match="integrity"):
        read_verified(results[0], tmp_path)


def test_revocation_denies_replay_of_already_acquired_data(tmp_path, monkeypatch):
    path = tmp_path / "registry.json"
    src = load_registry()["synthetic_registration"]
    receipt = intake(src, FIX / "registration.csv", tmp_path)
    source_list = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    source_list.append(dict(src.model_dump(mode="json"), registry_version=2, status="withdrawn"))
    path.write_text(json.dumps(source_list), encoding="utf-8")
    monkeypatch.setattr("pharmamatch_data.sources.REGISTRY_PATH", path)
    with pytest.raises(PermissionError):
        read_verified(receipt, tmp_path)
    with pytest.raises(PermissionError):
        intake(src, FIX / "registration.csv", tmp_path)
