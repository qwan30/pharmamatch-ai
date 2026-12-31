"""Local P5 fixtures. Run after seeding both dedicated supplier accounts."""

import base64
import uuid
from concurrent.futures import ThreadPoolExecutor

from tests.integration.test_wp08_receiving_inventory_invoicing import (
    _create_and_post_receipt,
    _create_dispatched_po,
    _create_sku,
    _create_supplier,
    _get_warehouse_id,
)
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    api_request,
    make_clean_pdf,
    oidc_token,
    psql_json,
    wait_for_document_status,
)


def call(token, path, body=None, version=None, status=200, tenant=TENANT_A, key=None):
    return api_request(
        "GET" if body is None else "POST",
        "/api/v1/" + path,
        token=token,
        tenant=tenant,
        body=body,
        version=version,
        idempotency_key=key,
        expected_status=status,
    )[2].get("data")


def test_portal_delivery():
    portal, other, reviewer = map(oidc_token, ("portal1", "portal2", "admin"))
    tag = uuid.uuid4().hex
    path = "portal-deliveries"
    body = {
        "filename": tag + ".pdf",
        "externalId": tag,
        "supplierCode": "SYN-PORTAL-1",
        "declaredType": "SUPPLIER_QUOTE",
        "contentType": "application/pdf",
        "contentBase64": base64.b64encode(make_clean_pdf(tag)).decode(),
    }
    call(portal, path, {**body, "allowDuplicate": True}, status=422)
    call(portal, path, {**body, "supplierId": str(uuid.uuid4())}, status=422)
    call(portal, path, {**body, "contentBase64": "YWJj"}, status=422)
    call(portal, path, tenant=TENANT_B, status=403)
    call(reviewer, path, body, status=403)
    call(portal, "documents/upload-url", {}, status=403)
    call(portal, "documents", status=403)
    call(portal, "delivery-reviews", status=403)
    with ThreadPoolExecutor(3) as pool:
        deliveries = list(
            pool.map(lambda _: call(portal, path, body, status=201), range(3))
        )
    first = deliveries[0]
    assert len({d["id"] for d in deliveries}) == 1
    assert first["status"] == "QUARANTINED"
    assert not any(d["id"] == first["id"] for d in call(other, path))
    call(other, f"{path}/{first['id']}/retry", {"reason": "test"}, 1, 404)
    call(other, "documents/" + first["id"], status=403)
    call(portal, "invoices", status=403)
    ambiguous = "Amb-" + tag
    for code in (ambiguous, ambiguous.upper()):
        _create_supplier(reviewer, TENANT_A, code, "Synthetic ambiguous " + code)
    cases = [
        (
            {
                "externalId": tag + "-amb",
                "supplierCode": ambiguous,
                "contentBase64": base64.b64encode(
                    make_clean_pdf(tag + "-amb")
                ).decode(),
            },
            "AMBIGUOUS",
        ),
        (
            {
                "externalId": tag + "-unknown",
                "supplierCode": "",
                "contentBase64": base64.b64encode(
                    make_clean_pdf(tag + "-unknown")
                ).decode(),
            },
            "UNKNOWN_CODE",
        ),
        ({"externalId": tag + "-repeat"}, "DUPLICATE_CONTENT"),
        (
            {
                "contentBase64": base64.b64encode(
                    make_clean_pdf(tag + "-other")
                ).decode()
            },
            "DUPLICATE_ID",
        ),
        (
            {
                "externalId": tag + "-mismatch",
                "supplierCode": "SYN-PORTAL-2",
                "contentBase64": base64.b64encode(
                    make_clean_pdf(tag + "-mismatch")
                ).decode(),
            },
            "IDENTITY_CONFLICT",
        ),
    ]
    for change, conflict in cases:
        row = call(portal, path, {**body, **change}, status=201)
        assert row["status"] == "HELD" and row["conflict"] == conflict, row
        assert row["supplierId"] == first["supplierId"]
        doc = row["id"]
        assert psql_json(f"SELECT count(*) FROM jobs WHERE entity_id='{doc}'") == 0
        assert any(d["id"] == doc for d in call(reviewer, "delivery-reviews?limit=100"))
        call(reviewer, f"documents/{doc}/finalize", {}, 1, 403)
        decide = f"delivery-reviews/{doc}/decide"
        decision = {"decision": "RELEASE", "reason": "Verified synthetic account"}
        call(portal, decide, decision, 1, 403)
        call(reviewer, decide, decision, 2, 409)
        call(reviewer, decide, {**decision, "reason": " "}, 1, 422)
        if conflict.startswith("DUPLICATE"):
            call(reviewer, decide, decision, 1, 409)
            decision["decision"] = "REJECT"
        if conflict in ("AMBIGUOUS", "UNKNOWN_CODE"):
            call(reviewer, decide, decision, 1, 409)
            assert psql_json(f"SELECT count(*) FROM jobs WHERE entity_id='{doc}'") == 0
            decision["decision"] = "REJECT"
        key = uuid.uuid4().hex
        result = call(reviewer, decide, decision, 1, key=key)
        assert call(reviewer, decide, decision, 1, key=key) == result
        assert result["status"] == (
            "REJECTED" if decision["decision"] == "REJECT" else "QUARANTINED"
        )
        call(reviewer, decide, decision, 1, 409)
    for doc in (first["id"], result["id"]):
        info = wait_for_document_status(
            reviewer, TENANT_A, doc, ("READY", "NEEDS_REVIEW", "QUEUED_FOR_MATCH")
        )
        assert info["document"]["supplierId"] == first["supplierId"]
        assert (
            psql_json(
                f"SELECT count(*) FROM jobs WHERE entity_id='{doc}' AND stage='DOCUMENT_SCAN'"
            )
            == 1
        )


