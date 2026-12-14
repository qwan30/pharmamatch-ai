import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from local import OUT, USERS, configure

A = "11111111-1111-4111-8111-111111111111"
B = "22222222-2222-4222-8222-222222222222"
WA = "11111111-0000-4000-8000-000000000001"
WB = "22222222-0000-4000-8000-000000000002"
CORE = "http://127.0.0.1:8181"
run_id = uuid.uuid4().hex
records = []
responses = {}
next_request = {}


def token(name):
    body = urlencode(
        {
            "grant_type": "password",
            "client_id": "pm-integration",
            "username": name,
            "password": os.environ["PM_USER_PASSWORD"],
        }
    )
    with urlopen(
        os.environ["PHARMAMATCH_OIDC_ISSUER"] + "/protocol/openid-connect/token",
        body.encode(),
        timeout=12,
    ) as res:
        return json.load(res)["access_token"]


def request(
    access, method, path, tenant=None, body=None, version=None, key=None, status=200
):
    # The two barrier-synchronized creations must reach Core together.
    if access and status is not None and not path.startswith("/internal/"):
        actor = hashlib.sha256(access.encode()).digest()
        delay = next_request.get(actor, 0) - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        next_request[actor] = time.monotonic() + 0.5
    headers = {
        "X-Request-Id": str(uuid.uuid4()),
        "Content-Type": "application/json",
        "traceparent": f"00-{run_id}-1234567891234567-01",
    }
    if access:
        headers["Authorization"] = "Bearer " + access
    if tenant:
        headers["X-Organization-Id"] = tenant
    if version is not None:
        headers["If-Match"] = f'"{version}"'
    if body is not None and key is not False:
        headers["Idempotency-Key"] = key or str(uuid.uuid4())
    route = path if path.startswith("/internal/") else "/api/v1" + path
    req = Request(
        CORE + route,
        method=method,
        headers=headers,
        data=json.dumps(body).encode() if body is not None else None,
    )
    for attempt in range(4):
        try:
            response = urlopen(req, timeout=15)
        except HTTPError as exc:
            response = exc
        if response.status != 429 or status in (None, 429) or attempt == 3:
            break
        with response:
            retry = response.headers.get("Retry-After", "2")
        time.sleep(min(15, max(1, int(retry))) if retry.isdecimal() else 2)
    with response:
        raw = response.read()
        data = json.loads(raw)
        responses[id(data)] = raw
        if status is not None and status != response.status:
            raise AssertionError(
                (method, path, status, response.status, data.get("code"))
            )
        assert response.headers["X-Request-Id"]
        assert "no-store" in response.headers["Cache-Control"]
        assert response.headers["traceparent"].split("-")[1] == run_id
        if response.status >= 400:
            assert (
                data["status"] == response.status
                and data["request_id"] == response.headers["X-Request-Id"]
            )
            assert "application/problem+json" in response.headers["Content-Type"]
        else:
            assert data["meta"]["request_id"] == response.headers["X-Request-Id"]
            assert response.headers["ETag"] == f'"{data["meta"]["version"]}"'
        records.append(
            {
                "method": method,
                "path": route.split("?")[0],
                "status": response.status,
                "etag": response.headers.get("ETag"),
                "request_id": response.headers["X-Request-Id"],
                "body": data,
            }
        )
        return data


def warehouse(row):
    return {k: row[k] for k in ["name", "code", "location", "active"]}


