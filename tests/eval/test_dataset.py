import hashlib
import json
from pathlib import Path

import pytest

from datasets.generator import generate, verify


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_full_scale_identity_and_counts():
    from datasets.generator.checks import validate_tables
    from datasets.generator.records import corpus

    data, counts = corpus(False)
    validate_tables(data, counts, small=False)
    assert [
        len(data[s + "/inputs"]) for s in ("train", "calibration", "validation", "test")
    ] == [6000, 1800, 1800, 2400]
    assert len({offer["order_unit"] for offer in data["offers"]}) >= 2
    assert len({row["content_sha256"] for row in data["membership"]}) == 12000
    exact = [
        (row["supplier_id"], row["supplier_code"])
        for split in ("train", "calibration", "validation", "test")
        for row, label in zip(
            data[f"{split}/inputs"], data[f"{split}/labels"], strict=True
        )
        if label["case_type"] == "exact"
    ]
    assert len(set(exact)) == len(exact)
    data["validation/labels"][0]["expected_sku_id"] = "WRONG"
    with pytest.raises(ValueError):
        validate_tables(data, counts, small=False)


@pytest.mark.parametrize("reason", ["invented", "pack", "identifier", "strength"])
def test_critical_reason_must_describe_actual_change(reason):
    from datasets.generator.checks import validate_tables
    from datasets.generator.records import corpus

    data, counts = corpus(True)
    label = next(
        label
        for label in data["validation/labels"]
        if label["critical_conflicts"] == ["denominator"]
    )
    label["critical_conflicts"] = [reason]
    with pytest.raises(ValueError, match="conflict"):
        validate_tables(data, counts, small=True)


def test_duplicate_content_even_with_different_ids_and_valid_evidence():
    from datasets.generator.checks import validate_tables
    from datasets.generator.records import corpus, encode

    data, counts = corpus(True)
    indices = [
        i
        for i, label in enumerate(data["train/labels"])
        if label["case_type"] == "exact"
    ]
    first, other = indices[:2]
    source = data["train/inputs"][first]
    target = data["train/inputs"][other]
    target.update(source, row_id=target["row_id"])
    data["train/labels"][other]["evidence"]["sha256"] = hashlib.sha256(
        encode(target)
    ).hexdigest()
    data["train/labels"][other]["expected_sku_id"] = data["train/labels"][first][
        "expected_sku_id"
    ]
    data["membership"][other].update(data["membership"][first], row_id=target["row_id"])
    with pytest.raises(ValueError, match="duplicate.*content"):
        validate_tables(data, counts, small=True)


def test_membership_hash_derived_from_the_actual_input():
    from datasets.generator.checks import validate_tables
    from datasets.generator.records import corpus

    data, counts = corpus(True)
    data["membership"][0]["content_sha256"] = "f" * 64
    with pytest.raises(ValueError, match="content"):
        validate_tables(data, counts, small=True)


def test_replay_and_manifest(tmp_path):
    a = generate(tmp_path / "a", small=True)
    b = generate(tmp_path / "b", small=True)
    assert a == b == verify(tmp_path / "a")
    assert a["release_eligible"] is False
    assert a == generate(tmp_path / "a", small=True)
    assert a == verify(Path("datasets/fixtures/smoke"))
    assert json.loads(Path("datasets/manifests/synthetic-dev.json").read_text()) == a
    assert a["counts"]["hard_negative"] * 4 >= a["counts"]["matching"]
    assert a["counts"]["components"] == 20


@pytest.mark.parametrize(
    "file,field,value",
    [
        ("inputs", "expected_sku_id", "secret"),
        ("inputs", "description", "ocr_text=answer"),
        ("labels", "expected_sku_id", "bogus"),
        ("labels", "expected_disposition", "invalid"),
        ("inputs", "manufacturer", "changed"),
    ],
)
def test_tamper_even_after_editing_digest(tmp_path, file, field, value):
    dst = tmp_path / "corpus"
    manifest = generate(dst, small=True)
    rel = f"validation/{file}.jsonl"
    path = dst / rel
    rows = read(path)
    rows[0][field] = value
    path.write_bytes(
        b"".join(
            (
                json.dumps(
                    row, sort_keys=True, ensure_ascii=False, separators=(",", ":")
                )
                + "\n"
            ).encode()
            for row in rows
        )
    )
    manifest["files"][rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    (dst / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        verify(dst)


def test_never_overwrite_or_certify(tmp_path):
    path = tmp_path / "sealed"
    path.mkdir()
    checksum = path / "frozen-test.sha256"
    checksum.write_text("preserve")
    with pytest.raises(ValueError):
        generate(path, small=True)
    assert checksum.read_text() == "preserve"
    good = tmp_path / "good"
    generate(good, small=True)
    (good / "train/inputs.jsonl").unlink()
    with pytest.raises(ValueError):
        verify(good)
