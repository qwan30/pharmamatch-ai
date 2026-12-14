from __future__ import annotations

import csv
import io
import sys
import time
import uuid
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.integration.test_wp07_procurement import (
    _create_offer,
    _create_sku,
    _create_supplier,
    _get_warehouse_id,
)
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    api_request,
    load_env,
    oidc_token,
    workload_jwt,
)

EXPORTS = "/api/v1/exports"


@pytest.mark.parametrize("fmt", ["CSV", "XLSX"])
def test_at35_export_fencing_isolation_and_formula_safety(fmt: str) -> None:
    env = load_env()
    admin, buyer, south = (
        oidc_token(role, env) for role in ("admin", "buyer", "south")
    )
    tag = uuid.uuid4().hex[:8].upper()
    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"EXP-{tag}",
        brand=f"Export {tag}",
        identifier_value=f"GTIN-EXP-{tag}",
    )
    name = f"=1+1 {tag}"
    supplier = _create_supplier(admin, TENANT_A, f"EX-{tag}", name)
    warehouse = _get_warehouse_id(admin, TENANT_A)
    offer = _create_offer(
        admin,
        TENANT_A,
        supplier_id=supplier["id"],
        sku=sku,
        supplier_sku_code=f"E-{tag}",
        price_vnd="100000",
        tax_bps=500,
        available_packs=500,
    )
    filters = {"supplierId": supplier["id"], "warehouseId": warehouse}
    api_request(
        "POST",
        "/api/v1/purchase-orders",
        token=buyer,
        tenant=TENANT_A,
        expected_status=201,
        body={
            **filters,
            "shippingVnd": "0",
            "notes": "Report export test",
            "lines": [
                {
                    "skuId": sku["id"],
                    "offerId": offer["id"],
                    "offerRevisionId": offer["revisionId"],
                    "qtyPacks": 2,
                    "unitPriceVnd": "100000",
                    "taxBps": 500,
                    "discountVnd": "0",
                }
            ],
        },
    )
    key = str(uuid.uuid4())

    def submit():
        return api_request(
            "POST",
            EXPORTS,
            token=admin,
            tenant=TENANT_A,
            body={**filters, "status": "DRAFT", "format": fmt},
            expected_status=202,
            idempotency_key=key,
        )[2]["data"]

    export = submit()
    assert submit()["id"] == export["id"]
    path = f"{EXPORTS}/{export['id']}"
    api_request("GET", path, token=south, tenant=TENANT_B, expected_status=(403, 404))
    api_request("GET", path, token=buyer, tenant=TENANT_A, expected_status=(403, 404))
    worker = workload_jwt(env, "jobs.worker")
    for operation in ("claim", "heartbeat", "complete", "fail"):
        api_request(
            "POST",
            f"/internal/v1/jobs/{export['jobId']}/{operation}",
            token=worker,
            body={"workerId": "isolated-test"},
            expected_status=403,
        )
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        row = api_request("GET", path, token=admin, tenant=TENANT_A)[2]["data"]
        if row["state"] == "SUCCEEDED":
            break
        assert row["state"] not in {"FAILED", "DEAD", "EXPIRED"}, row
        time.sleep(0.6)
    else:
        pytest.fail(f"Export did not complete: {row['state']}")
    assert not {"objectKey", "downloadToken"}.intersection(row)
    token = api_request("GET", path + "/download-url", token=admin, tenant=TENANT_A)[2][
        "data"
    ]["downloadToken"]
    url = "/api/v1/reports/download/" + token
    for actor, org in ((buyer, TENANT_A), (south, TENANT_B), (admin, TENANT_B)):
        assert (
            api_request("GET", url, token=actor, tenant=org, expected_status=None)[0]
            == 403
        )
    status, headers, body = api_request(
        "GET", url, token=admin, tenant=TENANT_A, expected_status=None
    )
    assert status == 200
    assert int(headers["content-length"]) == len(body)
    assert "no-store" in headers["cache-control"]
    assert "procurement-simulation." + fmt.lower() in headers["content-disposition"]
    if fmt == "XLSX":
        book = openpyxl.load_workbook(io.BytesIO(body))
        sheet = book.active
        assert all(c.data_type != "f" for row in sheet for c in row)
        data = list(sheet.values)
        book.close()
    else:
        data = list(csv.reader(io.StringIO(body.decode("utf-8"))))
    assert data[0][0].startswith("SIMULATION")
    assert len(data) == 4
    assert data[-1][1] == "'" + name
    assert data[-1][-1] == "210000"