def two_tenants():
    buyer, manager, admin, south = (
        token(x) for x in ["buyer", "manager", "admin", "south"]
    )
    for user, org in [(buyer, A), (buyer, B), (manager, A), (admin, A), (south, B)]:
        assert (
            request(user, "POST", f"/organizations/{org}/select", body={})["data"]["id"]
            == org
        )
    grants = request(buyer, "GET", "/me", A)["data"]
    assert grants["activeOrganization"] == A and {
        m["id"] for m in grants["memberships"]
    } == {A, B}
    assert request(buyer, "GET", "/organizations?limit=1")["meta"]["has_more"]
    rows = request(manager, "GET", "/warehouses", A)["data"]
    assert [r["id"] for r in rows] == [WA]
    b = request(south, "GET", "/warehouses", B)["data"]
    assert [r["id"] for r in b] == [WB]
    for org, who in [(A, manager), (B, south)]:
        assert request(who, "GET", "/organization/settings", org)["data"]["id"] == org
        assert all(
            r["userId"] != USERS["south" if org == A else "manager"]
            for r in request(who, "GET", "/members", org)["data"]
        )
        assert request(who, "GET", "/approval-policies", org)["data"][0]["id"] == org
    row = rows[0]

    def patch(user, wid, version, **opts):
        return request(
            user, "PATCH", "/warehouses/" + wid, A, warehouse(row), version, **opts
        )

    buyer_denial = patch(buyer, WA, row["version"], status=403)
    patch(manager, WA, None, status=428)
    patch(manager, WA, row["version"], key=False, status=428)
    new = patch(manager, WA, row["version"])["data"]
    assert new["version"] == row["version"] + 1
    patch(manager, WA, row["version"], status=409)
    errors = []
    for wid in [WB, str(uuid.uuid4())]:
        failure = patch(manager, wid, b[0]["version"], status=404)
        errors.append({k: v for k, v in failure.items() if k != "request_id"})
    assert errors[0] == errors[1]
    assert request(south, "GET", "/warehouses", B)["data"] == b
    request(manager, "GET", "/warehouses", B, status=403)
    request(manager, "GET", "/warehouses?limit=101", A, status=422)
    request(
        manager, "POST", "/warehouses", A, dict(warehouse(row), tenant_id=B), status=422
    )
    print(
        "AT-01 A allowed, B and unknown indistinguishable, B unchanged, Buyer separately denied"
    )
    member = next(
        m
        for m in request(admin, "GET", "/members", A)["data"]
        if m["userId"] == USERS["manager"]
    )
    assert member["active"]

    def set_access(enabled, version):
        return request(
            admin,
            "PATCH",
            "/members/" + member["id"],
            A,
            {"active": enabled, "roles": member["roles"]},
            version,
        )["data"]

    revoked = set_access(False, member["version"])
    try:
        revoked_denial = patch(manager, WA, new["version"], status=403)
        assert request(admin, "GET", "/warehouses", A)["data"][0] == new
        assert not request(manager, "GET", "/me")["data"]["memberships"]
        print(
            "AT-36 fresh key and current version denied after revocation, warehouse unchanged"
        )
    finally:
        set_access(True, revoked["version"])
    events = request(admin, "GET", "/audit-events?limit=100", A)
    audit = events["data"].copy()
    assert any(e["requestId"] == revoked_denial["request_id"] for e in audit)
    while events["meta"]["has_more"]:
        events = request(
            admin,
            "GET",
            "/audit-events?limit=100&cursor=" + events["meta"]["next_cursor"],
            A,
        )
        audit.extend(events["data"])
    order = [(datetime.fromisoformat(e["createdAt"]), e["id"]) for e in audit]
    assert order == sorted(set(order), reverse=True)
    narrowed = request(admin, "GET", "/audit-events?" + urlencode(
        {"q": revoked_denial["request_id"], "action": "denied"}), A)
    assert [e["requestId"] for e in narrowed["data"]] == [revoked_denial["request_id"]]
    assert not request(admin, "GET", "/audit-events?q=" + revoked_denial["request_id"] + "&action=editWarehouse", A)["data"]
    first = request(admin, "GET", "/audit-events?limit=1&action=denied", A)
    request(admin, "GET", "/audit-events?limit=1&q=warehouse&cursor=" + first["meta"]["next_cursor"], A, status=422)
    for denial, actor, version in [
        (buyer_denial, "buyer", row["version"]),
        (revoked_denial, "manager", new["version"]),
    ]:
        matched = [
            event for event in audit if event["requestId"] == denial["request_id"]
        ]
        assert len(matched) == 1
        event = matched[0]
        assert (
            event["entityId"] == WA
            and event["entity"] == "warehouse"
            and event["version"] == version
        ), event
        assert (
            event["actorId"] == USERS[actor]
            and event["action"] == "denied"
            and event["reason"] == "Authorization denied"
        )
    actions = [e["action"] for e in audit if e["traceId"] == run_id]
    assert (
        "revokeMember" in actions
        and actions.count("denied") >= 4
        and "editWarehouse" in actions
    ), actions
    assert not any(e["actorId"] == USERS["south"] for e in audit)
    assert not any(
        e["actorId"] == USERS["manager"]
        for e in request(south, "GET", "/audit-events", B)["data"]
    )
    print("INV-10 audit captures authorized write, revocation and denials in A only")


