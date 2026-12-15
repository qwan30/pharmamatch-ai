from __future__ import annotations

import concurrent.futures
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    api_request,
    load_env,
    oidc_token,
    psql_json,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_review_tasks,
    write_wp07_log,
)


def _get_warehouse_id(token: str, tenant: str) -> str:
    _, _, res = api_request(
        "GET", "/api/v1/warehouses?limit=20", token=token, tenant=tenant, expected_status=200
    )
    items = res.get("data") or []
    assert len(items) >= 1, f"No warehouses found for tenant {tenant}"
    return str(items[0]["id"])


def _create_sku(
    token: str,
    tenant: str,
    *,
    sku_code: str,
    brand: str,
    identifier_value: str,
) -> dict[str, Any]:
    _, _, res = api_request(
        "POST",
        "/api/v1/catalog/skus",
        token=token,
        tenant=tenant,
        body={
            "skuCode": sku_code,
            "brand": brand,
            "genericName": brand,
            "manufacturerCode": "SYN-MFR-01",
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "provenance": "synthetic-wp07",
            "status": "ACTIVE",
            "components": [
                {
                    "ingredientCode": "ING-A",
                    "amount": "500",
                    "unit": "mg",
                    "denominatorAmount": "1",
                    "denominatorUnit": "tablet",
                }
            ],
            "pack": {
                "orderUnit": "BOX",
                "baseUnit": "TABLET",
                "baseUnitsPerOrderPack": 100,
                "levels": [
                    {"unit": "BOX", "count": 10, "child": "BLISTER"},
                    {"unit": "BLISTER", "count": 10, "child": "TABLET"},
                ],
            },
            "identifiers": [
                {"kind": "GTIN", "value": identifier_value, "verified": True}
            ],
        },
        expected_status=201,
    )
    return res["data"]


def _create_supplier(token: str, tenant: str, code: str, name: str, lead_days: int = 2) -> dict[str, Any]:
    _, _, res = api_request(
        "POST",
        "/api/v1/suppliers",
        token=token,
        tenant=tenant,
        body={
            "code": code,
            "name": name,
            "status": "ACTIVE",
            "leadDays": lead_days,
        },
        expected_status=201,
    )
    return res["data"]


def _create_offer(
    token: str,
    tenant: str,
    *,
    supplier_id: str,
    sku: dict[str, Any],
    supplier_sku_code: str,
    price_vnd: str,
    tax_bps: int = 500,
    moq: int = 1,
    available_packs: int | None = 100,
    valid_from: str = "2025-01-01",
    valid_to: str = "2028-12-31",
    lead_days: int = 2,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "supplierId": supplier_id,
        "skuId": sku["id"],
        "skuRevisionId": sku["revisionId"],
        "supplierSkuCode": supplier_sku_code,
        "orderUnit": "BOX",
        "baseUnitsPerOrderPack": 100,
        "priceVnd": price_vnd,
        "taxBps": tax_bps,
        "moq": moq,
        "availablePacks": available_packs,
        "validFrom": valid_from,
        "validTo": valid_to,
        "leadDays": lead_days,
        "source": "synthetic-wp07",
        "status": "ACTIVE",
    }
    _, _, res = api_request(
        "POST", "/api/v1/offers", token=token, tenant=tenant, body=body, expected_status=201
    )
    return res["data"]


def _create_pr(
    token: str,
    tenant: str,
    *,
    warehouse_id: str,
    title: str,
    lines: list[dict[str, Any]],
) -> dict[str, Any]:
    _, _, res = api_request(
        "POST",
        "/api/v1/purchase-requests",
        token=token,
        tenant=tenant,
        body={
            "warehouseId": warehouse_id,
            "title": title,
            "needByDate": "2027-06-01",
            "lines": lines,
        },
        expected_status=201,
    )
    return res["data"]


def _csv_purchase_list(rows: list[tuple[str, str, str, str]]) -> bytes:
    lines = ["supplier_sku_code,description,qty_packs,unit_price_vnd"]
    for code, desc, qty, price in rows:
        lines.append(f'{code},"{desc}",{qty},{price}')
    return ("\n".join(lines) + "\n").encode()