def ready_invoice():
    buyer, manager, admin = map(oidc_token, ("buyer", "manager", "admin"))
    tag = uuid.uuid4().hex[:10].upper()
    warehouse = _get_warehouse_id(admin, TENANT_A)
    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"P5-{tag}",
        brand=f"Pilot {tag}",
        identifier_value=f"GTIN-P5-{tag}",
    )
    supplier = _create_supplier(admin, TENANT_A, f"SP5-{tag}", f"Pilot Supplier {tag}")
    order = _create_dispatched_po(
        buyer,
        manager,
        admin,
        TENANT_A,
        supplier_id=supplier["id"],
        warehouse_id=warehouse,
        sku_id=sku["id"],
        qty_packs=2,
    )
    po_id = order["purchaseOrder"]["id"]
    line = order["lines"][0]["id"]
    _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po_id,
        warehouse_id=warehouse,
        po_line_id=line,
        received_packs=2,
        lot_number=f"P5-{tag}",
        expiry_date="2029-01-01",
    )
    created = call(
        admin,
        "invoices",
        {
            "supplierId": supplier["id"],
            "purchaseOrderId": po_id,
            "invoiceNo": "P5-" + tag,
            "invoiceDate": "2026-12-12",
            "shippingVnd": "0",
            "lines": [
                {
                    "skuId": sku["id"],
                    "poLineId": line,
                    "billedPacks": 2,
                    "unitPriceVnd": "50000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
        status=201,
    )["invoice"]
    path = "invoices/" + created["id"]
    body = {"simulateFailure": False, "reason": "Unaccepted fixture"}
    call(admin, path + "/pilot", body, created["version"], 422)
    ready = call(admin, path + "/reconcile", {}, created["version"])["invoice"]
    return call(
        admin, path + "/accept", {"reason": "Matched local fixture"}, ready["version"]
    )["invoice"]


def test_local_pilot():
    admin = oidc_token("admin")
    inv = ready_invoice()
    version = inv["version"]
    path = f"invoices/{inv['id']}/pilot"
    body = {"simulateFailure": True, "reason": "Test recovery"}
    call(oidc_token("buyer"), path, body, version, 403)
    call(oidc_token("south"), path, body, version, 404, tenant=TENANT_B)
    call(admin, path, body, version - 1, 409)
    call(admin, path, {**body, "totalVnd": "1"}, version, 422)
    call(admin, path, {**body, "destination": "invalid"}, version, 422)
    failed = call(admin, path, body, version, key=inv["id"])
    assert failed["status"] == "FAILED" and failed["attempts"] == 1
    assert call(admin, path, body, version, key=inv["id"]) == failed
    assert failed["totalVnd"] == "105000"
    assert not failed["receiptId"]
    assert failed["netVnd"] == "100000" and failed["taxVnd"] == "5000"
    assert (
        failed["invoiceNo"] == inv["invoiceNo"]
        and failed["purchaseOrderId"] == inv["purchaseOrderId"]
    )
    with ThreadPoolExecutor(3) as pool:
        replies = list(
            pool.map(
                lambda _: call(
                    admin, path, {**body, "simulateFailure": False}, version
                ),
                range(3),
            )
        )
    assert all(r == call(admin, path) for r in replies)
    assert replies[0]["eventId"] == failed["eventId"]
    assert replies[0]["status"] == "ACKNOWLEDGED" and replies[0]["attempts"] == 2
    receipt = str(uuid.UUID(replies[0]["receiptId"]))
    assert (
        psql_json(
            f"SELECT count(*) FROM local_invoice_imports WHERE receipt_id='{receipt}' AND gross_vnd=105000 AND tax_vnd=5000 AND attempt=2"
        )
        == 1
    )
    assert not call(admin, "invoices/" + inv["id"])["invoice"]["paymentInitiated"]


if __name__ == "__main__":
    print(ready_invoice()["id"])
