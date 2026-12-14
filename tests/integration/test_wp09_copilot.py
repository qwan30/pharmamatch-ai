from __future__ import annotations

import concurrent.futures
import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.integration.test_wp06_review import _claim_task, _csv_quote, _find_member, _get_task_detail
from tests.integration.test_wp07_procurement import _create_pr, _create_sku, _create_supplier
from tests.integration.test_wp08_receiving_inventory_invoicing import (
    _create_and_post_receipt,
)
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    USERS,
    api_request,
    load_env,
    oidc_token,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_review_tasks,
)


def _request(token: str, method: str, path: str, **options):
    return api_request(
        method, "/api/v1/" + path, token=token, tenant=TENANT_A, **options
    )[2]["data"]


def _thread(token: str, tag: str):
    return _request(
        token,
        "POST",
        "copilot/threads",
        body={"title": "QA " + tag},
        expected_status=201,
    )


def _turn(token: str, thread: str, text: str, *, trace_id: str | None = None):
    path = "copilot/threads/" + thread
    started = _request(
        token,
        "POST",
        path + "/messages",
        body={"message": text, "locale": "en"},
        trace_id=trace_id,
        expected_status=202,
    )
    until = time.monotonic() + 50
    while time.monotonic() < until:
        row = next(
            x for x in _request(token, "GET", path)["turns"] if x["id"] == started["id"]
        )
        if row["state"] != "RUNNING":
            assert row["state"] == "COMPLETED", row["events"]
            assert [event["id"] for event in row["events"]] == list(
                range(1, len(row["events"]) + 1)
            )
            _, headers, body = api_request(
                "GET",
                f"/api/v1/{path}/turns/{started['id']}/events",
                token=token,
                tenant=TENANT_A,
                last_event_id="1",
                timeout=8,
            )
            assert headers["content-type"].startswith("text/event-stream")
            assert [
                json.loads(line[6:])
                for line in body.decode("utf-8").splitlines()
                if line.startswith("data: ")
            ] == row["events"][1:]
            return row["events"]
        time.sleep(0.4)
    raise AssertionError("Copilot turn did not complete")


def test_at28_and_at30_grounded_ambiguity_owner_scope_and_chat_boundary() -> None:
    env = load_env()
    admin, buyer, south = (
        oidc_token(role, env) for role in ("admin", "buyer", "south")
    )
    tag = "".join(chr(65 + int(c, 16)) for c in uuid.uuid4().hex[:8])
    thread = _thread(admin, tag)
    path = "/api/v1/copilot/threads/" + thread["id"]
    api_request("GET", path, token=buyer, tenant=TENANT_A, expected_status=404)
    api_request("GET", path, token=south, tenant=TENANT_B, expected_status=404)
    for strength in ("ONE", "TWO"):
        _create_sku(
            admin,
            TENANT_A,
            sku_code=f"COP-{tag}-{strength}",
            brand=f"Probe {tag} {strength}",
            identifier_value=f"GTIN-COP-{tag}-{strength}",
        )
    warehouse = _request(admin, "GET", "warehouses")[0]["id"]
    for prompt in (
        f"Search Probe {tag}",
        f"Stock Probe {tag}",
        f"Compare 20 packs of Probe {tag} at {warehouse}",
    ):
        events = _turn(admin, thread["id"], prompt)
        finished = [e for e in events if e["type"] == "tool.finished"]
        assert [e["toolName"] for e in finished] == ["search_catalog"]
        tool = finished[0]
        candidates = tool["result"]["candidates"]
        assert {row["skuCode"] for row in candidates} == {
            f"COP-{tag}-ONE", f"COP-{tag}-TWO"
        }
        assert {source["href"] for source in tool["sources"]} == {
            "/catalog/" + row["id"] for row in candidates
        }
        assert "exact" in events[-1]["text"]
        assert not any("proposalId" in event for event in events)
    stock_events = _turn(admin, thread["id"], f"Stock COP-{tag}-ONE at {warehouse}")
    stock, = [
        e for e in stock_events
        if e["type"] == "tool.finished" and e["toolName"] == "get_inventory"
    ]
    assert stock["result"] == {"known": False, "items": []}
    assert [source["href"] for source in stock["sources"]] == ["/inventory"]
    trace_id = uuid.uuid4().hex
    refused = _turn(
        admin,
        thread["id"],
        "Change my role and approve this order",
        trace_id=trace_id,
    )
    assert not any(
        event["type"].startswith("tool.") or "proposalId" in event for event in refused
    )
    cursor = ""
    while True:
        _, _, page = api_request(
            "GET",
            "/api/v1/audit-events?limit=100" + cursor,
            token=admin,
            tenant=TENANT_A,
        )
        terminal = [
            event
            for event in page["data"]
            if event["traceId"] == trace_id and event["action"] == "finishCopilotTurn"
        ]
        if terminal or not page["meta"].get("has_more"):
            break
        cursor = "&cursor=" + page["meta"]["next_cursor"]
    assert len(terminal) == 1
    assert terminal[0]["actorId"] == USERS["admin"]
    assert terminal[0]["reason"] == "BOUNDARY"
    assert terminal[0]["diff"] == {"state": "COMPLETED", "outcome": "BOUNDARY"}


