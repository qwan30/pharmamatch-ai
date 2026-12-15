from typing import Any

import pytest

from pharmamatch.matching.engine import (
    RetrievedRow,
    build_observed_for_candidate,
    match_document_rows,
)
from pharmamatch.matching.gates import evaluate_gates_from_dict
from pharmamatch.parsers.money_and_fields import (
    extract_pharma_attributes,
    observed_brand,
    observed_pack,
    observed_release_type,
)


@pytest.mark.parametrize(
    ("name", "route", "expected"),
    [
        ("Example ORAL / IV", "", "CONFLICT"),
        ("Example IV", "ORAL", "CONFLICT"),
        ("Example ORAL uống", "oral", "PASS"),
    ],
)
def test_conflicting_routes_block_exact_matches(
    name: str, route: str, expected: str
) -> None:
    row = {"rawName": name, "route": route, "supplierSku": "EXAMPLE"}
    candidate = {"route": "ORAL", "skuCode": "EXAMPLE", "mappingVerified": True}
    observed = build_observed_for_candidate(row, candidate, exact_id_match=True)
    assert evaluate_gates_from_dict(observed, candidate)["G06"] == expected


@pytest.mark.parametrize(
    ("raw_name", "strengths", "g03", "g04"),
    [
        ("Amoxicillin 500mg/5ml", ["500mg/5ml"], "CONFLICT", "CONFLICT"),
        ("Amoxicillin: 500mg/1 viên", [], "CONFLICT", "CONFLICT"),
        ("Paracetamol 500mg/5ml", ["500mg/5ml"], "PASS", "CONFLICT"),
        ("Paracetamol 500mg", ["500mg"], "PASS", "UNKNOWN"),
        ("Unlabeled 500mg", ["500mg"], "UNKNOWN", "UNKNOWN"),
        ("Unlabeled 500mg/5ml", ["500mg"], "UNKNOWN", "CONFLICT"),
        ("Paracetamol 650mg", ["650mg"], "PASS", "CONFLICT"),
        ("Paracetamol 500mg/1 viên", ["500mg"], "PASS", "PASS"),
        ("Paracetamol 500mg/1 viên", [], "PASS", "PASS"),
    ],
)
def test_identity_gates_use_document_evidence(
    raw_name: str, strengths: list[str], g03: str, g04: str
) -> None:
    candidate: dict[str, Any] = {
        "brand": "Example",
        "components": [
            {
                "ingredientCode": "PARACETAMOL",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
    }
    row = {"rawName": raw_name, "strengthRaw": strengths, "brand": "Example"}
    observed = build_observed_for_candidate(row, candidate, exact_id_match=False)
    result = evaluate_gates_from_dict(observed, candidate)
    assert (result["G03"], result["G04"]) == (g03, g04)


@pytest.mark.parametrize(
    ("name", "structured_strength", "verdict"),
    [
        ("Paracetamol 500mg/tablet", "0.5g/tablet", "PASS"),
        ("Acetaminophen 500mg/tablet", "500mg/tablet", "PASS"),
        ("Amoxicillin 250mg/5ml", "500mg/tablet", "CONFLICT"),
        ("Paracetamol 500mg/tablet", "500mg/5ml", "CONFLICT"),
        ("Example 500mg/tablet (Amoxicillin)", "500mg/tablet", "CONFLICT"),
        ("Example 500mg/5cc", "500mg/tablet", "CONFLICT"),
        ("Example 500mg per 5 cc", "500mg/tablet", "CONFLICT"),
        ("Example 500mg/0ml", "500mg/tablet", "CONFLICT"),
        ("Example 500mg/0 tablet", "500mg/tablet", "CONFLICT"),
        ("Example 500mg/tablet (Ibuprofen)", "500mg/tablet", "CONFLICT"),
        ("Example -500mg/tablet", "500mg/tablet", "CONFLICT"),
    ],
)
def test_names_resolve_only_through_observed_catalog_aliases(
    name: str, structured_strength: str, verdict: str
) -> None:
    candidate = {
        "skuCode": "EXAMPLE",
        "components": [
            {
                "ingredientCode": "ING-A",
                "ingredientNames": ["PARACETAMOL", "ACETAMINOPHEN"],
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        "mappingVerified": True,
    }
    row = {
        "rawName": name,
        "supplierSku": "EXAMPLE",
        "ingredientsRaw": ["ING-A"],
        "strengthRaw": [structured_strength],
    }
    observed = build_observed_for_candidate(row, candidate, exact_id_match=True)
    result = evaluate_gates_from_dict(observed, candidate)
    assert (result["G03"], result["G04"]) == (verdict, verdict)


def test_exact_match_can_use_the_verified_barcode() -> None:
    row = {"supplierSku": "UNMAPPED", "barcode": "123456789012"}
    candidate = {"verifiedIdentifiers": ["123456789012"], "mappingVerified": True}
    observed = build_observed_for_candidate(row, candidate, exact_id_match=True)
    assert observed["identifierKind"] == "BARCODE"
    assert observed["identifierValue"] == row["barcode"]
    assert evaluate_gates_from_dict(observed, candidate)["G01"] == "PASS"


def test_verified_identifier_cannot_override_inline_pack_or_release() -> None:
    candidate = {
        "skuCode": "EXAMPLE",
        "brand": "Example",
        "releaseType": "IMMEDIATE",
        "packOrderUnit": "BOX",
        "packBaseUnit": "TABLET",
        "packBaseUnitsPerOrderPack": 100,
        "mappingVerified": True,
    }
    row = {
        "rawName": "Example viên nén phóng thích kéo dài 500mg/tablet H50",
        "supplierSku": "EXAMPLE",
        "releaseType": "IMMEDIATE",
        "packRaw": "H100",
    }
    observation = build_observed_for_candidate(row, candidate, exact_id_match=True)
    gates = evaluate_gates_from_dict(observation, candidate)
    assert gates["G01"] == "PASS"
    assert gates["G07"] == gates["G09"] == "CONFLICT"


@pytest.mark.parametrize(
    ("pack", "expected"),
    [
        ("Hộp 10 vỉ x 10 viên", ("BOX", "TABLET", 100)),
        ("Hộp 3 vỉ x 10 viên nang", ("BOX", "CAPSULE", 30)),
        ("H100", ("BOX", "", 100)),
        ("H/10x10", ("BOX", "", 100)),
        ("Chai 60ml", ("BOTTLE", "ML", 60)),
        ("Tuýp 15g", ("TUBE", "G", 15)),
        ("Lọ 30 viên", ("BOTTLE", "TABLET", 30)),
    ],
)
def test_vietnamese_pack_keeps_count_and_unit(
    pack: str, expected: tuple[str, str, int]
) -> None:
    fields = extract_pharma_attributes(f"Example 500mg {pack}")
    assert fields.pack_raw == pack
    observed = build_observed_for_candidate(
        {"rawName": "Example", "packRaw": fields.pack_raw}, {}, exact_id_match=False
    )
    assert (
        observed["packOrderUnit"],
        observed["packBaseUnit"],
        observed["packBaseUnitsPerOrderPack"],
    ) == expected


@pytest.mark.parametrize(
    ("raw_name", "expected"),
    [
        ("Tobramycin Eye Drops 5ml", ""),
        ("Erythromycin 500mg", ""),
        ("Irbesartan 150mg", ""),
        ("Example DR 500mg", "DELAYED"),
        ("Example IR 500mg", "IMMEDIATE"),
        ("Example XR 500mg", "EXTENDED"),
    ],
)
def test_release_type_requires_word_boundaries(raw_name: str, expected: str) -> None:
    assert observed_release_type(raw_name) == expected


def test_shorthand_pack_does_not_swallow_vitamin_h_strength() -> None:
    fields = extract_pharma_attributes("Vitamin H 100 mg")
    assert fields.pack_raw is None
    assert fields.strength_raw == ["100 mg"]
    assert observed_pack("Vitamin H 100 mg", "") == ("", "", 0, False)
    assert observed_pack("Example H of 100", "") == ("", "", 0, False)


@pytest.mark.parametrize(
    ("raw_name", "strengths", "ingredients_raw", "expected"),
    [
        ("Paracetamol Extra", ["500mg/tablet"], ["ING-A"], ("PASS", "PASS")),
        ("Paracetamol Extra", [], [], ("PASS", "UNKNOWN")),
        ("Amoxicillin Extra", ["500mg/tablet"], ["ING-A"], ("CONFLICT", "CONFLICT")),
    ],
)
def test_separated_ingredient_and_strength_evidence(
    raw_name: str,
    strengths: list[str],
    ingredients_raw: list[str],
    expected: tuple[str, str],
) -> None:
    candidate = {
        "brand": "Paracetamol Extra",
        "components": [
            {
                "ingredientCode": "ING-A",
                "ingredientNames": ["PARACETAMOL"],
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
    }
    row = {
        "rawName": raw_name,
        "strengthRaw": strengths,
        "ingredientsRaw": ingredients_raw,
    }
    observed = build_observed_for_candidate(row, candidate, exact_id_match=False)
    gates = evaluate_gates_from_dict(observed, candidate)
    assert (gates["G03"], gates["G04"]) == expected


@pytest.mark.parametrize("signature", ["", "UNKNOWN"])
def test_hybrid_candidate_requires_known_identity_signature(signature: str) -> None:
    sku_id = "66666666-6666-4666-8666-666666666661"
    rev_id = "77777777-7777-4777-8777-777777777771"
    row_id = "88888888-8888-4888-8888-888888888881"
    rrev_id = "99999999-9999-4999-8999-999999999991"
    item: dict[str, Any] = {
        "skuId": sku_id,
        "skuRevisionId": rev_id,
        "skuCode": "SYN-1",
        "skuRevisionNo": 1,
        "brand": "Example",
        "status": "ACTIVE",
        "identitySignature": signature,
        "components": [],
    }
    report = match_document_rows(
        document_id="11111111-1111-4111-8111-111111111111",
        run_id="33333333-3333-4333-8333-333333333333",
        tenant_id="44444444-4444-4444-8444-444444444444",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[
            {
                "rowId": row_id,
                "rowRevisionId": rrev_id,
                "sourceRowKey": "S!R1",
                "rawName": "Example",
                "evidenceIds": ["ev-1"],
                "issues": [],
            }
        ],
        snapshot={},
        retrieved_rows={row_id: RetrievedRow(None, [item], {}, {}, {sku_id: 1})},
    )
    assert report["rows"][0]["candidates"][0]["gates"]["G10"] == "UNKNOWN"


def test_raw_name_infers_route_mfr_and_dosage_form_symmetrically() -> None:
    sku_id = "66666666-6666-4666-8666-666666666662"
    rev_id = "77777777-7777-4777-8777-777777777772"
    row_id = "88888888-8888-4888-8888-888888888882"
    rrev_id = "99999999-9999-4999-8999-999999999992"
    candidate: dict[str, Any] = {
        "skuId": sku_id,
        "skuRevisionId": rev_id,
        "skuRevisionNo": 1,
        "skuCode": "SYN-2",
        "brand": "Pana Fast",
        "genericName": "Paracetamol",
        "dosageForm": "TABLET",
        "route": "ORAL",
        "releaseType": "IMMEDIATE",
        "manufacturerCode": "SYN-MFR-01",
        "packOrderUnit": "BOX",
        "packBaseUnit": "TABLET",
        "packBaseUnitsPerOrderPack": 100,
        "status": "ACTIVE",
        "identitySignature": "sig-2",
        "verifiedIdentifiers": ["SUP-0202"],
        "verifiedAliases": [],
        "components": [
            {
                "ingredientCode": "ING-A",
                "ingredientNames": ["PARACETAMOL"],
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
    }
    row = {
        "rowId": row_id,
        "rowRevisionId": rrev_id,
        "sourceRowKey": "S!R2",
        "supplierSku": "SUP-0202",
        "rawName": "Pana Fast 500mg/tablet IV SYN-MFR-02",
        "evidenceIds": ["ev-1"],
        "issues": [],
    }
    obs = build_observed_for_candidate(row, candidate, exact_id_match=True)
    assert obs["route"] == "IV"
    assert obs["manufacturerCode"] == "SYN-MFR-02"
    assert obs["dosageForm"] == "tablet"

    report = match_document_rows(
        document_id="11111111-1111-4111-8111-111111111111",
        run_id="33333333-3333-4333-8333-333333333333",
        tenant_id="44444444-4444-4444-8444-444444444444",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[row],
        snapshot={"items": [candidate]},
    )
    assert report["rows"][0]["decision"] == "REJECTED_CONFLICT"
    assert report["rows"][0]["candidates"][0]["gates"]["G06"] == "CONFLICT"
    assert report["rows"][0]["candidates"][0]["gates"]["G08"] == "CONFLICT"


@pytest.mark.parametrize(
    "raw_name",
    ["Glucophage 500mg/tablet", "Glucophage Extra"],
)
def test_dynamic_catalog_ingredient_names_drive_g03_without_hardcoding(
    raw_name: str,
) -> None:
    candidate = {
        "brand": "Glucophage Extra",
        "components": [
            {
                "ingredientCode": "ING-MET",
                "ingredientNames": ["METFORMIN", "GLUCOPHAGE"],
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
    }
    row = {"rawName": raw_name, "strengthRaw": ["500mg/tablet"], "ingredientsRaw": []}
    observed = build_observed_for_candidate(row, candidate, exact_id_match=False)
    gates = evaluate_gates_from_dict(observed, candidate)
    assert (gates["G03"], gates["G04"]) == ("PASS", "PASS")


def test_pack_trailing_period_after_unit_matches_go() -> None:
    assert observed_pack("Example Hộp 100 viên.", "") == ("BOX", "TABLET", 100, False)
    assert observed_pack("Example Hộp 100.5", "") == ("", "", 0, False)
    unbounded_check = build_observed_for_candidate(
        {"rawName": "Duong huyet 500mg/tablet Ivermectin"}, {}, exact_id_match=False
    )
    assert unbounded_check["route"] == ""


def test_review_round1_parity_edge_cases() -> None:
    cand_ml = {
        "brand": "Dung dich",
        "components": [
            {
                "ingredientCode": "ING-X",
                "ingredientNames": ["ING-X"],
                "amount": "5",
                "unit": "ml",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
    }
    obs_cc = build_observed_for_candidate(
        {"rawName": "Dung dich 5 cc/1 viên", "ingredientsRaw": ["ING-X"]},
        cand_ml,
        exact_id_match=False,
    )
    assert evaluate_gates_from_dict(obs_cc, cand_ml)["G04"] == "PASS"

    assert observed_brand("Panadol vien nen") == "Panadol"
    assert observed_brand("Efferalgan effervescent tablet") == "Efferalgan"
    assert observed_brand("Mega500mg") == "Mega500mg"
    assert observed_pack("Hop 100 vienXYZ", "") == ("BOX", "", 100, False)

    dash_attrs = extract_pharma_attributes("Paracetamol-500mg")
    assert dash_attrs.strength_raw == ["500mg"]
    assert extract_pharma_attributes("Drug .5mg").strength_raw == []
    assert extract_pharma_attributes("Mega500mg").strength_raw == []

    unknown_id_obs = build_observed_for_candidate(
        {"rawName": "Example", "supplierSku": "UNKNOWN", "barcode": "8931234567890"},
        {"verifiedIdentifiers": ["8931234567890"]},
        exact_id_match=True,
    )
    assert unknown_id_obs["identifierKind"] == "BARCODE"
    assert unknown_id_obs["identifierValue"] == "8931234567890"

    conflict_empty = evaluate_gates_from_dict(
        {"identifierValue": "", "identifierConflict": True}, {}
    )
    assert conflict_empty["G01"] == "CONFLICT"

    unknown_g01 = evaluate_gates_from_dict(
        {"identifierValue": "UNKNOWN", "identifierVerified": False}, {}
    )
    assert unknown_g01["G01"] == "NOT_APPLICABLE"
