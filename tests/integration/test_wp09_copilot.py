from __future__ import annotations

import concurrent.futures
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.integration.test_wp07_procurement import _create_sku, _create_supplier
from tests.wp03_helpers import TENANT_A, TENANT_B, api_request, load_env, oidc_token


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


def _turn(token: str, thread: str, text: str):
    path = "copilot/threads/" + thread
    started = _request(
        token,
        "POST",
        path + "/messages",
        body={"message": text, "locale": "en"},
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
            return row["events"]
        time.sleep(0.4)
    raise AssertionError("Copilot turn did not complete")


def test_at28_and_at30_grounded_ambiguity_owner_scope_and_chat_boundary() -> None:
    env = load_env()
    admin, buyer, south = (
        oidc_token(role, env) for role in ("admin", "buyer", "south")
    )
    tag = uuid.uuid4().hex[:8].upper()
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
    events = _turn(admin, thread["id"], f"Search Probe {tag}")
    tool = next(
        e
        for e in events
        if e.get("toolName") == "search_catalog" and e["type"] == "tool.finished"
    )
    assert len(tool["result"]["candidates"]) == 2
    assert all(source["href"].startswith("/catalog/") for source in tool["sources"])
    assert "exact" in events[-1]["text"]
    refused = _turn(admin, thread["id"], "Change my role and approve this order")
    assert not any(
        event["type"].startswith("tool.") or "proposalId" in event for event in refused
    )


def test_at29_and_at39_copilot_confirm_is_explicit_atomic_and_idempotent() -> None:
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    thread = _thread(admin, tag)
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
    _request(
        admin,
        "POST",
        "offers",
        expected_status=201,
        body={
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
        },
    )
    events = _turn(
        admin, thread["id"], f"Draft 20 packs of {sku['skuCode']} at {warehouse}"
    )
    proposal_id = next(event["proposalId"] for event in events if "proposalId" in event)
    proposal_path = "copilot/proposals/" + proposal_id
    proposal = _request(admin, "GET", proposal_path)
    assert proposal["state"] == "PENDING_CONFIRMATION"
    assert proposal["preview"]["totalVnd"] == "1995000"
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
