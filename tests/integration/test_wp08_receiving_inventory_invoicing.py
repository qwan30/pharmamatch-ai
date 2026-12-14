from __future__ import annotations

import concurrent.futures
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.integration.test_wp06_review import _find_member
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    USERS,
    api_request,
    load_env,
    oidc_token,
    psql_json,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_review_tasks,
    write_wp08_log,
)

WP08_TABLES = (
    "goods_receipts",
    "receipt_lines",
    "inventory_lots",
    "stock_balances",
    "stock_movements",
    "inventory_adjustments",
    "inventory_returns",
    "supplier_invoices",
    "invoice_lines",
    "invoice_allocations",
    "reconciliation_issues",
)


def _get_warehouse_id(token: str, tenant: str) -> str:
    _, _, res = api_request(
        "GET", "/api/v1/warehouses?limit=20", token=token, tenant=tenant, expected_status=200
    )
    return str(res["data"][0]["id"])


def _create_sku(
    token: str, tenant: str, *, sku_code: str, brand: str, identifier_value: str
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
            "provenance": "synthetic-wp08",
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
            "identifiers": [{"kind": "GTIN", "value": identifier_value, "verified": True}],
        },
        expected_status=201,
    )
    return res["data"]


def _create_supplier(token: str, tenant: str, code: str, name: str) -> dict[str, Any]:
    _, _, res = api_request(
        "POST",
        "/api/v1/suppliers",
        token=token,
        tenant=tenant,
        body={"code": code, "name": name, "status": "ACTIVE", "leadDays": 2},
        expected_status=201,
    )
    return res["data"]


def _create_dispatched_po(
    buyer: str,
    manager: str,
    admin: str,
    tenant: str,
    *,
    supplier_id: str,
    warehouse_id: str,
    sku_id: str,
    qty_packs: int,
    unit_price_vnd: str = "50000",
    tax_bps: int = 500,
    discount_vnd: str = "0",
    shipping_vnd: str = "0",
) -> dict[str, Any]:
    _, _, po_res = api_request(
        "POST",
        "/api/v1/purchase-orders",
        token=buyer,
        tenant=tenant,
        body={
            "supplierId": supplier_id,
            "warehouseId": warehouse_id,
            "shippingVnd": shipping_vnd,
            "lines": [
                {
                    "skuId": sku_id,
                    "qtyPacks": qty_packs,
                    "unitPriceVnd": unit_price_vnd,
                    "taxBps": tax_bps,
                    "discountVnd": discount_vnd,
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
        tenant=tenant,
        version=po["version"],
        body={"notes": "Submit WP08 PO"},
        expected_status=200,
    )
    po = sub["data"]["purchaseOrder"]
    _, _, app = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/approve",
        token=manager,
        tenant=tenant,
        version=po["version"],
        body={"snapshotHash": po["snapshotHash"], "reason": "Approve WP08 PO"},
        expected_status=200,
    )
    po = app["data"]["purchaseOrder"]
    _, _, disp = api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/dispatch",
        token=admin,
        tenant=tenant,
        version=po["version"],
        body={"reason": "Dispatch WP08 PO", "simulateTimeout": False},
        expected_status=200,
    )
    assert disp["data"]["purchaseOrder"]["status"] == "DISPATCHED", disp["data"]
    _, _, detail = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}", token=admin, tenant=tenant, expected_status=200
    )
    return detail["data"]


def _create_and_post_receipt(
    token: str,
    tenant: str,
    *,
    po_id: str,
    warehouse_id: str,
    po_line_id: str,
    received_packs: int,
    lot_number: str,
    expiry_date: str,
    disposition: str = "ACCEPTED",
) -> dict[str, Any]:
    _, _, cr = api_request(
        "POST",
        "/api/v1/goods-receipts",
        token=token,
        tenant=tenant,
        body={
            "purchaseOrderId": po_id,
            "warehouseId": warehouse_id,
            "deliveryNoteRef": f"DN-{lot_number}",
            "lines": [
                {
                    "poLineId": po_line_id,
                    "receivedPacks": received_packs,
                    "lotNumber": lot_number,
                    "expiryDate": expiry_date,
                    "disposition": disposition,
                }
            ],
        },
        expected_status=201,
    )
    rec = cr["data"]["receipt"]
    _, _, posted = api_request(
        "POST",
        f"/api/v1/goods-receipts/{rec['id']}/post",
        token=token,
        tenant=tenant,
        version=rec["version"],
        body={"reason": f"Post receipt {lot_number}"},
        expected_status=200,
    )
    return posted["data"]


