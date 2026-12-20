from typing import Any

import pytest

from pharmamatch.matching.engine import RetrievedRow, match_document_rows

SKU: dict[str, Any] = {
    "skuId": "sku",
    "skuRevisionId": "v1",
    "skuRevisionNo": 1,
    "skuCode": "SYN-01",
    "brand": "Example",
    "verifiedAliases": ["Trade Name"],
    "status": "ACTIVE",
    "identitySignature": "synthetic",
    "dosageForm": "TABLET",
    "manufacturerCode": "SYN-MFR-01",
    "packOrderUnit": "BOX",
    "packBaseUnit": "TABLET",
    "packBaseUnitsPerOrderPack": 100,
    "components": [{"ingredientCode": "ING-A", "amount": "500", "unit": "mg"}],
}


def match(
    *, retrieved: RetrievedRow | None = None, outage: bool = False, **changes: Any
) -> dict[str, Any]:
    row = {
        "rowId": "r",
        "rowRevisionId": "rev",
        "sourceRowKey": "sheet!R2",
        "supplierSku": "SYN-01",
        "rawName": "Example tablet",
        "brand": "Example",
        "dosageForm": "TABLET",
        "manufacturer": "SYN-MFR-01",
        "evidenceIds": ["ev-2"],
        **changes,
    }
    result = match_document_rows(
        document_id="doc",
        run_id="run",
        tenant_id="tenant",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[row],
        snapshot={"items": [SKU]},
        retrieved_rows={"r": retrieved} if retrieved else None,
        simulate_qdrant_outage=outage,
    )
    assert result["summary"]["totalRows"] == 1
    return result["rows"][0]


def test_clear_id_still_auto_matches() -> None:
    assert match(orderUnit="PACK")["decision"] == "AUTO_MATCHED"
    assert match(rawName="Trade Name tablet")["decision"] == "AUTO_MATCHED"
    assert (
        match(rawName="Example tablet SYN-MFR-01 SYN-MFR-01")["decision"]
        == "AUTO_MATCHED"
    )


@pytest.mark.parametrize(
    ("name", "form"),
    [
        (
            "Budget Med 123 ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01",
            "TABLET",
        ),
        ("Budget Med 123 film-coated tablet", "FILM_COATED_TABLET"),
        ("Budget Med 123 viên nén bao phim", "FILM_COATED_TABLET"),
        ("Budget Med 123 oral ampoule", "ORAL_AMPOULE"),
    ],
)
def test_compatible_raw_evidence(name: str, form: str) -> None:
    item = {
        **SKU,
        "brand": "Budget Med 123",
        "dosageForm": form,
        "route": "ORAL",
        "releaseType": "IMMEDIATE",
        "components": [
            {
                "ingredientCode": "ING-A",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
    }
    ranked = RetrievedRow(None, [item], {"sku": 1}, {}, {}, exact_sku_id="sku")
    result = match(
        retrieved=ranked, rawName=name, brand="Budget Med 123", dosageForm=form
    )
    assert result["candidates"][0]["rejectionReasons"] == []


@pytest.mark.parametrize("retrieval", [False, True])
@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"issues": ["LINE_TOTAL_MISMATCH"]}, "G11_UNKNOWN"),
        ({"issues": ["FUTURE_ISSUE"]}, "G11_UNKNOWN"),
        ({"evidenceIds": []}, "G11_UNKNOWN"),
        ({"rawName": "OtherBrand tablet"}, "G02_CONFLICT"),
        ({"rawName": "ExampleOther tablet"}, "G02_CONFLICT"),
        ({"rawName": "Example tablet capsule"}, "G05_CONFLICT"),
        ({"rawName": "Example tablet SYN-MFR-01 SYN-MFR-02"}, "G08_CONFLICT"),
        ({"rawName": "Example capsule"}, "G05_CONFLICT"),
        ({"rawName": "Example tablet SYN-MFR-02"}, "G08_CONFLICT"),
        ({"orderUnit": "BOTTLE"}, "G09_CONFLICT"),
        ({"orderUnit": "BOX", "packRaw": "BOTTLE 100"}, "G09_CONFLICT"),
    ],
)
def test_blocked_candidate(
    changes: dict[str, Any], reason: str, retrieval: bool
) -> None:
    ranked = RetrievedRow(None, [SKU], {"sku": 1}, {}, {}, exact_sku_id="sku")
    row = match(retrieved=ranked if retrieval else None, **changes)
    assert row["selectedSkuId"] is None
    assert row["candidates"][0]["eligibleForAuto"] is False
    assert reason in row["reasonCodes"]
    for issue in changes.get("issues", []):
        assert issue in row["reasonCodes"]


@pytest.mark.parametrize(
    ("outage", "evidence", "decision", "reason"),
    [
        (False, [], "NEEDS_REVIEW", "INSUFFICIENT_EVIDENCE"),
        (True, ["ev"], "NEEDS_REVIEW", "INDEX_UNAVAILABLE"),
        (False, ["ev"], "UNMATCHED", "NO_CANDIDATES"),
    ],
)
def test_empty_ranking(
    outage: bool, evidence: list[str], decision: str, reason: str
) -> None:
    row = match(
        retrieved=RetrievedRow(None, [], {}, {}, {}),
        outage=outage,
        evidenceIds=evidence,
    )
    assert row["decision"] == decision
    assert row["decisionReason"] == reason
    assert reason in row["reasonCodes"]
    assert row["selectedSkuId"] is None