def test_at15_purchase_list_apply_and_zero_dup_replay() -> None:
    """AT-15 (WP07 slice): PURCHASE_LIST apply creates purchase_requests with provenance and zero-duplicate idempotent replay."""
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-15 PURCHASE_LIST APPLY & ZERO-DUP REPLAY (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    brand = f"Order List Med {tag}"
    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"PL-{tag}",
        brand=brand,
        identifier_value=f"GTIN-PL-{tag}",
    )

    csv_bytes = _csv_purchase_list(
        [(f"PL-ROW-{tag}", f"{brand} ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01", "25", "80000")]
    )
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at15-plist-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
        declared_type="PURCHASE_LIST",
    )
    doc_id = fin[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc_id, min_count=1, timeout_s=60.0)
    t = tasks[0]
    _, _, detail_res = api_request(
        "GET", f"/api/v1/review/tasks/{t['id']}", token=admin, tenant=TENANT_A, expected_status=200
    )
    detail = detail_res["data"]
    _, _, cl = api_request(
        "POST",
        f"/api/v1/review/tasks/{t['id']}/claim",
        token=admin,
        tenant=TENANT_A,
        version=detail["task"]["version"],
        body={"leaseMinutes": 15},
        expected_status=200,
    )
    _, _, corr = api_request(
        "POST",
        f"/api/v1/review/tasks/{t['id']}/correct",
        token=admin,
        tenant=TENANT_A,
        version=cl["data"]["version"],
        body={
            "brand": brand,
            "ingredientsRaw": ["ING-A"],
            "strengthRaw": ["500 mg/tablet"],
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "evidenceIds": list(detail["row"].get("evidenceIds") or []),
            "reason": "Normalize purchase list line for apply",
            "triggerRematch": False,
        },
        expected_status=200,
    )
    api_request(
        "POST",
        f"/api/v1/review/tasks/{t['id']}/decide",
        token=admin,
        tenant=TENANT_A,
        version=corr["data"]["task"]["version"],
        body={"decision": "CONFIRM_MATCH", "skuId": sku["id"], "reason": "Confirmed purchase list SKU"},
        expected_status=200,
    )

    _, _, doc_ready = api_request(
        "GET", f"/api/v1/documents/{doc_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    idem = f"apply-pl-{tag}"
    apply_body = {
        "reason": "Apply synthetic purchase list to procurement",
        "warehouseId": wh_id,
        "needByDate": "2027-06-15",
    }
    _, _, app1 = api_request(
        "POST",
        f"/api/v1/documents/{doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=doc_ready["data"]["document"]["version"],
        idempotency_key=idem,
        body=apply_body,
        expected_status=200,
    )
    d1 = app1["data"]
    assert d1["documentStatus"] == "APPLIED", d1
    pr_id = d1.get("createdPurchaseRequestId")
    assert pr_id, f"Expected createdPurchaseRequestId on PURCHASE_LIST apply: {d1}"

    # Replay with same Idempotency-Key -> identical response & zero duplicate PRs
    _, _, app2 = api_request(
        "POST",
        f"/api/v1/documents/{doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=doc_ready["data"]["document"]["version"],
        idempotency_key=idem,
        body=apply_body,
        expected_status=200,
    )
    assert app2["data"] == d1, (app2["data"], d1)

    _, _, pr_detail = api_request(
        "GET", f"/api/v1/purchase-requests/{pr_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    lines = pr_detail["data"]["lines"]
    assert len(lines) == 1 and lines[0]["skuId"] == sku["id"] and lines[0]["requestedPacks"] == 25, lines

    pr_sql = psql_json(
        f"SELECT json_build_object('cnt', (SELECT count(*) FROM purchase_requests WHERE source_document_id = '{doc_id}'));"
    )
    assert int(pr_sql["cnt"]) == 1, pr_sql
    logs.append(f"AT-15 PURCHASE_LIST apply PASS: doc={doc_id} pr={pr_id} requestedPacks=25 zero_dup_replay=True")
    write_wp07_log("at15-purchase-list-apply.log", logs)


def test_at16_offer_compare_and_split_sourcing_plan() -> None:
    """AT-16: Sourcing preview flags expired/MOQ offers and commits split sourcing across two suppliers."""
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-16 OFFER COMPARE & SPLIT SOURCING (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"SPL-{tag}", brand=f"Split Med {tag}", identifier_value=f"GTIN-SPL-{tag}"
    )
    sup_a = _create_supplier(admin, TENANT_A, f"SPA-{tag}", f"Supplier A {tag}", lead_days=2)
    sup_b = _create_supplier(admin, TENANT_A, f"SPB-{tag}", f"Supplier B {tag}", lead_days=4)
    sup_exp = _create_supplier(admin, TENANT_A, f"SPE-{tag}", f"Supplier Expired {tag}", lead_days=1)

    off_a = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup_a["id"],
        sku=sku,
        supplier_sku_code=f"OA-{tag}",
        price_vnd="50000",
        moq=5,
        available_packs=30,
        lead_days=2,
    )
    off_b = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup_b["id"],
        sku=sku,
        supplier_sku_code=f"OB-{tag}",
        price_vnd="55000",
        moq=1,
        available_packs=50,
        lead_days=4,
    )
    off_exp = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup_exp["id"],
        sku=sku,
        supplier_sku_code=f"OE-{tag}",
        price_vnd="30000",
        moq=1,
        available_packs=100,
        valid_from="2020-01-01",
        valid_to="2020-12-31",
        lead_days=1,
    )

    pr_detail = _create_pr(
        admin,
        TENANT_A,
        warehouse_id=wh_id,
        title=f"AT-16 Split Sourcing {tag}",
        lines=[{"skuId": sku["id"], "requestedPacks": 60}],
    )
    pr = pr_detail["purchaseRequest"]
    pr_line = pr_detail["lines"][0]

    _, _, prev_res = api_request(
        "POST",
        f"/api/v1/purchase-requests/{pr['id']}/sourcing/preview",
        token=admin,
        tenant=TENANT_A,
        body={"strategy": "LOWEST_TOTAL_VND"},
        expected_status=200,
    )
    prev = prev_res["data"]
    assert int(prev["totalVnd"]) > 0, prev
    cands = prev["lines"][0]["candidates"]
    exp_cand = next((c for c in cands if c["offerId"] == off_exp["id"]), None)
    assert exp_cand is not None and exp_cand["eligible"] is False, cands
    logs.append(f"AT-16 preview PASS: expired offer flagged ineligible, preview totalVnd={prev['totalVnd']}")

    _, _, comm_res = api_request(
        "POST",
        f"/api/v1/purchase-requests/{pr['id']}/sourcing/commit",
        token=admin,
        tenant=TENANT_A,
        version=pr["version"],
        body={
            "strategy": "MANUAL",
            "notes": "Split 30 + 30 across Supplier A and B",
            "allocations": [
                {
                    "requestLineId": pr_line["id"],
                    "offerId": off_a["id"],
                    "offerRevisionId": off_a["revisionId"],
                    "allocatedPacks": 30,
                },
                {
                    "requestLineId": pr_line["id"],
                    "offerId": off_b["id"],
                    "offerRevisionId": off_b["revisionId"],
                    "allocatedPacks": 30,
                },
            ],
        },
        expected_status=(200, 201),
    )
    comm = comm_res["data"]
    assert comm["purchaseRequest"]["status"] == "ALLOCATED", comm["purchaseRequest"]
    assert len(comm["purchaseOrders"]) == 2, comm["purchaseOrders"]
    assert {po["supplierId"] for po in comm["purchaseOrders"]} == {sup_a["id"], sup_b["id"]}
    logs.append(f"AT-16 split commit PASS: 2 DRAFT POs created {[po['poNo'] for po in comm['purchaseOrders']]}")
    expected = ((30, "PARTIALLY_ALLOCATED"), (0, "OPEN"))
    previous_version = comm["purchaseRequest"]["version"]
    for order, (packs, status) in zip(comm["purchaseOrders"], expected, strict=True):
        cancel_path = f"/api/v1/purchase-orders/{order['id']}/cancel"
        api_request(
            "POST", cancel_path, token=admin, tenant=TENANT_A,
            version=order["version"], body={"reason": "Synthetic cancellation"},
            expected_status=200,
        )
        _, _, restored = api_request(
            "GET", f"/api/v1/purchase-requests/{pr['id']}",
            token=admin, tenant=TENANT_A, expected_status=200,
        )
        request = restored["data"]["purchaseRequest"]
        assert restored["data"]["lines"][0]["allocatedPacks"] == packs
        assert request["status"] == status and request["version"] > previous_version
        previous_version = request["version"]
        logs.append(f"AT-16 cancel PASS: {packs} reserved, status {status}")
    write_wp07_log("at16-split-sourcing.log", logs)


