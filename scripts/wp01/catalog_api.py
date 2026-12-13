import json
import os
import subprocess
import uuid
from copy import deepcopy

import bulk_api
import vendor_api
from api_test import A, B, records, request, token
from local import ROOT, configure

OUT = ROOT / "artifacts/wp02"


def sample():
    fixture = ROOT / "contracts/identity-rules/shared-test-vectors.jsonl"
    return json.loads(fixture.read_text().splitlines()[0])["input"]


def sheet(suffix):
    rows = [bulk_api.COLUMNS]
    for i in range(5):
        sku = sample()
        sku["skuCode"] = f"UI-IMPORT-{suffix}-{i}"
        sku["identifiers"] = [
            {"kind": "GTIN", "value": f"GTIN-{suffix}-{min(i, 3)}", "verified": True}
        ]
        if i == 2:
            sku["components"][0]["amount"] = ""
        rows.append(bulk_api.cells(sku))
    (OUT / "mixed.xlsx").write_bytes(bulk_api.spreadsheet(rows))


def evidence(sku):
    export = json.loads(
        (OUT / "catalog-export-formula-check.log").read_text(encoding="utf8")
    )
    subprocess.run(
        [
            "go",
            "test",
            "-v",
            "-count=1",
            "-run",
            "^TestCatalogEvidence$",
            "./internal/platform/db",
        ],
        cwd=ROOT / "services/core",
        env=dict(
            os.environ, PM_EVIDENCE_SKU=sku["id"], PM_EVIDENCE_EXPORT=export["id"]
        ),
        check=True,
    )


def exercise():
    suffix = uuid.uuid4().hex[:8].upper()
    admin, manager, buyer = [token(n) for n in ("admin", "manager", "buyer")]
    sku = sample()
    sku["skuCode"] += "-" + suffix
    sku["brand"] += " " + suffix
    sku["identifiers"] = [{"kind": "GTIN", "value": "SYN-" + suffix, "verified": True}]
    base = "/catalog/skus"
    for table in ("ingredients", "manufacturers"):
        path = "/catalog/" + table
        request(
            manager,
            "POST",
            path,
            A,
            {"code": "T-" + suffix, "name": "Synthetic " + suffix},
            status=201,
        )
        assert request(buyer, "GET", path, A)["data"]
    request(buyer, "POST", base, A, sku, status=403)
    request(admin, "POST", base, A, {**sku, "route": "UNKNOWN"}, status=422)
    cycle = deepcopy(sku)
    cycle["pack"]["levels"][1]["child"] = "BOX"
    request(admin, "POST", base, A, cycle, status=422)
    key = str(uuid.uuid4())
    first = request(admin, "POST", base, A, sku, key=key, status=201)["data"]
    assert first == request(admin, "POST", base, A, sku, key=key, status=201)["data"]
    assert first["revision"] == 1 and len(first["identitySignature"]) == 64
    path = base + "/" + first["id"]
    request(admin, "POST", base, A, {**sku, "skuCode": "COPY-" + suffix}, status=409)
    request(buyer, "GET", path, B, status=404)
    assert request(buyer, "GET", path, A)["data"] == first
    found = request(buyer, "GET", "/catalog/search?q=SYN-" + suffix, A)["data"]
    assert any(p["id"] == first["id"] for p in found)
    query = (
        "?ingredient=ING-B&strength=65&form=TABLET&manufacturer=SYN-MFR-01&pack=BOX&status=ACTIVE&brand="
        + suffix
    )
    assert request(buyer, "GET", base + query, A)["data"][0]["id"] == first["id"]
    aliases = "/catalog/aliases"
    alias = "ALIAS-" + suffix
    proposal = request(
        admin, "POST", aliases, A, {"skuId": first["id"], "rawAlias": alias}, status=201
    )["data"]
    scope = aliases + "/" + proposal["id"]
    assert first["id"] not in {
        item["id"]
        for item in request(buyer, "GET", "/catalog/search?q=" + alias, A)["data"]
    }
    request(admin, "POST", scope + "/approve", A, {}, 1, status=409)
    request(manager, "POST", scope + "/approve", A, {}, 1)
    assert (
        request(buyer, "GET", aliases + "?skuId=" + first["id"], A)["data"][0]["status"]
        == "VERIFIED"
    )
    assert (
        request(buyer, "GET", "/catalog/search?q=" + alias, A)["data"][0]["id"]
        == first["id"]
    )
    request(manager, "POST", scope + "/revoke", A, {}, 2)
    assert first["id"] not in {
        item["id"]
        for item in request(buyer, "GET", "/catalog/search?q=" + alias, A)["data"]
    }
    bulk_api.exercise(first, admin, buyer, suffix)
    vendor_api.exercise(first, admin, manager, buyer, suffix)
    print(
        "AT-16 revisions, verification, eligibility, split sourcing, VND totals and stale offers passed"
    )
    revised = {**sku, "brand": "Revised " + suffix}
    request(manager, "PATCH", path, A, revised, status=428)
    second = request(manager, "PATCH", path, A, revised, 1)["data"]
    assert (
        second["revision"] == 2
        and second["identitySignature"] != first["identitySignature"]
    )
    request(manager, "PATCH", path, A, sku, 1, status=409)
    history = path + "/revisions"
    page = request(buyer, "GET", history + "?limit=1", A)
    assert page["data"] == [first]
    cursor = page["meta"]["next_cursor"]
    assert request(buyer, "GET", history + "?cursor=" + cursor, A)["data"] == [second]
    request(buyer, "GET", base + "?cursor=" + cursor, A, status=422)
    assert (
        request(admin, "POST", path + "/archive", A, {}, 2)["data"]["status"]
        == "ARCHIVED"
    )
    assert request(buyer, "GET", history + "/1", A)["data"] == first
    active = request(buyer, "GET", base + "?q=" + sku["skuCode"] + "&status=ACTIVE", A)[
        "data"
    ]
    assert first["id"] not in {item["id"] for item in active}
    evidence(first)
    sheet(suffix)
    print(
        "AT-02 multi-component SKU, pack, duplicate rejection, independent alias, immutable revisions, isolation and archive passed"
    )


if __name__ == "__main__":
    configure()
    OUT.mkdir(exist_ok=True, parents=True)
    try:
        exercise()
    finally:
        (OUT / "api-response.json").write_text(
            json.dumps(records, indent=2), encoding="utf8"
        )