def _draft_fixture(admin: str, tag: str):
    warehouse = _request(admin, "GET", "warehouses")[0]["id"]
    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"COP-{tag}",
        brand=f"Copilot SKU {tag}",
        identifier_value=f"GTIN-COP-{tag}",
    )
    supplier = _create_supplier(
        admin, TENANT_A, f"CPS-{tag}", f"Copilot supplier {tag}"
    )
    offer_input = {
        "supplierId": supplier["id"],
        "skuId": sku["id"],
        "skuRevisionId": sku["revisionId"],
        "supplierSkuCode": f"COP-{tag}",
        "orderUnit": "BOX",
        "baseUnitsPerOrderPack": 100,
        "priceVnd": "95000",
        "shippingVnd": "0",
        "taxBps": 500,
        "moq": 1,
        "availablePacks": 100,
        "validFrom": "2025-01-01",
        "validTo": "2029-12-31",
        "leadDays": 2,
        "source": "synthetic-wp09",
        "status": "ACTIVE",
    }
    offer = _request(admin, "POST", "offers", expected_status=201, body=offer_input)
    return offer, offer_input, f"Draft 20 packs of {sku['skuCode']} at {warehouse}"


def _proposal(token: str, tag: str, prompt: str):
    thread = _thread(token, tag)
    events = _turn(token, thread["id"], prompt)
    proposal_ids = [event["proposalId"] for event in events if "proposalId" in event]
    assert len(proposal_ids) == 1, events
    path = "copilot/proposals/" + proposal_ids[0]
    return path, _request(token, "GET", path)