def test_at17_concurrent_sourcing_over_allocation_blocked() -> None:
    """AT-17: Concurrent sourcing commits exceeding requestedPacks are serialized via FOR UPDATE and excess is rejected (409)."""
    env = load_env()
    admin = oidc_token("admin", env)
    manager = oidc_token("manager", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-17 CONCURRENT OVER-ALLOCATION BLOCK (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"CON-{tag}", brand=f"Conc Med {tag}", identifier_value=f"GTIN-CON-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"SPC-{tag}", f"Conc Supplier {tag}")
    off = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup["id"],
        sku=sku,
        supplier_sku_code=f"OC-{tag}",
        price_vnd="40000",
        available_packs=200,
    )
    pr_detail = _create_pr(
        admin,
        TENANT_A,
        warehouse_id=wh_id,
        title=f"AT-17 Concurrent PR {tag}",
        lines=[{"skuId": sku["id"], "requestedPacks": 50}],
    )
    pr = pr_detail["purchaseRequest"]
    pr_line = pr_detail["lines"][0]

    def _commit(tok: str) -> tuple[int, Any]:
        st, _, body = api_request(
            "POST",
            f"/api/v1/purchase-requests/{pr['id']}/sourcing/commit",
            token=tok,
            tenant=TENANT_A,
            version=pr["version"],
            body={
                "strategy": "MANUAL",
                "allocations": [
                    {
                        "requestLineId": pr_line["id"],
                        "offerId": off["id"],
                        "offerRevisionId": off["revisionId"],
                        "allocatedPacks": 40,
                    }
                ],
            },
            expected_status=(200, 201, 409),
        )
        return st, body

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_commit, admin)
        f2 = pool.submit(_commit, manager)
        r1, r2 = f1.result(), f2.result()

    statuses = sorted([r1[0], r2[0]])
    assert statuses[0] in (200, 201) and statuses[1] == 409, (r1, r2)

    _, _, after = api_request(
        "GET", f"/api/v1/purchase-requests/{pr['id']}", token=admin, tenant=TENANT_A, expected_status=200
    )
    alloc_after = after["data"]["lines"][0]["allocatedPacks"]
    assert alloc_after == 40, after["data"]["lines"]

    # Even sequentially with the new version, allocating another 20 (> 10 remaining) MUST fail with 409
    st_over, _, body_over = api_request(
        "POST",
        f"/api/v1/purchase-requests/{pr['id']}/sourcing/commit",
        token=admin,
        tenant=TENANT_A,
        version=after["data"]["purchaseRequest"]["version"],
        body={
            "strategy": "MANUAL",
            "allocations": [
                {
                    "requestLineId": pr_line["id"],
                    "offerId": off["id"],
                    "offerRevisionId": off["revisionId"],
                    "allocatedPacks": 20,
                }
            ],
        },
        expected_status=409,
    )
    assert st_over == 409, body_over
    logs.append(f"AT-17 PASS: race={statuses} allocatedPacks={alloc_after}/50 over-alloc=409({body_over.get('code')})")
    write_wp07_log("at17-concurrent-allocation.log", logs)


