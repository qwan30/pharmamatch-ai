"""Integration checks for the live, request-scoped buyer decision."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from tests.integration.test_wp06_review import (
    _claim_task,
    _csv_quote,
    _find_member,
    _get_task_detail,
)
from tests.integration.test_wp07_procurement import (
    _create_pr,
    _create_sku,
    _create_supplier,
    _get_warehouse_id,
)
from tests.integration.test_wp08_receiving_inventory_invoicing import (
    _create_and_post_receipt,
    _create_dispatched_po,
)
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    USERS,
    api_request,
    oidc_token,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_review_tasks,
)

STRATEGY = "LOWEST_LANDED_COST"


def _request(token, method, path, *, tenant=TENANT_A, **options):
    return api_request(
        method, "/api/v1/" + path, token=token, tenant=tenant, **options
    )[2]


def apply_quote(
    admin: str,
    supplier_id: str,
    rows: list[tuple[dict, int, int]],
    *,
    shipping: int | None = 0,
    tax: int | None = 0,
) -> tuple[str, dict]:
    """Upload, confirm and apply a quote. Rows contain SKU, packs and unit price."""
    tag = uuid.uuid4().hex[:8].upper()
    by_code = {f"BQ-{tag}-{i}": row for i, row in enumerate(rows)}
    content = _csv_quote(
        [
            (
                code,
                f"{sku['brand']} ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01",
                str(qty),
                str(price),
            )
            for code, (sku, qty, price) in by_code.items()
        ]
    )
    _, _, finalized = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"quote-{tag}.csv",
        content_type="text/csv",
        content=content,
        declared_type="SUPPLIER_QUOTE",
        supplier_id=supplier_id,
    )
    doc_id = finalized[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, doc_id)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc_id, min_count=len(rows))
    for task in tasks:
        task_id = task["id"]
        path = f"review/tasks/{task_id}"
        detail = _get_task_detail(admin, TENANT_A, task_id)
        row = detail["row"]
        sku, _, _ = by_code[row["supplierSku"]]
        _, claim = _claim_task(admin, TENANT_A, task_id, detail["task"]["version"])
        corrected = _request(
            admin,
            "POST",
            path + "/correct",
            version=claim["data"]["version"],
            body={
                "brand": sku["brand"],
                "ingredientsRaw": ["ING-A"],
                "strengthRaw": ["500 mg/tablet"],
                "dosageForm": "TABLET",
                "route": "ORAL",
                "releaseType": "IMMEDIATE",
                "manufacturer": "SYN-MFR-01",
                "packRaw": "BOX 100 TABLET",
                "evidenceIds": row["evidenceIds"],
                "reason": "Verify exact identity against synthetic quote",
                "triggerRematch": False,
            },
        )
        _request(
            admin,
            "POST",
            path + "/decide",
            version=corrected["data"]["task"]["version"],
            body={
                "decision": "CONFIRM_MATCH",
                "skuId": sku["id"],
                "reason": "Verified synthetic row",
            },
        )
    document = _request(admin, "GET", f"documents/{doc_id}")["data"]["document"]
    assert document["status"] == "READY"
    body: dict[str, str | int] = {"reason": "Apply reviewed synthetic supplier terms"}
    if shipping is not None:
        body["shippingVnd"] = str(shipping)
    if tax is not None:
        body["missingTaxBps"] = tax
    applied = _request(
        admin,
        "POST",
        f"documents/{doc_id}/apply",
        body=body,
        version=document["version"],
    )["data"]
    assert applied["documentStatus"] == "APPLIED" and applied["appliedRowCount"] == len(
        rows
    )
    return doc_id, applied


def _sku(admin):
    tag = uuid.uuid4().hex[:8].upper()
    return _create_sku(
        admin,
        TENANT_A,
        sku_code=f"BD-{tag}",
        brand=f"Budget Med {tag}",
        identifier_value=f"GTIN-BD-{tag}",
    )


def _supplier(admin):
    tag = uuid.uuid4().hex[:8].upper()
    return _create_supplier(admin, TENANT_A, f"BS-{tag}", f"Budget Supplier {tag}")[
        "id"
    ]


def _demand(buyer, *lines):
    return _create_pr(
        buyer,
        TENANT_A,
        title="Synthetic sourcing request",
        warehouse_id=_get_warehouse_id(buyer, TENANT_A),
        lines=[{"skuId": sku["id"], "requestedPacks": count} for sku, count in lines],
    )["purchaseRequest"]


def _preview(buyer, pr, cap, **options):
    return _request(
        buyer,
        "POST",
        f"purchase-requests/{pr['id']}/sourcing/preview",
        body={"strategy": STRATEGY, "budgetVnd": str(cap)},
        **options,
    )["data"]


def _confirmation(preview):
    return {
        "strategy": STRATEGY,
        "budgetVnd": preview["budgetVnd"],
        "recommendationHash": preview["recommendationHash"],
        "allocations": [
            {
                k: allocation[k]
                for k in (
                    "requestLineId",
                    "offerId",
                    "offerRevisionId",
                    "allocatedPacks",
                )
            }
            for line in preview["lines"]
            for allocation in line["proposedAllocations"]
        ],
    }


def _commit(buyer, pr, body, status=201, **options):
    return _request(
        buyer,
        "POST",
        f"purchase-requests/{pr['id']}/sourcing/commit",
        version=pr["version"],
        body=body,
        expected_status=status,
        **options,
    )


def test_budget_requires_valid_cap_and_current_buyer_scope():
    admin, buyer = oidc_token("admin"), oidc_token("buyer")
    pr = _demand(buyer, (_sku(admin), 4))
    path = f"purchase-requests/{pr['id']}/sourcing/preview"
    for body in (
        {"strategy": STRATEGY},
        {"strategy": STRATEGY, "budgetVnd": "0"},
        {"strategy": STRATEGY, "budgetVnd": "500000001"},
        {"strategy": STRATEGY, "budgetVnd": "1.1"},
        {"strategy": STRATEGY, "budgetVnd": "1000", "asOfDate": "2025-01-01"},
        {"strategy": "MANUAL", "budgetVnd": "1"},
    ):
        _request(buyer, "POST", path, body=body, expected_status=422)
    body = {"strategy": STRATEGY, "budgetVnd": "500000000"}
    _request(buyer, "POST", path, body=body, tenant=TENANT_B, expected_status=404)
    key = str(uuid.uuid4())
    preview = _preview(buyer, pr, 500_000_000, idempotency_key=key)
    assert preview["requestVersion"] == pr["version"]
    assert preview["lines"][0]["unallocatedPacks"] == 4
    sku = _sku(admin)
    apply_quote(admin, _supplier(admin), [(sku, 3, 11000)])
    writable = _demand(buyer, (sku, 2))
    confirmation = _confirmation(_preview(buyer, writable, 22000))
    write_key = str(uuid.uuid4())
    _commit(buyer, writable, confirmation, idempotency_key=write_key)
    member = _find_member(admin, TENANT_A, USERS["buyer"])
    member_path = f"members/{member['id']}"
    reviewer = _request(
        admin,
        "PATCH",
        member_path,
        version=member["version"],
        body={"active": True, "roles": ["Reviewer"]},
    )["data"]
    try:
        for revoked_key in (write_key, str(uuid.uuid4())):
            _commit(buyer, writable, confirmation, 403, idempotency_key=revoked_key)
        for replay_key in (key, str(uuid.uuid4())):
            _request(
                buyer,
                "POST",
                path,
                body=body,
                idempotency_key=replay_key,
                expected_status=403,
            )
    finally:
        _request(
            admin,
            "PATCH",
            member_path,
            version=reviewer["version"],
            body={"active": member["active"], "roles": member["roles"]},
        )


def test_two_approved_rows_and_split_supplier_match_drafts_on_replay():
    admin, buyer = oidc_token("admin"), oidc_token("buyer")
    first, second = _sku(admin), _sku(admin)
    supplier_a, supplier_b = _supplier(admin), _supplier(admin)
    doc_a, _ = apply_quote(
        admin,
        supplier_a,
        [(first, 2, 10000), (second, 1, 20010)],
        shipping=1000,
        tax=500,
    )
    doc_b, _ = apply_quote(admin, supplier_b, [(first, 5, 12000)])
    pr = _demand(buyer, (first, 4), (second, 1))
    preview = _preview(buyer, pr, 68012)
    assert (preview["subtotalVnd"], preview["taxVnd"], preview["shippingVnd"]) == (
        "64010",
        "2001",
        "2000",
    )
    assert preview["totalVnd"] == "68011" and preview["remainingBudgetVnd"] == "1"
    assert preview["supplierCount"] == 2
    line = preview["lines"][0]
    assert {c["sourceDocumentId"] for c in line["candidates"]} == {doc_a, doc_b}
    assert all(c["sourceRowId"] for c in line["candidates"])
    assert [a["allocatedPacks"] for a in line["proposedAllocations"]] == [2, 2]
    body = _confirmation(preview)
    for missing in ("budgetVnd", "recommendationHash"):
        _commit(buyer, pr, {k: v for k, v in body.items() if k != missing}, 422)
    _commit(buyer, pr, {**body, "strategy": "MANUAL"}, 422)
    _commit(buyer, pr, {**body, "budgetVnd": "68010"}, 409)
    altered = _confirmation(preview)
    altered["allocations"][0]["allocatedPacks"] = 1
    _commit(buyer, pr, altered, 409)
    detail = _request(buyer, "GET", f"purchase-requests/{pr['id']}")["data"]
    assert not detail["sourcingPlans"] and not detail["purchaseOrders"]
    key = str(uuid.uuid4())
    committed = _commit(buyer, pr, body, idempotency_key=key)["data"]
    assert _commit(buyer, pr, body, idempotency_key=key)["data"] == committed
    assert committed["purchaseRequest"]["status"] == "ALLOCATED"
    orders = committed["purchaseOrders"]
    assert len(orders) == 2 and all(o["status"] == "DRAFT" for o in orders)
    assert {o["supplierId"]: o["totalVnd"] for o in orders} == {
        supplier_a: "44011",
        supplier_b: "24000",
    }
    restored = _request(buyer, "GET", f"purchase-requests/{pr['id']}")["data"]
    assert len(restored["purchaseOrders"]) == 2
    assert restored["sourcingPlans"] == [committed["plan"]]
    for key in ("budgetVnd", "recommendationHash", "totalVnd"):
        assert committed["plan"][key] == preview[key]


def test_unknown_terms_do_not_hide_shortfalls_or_compete_with_explicit_zero():
    admin, buyer = oidc_token("admin"), oidc_token("buyer")
    sku = _sku(admin)
    no_tax, _ = apply_quote(admin, _supplier(admin), [(sku, 5, 11000)], tax=None)
    no_freight, _ = apply_quote(
        admin, _supplier(admin), [(sku, 5, 12000)], shipping=None
    )
    verified, _ = apply_quote(admin, _supplier(admin), [(sku, 5, 13000)])
    pr = _demand(buyer, (sku, 3), (sku, 1))
    decision = _preview(buyer, pr, 35000)
    line, repeated = decision["lines"]
    by_doc = {c["sourceDocumentId"]: c for c in line["candidates"]}
    assert by_doc[no_tax]["taxUnknown"] and not by_doc[no_tax]["eligible"]
    assert by_doc[no_freight]["shippingUnknown"] and not by_doc[no_freight]["eligible"]
    assert by_doc[verified]["eligible"]
    assert decision["totalVnd"] == "26000" and decision["remainingBudgetVnd"] == "9000"
    assert line["unallocatedPacks"] == 1 and repeated["unallocatedPacks"] == 1
    full_cap = _preview(buyer, pr, 52000)
    assert full_cap["lines"][0]["unallocatedPacks"] == 0
    assert full_cap["lines"][1]["unallocatedPacks"] == 1
    assert full_cap["lines"][1]["warnings"]
    partial = _commit(buyer, pr, _confirmation(decision))["data"]
    assert partial["purchaseRequest"]["status"] == "PARTIALLY_ALLOCATED"
    assert partial["purchaseOrders"][0]["totalVnd"] == "26000"


def test_stock_and_offer_changes_require_new_confirmation():
    admin, buyer, manager = map(oidc_token, ("admin", "buyer", "manager"))
    sku, supplier = _sku(admin), _supplier(admin)
    apply_quote(admin, supplier, [(sku, 4, 25000)])
    pr = _demand(buyer, (sku, 3))
    empty_stock = _preview(buyer, pr, 80000)
    assert empty_stock["lines"][0]["availableBaseUnits"] == "0"
    po = _create_dispatched_po(
        buyer,
        manager,
        admin,
        TENANT_A,
        supplier_id=supplier,
        warehouse_id=pr["warehouseId"],
        sku_id=sku["id"],
        qty_packs=4,
    )
    _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["purchaseOrder"]["id"],
        warehouse_id=pr["warehouseId"],
        po_line_id=po["lines"][0]["id"],
        received_packs=4,
        lot_number="BD-" + uuid.uuid4().hex[:10],
        expiry_date=(datetime.now(UTC).date() + timedelta(days=730)).isoformat(),
    )
    _commit(buyer, pr, _confirmation(empty_stock), 409)
    stocked = _preview(buyer, pr, 80000)
    assert stocked["recommendationHash"] != empty_stock["recommendationHash"]
    assert stocked["lines"][0]["availableBaseUnits"] == "400"
    assert stocked["lines"][0]["warnings"]
    record = stocked["lines"][0]["candidates"][0]["trackRecord"]
    assert record["receipts"] == record["cleanReceipts"] == 1
    assert stocked["totalVnd"] == "75000"
    apply_quote(admin, _supplier(admin), [(sku, 4, 20000)])
    _commit(buyer, pr, _confirmation(stocked), 409)
    revised = _preview(buyer, pr, 80000)
    assert revised["recommendationHash"] != stocked["recommendationHash"]
    assert revised["totalVnd"] == "60000"
    saved = _commit(buyer, pr, _confirmation(revised))["data"]
    assert saved["purchaseOrders"][0]["totalVnd"] == "60000"
    _commit(buyer, pr, _confirmation(revised), 409)


def test_comparable_quote_history_and_duplicate_demand():
    admin, buyer = map(oidc_token, ("admin", "buyer"))
    sku, supplier = _sku(admin), _supplier(admin)
    older, _ = apply_quote(admin, supplier, [(sku, 5, 13000)])
    current, _ = apply_quote(admin, supplier, [(sku, 5, 12000)])
    request = _demand(buyer, (sku, 3))
    plan = _preview(buyer, request, 50000)
    assert "savingsVnd" not in plan and "fastestTotalVnd" not in plan
    by_doc = {c["sourceDocumentId"]: c for c in plan["lines"][0]["candidates"]}
    point = by_doc[current]["trackRecord"]["priorPrices"][0]
    assert by_doc[current]["trackRecord"]["priceDeltaVnd"] == "-1000"
    assert point["documentId"] == older and point["priceVnd"] == "13000"
    assert by_doc[older]["trackRecord"]["priorPrices"] == []
    _demand(buyer, (sku, 1))
    _commit(buyer, request, _confirmation(plan), 409)
    line = _preview(buyer, request, 50000)["lines"][0]
    assert line["otherOpenRequests"] == 1 and "CHECK_DUPLICATE" in line["warnings"]