def races():
    access = token("admin")
    key = str(uuid.uuid4())
    body = {"name": "Race fixture", "slug": "run-" + run_id}
    org = request(access, "POST", "/organizations", body=body, key=key, status=201)
    assert org == request(
        access, "POST", "/organizations", body=body, key=key, status=201
    )
    target = org["data"]["id"]
    for same in [False, True]:
        key = str(uuid.uuid4())
        inputs = [
            {
                "name": "Parallel fixture",
                "code": code,
                "location": "Test",
                "active": True,
            }
            for code in (["C", "C"] if same else ["A", "B"])
        ]
        # Reserve time for both tokens in the two-per-second user bucket.
        # Neither request inside the barrier may retry independently.
        time.sleep(1.1)
        barrier = Barrier(2)

        def create(i, barrier=barrier, inputs=inputs, key=key):
            barrier.wait(10)
            return request(
                access, "POST", "/warehouses", target, inputs[i], key=key, status=None
            )

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(create, range(2)))
        winners = [i for i, r in enumerate(results) if "data" in r]
        assert len(winners) == (2 if same else 1), results
        i = winners[0]
        if same:
            assert results[0] == results[1]
        else:
            assert (
                results[1 - i]["code"] == "IDEMPOTENCY_CONFLICT"
                and results[1 - i]["status"] == 409
            )
        replay = request(
            access,
            "POST",
            "/warehouses",
            target,
            dict(reversed(list(inputs[i].items()))),
            key=key,
            status=201,
        )
        assert replay == results[i]
        assert responses[id(replay)] == responses[id(results[i])]
        events = request(access, "GET", "/audit-events", target)["data"]
        assert (
            len(
                [
                    e
                    for e in events
                    if e["action"] == "createWarehouse"
                    and e["entityId"] == replay["data"]["id"]
                ]
            )
            == 1
        )
        print(
            "AT-39 same_body=",
            same,
            "one warehouse, one audited creation, byte-equivalent replay",
        )
    assert len(request(access, "GET", "/warehouses", target)["data"]) == 2
    first = request(access, "GET", "/warehouses?limit=1", target)
    cursor = first["meta"]["next_cursor"]
    second = request(access, "GET", "/warehouses?limit=1&cursor=" + cursor, target)
    assert first["data"] != second["data"] and not second["meta"]["has_more"]
    request(access, "GET", "/warehouses?cursor=" + cursor, A, status=422)
    pref = request(access, "GET", "/organization/settings", target)["data"]
    request(
        access,
        "PATCH",
        "/organization/settings",
        target,
        {
            "name": "Small lab",
            "timezone": "Asia/Ho_Chi_Minh",
            "language": "en",
            "tokenLimit": 500,
            "concurrency": 1,
        },
        pref["version"],
    )
    policy = request(
        access,
        "POST",
        "/approval-policies",
        target,
        {"name": "Standard", "threshold": "20000000", "approvers": 2},
        status=201,
    )["data"]
    route = "/approval-policies/" + policy["id"] + "/activate"
    request(access, "POST", route, target, {}, 1)
    request(access, "POST", route, target, {}, 2, status=409)
    request(
        access,
        "POST",
        "/members",
        target,
        {"email": "invite@example.invalid", "roles": ["Buyer"]},
        status=201,
    )
    assert request(token("invite"), "GET", "/warehouses", target)["data"]
    print(
        "Organization, pagination, settings, immutable policy activation and member onboarding passed"
    )


def security():
    def part(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")

    def workload(**extra):
        now = int(time.time())
        data = {
            "iss": "pm-workload",
            "aud": "pm-internal",
            "sub": "ai",
            "iat": now,
            "exp": now + 45,
            "scope": "health.read",
            **extra,
        }
        header = part(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        content = header + "." + part(json.dumps(data).encode())
        return (
            content
            + "."
            + part(
                hmac.digest(
                    os.environ["PM_WORKLOAD_KEY"].encode(),
                    content.encode(),
                    hashlib.sha256,
                )
            )
        )

    for bad in ["", "invalid", workload()]:
        request(bad, "GET", "/me", status=401)
    internal = "/internal/v1/health/ready"
    request(workload(), "GET", internal)
    for bad in [
        token("buyer"),
        workload(aud="other"),
        workload(exp=int(time.time()) + 90),
        workload(tenant_id=A),
        workload(exp=1),
    ]:
        request(bad, "GET", internal, status=401)
    print(
        "Workload audience, maximum lifetime, expiry, no tenant override and token separation passed"
    )


if __name__ == "__main__":
    configure()
    operation = sys.argv[1]
    {"isolation": two_tenants, "concurrency": races, "security": security}[operation]()
    (OUT / (operation + ".json")).write_text(
        json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8"
    )