def test_at18_po_revisions_sod_self_approval_and_two_step_20m_threshold() -> None:
    """AT-18: Immutable PO revisions + snapshot_hash, SoD self-approval denied (403), and >= 20M VND requires 2 distinct approvers."""
    env = load_env()
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-18 PO REVISIONS, SOD & >=20M TWO-STEP APPROVALS (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"SOD-{tag}", brand=f"HighValue Med {tag}", identifier_value=f"GTIN-SOD-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"SPS-{tag}", f"SoD Supplier {tag}")
    off = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup["id"],
        sku=sku,
        supplier_sku_code=f"OS-{tag}",
        price_vnd="100000",
        tax_bps=500,
        available_packs=500,
    )

    # Buyer creates DRAFT PO >= 20,000,000 VND (250 * 100,000 = 25,000,000 + 5% tax = 26,250,000 VND)
    draft = {
        "supplierId": sup["id"],
        "warehouseId": wh_id,
        "shippingVnd": "0",
        "notes": f"AT-18 high value PO {tag}",
        "lines": [
            {
                "skuId": sku["id"],
                "offerId": off["id"],
                "offerRevisionId": off["revisionId"],
                "qtyPacks": 250,
                "unitPriceVnd": "100000",
                "taxBps": 500,
                "discountVnd": "0",
            }
        ],
    }
    _, _, po_res = api_request(
        "POST",
        "/api/v1/purchase-orders",
        token=buyer,
        tenant=TENANT_A,
        body=draft,
        expected_status=201,
    )
    po = po_res["data"]["purchaseOrder"]
    assert int(po["subtotalVnd"]) == 25_000_000, po
    assert int(po["taxVnd"]) == 1_250_000, po
    assert int(po["totalVnd"]) == 26_250_000, po

    # Buyer submits -> immutable revision + snapshotHash + 2 required approval steps
    _, _, sub_res = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/submit",
        token=buyer,
        tenant=TENANT_A,
        version=po["version"],
        body={"notes": "Submit for 2-step approval"},
        expected_status=200,
    )
    po = sub_res["data"]["purchaseOrder"]
    snap_hash = po["snapshotHash"]
    assert po["status"] == "SUBMITTED" and po["requiredApprovals"] == 2 and len(snap_hash) == 64, po

    def pending_step(token: str) -> dict:
        from urllib.parse import urlencode

        steps = []
        params = {"limit": "100"}
        while True:
            _, _, queue = api_request(
                "GET", f"/api/v1/approvals?{urlencode(params)}", token=token, tenant=TENANT_A, expected_status=200
            )
            steps.extend(item for item in queue["data"] if item["purchaseOrderId"] == po["id"])
            cursor = queue["meta"].get("next_cursor")
            if not cursor:
                break
            assert cursor != params.get("cursor")
            params["cursor"] = cursor
        (step,) = steps
        return step

    first = pending_step(manager)
    assert first["stepNo"] == 1 and first["canApprove"], first

    # SoD: Buyer (creator/submitter) CANNOT self-approve -> 403
    _, _, sod_err = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=buyer,
        tenant=TENANT_A,
        version=po["version"],
        body={"snapshotHash": snap_hash, "reason": "Illegal self-approval attempt"},
        expected_status=403,
    )
    logs.append(f"AT-18 self-approval blocked PASS: 403 {sod_err.get('code')}")

    # Step 1: Manager approves -> still SUBMITTED (1/2)
    _, _, ap1 = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=po["version"],
        body={"snapshotHash": snap_hash, "reason": "Manager first approval"},
        expected_status=200,
    )
    po = ap1["data"]["purchaseOrder"]
    assert po["status"] == "SUBMITTED" and po["completedApprovals"] == 1, po

    second = pending_step(manager)
    assert second["stepNo"] == 2 and not second["canApprove"], second
    assert second["blockReason"] == "DUPLICATE_APPROVER", second
    assert pending_step(admin)["canApprove"]

    # SoD: Manager CANNOT satisfy step 2 as duplicate approver -> 403 or 409
    st_dup, _, dup_err = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=po["version"],
        body={"snapshotHash": snap_hash, "reason": "Duplicate approver attempt"},
        expected_status=(403, 409),
    )
    logs.append(f"AT-18 duplicate approver blocked PASS: {st_dup} {dup_err.get('code')}")

    # Step 2: Admin (2nd distinct approver) approves -> APPROVED (2/2)
    _, _, ap2 = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=admin,
        tenant=TENANT_A,
        version=po["version"],
        body={"snapshotHash": snap_hash, "reason": "Admin second approval"},
        expected_status=200,
    )
    po = ap2["data"]["purchaseOrder"]
    assert po["status"] == "APPROVED" and po["completedApprovals"] == 2, po

    _, _, revs = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}/revisions", token=admin, tenant=TENANT_A, expected_status=200
    )
    assert len(revs["data"]) >= 1 and any(r["snapshotHash"] == snap_hash for r in revs["data"]), revs["data"]
    logs.append(f"AT-18 2-step approval PASS: po={po['poNo']} totalVnd={po['totalVnd']} hash={snap_hash[:12]}...")
    api_request(
        "POST", f"/api/v1/catalog/skus/{sku['id']}/archive", token=admin,
        tenant=TENANT_A, version=sku["version"], body={}, expected_status=200,
    )
    _, _, blocked = api_request(
        "POST", "/api/v1/purchase-orders", token=buyer, tenant=TENANT_A,
        body=draft, expected_status=409,
    )
    assert blocked["code"] == "SKU_INACTIVE"
    _, _, historical = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}", token=buyer, tenant=TENANT_A,
        expected_status=200,
    )
    after = historical["data"]
    assert after["purchaseOrder"]["snapshotHash"] == snap_hash
    assert after["purchaseOrder"]["totalVnd"] == po["totalVnd"]
    assert after["lines"][0]["skuRevisionId"] == sku["revisionId"]
    assert after["lines"][0]["skuName"] == f"HighValue Med {tag}"
    logs.append("AT-02 historical PO PASS: archived SKU blocked, original revision, brand, amount and hash retained")
    write_wp07_log("at18-sod-and-two-step-approvals.log", logs)


