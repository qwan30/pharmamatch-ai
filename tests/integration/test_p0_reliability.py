"""Follow financial holds from a quarantined synthetic quote to a verified offer."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from tests.integration.test_budget_sourcing import _request, _sku, _supplier
from tests.integration.test_wp06_review import _claim_task, _get_task_detail
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    load_env,
    oidc_token,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_document_status,
    wait_for_job_state,
    wait_for_review_tasks,
)

OUT = Path(__file__).resolve().parents[2] / "artifacts/verify/p0"


def _upload(admin, text: str):
    tag = uuid.uuid4().hex[:8]
    _, _, finalized = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"quote-{tag}.csv",
        content_type="text/csv",
        content=text.encode(),
        declared_type="SUPPLIER_QUOTE",
        supplier_id=_supplier(admin),
    )
    return finalized[2]["data"]["document"]["id"]


def _claim(admin, task):
    _, body = _claim_task(admin, TENANT_A, task["id"], task["version"])
    return body["data"]


def _exclude(admin, task):
    _request(
        admin,
        "POST",
        f"review/tasks/{task['id']}/decide",
        version=task["version"],
        body={
            "decision": "EXCLUDE_ROW",
            "exclusionCode": "NON_PRODUCT",
            "reason": "Exclude freight note",
        },
    )


def test_unsupported_summary_stays_held():
    admin = oidc_token("admin", load_env())
    doc = _upload(
        admin,
        f"Name,Qty,Price\nSynthetic {uuid.uuid4().hex[:8]},2,12300\nGrand Total (VND),,25000",
    )
    detail = wait_for_document_status(
        admin, TENANT_A, doc, ("NEEDS_REVIEW", "READY", "FAILED")
    )
    assert detail["document"]["status"] == "NEEDS_REVIEW"
    extracted = _request(admin, "GET", f"documents/{doc}/extracted")["data"]
    trace = _request(admin, "GET", f"ai/trace?kind=document&id={doc}")["data"]
    assert "UNSUPPORTED_TOTAL" in trace["documentReasons"]
    assert len(extracted["extractedRows"]) == 1
    assert any(
        i["code"] == "UNSUPPORTED_TOTAL"
        for i in extracted["extractionSummary"]["issues"]
    )
    _request(
        admin,
        "POST",
        f"documents/{doc}/apply",
        version=detail["document"]["version"],
        body={"reason": "Attempt apply on summary hold"},
        expected_status=(409, 422),
    )


def test_mixed_quote_correction_rematches_without_losing_siblings():
    admin = oidc_token("admin", load_env())
    sku = _sku(admin)
    tag = uuid.uuid4().hex[:8]
    name = (
        f"{sku['brand']} ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01"
    )
    doc = _upload(
        admin,
        "SKU,Name,Qty,Price,Total\n"
        f"P0-{tag},{name},2,VND 12.300,25000\n"
        f"F1-{tag},Freight note one,1,100,100\n"
        f"F2-{tag},Freight note two,1,200,200\n",
    )
    matches = wait_for_document_matches(admin, TENANT_A, doc)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc, min_count=3)
    details = [_get_task_detail(admin, TENANT_A, t["id"]) for t in tasks]
    holds = {d["row"]["supplierSku"].split("-")[0]: d for d in details}
    target = holds["P0"]
    row = target["row"]
    assert row["unitPriceVnd"] == "12300" and row["lineTotalVnd"] == "25000"
    assert "LINE_TOTAL_MISMATCH" in row["issues"]
    assert all(r["selectedSkuId"] is None for r in matches["rows"])
    task = target["task"]
    path = "review/tasks/" + task["id"]
    _request(
        oidc_token("south", load_env()),
        "GET",
        path,
        tenant=TENANT_B,
        expected_status=404,
    )
    document = _request(admin, "GET", f"documents/{doc}")["data"]["document"]
    assert document["status"] == "NEEDS_REVIEW"
    early = _request(
        admin,
        "POST",
        f"documents/{doc}/apply",
        version=document["version"],
        body={"reason": "Premature apply"},
        expected_status=422,
    )
    assert early["code"] == "UNRESOLVED_REVIEW_TASKS"
    excluded = _claim(admin, holds["F1"]["task"])
    _exclude(admin, excluded)
    sibling = _claim(admin, holds["F2"]["task"])
    sibling = _request(
        admin,
        "POST",
        f"review/tasks/{sibling['id']}/correct",
        version=sibling["version"],
        body={
            "rawName": "Freight note two verified",
            "reason": "Verify separate fee",
            "evidenceIds": holds["F2"]["row"]["evidenceIds"],
            "triggerRematch": False,
        },
    )["data"]["task"]
    active = _claim(admin, task)
    decision = {
        "decision": "CONFIRM_MATCH",
        "skuId": sku["id"],
        "reason": "Check exact selection",
    }
    denied = _request(
        admin,
        "POST",
        path + "/decide",
        body=decision,
        version=active["version"],
        expected_status=422,
    )
    assert denied["code"] == "HARD_GATE_CONFLICT"
    fix = {
        "unitPriceVnd": "12500",
        "priceBasis": "NET",
        "brand": sku["brand"],
        "ingredientsRaw": ["ING-A"],
        "strengthRaw": ["500 mg/tablet"],
        "dosageForm": "TABLET",
        "route": "ORAL",
        "releaseType": "IMMEDIATE",
        "manufacturer": "SYN-MFR-01",
        "packRaw": "BOX 100 TABLET",
        "reason": "Verify synthetic price and pack against original",
        "triggerRematch": True,
        "evidenceIds": row["evidenceIds"],
    }
    _request(
        admin,
        "POST",
        path + "/correct",
        body=fix,
        version=task["version"],
        expected_status=409,
    )
    _request(
        admin,
        "POST",
        path + "/correct",
        body={**fix, "evidenceIds": holds["F1"]["row"]["evidenceIds"]},
        version=active["version"],
        expected_status=422,
    )
    result = _request(
        admin, "POST", path + "/correct", body=fix, version=active["version"]
    )["data"]
    wait_for_job_state(admin, TENANT_A, result["rematchJobId"], ("SUCCEEDED",))
    detail = _get_task_detail(admin, TENANT_A, task["id"])
    assert detail["row"]["unitPriceVnd"] == "12500" and detail["row"]["issues"] == []
    assert {r["revisionNo"]: r["unitPriceVnd"] for r in detail["revisions"]} == {
        1: "12300",
        2: "12500",
    }
    assert (
        _get_task_detail(admin, TENANT_A, excluded["id"])["task"]["status"]
        == "RESOLVED_EXCLUDED"
    )
    after = _get_task_detail(admin, TENANT_A, sibling["id"])["task"]
    assert (
        after["status"] == "IN_PROGRESS" and after["claimedBy"] == sibling["claimedBy"]
    )
    assert (
        after["version"] == sibling["version"]
        and after["leaseUntil"] == sibling["leaseUntil"]
    )
    _exclude(admin, after)
    current = detail["task"]
    if current["status"] == "OPEN":
        current = _claim(admin, current)
    _request(admin, "POST", path + "/decide", body=decision, version=current["version"])
    ready = _request(admin, "GET", f"documents/{doc}")["data"]["document"]
    assert ready["status"] == "READY"
    applied = _request(
        admin,
        "POST",
        f"documents/{doc}/apply",
        body={
            "reason": "Verified source price",
            "shippingVnd": "0",
            "missingTaxBps": 0,
        },
        version=ready["version"],
    )["data"]
    [offer_id] = applied["createdOfferIds"]
    offer = _request(admin, "GET", f"offers/{offer_id}")["data"]
    assert offer["priceVnd"] == "12500" and offer["skuId"] == sku["id"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "journey.json").write_text(
        json.dumps(
            {
                "document": doc,
                "task": task["id"],
                "blocked": denied["code"],
                "rematch": result["rematchJobId"],
                "offer": offer_id,
                "priceVnd": offer["priceVnd"],
                "siblingClaimPreserved": True,
            },
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )


def test_held_price_has_reviewable_source():
    admin = oidc_token("admin", load_env())
    tag = uuid.uuid4().hex[:8].upper()
    doc = _upload(
        admin,
        f"SKU,Name,Qty,Price,Total\nFX-{tag},Synthetic review {tag},2,12300,25000\n",
    )
    wait_for_document_matches(admin, TENANT_A, doc)
    [task] = wait_for_review_tasks(admin, TENANT_A, doc)
    row = _get_task_detail(admin, TENANT_A, task["id"])["row"]
    assert "LINE_TOTAL_MISMATCH" in row["issues"]
    assert row["unitPriceVnd"] == "12300" and row["lineTotalVnd"] == "25000"
    [anchor] = row["evidenceIds"]
    if dest := os.getenv("PM_P0_REVIEW_CASE"):
        Path(dest).write_text(
            json.dumps({"task": task["id"], "anchor": anchor, "tag": tag}),
            encoding="utf8",
        )