def test_at21_and_at22_partial_receipt_concurrent_over_receipt_and_double_post() -> None:
    """AT-21 & AT-22: Partial receipts (12 + 8 = 20 packs) update lots/balances/movements; concurrent over-receipt blocked (409); double-post idempotent."""
    env = load_env()
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-21 & AT-22 RECEIVING & OVER-RECEIPT GUARD (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"RCV-{tag}", brand=f"Recv Med {tag}", identifier_value=f"GTIN-RCV-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"SRCV-{tag}", f"Recv Supplier {tag}")
    po_detail = _create_dispatched_po(
        buyer, manager, admin, TENANT_A, supplier_id=sup["id"], warehouse_id=wh_id, sku_id=sku["id"], qty_packs=20
    )
    po = po_detail["purchaseOrder"]
    po_line = po_detail["lines"][0]

    refused = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=20,
        lot_number=f"REFUSED-{tag}",
        expiry_date="2028-06-30",
        disposition="REJECTED_AT_DOCK",
    )
    assert refused["poStatus"] == "DISPATCHED", refused
    assert refused["receipt"]["rejectedBaseUnits"] == 2000, refused
    assert refused["lines"][0]["lotId"] is None, refused

    # AT-21: Partial receipt #1 (12 packs = 1200 base units) -> PARTIALLY_RECEIVED
    r1 = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=12,
        lot_number=f"LOT-A-{tag}",
        expiry_date="2028-06-30",
    )
    assert r1["receipt"]["status"] == "POSTED", r1
    assert r1["receipt"]["acceptedBaseUnits"] == 1200, r1
    assert r1["poStatus"] == "PARTIALLY_RECEIVED", r1

    # AT-22: Concurrent over-receipt race (two draft receipts each for 8 packs when only 8 remain)
    _, _, d_a = api_request(
        "POST",
        "/api/v1/goods-receipts",
        token=admin,
        tenant=TENANT_A,
        body={
            "purchaseOrderId": po["id"],
            "warehouseId": wh_id,
            "lines": [
                {
                    "poLineId": po_line["id"],
                    "receivedPacks": 8,
                    "lotNumber": f"LOT-B1-{tag}",
                    "expiryDate": "2028-08-31",
                    "disposition": "ACCEPTED",
                }
            ],
        },
        expected_status=201,
    )
    _, _, d_b = api_request(
        "POST",
        "/api/v1/goods-receipts",
        token=manager,
        tenant=TENANT_A,
        body={
            "purchaseOrderId": po["id"],
            "warehouseId": wh_id,
            "lines": [
                {
                    "poLineId": po_line["id"],
                    "receivedPacks": 8,
                    "lotNumber": f"LOT-B2-{tag}",
                    "expiryDate": "2028-08-31",
                    "disposition": "ACCEPTED",
                }
            ],
        },
        expected_status=201,
    )
    rec_a, rec_b = d_a["data"]["receipt"], d_b["data"]["receipt"]
    idem_a = f"post-a-{tag}"

    def _post(tok: str, rec: dict[str, Any], idem: str) -> tuple[int, Any]:
        st, _, body = api_request(
            "POST",
            f"/api/v1/goods-receipts/{rec['id']}/post",
            token=tok,
            tenant=TENANT_A,
            version=rec["version"],
            idempotency_key=idem,
            body={"reason": "Concurrent receipt post"},
            expected_status=(200, 409),
        )
        return st, body

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        fa = pool.submit(_post, admin, rec_a, idem_a)
        fb = pool.submit(_post, manager, rec_b, f"post-b-{tag}")
        ra, rb = fa.result(), fb.result()

    assert sorted([ra[0], rb[0]]) == [200, 409], (ra, rb)
    winner_tok, winner_rec, winner_idem, winner_body = (
        (admin, rec_a, idem_a, ra[1]["data"]) if ra[0] == 200 else (manager, rec_b, f"post-b-{tag}", rb[1]["data"])
    )
    assert winner_body["poStatus"] == "RECEIVED", winner_body

    # Double-post replay with same Idempotency-Key -> byte-equivalent, zero duplicate movements
    _, _, replay = api_request(
        "POST",
        f"/api/v1/goods-receipts/{winner_rec['id']}/post",
        token=winner_tok,
        tenant=TENANT_A,
        version=winner_rec["version"],
        idempotency_key=winner_idem,
        body={"reason": "Concurrent receipt post"},
        expected_status=200,
    )
    assert replay["data"] == winner_body

    loser = rec_b if ra[0] == 200 else rec_a
    cancel_path = f"/api/v1/goods-receipts/{loser['id']}/cancel"
    cancel_args = {
        "tenant": TENANT_A,
        "version": loser["version"],
        "idempotency_key": f"cancel-{tag}",
        "body": {"reason": "Replacement dock receipt was already posted"},
    }
    api_request("POST", cancel_path, token=buyer, expected_status=403, **cancel_args)
    _, _, cancelled = api_request("POST", cancel_path, token=admin, **cancel_args)
    assert cancelled["data"]["receipt"]["status"] == "CANCELLED"
    _, _, cancel_replay = api_request("POST", cancel_path, token=admin, **cancel_args)
    assert cancel_replay["data"] == cancelled["data"]

    # Verify stock ledger invariant: SUM(delta_base_units) == physical_base_units == 2000
    ledger = psql_json(
        f"""
        SELECT json_build_object(
          'physical', COALESCE((SELECT sum(physical_base_units) FROM stock_balances WHERE warehouse_id='{wh_id}' AND sku_id='{sku['id']}'), 0),
          'movement_sum', COALESCE((SELECT sum(delta_base_units) FROM stock_movements WHERE warehouse_id='{wh_id}' AND sku_id='{sku['id']}'), 0)
        );
        """
    )
    assert int(ledger["physical"]) == 2000 and int(ledger["movement_sum"]) == 2000, ledger
    logs.append("AT-21 & AT-22 PASS: 12+8=20 packs (2000 units), race=[200,409], loser cancelled, replay=idempotent, ledger_sum=2000")
    write_wp08_log("at21-at22-receiving-and-over-receipt.log", logs)