def test_at19_edit_and_expired_offer_invalidate_approval() -> None:
    """AT-19: Revising/editing an approved PO invalidates prior approvals; expired offer before dispatch invalidates approval."""
    env = load_env()
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-19 EDIT & EXPIRED OFFER APPROVAL INVALIDATION (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"INV-{tag}", brand=f"Invalidate Med {tag}", identifier_value=f"GTIN-INV-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"SPI-{tag}", f"Invalidate Supplier {tag}")
    off = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup["id"],
        sku=sku,
        supplier_sku_code=f"OI-{tag}",
        price_vnd="50000",
        tax_bps=500,
        available_packs=200,
    )

    # Part A: Revise & edit approved PO -> invalidates approval
    _, _, po_res = api_request(
        "POST",
        "/api/v1/purchase-orders",
        token=buyer,
        tenant=TENANT_A,
        body={
            "supplierId": sup["id"],
            "warehouseId": wh_id,
            "shippingVnd": "0",
            "lines": [
                {
                    "skuId": sku["id"],
                    "offerId": off["id"],
                    "offerRevisionId": off["revisionId"],
                    "qtyPacks": 10,
                    "unitPriceVnd": "50000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
        expected_status=201,
    )
    po = po_res["data"]["purchaseOrder"]
    _, _, sub = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/submit",
        token=buyer,
        tenant=TENANT_A,
        version=po["version"],
        body={"notes": "Submit PO"},
        expected_status=200,
    )
    po = sub["data"]["purchaseOrder"]
    _, _, app = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=po["version"],
        body={"snapshotHash": po["snapshotHash"], "reason": "Approve before revise"},
        expected_status=200,
    )
    po = app["data"]["purchaseOrder"]
    assert po["status"] == "APPROVED", po

    _, _, rev_res = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/revise",
        token=buyer,
        tenant=TENANT_A,
        version=po["version"],
        body={"reason": "Update quantity from 10 to 12"},
        expected_status=200,
    )
    po_rev = rev_res["data"]["purchaseOrder"]
    assert po_rev["status"] == "DRAFT", po_rev
    assert any(s["status"] == "INVALIDATED" for s in rev_res["data"]["approvalSteps"]), rev_res["data"]["approvalSteps"]

    _, _, patched = api_request(
        "PATCH",
        f"/api/v1/purchase-orders/{po_rev['id']}",
        token=buyer,
        tenant=TENANT_A,
        version=po_rev["version"],
        body={
            "lines": [
                {
                    "skuId": sku["id"],
                    "offerId": off["id"],
                    "offerRevisionId": off["revisionId"],
                    "qtyPacks": 12,
                    "unitPriceVnd": "50000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ]
        },
        expected_status=200,
    )
    po_p = patched["data"]["purchaseOrder"]
    assert int(po_p["subtotalVnd"]) == 600_000, po_p
    logs.append(f"AT-19 Part A revise/edit invalidation PASS: status=DRAFT subtotalVnd={po_p['subtotalVnd']}")

    # Part B: Re-submit & re-approve, then expire the backing offer revision -> dispatch MUST be blocked
    _, _, sub2 = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po_p['id']}/submit",
        token=buyer,
        tenant=TENANT_A,
        version=po_p["version"],
        body={"notes": "Resubmit after edit"},
        expected_status=200,
    )
    po2 = sub2["data"]["purchaseOrder"]
    _, _, app2 = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po2['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=po2["version"],
        body={"snapshotHash": po2["snapshotHash"], "reason": "Re-approve before offer expiry"},
        expected_status=200,
    )
    po2 = app2["data"]["purchaseOrder"]
    assert po2["status"] == "APPROVED", po2

    # Update the backing offer via API to an expired validity window (immutable offer_revisions gets a new expired revision)
    api_request(
        "PATCH",
        f"/api/v1/offers/{off['id']}",
        token=admin,
        tenant=TENANT_A,
        version=off["version"],
        body={
            "supplierId": sup["id"],
            "skuId": sku["id"],
            "skuRevisionId": sku["revisionId"],
            "supplierSkuCode": f"OI-{tag}",
            "orderUnit": "BOX",
            "baseUnitsPerOrderPack": 100,
            "priceVnd": "50000",
            "taxBps": 500,
            "moq": 1,
            "availablePacks": 200,
            "validFrom": "2020-01-01",
            "validTo": "2020-01-02",
            "leadDays": 2,
            "source": "synthetic-wp07-expired",
            "status": "ACTIVE",
        },
        expected_status=200,
    )
    st_disp, _, err_disp = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po2['id']}/dispatch",
        token=admin,
        tenant=TENANT_A,
        version=po2["version"],
        body={"reason": "Attempt dispatch with expired offer"},
        expected_status=(409, 422),
    )
    assert err_disp.get("code") in ("OFFER_EXPIRED", "APPROVAL_INVALIDATED"), err_disp
    logs.append(f"AT-19 Part B expired offer dispatch block PASS: {st_disp} {err_disp.get('code')}")
    write_wp07_log("at19-approval-invalidation.log", logs)


