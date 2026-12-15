from __future__ import annotations

import os
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from tests.integration.test_wp06_review import (
    _claim_task,
    _create_sku,
    _csv_quote,
    _find_member,
    _get_task_detail,
)
from tests.integration.test_wp07_procurement import (
    _create_pr,
    _create_supplier,
)
from tests.integration.test_wp08_receiving_inventory_invoicing import (
    _create_and_post_receipt,
    _create_dispatched_po,
)
from tests.wp03_helpers import (
    TENANT_A,
    USERS,
    api_request,
    load_env,
    oidc_token,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_review_tasks,
)


def _req(token: str, method: str, path: str, **options):
    return api_request(
        method, "/api/v1/" + path, token=token, tenant=TENANT_A, **options
    )


def _current_vn_monday_iso() -> str:
    now_vn = datetime.now(UTC) + timedelta(hours=7)
    monday = now_vn.date() - timedelta(days=now_vn.weekday())
    return monday.isoformat()


def _create_thread(token: str, tag: str) -> dict:
    _, _, body = _req(
        token,
        "POST",
        "copilot/threads",
        body={"title": "Step3 " + tag},
        expected_status=201,
    )
    return body["data"]


def _poll_turn(token: str, thread_id: str, turn_id: str) -> dict:
    until = time.monotonic() + 50
    while time.monotonic() < until:
        _, _, detail = _req(
            token,
            "GET",
            f"copilot/threads/{thread_id}",
            expected_status=200,
        )
        turn = next(t for t in detail["data"]["turns"] if t["id"] == turn_id)
        if turn["state"] != "RUNNING":
            assert turn["state"] == "COMPLETED", turn["events"]
            return turn
        time.sleep(0.4)
    raise AssertionError("Research turn did not complete before timeout")


def _post_turn_message(
    token: str, path: str, body: dict[str, object], expected_status: int
) -> dict:
    deadline = time.monotonic() + 70
    while True:
        status, _, data = _req(
            token, "POST", path, body=body, expected_status=(expected_status, 429)
        )
        if status == expected_status:
            return data
        if time.monotonic() >= deadline:
            raise AssertionError(
                f"Timed out waiting for turn quota on POST {path}: {data!r}"
            )
        time.sleep(5)


def test_step3_research_disabled_default_and_wp09_intact() -> None:
    if os.environ.get("PM_TEST_RESEARCH_MODE") == "enabled":
        pytest.skip("Running research-enabled suite phase")
    buyer = oidc_token("buyer", load_env())
    tag = uuid.uuid4().hex[:8].upper()
    thread = _create_thread(buyer, tag)
    _, _, err = _req(
        buyer,
        "POST",
        f"copilot/threads/{thread['id']}/research-messages",
        body={
            "message": "Check open quotes",
            "locale": "en",
            "architecture": "M1",
            "maxModelTurns": 5,
        },
        expected_status=403,
    )
    assert err["code"] == "RESEARCH_COPILOT_DISABLED", err

    wp09 = _post_turn_message(
        buyer,
        f"copilot/threads/{thread['id']}/messages",
        {"message": "Find missing record", "locale": "en"},
        expected_status=202,
    )
    assert wp09["data"]["state"] == "RUNNING"


def _resolve_leftover_quote_tasks(admin: str, manager: str, buyer: str) -> None:
    actor_tokens = {
        USERS["admin"]: admin,
        USERS["manager"]: manager,
        USERS["buyer"]: buyer,
    }
    _, _, docs_res = _req(
        admin,
        "GET",
        "documents?declaredType=SUPPLIER_QUOTE&status=NEEDS_REVIEW&limit=50",
        expected_status=200,
    )
    for doc in docs_res.get("data") or []:
        _, _, tasks_res = _req(
            admin,
            "GET",
            f"review/tasks?documentId={doc['id']}&limit=50",
            expected_status=200,
        )
        for task in tasks_res.get("data") or []:
            if task["status"] not in ("OPEN", "IN_PROGRESS"):
                continue
            cur = _get_task_detail(admin, TENANT_A, task["id"])["task"]
            if cur["status"] == "IN_PROGRESS":
                claimer_tok = actor_tokens.get(cur.get("claimedBy") or "")
                if claimer_tok is not None and claimer_tok != admin:
                    _req(
                        claimer_tok,
                        "POST",
                        f"review/tasks/{cur['id']}/release",
                        version=cur["version"],
                        body={"reason": "Release prior fixture task"},
                        expected_status=(200, 409),
                    )
                    cur = _get_task_detail(admin, TENANT_A, cur["id"])["task"]
            if cur["status"] == "OPEN":
                _, claimed = _claim_task(
                    admin, TENANT_A, cur["id"], cur["version"], expected_status=200
                )
                cur = claimed["data"]
            decide_tok = actor_tokens.get(cur.get("claimedBy") or "", admin)
            _req(
                decide_tok,
                "POST",
                f"review/tasks/{cur['id']}/decide",
                version=cur["version"],
                body={
                    "decision": "EXCLUDE_ROW",
                    "exclusionCode": "NON_PRODUCT",
                    "reason": "Exclude prior fixture row before weekly scenario",
                },
                expected_status=200,
            )


