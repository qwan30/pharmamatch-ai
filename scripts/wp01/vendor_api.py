from api_test import WA, A, B, request


def exercise(sku, admin, manager, buyer, suffix):
    supplier = {
        "code": "SUP-" + suffix,
        "name": "Synthetic supplier",
        "status": "ACTIVE",
        "leadDays": 2,
        "warehouseIds": [WA],
    }
    first = request(buyer, "POST", "/suppliers", A, supplier, status=201)["data"]
    other = request(
        buyer,
        "POST",
        "/suppliers",
        A,
        {**supplier, "code": "ALT-" + suffix},
        status=201,
    )["data"]
    path = "/suppliers/" + first["id"]
    assert request(buyer, "GET", path, A)["data"] == first
    assert request(buyer, "GET", "/suppliers?limit=1", A)["meta"]["has_more"]
    request(buyer, "GET", path, B, status=404)
    request(buyer, "POST", "/suppliers", A, supplier, status=409)

    mapping = {
        "supplierSkuCode": "BOX-" + suffix,
        "skuId": sku["id"],
        "skuRevisionId": sku["revisionId"],
        "source": "Synthetic manual verification",
    }
    mappings = path + "/mappings"
    proposal = request(admin, "POST", mappings, A, mapping, status=201)["data"]
    assert proposal["status"] == "PROPOSED" and proposal["verifiedBy"] is None
    verify = mappings + "/" + proposal["id"] + "/verify"
    reason = {"reason": "Checked synthetic packaging evidence"}
    request(admin, "POST", verify, A, reason, 1, status=409)
    request(buyer, "POST", verify, A, reason, 1, status=403)
    approved = request(manager, "POST", verify, A, reason, 1)["data"]
    assert approved["status"] == "VERIFIED"
    assert approved["proposedBy"] != approved["verifiedBy"]
    assert approved["identitySignature"] == sku["identitySignature"]
    assert request(buyer, "GET", mappings, A)["data"] == [approved]

    offer = {
        **mapping,
        "supplierId": first["id"],
        "orderUnit": "BOX",
        "baseUnitsPerOrderPack": 100,
        "priceVnd": "100",
        "taxBps": 500,
        "moq": 2,
        "availablePacks": 7,
        "validFrom": "2020-01-01",
        "validTo": "2099-12-31",
        "leadDays": 1,
        "shippingVnd": "5",
        "discountVnd": "10",
    }

    def create(**fields):
        return request(buyer, "POST", "/offers", A, {**offer, **fields}, status=201)[
            "data"
        ]

    request(
        buyer, "POST", "/offers", A, {**offer, "baseUnitsPerOrderPack": 10}, status=422
    )
    left = create()
    right = create(
        supplierId=other["id"],
        priceVnd="110",
        taxBps=0,
        moq=4,
        availablePacks=6,
        shippingVnd="0",
        discountVnd="0",
    )
    expired = create(supplierSkuCode="EXP", validTo="2021-01-01")
    minimum = create(supplierSkuCode="MOQ", moq=11, availablePacks=50)
    unknown = create(supplierSkuCode="UNK", availablePacks=None, shippingVnd=None)
    detail = "/offers/" + left["id"]
    assert request(buyer, "GET", detail, A)["data"] == left
    request(buyer, "GET", detail, B, status=404)
    filtered = "/offers?skuId=" + sku["id"] + "&supplierId=" + other["id"]
    assert request(buyer, "GET", filtered, A)["data"] == [right]

    compare = {"skuId": sku["id"], "qtyPacks": 10, "warehouseId": WA}
    result = request(buyer, "POST", "/offers/compare", A, compare)["data"]
    assert result["feasible"]
    reasons = {item["offerId"]: item for item in result["offers"]}
    assert reasons[expired["id"]]["reason"] == "EXPIRED"
    assert reasons[minimum["id"]]["reason"] == "MOQ"
    assert reasons[unknown["id"]]["requiresConfirmation"]
    assert reasons[unknown["id"]]["availablePacks"] is None
    assert reasons[unknown["id"]]["totalVnd"] is None
    assert result["allocations"] == [
        {
            "offerId": left["id"],
            "revisionId": left["revisionId"],
            "qtyPacks": 6,
            "totalVnd": "625",
        },
        {
            "offerId": right["id"],
            "revisionId": right["revisionId"],
            "qtyPacks": 4,
            "totalVnd": "440",
        },
    ]

    change = {**offer, "priceVnd": "130"}
    revised = request(buyer, "PATCH", detail, A, change, 1)["data"]
    assert revised["revision"] == 2 and revised["revisionId"] != left["revisionId"]
    request(buyer, "PATCH", detail, A, change, 1, status=409)
    stale = {"offerId": left["id"], "revisionId": left["revisionId"]}
    request(
        buyer,
        "POST",
        "/offers/compare",
        A,
        {**compare, "expectedRevisions": [stale]},
        status=409,
    )
    archived = {**supplier, "status": "ARCHIVED"}
    request(buyer, "PATCH", path, A, archived, 1)
    request(
        buyer, "POST", "/offers", A, {**offer, "supplierSkuCode": "BLOCK"}, status=409
    )
    assert request(buyer, "GET", detail, A)["data"] == revised
    assert not request(buyer, "POST", "/offers/compare", A, compare)["data"]["feasible"]