def test_at20_and_at01_simulated_dispatch_reconciliation_isolation_and_rls() -> None:
    """AT-20 & AT-01: Simulated dispatch timeout reconciles one SIM-PO-* ref; cross-tenant PO/PR 404 isolation; >=53 FORCE RLS tables."""
    env = load_env()
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    admin = oidc_token("admin", env)
    south = oidc_token("south", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-20 SIMULATED DISPATCH, AT-01 ISOLATION & 53 RLS (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"DSP-{tag}", brand=f"Dispatch Med {tag}", identifier_value=f"GTIN-DSP-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"SPD-{tag}", f"Dispatch Supplier {tag}")
    off = _create_offer(
        admin,
        TENANT_A,
        supplier_id=sup["id"],
        sku=sku,
        supplier_sku_code=f"OD-{tag}",
        price_vnd="60000",
        tax_bps=500,
        available_packs=100,
    )

    _, _, po_res = api_request(
        "POST",
        "/api/v1/purchase-orders",
        token=buyer,
        tenant=TENANT_A,
        body={
            "supplierId": sup["id"],
            "warehouseId": wh_id,
            "shippingVnd": "10000",
            "lines": [
                {
                    "skuId": sku["id"],
                    "offerId": off["id"],
                    "offerRevisionId": off["revisionId"],
                    "qtyPacks": 10,
                    "unitPriceVnd": "60000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
        expected_status=201,
    )
    po = po_res["data"]["purchaseOrder"]
    _, _, sub = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/submit",
        token=buyer,
        tenant=TENANT_A,
        version=po["version"],
        body={"notes": "Submit for AT-20 simulated dispatch"},
        expected_status=200,
    )
    po = sub["data"]["purchaseOrder"]
    _, _, app = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=po["version"],
        body={"snapshotHash": po["snapshotHash"], "reason": "Approve for AT-20"},
        expected_status=200,
    )
    po = app["data"]["purchaseOrder"]
    assert po["status"] == "APPROVED", po

    # Step 1: Uncertain timeout -> DISPATCH_PENDING
    _, _, d_pend = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/dispatch",
        token=admin,
        tenant=TENANT_A,
        version=po["version"],
        body={"reason": "AT-20 simulate timeout", "simulateTimeout": True},
        expected_status=(200, 202),
    )
    pend_data = d_pend["data"]
    assert pend_data["purchaseOrder"]["status"] == "DISPATCH_PENDING", pend_data
    assert pend_data["attempt"]["status"] == "DISPATCH_PENDING", pend_data
    assert pend_data["attempt"]["simulation"] is True, pend_data
    assert "SIMULATION" in pend_data["simulationBanner"], pend_data

    # Step 2: Retry dispatch -> reconciles to ONE SIM-PO-* reference
    _, _, d_rec = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/dispatch",
        token=admin,
        tenant=TENANT_A,
        version=pend_data["purchaseOrder"]["version"],
        body={"reason": "AT-20 reconcile pending dispatch", "simulateTimeout": False},
        expected_status=200,
    )
    rec_data = d_rec["data"]
    ext_ref = rec_data["attempt"]["externalRef"]
    assert rec_data["purchaseOrder"]["status"] == "DISPATCHED", rec_data
    assert rec_data["attempt"]["status"] == "DISPATCHED", rec_data
    assert rec_data["reconciled"] is True, rec_data
    assert isinstance(ext_ref, str) and ext_ref.startswith("SIM-PO-"), rec_data

    # Confirm only 1 externalRef across all dispatchAttempts on this PO
    _, _, po_final = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}", token=admin, tenant=TENANT_A, expected_status=200
    )
    refs = {a["externalRef"] for a in po_final["data"]["dispatchAttempts"] if a.get("externalRef")}
    assert refs == {ext_ref}, po_final["data"]["dispatchAttempts"]
    logs.append(f"AT-20 dispatch reconciliation PASS: po={po['poNo']} ref={ext_ref} reconciled=True unique_refs=1")

    # AT-01: Cross-tenant PO isolation (404 indistinguishable from unknown UUID)
    _, _, err_b = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}", token=south, tenant=TENANT_B, expected_status=404
    )
    _, _, err_u = api_request(
        "GET", f"/api/v1/purchase-orders/{uuid.uuid4()}", token=south, tenant=TENANT_B, expected_status=404
    )
    assert {k: v for k, v in err_b.items() if k != "request_id"} == {
        k: v for k, v in err_u.items() if k != "request_id"
    }
    logs.append("AT-01 cross-tenant PO isolation PASS")

    # PostgreSQL >= 52 FORCE RLS tables & 0 BYPASSRLS (43 WP01-WP06 + 9 WP07; approval_policies existed in 0001)
    rls_info = psql_json(
        """
        SELECT json_build_object(
          'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
          'core_wp07_tables', (SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
                               FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN ('purchase_requests','purchase_request_lines','sourcing_plans','sourcing_allocations','purchase_orders','po_revisions','po_lines','po_approval_steps','dispatch_attempts')),
          'bypass_roles', (SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
                           FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login'))
        );
        """
    )
    assert int(rls_info["restricted_tables"]) >= 52, rls_info
    assert len(rls_info["core_wp07_tables"] or []) == 9, rls_info
    assert all(r["rls"] and r["force"] for r in (rls_info["core_wp07_tables"] or [])), rls_info
    assert all(not r["bypassrls"] for r in (rls_info["bypass_roles"] or [])), rls_info
    logs.append(f"WP07 FORCE RLS PASS: restricted_tables={rls_info['restricted_tables']} wp07=9/9 bypass=0")

    write_wp07_log("at20-at01-dispatch-isolation-and-rls.log", logs)