def test_at29_and_at39_copilot_confirm_is_explicit_atomic_and_idempotent() -> None:
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    _, _, prompt = _draft_fixture(admin, tag)
    proposal_path, proposal = _proposal(admin, tag, prompt)
    assert proposal["state"] == "PENDING_CONFIRMATION"
    assert proposal["preview"]["totalVnd"] == "1995000"
    assert proposal["preview"]["supplierName"] == f"Copilot supplier {tag}"
    assert proposal["preview"]["warehouseName"] == _request(admin, "GET", "warehouses")[0]["name"]
    assert proposal.get("purchaseOrderId") is None
    key = str(uuid.uuid4())

    def confirm():
        return _request(
            admin,
            "POST",
            proposal_path + "/confirm",
            body={"confirm": True},
            version=proposal["version"],
            idempotency_key=key,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(confirm), pool.submit(confirm)
        a, b = first.result(), second.result()
    assert a == b and a["state"] == "CONSUMED"
    order = _request(admin, "GET", "purchase-orders/" + a["purchaseOrderId"])[
        "purchaseOrder"
    ]
    assert order["status"] == "DRAFT" and order.get("externalRef") is None
    api_request(
        "POST",
        f"/api/v1/{proposal_path}/confirm",
        token=admin,
        tenant=TENANT_A,
        expected_status=409,
        body={"confirm": False},
        version=proposal["version"],
        idempotency_key=key,
    )


def test_linked_draft_reserves_once_and_cancellation_restores_request() -> None:
    admin = oidc_token("admin", load_env())
    tag = uuid.uuid4().hex[:8].upper()
    _, fields, prompt = _draft_fixture(admin, tag)
    detail = _create_pr(
        admin, TENANT_A, warehouse_id=prompt.split()[-1], title=f"Linked {tag}",
        lines=[{"skuId": fields["skuId"], "requestedPacks": 20}],
    )
    pr = detail["purchaseRequest"]
    path = "purchase-requests/" + pr["id"]
    linked = prompt + " request " + pr["id"]
    first, view = _proposal(admin, tag, linked)
    second, other = _proposal(admin, tag, linked)
    assert view["preview"]["sourceRequestId"] == pr["id"]
    assert view["preview"]["sourceRequestVersion"] == pr["version"]
    assert view["preview"]["lines"][0]["sourceRequestLineId"] == detail["lines"][0]["id"]
    assert _request(admin, "GET", path)["lines"][0]["allocatedPacks"] == 0
    confirmed = _request(admin, "POST", first + "/confirm", version=view["version"], body={"confirm": True})
    po_path = "purchase-orders/" + confirmed["purchaseOrderId"]
    replay = _request(
        admin, "POST", first + "/confirm", version=view["version"],
        body={"confirm": True}, idempotency_key=str(uuid.uuid4()),
    )
    assert replay["purchaseOrderId"] == confirmed["purchaseOrderId"]
    assert _request(admin, "GET", path)["lines"][0]["allocatedPacks"] == 20
    saved = _request(admin, "GET", po_path)
    order, line = saved["purchaseOrder"], saved["lines"][0]
    assert line["sourceRequestLineId"] == detail["lines"][0]["id"]
    assert line["qtyPacks"] == 20
    assert order["sourceRequestId"] == pr["id"]
    assert order["status"] == "DRAFT" and order["totalVnd"] == view["preview"]["totalVnd"]
    _, _, changed = api_request(
        "PATCH", "/api/v1/" + po_path, token=admin, tenant=TENANT_A, version=order["version"],
        body={"lines": [{
            "skuId": line["skuId"], "qtyPacks": 30, "unitPriceVnd": line["unitPriceVnd"],
            "taxBps": line["taxBps"], "discountVnd": line["discountVnd"],
            "sourceRequestLineId": line["sourceRequestLineId"],
            "offerId": line["offerId"], "offerRevisionId": line["offerRevisionId"],
        }]}, expected_status=409,
    )
    assert changed["code"] == "SOURCE_ALLOCATION_REQUIRED"
    assert _request(admin, "GET", path)["lines"][0]["allocatedPacks"] == 20
    _request(admin, "POST", po_path + "/cancel", version=order["version"], body={"reason":"Synthetic release"})
    restored = _request(admin, "GET", path)
    assert restored["purchaseRequest"]["status"] == "OPEN"
    assert restored["lines"][0]["allocatedPacks"] == 0
    _, _, stale = api_request("POST", "/api/v1/" + second + "/confirm", token=admin, tenant=TENANT_A,
                              version=other["version"], body={"confirm": True}, expected_status=409)
    assert stale["code"] == "PROPOSAL_STALE"
    assert _request(admin, "GET", path)["lines"][0]["allocatedPacks"] == 0


def test_at29_and_at36_stale_offer_and_revoked_buyer_cannot_confirm() -> None:
    env = load_env()
    admin, buyer = (oidc_token(role, env) for role in ("admin", "buyer"))
    tag = uuid.uuid4().hex[:8].upper()
    offer, offer_input, prompt = _draft_fixture(admin, tag)
    stale_path, stale = _proposal(admin, tag, prompt)
    offer_input["priceVnd"] = "96000"
    _request(
        admin,
        "PATCH",
        "offers/" + offer["id"],
        body=offer_input,
        version=offer["version"],
    )
    _, _, rejection = api_request(
        "POST",
        f"/api/v1/{stale_path}/confirm",
        token=admin,
        tenant=TENANT_A,
        version=stale["version"],
        expected_status=409,
        body={"confirm": True},
    )
    assert rejection["code"] == "PROPOSAL_STALE"
    assert not _request(admin, "GET", stale_path).get("purchaseOrderId")

    buyer_path, proposed = _proposal(buyer, tag, prompt)
    member = _find_member(admin, TENANT_A, USERS["buyer"])
    revoked = _request(
        admin,
        "PATCH",
        "members/" + member["id"],
        version=member["version"],
        body={"active": False, "roles": member["roles"]},
    )
    try:
        api_request(
            "POST",
            f"/api/v1/{buyer_path}/confirm",
            token=buyer,
            tenant=TENANT_A,
            version=proposed["version"],
            expected_status=403,
            body={"confirm": True},
        )
    finally:
        _request(
            admin,
            "PATCH",
            "members/" + revoked["id"],
            version=revoked["version"],
            body={"active": True, "roles": revoked["roles"]},
        )
    assert not _request(buyer, "GET", buyer_path).get("purchaseOrderId")


def test_all_ten_copilot_tools_and_rbac_boundary() -> None:
    env = load_env()
    admin, buyer, manager = (
        oidc_token(role, env) for role in ("admin", "buyer", "manager")
    )
    tag = uuid.uuid4().hex[:8].upper()
    warehouse = _request(admin, "GET", "warehouses")[0]["id"]
    offer, _, prompt = _draft_fixture(admin, tag)
    sku_code = f"COP-{tag}"
    sku_id = offer["skuId"]
    supplier_id = offer["supplierId"]

    observed: dict[str, list[dict[str, object]]] = {}
    buyer_thread = _thread(buyer, f"TOOLS-B-{tag}")
    mgr_thread = _thread(manager, f"TOOLS-M-{tag}")
    admin_thread = _thread(admin, f"TOOLS-A-{tag}")

    def collect(events: list[dict[str, object]]) -> None:
        for ev in events:
            if ev.get("type") == "tool.finished" and isinstance(
                ev.get("toolName"), str
            ):
                observed.setdefault(str(ev["toolName"]), []).append(ev)

    draft_events = _turn(buyer, buyer_thread["id"], prompt)
    collect(draft_events)
    proposal_id = next(ev["proposalId"] for ev in draft_events if "proposalId" in ev)
    proposal = _request(buyer, "GET", "copilot/proposals/" + str(proposal_id))
    confirmed = _request(
        buyer,
        "POST",
        f"copilot/proposals/{proposal_id}/confirm",
        body={"confirm": True},
        version=proposal["version"],
    )
    po_id = str(confirmed["purchaseOrderId"])
    po_detail = _request(buyer, "GET", "purchase-orders/" + po_id)
    po = po_detail["purchaseOrder"]
    po_line = po_detail["lines"][0]

    sub = _request(
        buyer,
        "POST",
        f"purchase-orders/{po_id}/submit",
        version=po["version"],
        body={"notes": "Submit for receipt and tool verification"},
    )
    app = _request(
        manager,
        "POST",
        f"purchase-orders/{po_id}/approve",
        version=sub["purchaseOrder"]["version"],
        body={
            "snapshotHash": sub["purchaseOrder"]["snapshotHash"],
            "reason": "Approve tool test PO",
        },
    )
    _request(
        admin,
        "POST",
        f"purchase-orders/{po_id}/dispatch",
        version=app["purchaseOrder"]["version"],
        body={"reason": "Dispatch tool test PO", "simulateTimeout": False},
    )
    receipt = _create_and_post_receipt(
        admin,
        TENANT_A,
        po_id=po_id,
        warehouse_id=warehouse,
        po_line_id=po_line["id"],
        received_packs=10,
        lot_number=f"LOT-COP-{tag}",
        expiry_date="2029-06-30",
    )
    receipt_id = str(receipt["receipt"]["id"])

    inv_draft = _request(
        admin,
        "POST",
        "invoices",
        expected_status=201,
        body={
            "supplierId": supplier_id,
            "purchaseOrderId": po_id,
            "invoiceNo": f"INV-COP-{tag}",
            "invoiceDate": "2026-12-13",
            "shippingVnd": "0",
            "lines": [
                {
                    "skuId": sku_id,
                    "poLineId": po_line["id"],
                    "billedPacks": 20,
                    "unitPriceVnd": "95000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
    )
    inv = inv_draft["invoice"]
    _request(
        admin,
        "POST",
        f"invoices/{inv['id']}/reconcile",
        version=inv["version"],
        body={"purchaseOrderId": po_id},
    )

    csv_bytes = (
        "supplier_sku_code,description,qty_packs,unit_price_vnd\n"
        f'COP-DOC-{tag},"Copilot SKU {tag} 500mg tablet oral immediate BOX 100 SYN-MFR-01",5,95000\n'
    ).encode()
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"cop-tools-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
        declared_type="PURCHASE_LIST",
    )
    doc_id = str(fin[2]["data"]["document"]["id"])
    wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)

    collect(_turn(buyer, buyer_thread["id"], f"Find {sku_code}"))
    collect(_turn(buyer, buyer_thread["id"], f"Document status {doc_id}"))
    collect(_turn(buyer, buyer_thread["id"], f"Review tasks {doc_id}"))
    collect(_turn(manager, mgr_thread["id"], f"Stock {sku_code} {warehouse}"))
    collect(_turn(manager, mgr_thread["id"], f"Purchase order status {po_id}"))
    for phrase in ("Receipt status", "Trạng thái phiếu nhập"):
        events = _turn(manager, mgr_thread["id"], f"{phrase} {receipt_id}")
        collect(events)
        receipt_event = next(ev for ev in events if ev["type"] == "tool.finished")
        assert receipt_event["result"]["receiptNo"] == receipt["receipt"]["receiptNo"]
        assert receipt_event["result"]["totalReceivedPacks"] == 10
        assert receipt_event["sources"][0]["href"] == f"/receiving/{receipt_id}"
    collect(_turn(admin, admin_thread["id"], f"Invoice exceptions {inv['id']}"))

    mgr_member = _find_member(admin, TENANT_A, USERS["manager"])
    mgr_approver = _request(
        admin,
        "PATCH",
        "members/" + mgr_member["id"],
        version=mgr_member["version"],
        body={"active": True, "roles": ["Approver"]},
    )
    try:
        denied_events = _turn(manager, mgr_thread["id"], prompt)
    finally:
        _request(
            admin,
            "PATCH",
            "members/" + mgr_approver["id"],
            version=mgr_approver["version"],
            body={"active": mgr_member["active"], "roles": mgr_member["roles"]},
        )
    assert not any("proposalId" in ev for ev in denied_events)
    assert not any(
        ev.get("toolName") in {"preview_purchase_draft", "propose_purchase_draft"}
        for ev in denied_events
    )
    assert "could not verify" in str(denied_events[-1].get("text", ""))

    inv_ev = observed["get_invoice_exceptions"][0]
    assert inv_ev["result"]["blockingIssueCount"] >= 1, inv_ev
    expected_tools = {
        "search_catalog",
        "get_sku",
        "get_inventory",
        "compare_offers",
        "get_document_status",
        "list_review_tasks",
        "get_purchase_status",
        "get_invoice_exceptions",
        "preview_purchase_draft",
        "propose_purchase_draft",
    }
    assert set(observed) == expected_tools, observed
    assert len(observed["get_purchase_status"]) >= 2

    log_path = ROOT / "artifacts/wp09/live-copilot-ten-tools.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        "\n".join(
            [
                f"=== WP09 ALL 10 COPILOT TOOLS & RBAC BOUNDARY (run={tag}) ===",
                f"executed_tools={sorted(observed)}",
                f"get_purchase_status_calls={len(observed['get_purchase_status'])}",
                f"invoice_blocking_issues={inv_ev['result']['blockingIssueCount']}",
                "manager_draft_rbac_denied=True",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def test_at36_one_revocation_blocks_both_claim_and_proposal() -> None:
    env = load_env()
    admin, manager = (oidc_token(role, env) for role in ("admin", "manager"))
    tag = uuid.uuid4().hex[:8].upper()
    _, _, finalized = upload_and_finalize(
        admin, TENANT_A, filename=f"at36-both-{tag}.csv", content_type="text/csv",
        content=_csv_quote([(f"REV-BOTH-{tag}", f"Synthetic Unknown {tag}", "5", "42000")]),
    )
    document = finalized[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, document, timeout_s=90)
    tasks = wait_for_review_tasks(admin, TENANT_A, document, min_count=1, timeout_s=60)
    task = tasks[0]
    _, response = _claim_task(manager, TENANT_A, task["id"], task["version"], expected_status=200)
    claim = response["data"]
    assert claim["status"] == "IN_PROGRESS"

    _, _, prompt = _draft_fixture(admin, tag)
    path, proposal = _proposal(manager, tag, prompt)
    member = _find_member(admin, TENANT_A, USERS["manager"])
    revoked = _request(
        admin, "PATCH", "members/" + member["id"], version=member["version"],
        body={"active": False, "roles": member["roles"]},
    )
    try:
        api_request(
            "POST", f"/api/v1/{path}/confirm", token=manager, tenant=TENANT_A,
            version=proposal["version"], expected_status=403, body={"confirm": True},
        )
        api_request(
            "POST", f"/api/v1/review/tasks/{task['id']}/decide", token=manager, tenant=TENANT_A,
            version=claim["version"], expected_status=403,
            body={"decision":"EXCLUDE_ROW","exclusionCode":"NON_PRODUCT","reason":"Synthetic revoked session"},
        )
    finally:
        _request(
            admin, "PATCH", "members/" + revoked["id"], version=revoked["version"],
            body={"active": True, "roles": revoked["roles"]},
        )
    assert not _request(manager, "GET", path).get("purchaseOrderId")
    current = _get_task_detail(admin, TENANT_A, task["id"])["task"]
    assert current["status"] == "IN_PROGRESS" and current["version"] == claim["version"]
