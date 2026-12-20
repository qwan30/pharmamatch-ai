"""Verify one applied quote through UI confirmation, receipt and invoice acceptance."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from tests.integration.test_budget_sourcing import (
    _demand,
    _request,
    _sku,
    _supplier,
    apply_quote,
)
from tests.integration.test_wp08_receiving_inventory_invoicing import (
    _create_and_post_receipt,
)
from tests.wp03_helpers import TENANT_A, load_env, oidc_token

ROOT = Path(__file__).resolve().parents[2]


def _approve_and_simulate(buyer, manager, draft):
    path = f"purchase-orders/{draft['id']}"
    submitted = _request(
        buyer,
        "POST",
        path + "/submit",
        version=draft["version"],
        body={"notes": "Submit confirmed synthetic recommendation"},
    )["data"]["purchaseOrder"]
    approved = _request(
        manager,
        "POST",
        path + "/approve",
        version=submitted["version"],
        body={
            "reason": "Reviewed quote and budget",
            "snapshotHash": submitted["snapshotHash"],
        },
    )["data"]["purchaseOrder"]
    assert approved["status"] == "APPROVED"
    result = _request(
        buyer,
        "POST",
        path + "/dispatch",
        version=approved["version"],
        body={"reason": "Test simulated dispatch only", "simulateTimeout": False},
    )["data"]
    assert result["purchaseOrder"]["status"] == "DISPATCHED"
    assert result["attempt"]["externalRef"].startswith("SIM-PO-")
    return result["attempt"]["externalRef"]


def _receive(admin, draft, line, count, suffix):
    receipt = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=draft["id"],
        warehouse_id=draft["warehouseId"],
        po_line_id=line["id"],
        received_packs=count,
        lot_number=f"V2-{draft['id'][:8]}-{suffix}",
        expiry_date=(datetime.now(UTC).date() + timedelta(days=365)).isoformat(),
    )
    assert receipt["receipt"]["status"] == "POSTED"
    return receipt


def _reconcile(admin, draft, line):
    first = _receive(admin, draft, line, 6, "A")
    invoice = _request(
        admin,
        "POST",
        "invoices",
        expected_status=201,
        body={
            "supplierId": draft["supplierId"],
            "purchaseOrderId": draft["id"],
            "invoiceNo": "V2-" + draft["id"][:12],
            "invoiceDate": datetime.now(UTC).date().isoformat(),
            "shippingVnd": "10000",
            "lines": [
                {
                    "skuId": line["skuId"],
                    "poLineId": line["id"],
                    "billedPacks": 10,
                    "unitPriceVnd": "88000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
    )["data"]["invoice"]
    path = f"invoices/{invoice['id']}"
    body = {"purchaseOrderId": draft["id"]}
    mismatch = _request(
        admin, "POST", path + "/reconcile", body=body, version=invoice["version"]
    )["data"]
    assert any(
        i["issueCode"] == "QTY_OVER_RECEIPT" and not i["waivable"]
        for i in mismatch["issues"]
    )
    version = mismatch["invoice"]["version"]
    blocked = _request(
        admin,
        "POST",
        path + "/accept",
        body={"reason": "Check incomplete receipt"},
        version=version,
        expected_status=422,
    )
    assert blocked["code"] == "RECONCILIATION_BLOCKED"
    second = _receive(admin, draft, line, 4, "B")
    lots = _request(
        admin,
        "GET",
        f"inventory/lots?warehouseId={draft['warehouseId']}&skuId={line['skuId']}",
    )["data"]
    assert {lot["id"]: lot["availableBaseUnits"] for lot in lots} == {
        first["lines"][0]["lotId"]: 600,
        second["lines"][0]["lotId"]: 400,
    }
    matched = _request(admin, "POST", path + "/reconcile", body=body, version=version)[
        "data"
    ]
    assert matched["invoice"]["status"] == "READY_FOR_ACCEPTANCE"
    assert matched["invoice"]["blockingIssueCount"] == 0
    assert {
        a["receiptLineId"]: a["allocatedPacks"] for a in matched["allocations"]
    } == {first["lines"][0]["id"]: 6, second["lines"][0]["id"]: 4}
    _request(
        admin,
        "POST",
        path + "/accept",
        version=matched["invoice"]["version"],
        body={"reason": "Both synthetic lots received and invoice matches"},
    )
    accepted = _request(admin, "GET", path)["data"]["invoice"]
    assert accepted["status"] == "ACCEPTED" and accepted["paymentInitiated"] is False
    assert accepted["totalVnd"] == draft["totalVnd"]
    assert accepted["purchaseOrderId"] == draft["id"]
    return {
        "receiptIds": [r["receipt"]["id"] for r in (first, second)],
        "invoiceId": accepted["id"],
        "firstAcceptance": blocked["code"],
        "finalStatus": accepted["status"],
        "paymentInitiated": accepted["paymentInitiated"],
    }


def test_quote_to_reconciled_invoice():
    env = load_env()
    assert env["MODEL_MODE"] == "stub" and env["CALIBRATED_AUTO_ENABLED"] == "false"
    admin, buyer = oidc_token("admin", env), oidc_token("buyer", env)
    sku, supplier_id = _sku(admin), _supplier(admin)
    doc_id, applied = apply_quote(
        admin, supplier_id, [(sku, 20, 88000)], shipping=10000, tax=500
    )
    [offer_id] = applied["createdOfferIds"]
    request = _demand(buyer, (sku, 12))
    locale = os.environ.get("PM_BUYER_LOCALE", "en")
    assert locale in {"en", "vi"}
    out = ROOT / "artifacts" / "verify" / "v2" / locale / request["id"]
    out.mkdir(parents=True)
    browser = subprocess.run(
        [
            "node",
            "--experimental-strip-types",
            ".agents/skills/verify-pharmamatch/scripts/buyer-sourcing.ts",
            request["id"],
            doc_id,
            offer_id,
            str(out),
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        encoding="utf8",
        check=True,
        timeout=150,
    )
    evidence = json.loads(browser.stdout)
    request_view = _request(buyer, "GET", f"purchase-requests/{request['id']}")["data"]
    [plan] = request_view["sourcingPlans"]
    assert plan["id"] == evidence["planId"]
    assert plan["budgetVnd"] == "950000"
    assert plan["recommendationHash"] == evidence["recommendationHash"]
    [requested] = request_view["lines"]
    assert requested["remainingPacks"] == 2
    po = _request(buyer, "GET", f"purchase-orders/{evidence['orderId']}")["data"]
    draft = po["purchaseOrder"]
    assert draft["sourceRequestId"] == request["id"]
    assert draft["supplierId"] == supplier_id and draft["status"] == "DRAFT"
    assert draft["totalVnd"] == plan["totalVnd"] == evidence["totalVnd"] == "934000"
    assert draft["taxVnd"] == "44000" and draft["shippingVnd"] == "10000"
    [line] = po["lines"]
    assert line["sourceRequestLineId"] == requested["id"]
    assert (
        line["offerId"] == offer_id
        and line["offerRevisionId"] == evidence["offerRevisionId"]
    )
    assert line["skuId"] == sku["id"] and line["qtyPacks"] == 10
    evidence["simulation"] = _approve_and_simulate(
        buyer, oidc_token("manager", env), draft
    )
    evidence.update(_reconcile(admin, draft, line))
    (out / "result.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf8"
    )
    print(out.relative_to(ROOT))