def test_step3_enabled_weekly_packet_wp09_rollback_and_inventory_stale_proposal() -> (
    None
):
    if os.environ.get("PM_TEST_RESEARCH_MODE") != "enabled":
        pytest.skip("Requires PM_TEST_RESEARCH_MODE=enabled stack override")

    env = load_env()
    admin = oidc_token("admin", env)
    buyer = oidc_token("buyer", env)
    manager = oidc_token("manager", env)
    tag = uuid.uuid4().hex[:8].upper()
    wh_id = _req(admin, "GET", "warehouses", expected_status=200)[2]["data"][0]["id"]
    week_monday = _current_vn_monday_iso()

    mgr_member = _find_member(admin, TENANT_A, USERS["manager"])
    _, _, mgr_approver = _req(
        admin,
        "PATCH",
        f"members/{mgr_member['id']}",
        version=mgr_member["version"],
        body={"active": True, "roles": ["Approver"]},
        expected_status=200,
    )
    try:
        mgr_thread = _create_thread(manager, "app-" + tag)
        wh_forbidden_turn = _post_turn_message(
            manager,
            f"copilot/threads/{mgr_thread['id']}/research-messages",
            {
                "message": f"Analyze {wh_id} week {week_monday}",
                "locale": "en",
                "architecture": "M1",
                "maxModelTurns": 5,
                "analysisRequest": {
                    "warehouseId": wh_id,
                    "weekStartVn": week_monday,
                    "budgetCapVnd": 500_000_000,
                },
            },
            expected_status=202,
        )
        mgr_done = _poll_turn(
            manager,
            wh_forbidden_turn["data"]["threadId"],
            wh_forbidden_turn["data"]["id"],
        )
    finally:
        _req(
            admin,
            "PATCH",
            f"members/{mgr_approver['data']['id']}",
            version=mgr_approver["data"]["version"],
            body={"active": mgr_member["active"], "roles": mgr_member["roles"]},
            expected_status=200,
        )
    assert any(
        (ev.get("decisionPacket") or {}).get("status") == "FORBIDDEN"
        and (ev.get("decisionPacket") or {}).get("readCount") == 0
        for ev in mgr_done["events"]
    ), mgr_done["events"]

    _resolve_leftover_quote_tasks(admin, manager, buyer)

    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"S3W-{tag}",
        brand=f"Weekly Med {tag}",
        strength_mg="500",
        identifier_value=f"GTIN-S3W-{tag}",
    )
    supplier = _create_supplier(admin, TENANT_A, f"WKS-{tag}", f"Weekly Supplier {tag}")
    quote_csv = _csv_quote(
        [
            (
                f"WQ-{tag}",
                f"Weekly Med {tag} 500mg tablet oral immediate BOX 100 SYN-MFR-01",
                "10",
                "15000000",
            )
        ]
    )
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"weekly-quote-{tag}.csv",
        content_type="text/csv",
        content=quote_csv,
        declared_type="SUPPLIER_QUOTE",
        supplier_id=supplier["id"],
    )
    doc_id = fin[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc_id, min_count=1, timeout_s=60.0)
    t0 = tasks[0]
    detail = _get_task_detail(admin, TENANT_A, t0["id"])
    _, cl = _claim_task(
        admin, TENANT_A, t0["id"], detail["task"]["version"], expected_status=200
    )
    _, _, corr = api_request(
        "POST",
        f"/api/v1/review/tasks/{t0['id']}/correct",
        token=admin,
        tenant=TENANT_A,
        version=cl["data"]["version"],
        body={
            "brand": f"Weekly Med {tag}",
            "strengthRaw": ["500 mg"],
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "evidenceIds": list(detail["row"].get("evidenceIds") or []),
            "reason": "Normalize weekly test quote line",
            "triggerRematch": False,
        },
        expected_status=200,
    )
    api_request(
        "POST",
        f"/api/v1/review/tasks/{t0['id']}/decide",
        token=admin,
        tenant=TENANT_A,
        version=corr["data"]["task"]["version"],
        body={
            "decision": "CONFIRM_MATCH",
            "skuId": sku["id"],
            "reason": "Match confirmed SKU",
        },
        expected_status=200,
    )
    _, _, doc_ready = _req(admin, "GET", f"documents/{doc_id}", expected_status=200)
    today_vn = (datetime.now(UTC) + timedelta(hours=7)).date()
    _, _, applied = _req(
        admin,
        "POST",
        f"documents/{doc_id}/apply",
        version=doc_ready["data"]["document"]["version"],
        body={
            "reason": "Create offer from weekly quote",
            "validFrom": (today_vn - timedelta(days=5)).isoformat(),
            "validTo": (today_vn + timedelta(days=30)).isoformat(),
            "leadDays": 1,
            "shippingVnd": "500000",
            "quoteDate": today_vn.isoformat(),
        },
        expected_status=200,
    )
    created_offer_ids = applied["data"].get("createdOfferIds") or []
    assert created_offer_ids, applied
    _, _, offers_list = _req(
        admin,
        "GET",
        f"offers?skuId={sku['id']}&supplierId={supplier['id']}",
        expected_status=200,
    )
    offers = offers_list["data"]
    assert offers, applied
    off = offers[0]
    assert off["id"] in created_offer_ids, (off, created_offer_ids)

    pr = _create_pr(
        admin,
        TENANT_A,
        warehouse_id=wh_id,
        title=f"Weekly PR {tag}",
        lines=[{"skuId": sku["id"], "requestedPacks": 6}],
    )
    assert pr["purchaseRequest"]["warehouseId"] == wh_id

    m1_inv_rev = ""
    for arch in ("M1", "S1"):
        thread = _create_thread(buyer, f"{arch}-{tag}")
        started = _post_turn_message(
            buyer,
            f"copilot/threads/{thread['id']}/research-messages",
            {
                "message": (
                    f"Analyze weekly quotes for {wh_id} week {week_monday} "
                    "and draft purchase within 500M VND"
                ),
                "locale": "en",
                "architecture": arch,
                "maxModelTurns": 5,
                "analysisRequest": {
                    "warehouseId": wh_id,
                    "weekStartVn": week_monday,
                    "budgetCapVnd": 500_000_000,
                },
            },
            expected_status=202,
        )
        done = _poll_turn(buyer, thread["id"], started["data"]["id"])
        packets = [
            ev["decisionPacket"] for ev in done["events"] if ev.get("decisionPacket")
        ]
        assert packets, done["events"]
        pkt = packets[-1]
        assert pkt["status"] == "FEASIBLE", pkt
        assert int(pkt["totalVnd"]) <= 500_000_000
        assert pkt["draftEligible"] is True
        assert pkt["isMultiSupplier"] is False

        if arch == "M1":
            prop_ids = [
                ev["proposalId"] for ev in done["events"] if ev.get("proposalId")
            ]
            assert prop_ids, done["events"]
            prop_id = prop_ids[-1]
            _, _, prop = _req(
                buyer, "GET", f"copilot/proposals/{prop_id}", expected_status=200
            )
            m1_inv_rev = prop["data"]["preview"].get("inventoryRevision") or ""
            assert m1_inv_rev, prop["data"]
            assert prop["data"]["preview"].get("budgetCapVnd") == "500000000", prop[
                "data"
            ]

            dispatched = _create_dispatched_po(
                buyer,
                manager,
                admin,
                TENANT_A,
                supplier_id=supplier["id"],
                warehouse_id=wh_id,
                sku_id=sku["id"],
                qty_packs=1,
                unit_price_vnd="15000000",
            )
            _create_and_post_receipt(
                admin,
                TENANT_A,
                po_id=dispatched["purchaseOrder"]["id"],
                warehouse_id=wh_id,
                po_line_id=dispatched["lines"][0]["id"],
                received_packs=1,
                lot_number=f"S3LOT-{tag}",
                expiry_date="2028-12-31",
            )

            _, _, stale_err = _req(
                buyer,
                "POST",
                f"copilot/proposals/{prop_id}/confirm",
                version=prop["data"]["version"],
                body={"confirm": True},
                expected_status=409,
            )
            assert stale_err["code"] == "PROPOSAL_STALE", stale_err
        elif arch == "S1":
            s1_prop_ids = [
                ev["proposalId"] for ev in done["events"] if ev.get("proposalId")
            ]
            assert s1_prop_ids, done["events"]
            s1_prop_id = s1_prop_ids[-1]
            _, _, s1_prop = _req(
                buyer, "GET", f"copilot/proposals/{s1_prop_id}", expected_status=200
            )
            s1_inv_rev = s1_prop["data"]["preview"].get("inventoryRevision") or ""
            assert s1_inv_rev and s1_inv_rev != m1_inv_rev, (
                s1_inv_rev,
                m1_inv_rev,
            )
            _, _, confirmed = _req(
                buyer,
                "POST",
                f"copilot/proposals/{s1_prop_id}/confirm",
                version=s1_prop["data"]["version"],
                body={"confirm": True},
                expected_status=200,
            )
            assert confirmed["data"]["state"] == "CONSUMED", confirmed["data"]
            po_id = confirmed["data"]["purchaseOrderId"]
            _, _, po_saved = _req(
                buyer, "GET", f"purchase-orders/{po_id}", expected_status=200
            )
            assert po_saved["data"]["purchaseOrder"]["status"] == "DRAFT", po_saved[
                "data"
            ]

    rb_thread = _create_thread(buyer, "wp09-rb-" + tag)
    rb_started = _post_turn_message(
        buyer,
        f"copilot/threads/{rb_thread['id']}/research-messages",
        {
            "message": f"Find {sku['skuCode']}",
            "locale": "vi",
            "architecture": "WP09",
            "maxModelTurns": 3,
        },
        expected_status=202,
    )
    rb_done = _poll_turn(buyer, rb_thread["id"], rb_started["data"]["id"])
    assert not any(
        ev.get("toolName") == "optimize_weekly_procurement" for ev in rb_done["events"]
    )