def test_at23_and_at24_expiry_quarantine_sod_adjustments_returns_and_negative_block() -> None:
    """AT-23 & AT-24: Expired/quarantined lots have available=0; release blocked on expired lot; SoD 403 on own adj/return; negative stock 409."""
    env = load_env()
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-23 & AT-24 LOTS, QUARANTINE, SOD & NEGATIVE STOCK (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"INV8-{tag}", brand=f"Stock Med {tag}", identifier_value=f"GTIN-INV8-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"SINV-{tag}", f"Stock Supplier {tag}")
    po_detail = _create_dispatched_po(
        buyer, manager, admin, TENANT_A, supplier_id=sup["id"], warehouse_id=wh_id, sku_id=sku["id"], qty_packs=10
    )
    po = po_detail["purchaseOrder"]
    po_line = po_detail["lines"][0]

    # Post 3 packs as EXPIRED lot (past expiryDate) + 4 packs as QUARANTINE lot (future expiryDate) + 3 packs ACCEPTED
    r_exp = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=3,
        lot_number=f"LOT-EXP-{tag}",
        expiry_date="2020-01-15",
        disposition="QUARANTINE",
    )
    r_quar = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=4,
        lot_number=f"LOT-Q-{tag}",
        expiry_date="2028-10-01",
        disposition="QUARANTINE",
    )
    r_acc = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=3,
        lot_number=f"LOT-OK-{tag}",
        expiry_date="2028-12-01",
        disposition="ACCEPTED",
    )

    _, _, lots_res = api_request(
        "GET",
        f"/api/v1/inventory/lots?warehouseId={wh_id}&skuId={sku['id']}",
        token=admin,
        tenant=TENANT_A,
        expected_status=200,
    )
    lots_by_num = {lot["lotNumber"]: lot for lot in lots_res["data"]}
    lot_exp = lots_by_num[f"LOT-EXP-{tag}"]
    lot_q = lots_by_num[f"LOT-Q-{tag}"]
    lot_ok = lots_by_num[f"LOT-OK-{tag}"]

    assert lot_exp["availableBaseUnits"] == 0 and lot_exp["isExpired"] is True, lot_exp
    assert lot_q["availableBaseUnits"] == 0 and lot_q["disposition"] == "QUARANTINE", lot_q
    assert lot_ok["availableBaseUnits"] == 300, lot_ok

    # AT-23: Releasing expired lot to AVAILABLE MUST fail (422)
    api_request(
        "POST",
        f"/api/v1/inventory/lots/{lot_exp['id']}/disposition",
        token=admin,
        tenant=TENANT_A,
        version=lot_exp["version"],
        body={"disposition": "AVAILABLE", "reason": "Illegal release of expired lot"},
        expected_status=(409, 422),
    )

    # AT-23: Releasing valid non-expired QUARANTINE lot to AVAILABLE succeeds
    _, _, rel = api_request(
        "POST",
        f"/api/v1/inventory/lots/{lot_q['id']}/disposition",
        token=admin,
        tenant=TENANT_A,
        version=lot_q["version"],
        body={"disposition": "AVAILABLE", "reason": "QA passed release"},
        expected_status=200,
    )
    assert rel["data"]["disposition"] == "AVAILABLE" and rel["data"]["availableBaseUnits"] == 400, rel["data"]
    logs.append("AT-23 PASS: expired/quarantine available=0, expired release blocked, valid quarantine released (+400)")

    disposition = f"/api/v1/inventory/lots/{lot_q['id']}/disposition"
    damage = {"disposition": "DAMAGED", "reason": "Packaging damage found during inspection"}
    api_request(
        "POST", disposition, token=oidc_token("south", env), tenant=TENANT_B,
        version=rel["data"]["version"], body=damage, expected_status=404,
    )
    _, _, damaged = api_request(
        "POST", disposition, token=admin, tenant=TENANT_A,
        version=rel["data"]["version"], body=damage,
    )
    assert damaged["data"]["availableBaseUnits"] == 0
    assert damaged["data"]["physicalBaseUnits"] == 400
    logs.append("AT-01 and AT-23 PASS: foreign lot write 404, 400 damaged units, 0 available")

    # AT-24: Inventory adjustment SoD + negative stock block
    _, _, adj_res = api_request(
        "POST",
        "/api/v1/inventory/adjustments",
        token=manager,
        tenant=TENANT_A,
        body={
            "warehouseId": wh_id,
            "lotId": lot_ok["id"],
            "adjustmentType": "COUNT_LOSS",
            "deltaBaseUnits": -500,  # exceeds 300 physical
            "reason": "Test negative stock block",
        },
        expected_status=201,
    )
    adj_neg = adj_res["data"]
    # Self-approval denied (403)
    api_request(
        "POST",
        f"/api/v1/inventory/adjustments/{adj_neg['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=adj_neg["version"],
        body={"reason": "Illegal self-approve adjustment"},
        expected_status=403,
    )
    # Admin approval blocked by negative stock guard (409)
    api_request(
        "POST",
        f"/api/v1/inventory/adjustments/{adj_neg['id']}/approve",
        token=admin,
        tenant=TENANT_A,
        version=adj_neg["version"],
        body={"reason": "Attempt approve exceeding balance"},
        expected_status=(409, 422),
    )

    # Valid adjustment (-50) requested by manager, approved by admin
    _, _, adj_ok_res = api_request(
        "POST",
        "/api/v1/inventory/adjustments",
        token=manager,
        tenant=TENANT_A,
        body={
            "warehouseId": wh_id,
            "lotId": lot_ok["id"],
            "adjustmentType": "COUNT_LOSS",
            "deltaBaseUnits": -50,
            "reason": "Verified cycle count variance",
        },
        expected_status=201,
    )
    adj_ok = adj_ok_res["data"]
    _, _, adj_app = api_request(
        "POST",
        f"/api/v1/inventory/adjustments/{adj_ok['id']}/approve",
        token=admin,
        tenant=TENANT_A,
        version=adj_ok["version"],
        body={"reason": "Independent approval of count loss"},
        expected_status=200,
    )
    assert adj_app["data"]["status"] == "APPROVED", adj_app["data"]

    # Return to supplier SoD check
    _, _, ret_res = api_request(
        "POST",
        "/api/v1/inventory/returns",
        token=manager,
        tenant=TENANT_A,
        body={
            "purchaseOrderId": po["id"],
            "receiptId": r_acc["receipt"]["id"],
            "warehouseId": wh_id,
            "lotId": lot_ok["id"],
            "returnBaseUnits": 100,
            "reason": "Return 1 damaged box",
        },
        expected_status=201,
    )
    ret = ret_res["data"]
    api_request(
        "POST",
        f"/api/v1/inventory/returns/{ret['id']}/approve",
        token=manager,
        tenant=TENANT_A,
        version=ret["version"],
        body={"reason": "Illegal self-approve return"},
        expected_status=403,
    )
    def approve_return(_):
        return api_request(
            "POST", f"/api/v1/inventory/returns/{ret['id']}/approve",
            token=admin, tenant=TENANT_A, version=ret["version"],
            body={"reason": "Approve supplier return"}, expected_status=(200, 409),
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        approvals = list(pool.map(approve_return, range(2)))
    assert sorted(code for code, _, _ in approvals) == [200, 409]
    assert next(row for code, _, row in approvals if code == 200)["data"]["status"] == "APPROVED"
    _, _, after = api_request(
        "GET", f"/api/v1/inventory/lots?warehouseId={wh_id}&skuId={sku['id']}",
        token=admin, tenant=TENANT_A,
    )
    assert next(lot for lot in after["data"] if lot["id"] == lot_ok["id"])["physicalBaseUnits"] == 150
    logs.append("AT-24 PASS: concurrent approvals 200 and 409, balance 300 - 50 - 100 = 150")
    assert r_exp["receipt"]["status"] == "POSTED" and r_quar["receipt"]["status"] == "POSTED"
    logs.append("AT-24 PASS: adjustment/return SoD 403, negative stock blocked 409, valid -50 adj & 100-unit return approved")
    write_wp08_log("at23-at24-inventory-lots-and-sod.log", logs)


def test_at15_invoice_apply_at25_at26_reconcile_at27_po_close_and_at01_63_rls() -> None:
    """AT-15 (invoice apply), AT-25, AT-26, AT-27, AT-01 & 63 FORCE RLS: Invoice apply, 3-way match, non-waivable blocker, duplicate block, PO close, cross-tenant 404 & 63 RLS."""
    env = load_env()
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    admin = oidc_token("admin", env)
    south = oidc_token("south", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-15 INVOICE APPLY, AT-25..27 RECONCILE/CLOSE & 63 RLS (run={tag}) ==="]

    wh_id = _get_warehouse_id(admin, TENANT_A)
    brand = f"Invoice Med {tag}"
    sku = _create_sku(
        admin, TENANT_A, sku_code=f"INV3-{tag}", brand=brand, identifier_value=f"GTIN-INV3-{tag}"
    )
    sup = _create_supplier(admin, TENANT_A, f"S3W-{tag}", f"ThreeWay Supplier {tag}")
    po_detail = _create_dispatched_po(
        buyer,
        manager,
        admin,
        TENANT_A,
        supplier_id=sup["id"],
        warehouse_id=wh_id,
        sku_id=sku["id"],
        qty_packs=10,
        unit_price_vnd="50000",
        tax_bps=500,
    )
    po = po_detail["purchaseOrder"]
    po_line = po_detail["lines"][0]

    # Partial receipt of 6 packs first -> AT-27 PO close MUST be blocked
    rec1 = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=6,
        lot_number=f"LOT-3W1-{tag}",
        expiry_date="2028-11-01",
    )
    _, _, po_mid = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}", token=admin, tenant=TENANT_A, expected_status=200
    )
    api_request(
        "POST",
        f"/api/v1/purchase-orders/{po['id']}/close",
        token=admin,
        tenant=TENANT_A,
        version=po_mid["data"]["purchaseOrder"]["version"],
        body={"reason": "Attempt premature PO close"},
        expected_status=(409, 422),
    )

    # AT-26: Over-billed invoice (10 packs billed when only 6 received) -> QTY_OVER_RECEIPT non-waivable (422)
    _, _, bad_inv_res = api_request(
        "POST",
        "/api/v1/invoices",
        token=admin,
        tenant=TENANT_A,
        body={
            "supplierId": sup["id"],
            "purchaseOrderId": po["id"],
            "invoiceNo": f"INV-OVER-{tag}",
            "invoiceDate": "2026-12-10",
            "shippingVnd": "0",
            "lines": [
                {
                    "skuId": sku["id"],
                    "poLineId": po_line["id"],
                    "billedPacks": 10,
                    "unitPriceVnd": "50000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
        expected_status=201,
    )
    bad_inv = bad_inv_res["data"]["invoice"]
    _, _, bad_rec = api_request(
        "POST",
        f"/api/v1/invoices/{bad_inv['id']}/reconcile",
        token=admin,
        tenant=TENANT_A,
        version=bad_inv["version"],
        body={"purchaseOrderId": po["id"]},
        expected_status=200,
    )
    bad_issues = bad_rec["data"]["issues"]
    qty_issue = next((i for i in bad_issues if i["issueCode"] == "QTY_OVER_RECEIPT"), None)
    assert qty_issue is not None and qty_issue["waivable"] is False, bad_issues
    # Attempt to waive non-waivable QTY_OVER_RECEIPT -> 422 ISSUE_NOT_WAIVABLE
    api_request(
        "POST",
        f"/api/v1/invoices/{bad_inv['id']}/issues/{qty_issue['id']}/resolve",
        token=admin,
        tenant=TENANT_A,
        version=bad_rec["data"]["invoice"]["version"],
        body={"action": "WAIVE", "reason": "Illegal waive of qty over-receipt"},
        expected_status=422,
    )
    # Reject the bad over-billed invoice so it doesn't block PO closure later
    api_request(
        "POST",
        f"/api/v1/invoices/{bad_inv['id']}/reject",
        token=admin,
        tenant=TENANT_A,
        version=bad_rec["data"]["invoice"]["version"],
        body={"reason": "Rejected over-billed invoice"},
        expected_status=200,
    )
    logs.append("AT-26 over-bill & non-waivable issue guard PASS: QTY_OVER_RECEIPT waivable=False, WAIVE->422")

    other = _create_sku(
        admin, TENANT_A, sku_code=f"OTHER-{tag}", brand=f"Different {tag}", identifier_value=f"GTIN-OTHER-{tag}"
    )
    for issue, product, price in (
        ("SKU_MISMATCH", other["id"], "50000"),
        ("UNIT_PRICE_VARIANCE", sku["id"], "50001"),
    ):
        _, _, drafted = api_request(
            "POST", "/api/v1/invoices", token=admin, tenant=TENANT_A, expected_status=201,
            body={
                "supplierId": sup["id"], "purchaseOrderId": po["id"],
                "invoiceNo": f"{issue}-{tag}", "invoiceDate": "2026-12-10", "shippingVnd": "0",
                "lines": [{
                    "skuId": product, "poLineId": po_line["id"], "billedPacks": 1,
                    "unitPriceVnd": price, "taxBps": 500, "discountVnd": "0",
                }],
            },
        )
        bad = drafted["data"]["invoice"]
        path = f"/api/v1/invoices/{bad['id']}"
        _, _, checked = api_request(
            "POST", path + "/reconcile", token=admin, tenant=TENANT_A,
            version=bad["version"], body={"purchaseOrderId": po["id"]},
        )
        assert any(i["issueCode"] == issue and not i["waivable"] for i in checked["data"]["issues"])
        version = checked["data"]["invoice"]["version"]
        for action, status in (("accept", (409, 422)), ("reject", 200)):
            api_request(
                "POST", path + "/" + action, token=admin, tenant=TENANT_A,
                version=version, body={"reason": "Mismatch against order line"}, expected_status=status,
            )
        logs.append(f"AT-26 PASS: {issue} blocked acceptance during partial receipt")

    _, _, variance_draft = api_request(
        "POST",
        "/api/v1/invoices",
        token=admin,
        tenant=TENANT_A,
        body={
            "supplierId": sup["id"],
            "purchaseOrderId": po["id"],
            "invoiceNo": f"INV-VARIANCE-{tag}",
            "invoiceDate": "2026-12-10",
            "shippingVnd": "3000",
            "lines": [{
                "skuId": sku["id"], "poLineId": po_line["id"], "billedPacks": 1,
                "unitPriceVnd": "50000", "taxBps": 500, "discountVnd": "1000",
            }],
        },
        expected_status=201,
    )
    variance = variance_draft["data"]["invoice"]
    variance_path = f"/api/v1/invoices/{variance['id']}"
    _, _, variance_result = api_request(
        "POST", variance_path + "/reconcile", token=admin, tenant=TENANT_A,
        version=variance["version"], body={"purchaseOrderId": po["id"]},
    )
    totals = [issue for issue in variance_result["data"]["issues"] if issue["issueCode"] == "TOTAL_VARIANCE"]
    assert len(totals) == 2 and all(not issue["waivable"] for issue in totals)
    api_request(
        "POST", variance_path + "/reject", token=admin, tenant=TENANT_A,
        version=variance_result["data"]["invoice"]["version"], body={"reason": "Shipping and discount differ from PO"},
    )
    logs.append("AT-26 total variance PASS: shipping and discount blocked at zero tolerance")

    # Receive remaining 4 packs (total 10/10 -> PO status RECEIVED)
    _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po["id"],
        warehouse_id=wh_id,
        po_line_id=po_line["id"],
        received_packs=4,
        lot_number=f"LOT-3W2-{tag}",
        expiry_date="2028-11-15",
    )

    # AT-15 (WP08 closeout): Upload SUPPLIER_INVOICE CSV -> confirm review -> apply -> createdInvoiceId + zero-dup replay
    inv_csv = (
        "supplier_sku_code,description,qty_packs,unit_price_vnd\n"
        f'INV-ROW-{tag},"{brand} ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01",9,50000\n'
    ).encode()
    _, _, fin_inv = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at15-inv-{tag}.csv",
        content_type="text/csv",
        content=inv_csv,
        declared_type="SUPPLIER_INVOICE",
        supplier_id=sup["id"],
    )
    inv_doc_id = fin_inv[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, inv_doc_id, timeout_s=90.0)
    tasks = wait_for_review_tasks(admin, TENANT_A, inv_doc_id, min_count=1, timeout_s=60.0)
    t = tasks[0]
    _, _, td_res = api_request(
        "GET", f"/api/v1/review/tasks/{t['id']}", token=admin, tenant=TENANT_A, expected_status=200
    )
    td = td_res["data"]
    _, _, cl = api_request(
        "POST",
        f"/api/v1/review/tasks/{t['id']}/claim",
        token=admin,
        tenant=TENANT_A,
        version=td["task"]["version"],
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
            "taxBps": 500,
            "evidenceIds": list(td["row"].get("evidenceIds") or []),
            "reason": "Normalize invoice line attributes",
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
        body={"decision": "CONFIRM_MATCH", "skuId": sku["id"], "reason": "Confirmed invoice SKU"},
        expected_status=200,
    )
    _, _, doc_ready = api_request(
        "GET", f"/api/v1/documents/{inv_doc_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    inv_no = f"INV-EXACT-{tag}"
    idem_apply = f"apply-inv-{tag}"
    apply_body = {
        "reason": "Apply verified supplier invoice",
        "poId": po["id"],
        "invoiceNo": inv_no,
        "invoiceDate": "2026-12-12",
    }
    _, _, app1 = api_request(
        "POST",
        f"/api/v1/documents/{inv_doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=doc_ready["data"]["document"]["version"],
        idempotency_key=idem_apply,
        body=apply_body,
        expected_status=200,
    )
    inv_id = app1["data"].get("createdInvoiceId")
    assert app1["data"]["documentStatus"] == "APPLIED" and inv_id, app1["data"]
    _, _, app2 = api_request(
        "POST",
        f"/api/v1/documents/{inv_doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=doc_ready["data"]["document"]["version"],
        idempotency_key=idem_apply,
        body=apply_body,
        expected_status=200,
    )
    assert app2["data"] == app1["data"]
    logs.append(f"AT-15 SUPPLIER_INVOICE apply PASS: doc={inv_doc_id} invoice={inv_id} zero_dup_replay=True")

    # AT-25: Reconcile exact 3-way match -> READY_FOR_ACCEPTANCE -> Accept (paymentInitiated=False)
    _, _, inv_det = api_request(
        "GET", f"/api/v1/invoices/{inv_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    _, _, rec_ok = api_request(
        "POST",
        f"/api/v1/invoices/{inv_id}/reconcile",
        token=admin,
        tenant=TENANT_A,
        version=inv_det["data"]["invoice"]["version"],
        body={"purchaseOrderId": po["id"]},
        expected_status=200,
    )
    assert rec_ok["data"]["invoice"]["status"] == "READY_FOR_ACCEPTANCE", rec_ok["data"]
    assert rec_ok["data"]["invoice"]["blockingIssueCount"] == 0, rec_ok["data"]

    _, _, requested_return = api_request(
        "POST",
        "/api/v1/inventory/returns",
        token=manager,
        tenant=TENANT_A,
        body={
            "purchaseOrderId": po["id"],
            "receiptId": rec1["receipt"]["id"],
            "warehouseId": wh_id,
            "lotId": rec1["lines"][0]["lotId"],
            "returnBaseUnits": 100,
            "reason": "Review a potential discrepancy after reconciliation",
        },
        expected_status=201,
    )
    ret = requested_return["data"]
    _, _, current = api_request("GET", f"/api/v1/purchase-orders/{po['id']}", token=admin, tenant=TENANT_A)
    _, _, blocked = api_request(
        "POST", f"/api/v1/purchase-orders/{po['id']}/close", token=admin, tenant=TENANT_A,
        version=current["data"]["purchaseOrder"]["version"],
        body={"reason": "Return and invoice still outstanding"}, expected_status=422,
    )
    assert blocked["code"] == "PO_CLOSURE_BLOCKED"
    logs.append("AT-27 PASS: close denied with pending return and outstanding invoice")
    api_request(
        "POST",
        f"/api/v1/invoices/{inv_id}/accept",
        token=admin,
        tenant=TENANT_A,
        version=rec_ok["data"]["invoice"]["version"],
        body={"reason": "Cannot accept until current return is reviewed"},
        expected_status=422,
    )
    api_request(
        "POST",
        f"/api/v1/inventory/returns/{ret['id']}/reject",
        token=admin,
        tenant=TENANT_A,
        version=ret["version"],
        body={"reason": "Verified the lot and found no discrepancy"},
        expected_status=200,
    )

    accept_path = f"/api/v1/invoices/{inv_id}/accept"
    invoice_version = rec_ok["data"]["invoice"]["version"]
    api_request(
        "POST", accept_path, token=buyer, tenant=TENANT_A, version=invoice_version,
        body={"reason": "Buyer cannot accept invoices"}, expected_status=403,
    )
    member = _find_member(admin, TENANT_A, USERS["manager"])
    member_path = "/api/v1/members/" + member["id"]
    _, _, finance = api_request(
        "PATCH", member_path, token=admin, tenant=TENANT_A, version=member["version"],
        body={"active": True, "roles": ["Finance"]},
    )
    try:
        assert finance["data"]["roles"] == ["Finance"]
        _, _, acc_res = api_request(
            "POST", accept_path, token=manager, tenant=TENANT_A, version=invoice_version,
            body={"reason": "Exact 3-way match accepted"}, expected_status=200,
        )
    finally:
        api_request(
            "PATCH", member_path, token=admin, tenant=TENANT_A, version=finance["data"]["version"],
            body={"active": member["active"], "roles": member["roles"]},
        )
    assert acc_res["data"]["invoice"]["status"] == "ACCEPTED", acc_res["data"]
    assert acc_res["data"]["invoice"]["paymentInitiated"] is False, acc_res["data"]
    logs.append(f"AT-25 exact 3-way match & accept PASS: invoice={inv_id} Buyer=403 Finance=ACCEPTED paymentInitiated=False")

    # AT-26: Duplicate invoice number blocked
    st_dup, _, duplicate = api_request(
        "POST",
        "/api/v1/invoices",
        token=admin,
        tenant=TENANT_A,
        body={
            "supplierId": sup["id"],
            "purchaseOrderId": po["id"],
            "invoiceNo": inv_no.lower(),  # normalized duplicate
            "invoiceDate": "2026-12-12",
            "shippingVnd": "0",
            "lines": [
                {
                    "skuId": sku["id"],
                    "poLineId": po_line["id"],
                    "billedPacks": 10,
                    "unitPriceVnd": "50000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
        expected_status=(201, 409),
    )
    if st_dup == 201:
        draft = duplicate["data"]["invoice"]
        _, _, result = api_request(
            "POST",
            f"/api/v1/invoices/{draft['id']}/reconcile",
            token=admin,
            tenant=TENANT_A,
            version=draft["version"],
            body={"purchaseOrderId": po["id"]},
            expected_status=200,
        )
        assert any(issue["issueCode"] == "INVOICE_DUPLICATE" for issue in result["data"]["issues"])
        api_request(
            "POST",
            f"/api/v1/invoices/{draft['id']}/reject",
            token=admin,
            tenant=TENANT_A,
            version=result["data"]["invoice"]["version"],
            body={"reason": "Reject duplicate invoice draft"},
            expected_status=200,
        )
        logs.append("AT-26 duplicate invoice flagged on reconcile and rejected")
    else:
        logs.append("AT-26 duplicate invoice blocked at creation with 409")

    _, _, po_ready = api_request(
        "GET", f"/api/v1/purchase-orders/{po['id']}", token=admin, tenant=TENANT_A, expected_status=200
    )
    close_path = f"/api/v1/purchase-orders/{po['id']}/close"
    po_version = po_ready["data"]["purchaseOrder"]["version"]
    api_request(
        "POST", close_path, token=admin, tenant=TENANT_A, version=po_version,
        body={"reason": "One received pack is still unbilled"}, expected_status=422,
    )
    _, _, remainder = api_request(
        "POST",
        "/api/v1/invoices",
        token=admin,
        tenant=TENANT_A,
        body={
            "supplierId": sup["id"],
            "purchaseOrderId": po["id"],
            "invoiceNo": f"INV-REMAINING-{tag}",
            "invoiceDate": "2026-12-12",
            "shippingVnd": "0",
            "lines": [{
                "skuId": sku["id"], "poLineId": po_line["id"], "billedPacks": 1,
                "unitPriceVnd": "50000", "taxBps": 500, "discountVnd": "0",
            }],
        },
        expected_status=201,
    )
    remaining = remainder["data"]["invoice"]
    remaining_path = f"/api/v1/invoices/{remaining['id']}"
    _, _, reconciled = api_request(
        "POST", remaining_path + "/reconcile", token=admin, tenant=TENANT_A,
        version=remaining["version"], body={"purchaseOrderId": po["id"]},
    )
    assert reconciled["data"]["invoice"]["status"] == "READY_FOR_ACCEPTANCE"
    api_request(
        "POST", remaining_path + "/accept", token=admin, tenant=TENANT_A,
        version=reconciled["data"]["invoice"]["version"], body={"reason": "Final pack reconciled"},
    )
    _, _, closed = api_request(
        "POST",
        close_path,
        token=admin,
        tenant=TENANT_A,
        version=po_version,
        body={"reason": "All ten received packs reconciled across both invoices"},
        expected_status=200,
    )
    assert closed["data"]["purchaseOrder"]["status"] == "CLOSED", closed["data"]
    logs.append(f"AT-27 PO close PASS: po={po['poNo']} CLOSED")

    # AT-01: Cross-tenant 404 isolation on receipt & invoice
    for path in (f"/api/v1/goods-receipts/{rec1['receipt']['id']}", f"/api/v1/invoices/{inv_id}"):
        api_request("GET", path, token=south, tenant=TENANT_B, expected_status=404)
    logs.append("AT-01 cross-tenant receipt & invoice 404 isolation PASS")

    # Verify PostgreSQL >= 63 FORCE RLS tables + stock_movements immutability trigger + 0 BYPASSRLS
    rls_info = psql_json(
        """
        SELECT json_build_object(
          'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
          'wp08_tables', (SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
                          FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN ('goods_receipts','receipt_lines','inventory_lots','stock_balances','stock_movements','inventory_adjustments','inventory_returns','supplier_invoices','invoice_lines','invoice_allocations','reconciliation_issues')),
          'bypass_roles', (SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
                           FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login')),
          'stock_movements_triggers', (SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
                                       WHERE c.relname = 'stock_movements' AND NOT t.tgisinternal)
        );
        """
    )
    assert int(rls_info["restricted_tables"]) >= 63, rls_info
    found = {r["table"] for r in (rls_info["wp08_tables"] or []) if r["rls"] and r["force"]}
    assert found == set(WP08_TABLES), rls_info
    assert all(not r["bypassrls"] for r in (rls_info["bypass_roles"] or [])), rls_info
    assert int(rls_info["stock_movements_triggers"]) >= 1, rls_info
    logs.append(
        f"WP08 DB invariants PASS: restricted_tables={rls_info['restricted_tables']} "
        f"wp08=11/11 bypass=0 stock_movements_triggers={rls_info['stock_movements_triggers']}"
    )
    write_wp08_log("at15-at25-at26-at27-at01-reconcile-and-rls.log", logs)


def test_acceptance_rechecks_one_vnd_remainder_after_another_invoice_commits() -> None:
    env = load_env()
    buyer, manager, admin = (oidc_token(role, env) for role in ("buyer", "manager", "admin"))
    tag = uuid.uuid4().hex[:8].upper()
    warehouse = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(admin, TENANT_A, sku_code=f"RND-{tag}", brand=f"Rounding {tag}", identifier_value=f"GTIN-RND-{tag}")
    supplier = _create_supplier(admin, TENANT_A, f"SRND-{tag}", f"Rounding Supplier {tag}")
    order = _create_dispatched_po(
        buyer, manager, admin, TENANT_A, supplier_id=supplier["id"], warehouse_id=warehouse,
        sku_id=sku["id"], qty_packs=2, discount_vnd="1", shipping_vnd="1",
    )
    po_id = order["purchaseOrder"]["id"]
    po_line = order["lines"][0]["id"]
    _create_and_post_receipt(
        admin, TENANT_A, po_id=po_id, warehouse_id=warehouse, po_line_id=po_line,
        received_packs=2, lot_number=f"RND-{tag}", expiry_date="2029-01-01",
    )

    def create_and_reconcile(suffix: str, amount: str) -> tuple[str, int]:
        _, _, created = api_request(
            "POST", "/api/v1/invoices", token=admin, tenant=TENANT_A, expected_status=201,
            body={
                "supplierId": supplier["id"],
                "purchaseOrderId": po_id,
                "invoiceNo": f"RND-{tag}-{suffix}",
                "invoiceDate": "2026-12-12",
                "shippingVnd": amount,
                "lines": [{
                    "skuId": sku["id"], "poLineId": po_line, "billedPacks": 1,
                    "unitPriceVnd": "50000", "taxBps": 500, "discountVnd": amount,
                }],
            },
        )
        invoice = created["data"]["invoice"]
        path = f"/api/v1/invoices/{invoice['id']}"
        _, _, ready = api_request(
            "POST", path + "/reconcile", token=admin, tenant=TENANT_A,
            version=invoice["version"], body={},
        )
        assert ready["data"]["invoice"]["status"] == "READY_FOR_ACCEPTANCE", ready
        return path, ready["data"]["invoice"]["version"]

    first, first_version = create_and_reconcile("FIRST", "0")
    competing, competing_version = create_and_reconcile("COMPETING", "0")
    api_request(
        "POST", first + "/accept", token=admin, tenant=TENANT_A,
        version=first_version, body={"reason": "First pack reconciled"},
    )
    api_request(
        "POST", competing + "/accept", token=admin, tenant=TENANT_A, expected_status=422,
        version=competing_version, body={"reason": "Verify amounts against remaining pack"},
    )
    api_request(
        "POST", competing + "/reject", token=admin, tenant=TENANT_A,
        version=competing_version, body={"reason": "Record the corrected remainder"},
    )
    final, final_version = create_and_reconcile("FINAL", "1")
    api_request(
        "POST", final + "/accept", token=admin, tenant=TENANT_A,
        version=final_version, body={"reason": "Remainder reconciled"},
    )
    write_wp08_log("invoice-proration-recheck.log", [
        (
            "PASS: competing zero-share draft could not accept after first invoice committed. "
            "The corrected second invoice consumed the single VND discount and shipping remainders."
        ),
    ])
