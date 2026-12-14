from __future__ import annotations

import concurrent.futures
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    USERS,
    WP06_RLS_TABLES,
    api_request,
    load_env,
    oidc_token,
    psql_json,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_job_state,
    wait_for_review_tasks,
    write_wp06_log,
)


def _create_sku(
    token: str,
    tenant: str,
    *,
    sku_code: str,
    brand: str,
    strength_mg: str = "500",
    identifier_value: str,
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
            "provenance": "synthetic-wp06",
            "status": "ACTIVE",
            "components": [
                {
                    "ingredientCode": "ING-A",
                    "amount": strength_mg,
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
            "identifiers": [
                {"kind": "GTIN", "value": identifier_value, "verified": True}
            ],
        },
        expected_status=201,
    )
    return res["data"]


def _create_supplier(token: str, tenant: str, tag: str) -> dict[str, Any]:
    _, _, res = api_request(
        "POST",
        "/api/v1/suppliers",
        token=token,
        tenant=tenant,
        body={
            "code": f"SUP6-{tag}",
            "name": f"Synthetic Quote Supplier {tag}",
            "status": "ACTIVE",
            "leadDays": 3,
        },
        expected_status=201,
    )
    return res["data"]


def _csv_quote(rows: list[tuple[str, str, str, str]]) -> bytes:
    lines = ["supplier_sku_code,description,qty_packs,unit_price_vnd"]
    for code, desc, qty, price in rows:
        lines.append(f'{code},"{desc}",{qty},{price}')
    return ("\n".join(lines) + "\n").encode()


def _get_task_detail(token: str, tenant: str, task_id: str) -> dict[str, Any]:
    _, _, res = api_request(
        "GET",
        f"/api/v1/review/tasks/{task_id}",
        token=token,
        tenant=tenant,
        expected_status=200,
    )
    return res["data"]


def _claim_task(
    token: str,
    tenant: str,
    task_id: str,
    version: int,
    *,
    lease_minutes: int = 15,
    expected_status: int | tuple[int, ...] = 200,
) -> tuple[int, Any]:
    status, _, body = api_request(
        "POST",
        f"/api/v1/review/tasks/{task_id}/claim",
        token=token,
        tenant=tenant,
        version=version,
        body={"leaseMinutes": lease_minutes},
        expected_status=expected_status,
    )
    return status, body


def _find_member(admin_token: str, tenant: str, user_id: str) -> dict[str, Any]:
    _, _, res = api_request(
        "GET",
        "/api/v1/members?limit=100",
        token=admin_token,
        tenant=tenant,
        expected_status=200,
    )
    for member in res.get("data") or []:
        if member.get("userId") == user_id or member.get("id") == user_id:
            return member
    raise AssertionError(f"Member {user_id} not found in tenant {tenant}: {res}")


def test_at12_concurrent_review_claim_conflict_lease_isolation_and_rls() -> None:
    """AT-12 & AT-01: Two reviewers concurrent claim CAS (409 CLAIM_CONFLICT), release/reclaim, tenant isolation & 43 FORCE RLS."""
    env = load_env()
    admin = oidc_token("admin", env)
    manager = oidc_token("manager", env)
    south = oidc_token("south", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-12 CONCURRENT CLAIM CAS, ISOLATION & 43 RLS (run={tag}) ==="]

    csv_bytes = _csv_quote([(f"REV-CAS-{tag}", f"Ambiguous Pharma {tag} 500mg", "10", "75000")])
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at12-cas-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
    )
    doc_id = fin[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc_id, min_count=1, timeout_s=60.0)
    task = tasks[0]
    task_id = task["id"]
    initial_version = task["version"]
    assert task["status"] == "OPEN", task

    # Concurrent claim race with identical If-Match version
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_admin = pool.submit(
            _claim_task, admin, TENANT_A, task_id, initial_version, expected_status=(200, 409)
        )
        f_mgr = pool.submit(
            _claim_task, manager, TENANT_A, task_id, initial_version, expected_status=(200, 409)
        )
        res_admin = f_admin.result()
        res_mgr = f_mgr.result()

    statuses = [res_admin[0], res_mgr[0]]
    assert sorted(statuses) == [200, 409], f"Expected one 200 and one 409 CLAIM_CONFLICT: {res_admin}, {res_mgr}"

    if res_admin[0] == 200:
        winner_name, winner_tok, winner_body = "admin", admin, res_admin[1]
        loser_name, loser_tok, loser_body = "manager", manager, res_mgr[1]
    else:
        winner_name, winner_tok, winner_body = "manager", manager, res_mgr[1]
        loser_name, loser_tok, loser_body = "admin", admin, res_admin[1]

    assert loser_body["code"] in ("CLAIM_CONFLICT", "VERSION_CONFLICT"), loser_body
    claimed_task = winner_body["data"]
    assert claimed_task["status"] == "IN_PROGRESS", claimed_task
    assert claimed_task["leaseUntil"], claimed_task
    logs.append(
        f"AT-12 race PASS: winner={winner_name} (v={claimed_task['version']}) loser={loser_name} (409 {loser_body['code']})"
    )

    # Even with the fresh version, loser cannot steal an active lease
    st_steal, body_steal = _claim_task(
        loser_tok, TENANT_A, task_id, claimed_task["version"], expected_status=409
    )
    assert st_steal == 409 and body_steal["code"] == "CLAIM_CONFLICT", body_steal
    logs.append(f"AT-12 active-lease block PASS: {loser_name} got 409 CLAIM_CONFLICT on fresh version")

    # Winner releases -> loser claims cleanly
    _, _, rel_res = api_request(
        "POST",
        f"/api/v1/review/tasks/{task_id}/release",
        token=winner_tok,
        tenant=TENANT_A,
        version=claimed_task["version"],
        body={"reason": "Handing off task to second reviewer"},
        expected_status=200,
    )
    released = rel_res["data"]
    assert released["status"] == "OPEN" and released["claimedBy"] is None, released

    st_reclaim, body_reclaim = _claim_task(loser_tok, TENANT_A, task_id, released["version"], expected_status=200)
    assert st_reclaim == 200 and body_reclaim["data"]["status"] == "IN_PROGRESS"
    logs.append(f"AT-12 release & handoff PASS: {loser_name} reclaimed v={body_reclaim['data']['version']}")

    # AT-01: Cross-tenant isolation on review tasks (404 indistinguishable from unknown UUID)
    _, _, err_b = api_request(
        "GET", f"/api/v1/review/tasks/{task_id}", token=south, tenant=TENANT_B, expected_status=404
    )
    _, _, err_u = api_request(
        "GET", f"/api/v1/review/tasks/{uuid.uuid4()}", token=south, tenant=TENANT_B, expected_status=404
    )
    assert {k: v for k, v in err_b.items() if k != "request_id"} == {
        k: v for k, v in err_u.items() if k != "request_id"
    }
    _, _, list_b = api_request(
        "GET", f"/api/v1/review/tasks?documentId={doc_id}", token=south, tenant=TENANT_B, expected_status=200
    )
    assert len(list_b.get("data") or []) == 0, list_b
    logs.append("AT-01 review task cross-tenant isolation PASS")

    # Verify PostgreSQL >= 43 FORCE RLS tables + append-only review_actions trigger
    db_info = psql_json(
        """
        SELECT json_build_object(
          'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
          'wp06_tables', (SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
                          FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN ('review_tasks','review_actions')),
          'bypass_roles', (SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
                           FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login')),
          'review_actions_triggers', (SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
                                      WHERE c.relname = 'review_actions' AND NOT t.tgisinternal)
        );
        """
    )
    assert db_info["restricted_tables"] >= 43, db_info
    found = {r["table"] for r in (db_info["wp06_tables"] or []) if r["rls"] and r["force"]}
    assert found == set(WP06_RLS_TABLES), db_info
    assert all(not r["bypassrls"] for r in (db_info["bypass_roles"] or [])), db_info
    assert int(db_info["review_actions_triggers"]) >= 1, db_info
    logs.append(
        f"WP06 DB invariants PASS: restricted_tables={db_info['restricted_tables']} "
        f"wp06=2/2 bypass=0 review_actions_immutability_triggers={db_info['review_actions_triggers']}"
    )

    write_wp06_log("at12-claim-cas-and-rls.log", logs)


def test_at13_and_inv14_zero_override_hard_gate_and_immutable_row_correction() -> None:
    """INV-14 & AT-13: Hard gate conflict blocks CONFIRM_MATCH (422 HARD_GATE_CONFLICT); OCR correction creates immutable row_revision + rematch -> CONFIRM_MATCH."""
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-13 & INV-14 ZERO OVERRIDE & IMMUTABLE CORRECTION (run={tag}) ==="]

    brand = f"Para Review {tag}"
    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"REV500-{tag}",
        brand=brand,
        strength_mg="500",
        identifier_value=f"GTIN-REV-{tag}",
    )

    # Misread OCR strength: 650mg instead of 500mg -> hard G04 conflict
    csv_bytes = _csv_quote(
        [(f"OCR-ERR-{tag}", f"{brand} ING-A 650 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01", "15", "92000")]
    )
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at13-ocr-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
    )
    doc_id = fin[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc_id, min_count=1, timeout_s=60.0)
    task = tasks[0]
    task_id = task["id"]

    _, claim_res = _claim_task(admin, TENANT_A, task_id, task["version"], expected_status=200)
    task = claim_res["data"]

    # INV-14: Attempting CONFIRM_MATCH against 500mg SKU while row says 650mg MUST fail with 422 HARD_GATE_CONFLICT
    _, _, hard_err = api_request(
        "POST",
        f"/api/v1/review/tasks/{task_id}/decide",
        token=admin,
        tenant=TENANT_A,
        version=task["version"],
        body={
            "decision": "CONFIRM_MATCH",
            "skuId": sku["id"],
            "reason": "Attempt illegal strength override",
        },
        expected_status=422,
    )
    assert hard_err["code"] == "HARD_GATE_CONFLICT", hard_err

    detail_before = _get_task_detail(admin, TENANT_A, task_id)
    assert detail_before["task"]["status"] == "IN_PROGRESS", detail_before["task"]
    assert detail_before["task"]["selectedSkuId"] is None, detail_before["task"]
    evidence_ids = list(detail_before["row"].get("evidenceIds") or [])
    assert len(evidence_ids) >= 1, detail_before["row"]
    logs.append(f"INV-14 zero-override PASS: 422 {hard_err['code']}, task remained IN_PROGRESS")

    # AT-13: Correct extracted fields -> immutable row_revision + 1 + triggerRematch=True
    _, _, corr_res = api_request(
        "POST",
        f"/api/v1/review/tasks/{task_id}/correct",
        token=admin,
        tenant=TENANT_A,
        version=detail_before["task"]["version"],
        body={
            "brand": brand,
            "rawName": f"{brand} ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01",
            "ingredientsRaw": ["ING-A"],
            "strengthRaw": ["500 mg/tablet"],
            "dosageForm": "TABLET",
            "route": "ORAL",
            "releaseType": "IMMEDIATE",
            "manufacturer": "SYN-MFR-01",
            "packRaw": "BOX 100 TABLET",
            "evidenceIds": evidence_ids,
            "reason": "Corrected OCR strength 650mg -> 500mg per source quote",
            "triggerRematch": True,
        },
        expected_status=200,
    )
    corr_data = corr_res["data"]
    assert corr_data["row"]["revisionNo"] >= 2, corr_data["row"]
    rematch_job_id = corr_data["rematchJobId"]
    assert rematch_job_id, corr_data
    wait_for_job_state(admin, TENANT_A, rematch_job_id, ("SUCCEEDED",), timeout_s=90.0)
    logs.append(
        f"AT-13 correction + rematch PASS: revisionNo={corr_data['row']['revisionNo']} rematchJob={rematch_job_id}"
    )

    detail_after = _get_task_detail(admin, TENANT_A, task_id)
    rev_nos = [r["revisionNo"] for r in detail_after["revisions"]]
    assert 1 in rev_nos and 2 in rev_nos, f"Original revision 1 must be preserved immutably: {rev_nos}"
    original = next(row for row in detail_after["revisions"] if row["revisionNo"] == 1)
    assert "650 mg/tablet" in original["rawName"]
    assert "500 mg/tablet" in detail_after["row"]["rawName"]
    cur_task = detail_after["task"]
    if cur_task["status"] == "OPEN":
        _, reclaimed = _claim_task(admin, TENANT_A, task_id, cur_task["version"], expected_status=200)
        cur_task = reclaimed["data"]

    # Now CONFIRM_MATCH succeeds with 0 failed gates
    _, _, dec_res = api_request(
        "POST",
        f"/api/v1/review/tasks/{task_id}/decide",
        token=admin,
        tenant=TENANT_A,
        version=cur_task["version"],
        body={
            "decision": "CONFIRM_MATCH",
            "skuId": sku["id"],
            "reason": "Verified corrected 500mg strength matches SKU",
        },
        expected_status=200,
    )
    dec = dec_res["data"]
    assert dec["task"]["status"] == "RESOLVED_MATCH", dec
    assert dec["selectedSkuId"] == sku["id"], dec
    assert dec["failedGates"] == [], dec
    logs.append(f"AT-13 CONFIRM_MATCH PASS: selectedSkuId={sku['id']} docStatus={dec['documentStatus']}")

    write_wp06_log("at13-inv14-correction-and-zero-override.log", logs)


def test_at14_exclusion_blocks_all_excluded_and_at15_quote_apply_provenance() -> None:
    """AT-14 & AT-15: All-excluded apply blocked (422 ALL_ROWS_EXCLUDED); unresolved tasks blocked; SUPPLIER_QUOTE apply creates provenance-linked supplier_offers with zero-dup replay."""
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-14 EXCLUSION & AT-15 QUOTE APPLY (run={tag}) ==="]

    # Part A: AT-14 all-excluded document cannot be applied
    all_excl_csv = _csv_quote([(f"SHIP-{tag}", "Delivery surcharge non-product fee", "1", "25000")])
    _, _, fin_excl = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at14-all-excl-{tag}.csv",
        content_type="text/csv",
        content=all_excl_csv,
    )
    excl_doc_id = fin_excl[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, excl_doc_id, timeout_s=90.0)
    excl_tasks = wait_for_review_tasks(admin, TENANT_A, excl_doc_id, min_count=1, timeout_s=60.0)
    t_excl = excl_tasks[0]
    _, cl_excl = _claim_task(admin, TENANT_A, t_excl["id"], t_excl["version"], expected_status=200)
    api_request(
        "POST",
        f"/api/v1/review/tasks/{t_excl['id']}/decide",
        token=admin,
        tenant=TENANT_A,
        version=cl_excl["data"]["version"],
        body={
            "decision": "EXCLUDE_ROW",
            "exclusionCode": "NON_PRODUCT",
            "reason": "Delivery surcharge is not a pharmaceutical SKU",
        },
        expected_status=200,
    )
    _, _, excl_doc = api_request(
        "GET", f"/api/v1/documents/{excl_doc_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    _, _, all_excl_err = api_request(
        "POST",
        f"/api/v1/documents/{excl_doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=excl_doc["data"]["document"]["version"],
        body={"reason": "Attempt apply on all-excluded document"},
        expected_status=422,
    )
    assert all_excl_err["code"] == "ALL_ROWS_EXCLUDED", all_excl_err
    logs.append(f"AT-14 all-excluded apply block PASS: 422 {all_excl_err['code']}")

    # Part B: AT-15 mixed quote (1 matched product row + 1 excluded row) -> supplier_offers provenance + zero-dup replay
    brand = f"Apply Quote Med {tag}"
    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"APP-{tag}",
        brand=brand,
        strength_mg="500",
        identifier_value=f"GTIN-APP-{tag}",
    )
    supplier = _create_supplier(admin, TENANT_A, tag)
    quote_csv = _csv_quote(
        [
            (f"Q-MED-{tag}", f"{brand} ING-A 500 mg/tablet oral immediate BOX 100 TABLET SYN-MFR-01", "20", "88000"),
            (f"Q-UNK-{tag}", "VIT EXAMPLE C 500", "15", "45000"),
        ]
    )
    _, _, fin_q = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at15-quote-{tag}.csv",
        content_type="text/csv",
        content=quote_csv,
        declared_type="SUPPLIER_QUOTE",
        supplier_id=supplier["id"],
    )
    quote_doc_id = fin_q[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, quote_doc_id, timeout_s=90.0)
    q_tasks = wait_for_review_tasks(admin, TENANT_A, quote_doc_id, min_count=2, timeout_s=60.0)

    # Guard: apply while unresolved tasks remain -> 422 UNRESOLVED_REVIEW_TASKS
    _, _, q_doc_pre = api_request(
        "GET", f"/api/v1/documents/{quote_doc_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    _, _, unres_err = api_request(
        "POST",
        f"/api/v1/documents/{quote_doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=q_doc_pre["data"]["document"]["version"],
        body={"reason": "Premature apply with open tasks"},
        expected_status=422,
    )
    assert unres_err["code"] == "UNRESOLVED_REVIEW_TASKS", unres_err
    logs.append(f"AT-14 unresolved tasks apply block PASS: 422 {unres_err['code']}")

    # Resolve row 1 (confirm match) and row 2 (exclude)
    for t in q_tasks:
        detail = _get_task_detail(admin, TENANT_A, t["id"])
        raw_name = str(detail["row"].get("rawName") or "")
        _, cl = _claim_task(admin, TENANT_A, t["id"], detail["task"]["version"], expected_status=200)
        cur_t = cl["data"]
        if brand.lower() in raw_name.lower():
            ev_ids = list(detail["row"].get("evidenceIds") or [])
            _, _, corr = api_request(
                "POST",
                f"/api/v1/review/tasks/{t['id']}/correct",
                token=admin,
                tenant=TENANT_A,
                version=cur_t["version"],
                body={
                    "brand": brand,
                    "ingredientsRaw": ["ING-A"],
                    "strengthRaw": ["500 mg/tablet"],
                    "dosageForm": "TABLET",
                    "route": "ORAL",
                    "releaseType": "IMMEDIATE",
                    "manufacturer": "SYN-MFR-01",
                    "packRaw": "BOX 100 TABLET",
                    "evidenceIds": ev_ids,
                    "reason": "Normalize quote row attributes for confirmation",
                    "triggerRematch": False,
                },
                expected_status=200,
            )
            cur_t = corr["data"]["task"]
            api_request(
                "POST",
                f"/api/v1/review/tasks/{t['id']}/decide",
                token=admin,
                tenant=TENANT_A,
                version=cur_t["version"],
                body={
                    "decision": "CONFIRM_MATCH",
                    "skuId": sku["id"],
                    "reason": "Confirmed product line for quote apply",
                },
                expected_status=200,
            )
        else:
            api_request(
                "POST",
                f"/api/v1/review/tasks/{t['id']}/decide",
                token=admin,
                tenant=TENANT_A,
                version=cur_t["version"],
                body={
                    "decision": "EXCLUDE_ROW",
                    "exclusionCode": "NON_PRODUCT",
                    "reason": "Exclude unresolved unrelated vitamin line",
                },
                expected_status=200,
            )

    _, _, q_doc_ready = api_request(
        "GET", f"/api/v1/documents/{quote_doc_id}", token=admin, tenant=TENANT_A, expected_status=200
    )
    apply_idem = f"apply-wp06-{tag}"
    apply_body = {"reason": "Apply verified synthetic supplier quote", "leadDays": 3}
    _, _, app1 = api_request(
        "POST",
        f"/api/v1/documents/{quote_doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=q_doc_ready["data"]["document"]["version"],
        idempotency_key=apply_idem,
        body=apply_body,
        expected_status=200,
    )
    d1 = app1["data"]
    assert d1["documentStatus"] == "APPLIED", d1
    assert d1["appliedRowCount"] == 1, d1
    assert d1["excludedRowCount"] == 1, d1
    offer_ids = list(d1["createdOfferIds"]) + list(d1["updatedOfferIds"])
    assert len(offer_ids) == 1, d1

    # Idempotent replay with same Idempotency-Key -> zero duplicate offers
    _, _, app2 = api_request(
        "POST",
        f"/api/v1/documents/{quote_doc_id}/apply",
        token=admin,
        tenant=TENANT_A,
        version=q_doc_ready["data"]["document"]["version"],
        idempotency_key=apply_idem,
        body=apply_body,
        expected_status=200,
    )
    assert app2["data"] == d1, (app2["data"], d1)

    # Verify SQL supplier_offers + offer_revisions count == 1 and exact integer VND 88000
    offer_sql = psql_json(
        f"""
        SELECT json_build_object(
          'offer_count', (SELECT count(*) FROM supplier_offers WHERE supplier_id = '{supplier['id']}' AND sku_id = '{sku['id']}'),
          'revisions', COALESCE((
            SELECT json_agg(json_build_object('price_vnd', r.price_vnd_per_order_pack, 'source_document_id', r.source_document_id))
            FROM offer_revisions r
            JOIN supplier_offers o ON o.id = r.offer_id
            WHERE o.supplier_id = '{supplier['id']}' AND o.sku_id = '{sku['id']}'
          ), '[]'::json)
        );
        """
    )
    assert int(offer_sql["offer_count"]) == 1, offer_sql
    assert any(int(r["price_vnd"]) == 88000 for r in offer_sql["revisions"]), offer_sql
    logs.append(
        f"AT-15 quote apply PASS: doc={quote_doc_id} APPLIED offers={offer_ids} unit_price_vnd=88000 zero_dup_replay=True"
    )

    write_wp06_log("at14-at15-exclusion-and-apply.log", logs)


def test_at36_revoked_reviewer_denied_on_open_review_task() -> None:
    """AT-36: Revoking a reviewer immediately denies mutations (403) on their already-claimed open review task."""
    env = load_env()
    admin = oidc_token("admin", env)
    manager = oidc_token("manager", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-36 REVOKED REVIEWER DENIAL (run={tag}) ==="]

    csv_bytes = _csv_quote([(f"REV-AT36-{tag}", f"Revocation Check Drug {tag} 500mg", "5", "42000")])
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at36-rev-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
    )
    doc_id = fin[2]["data"]["document"]["id"]
    wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    tasks = wait_for_review_tasks(admin, TENANT_A, doc_id, min_count=1, timeout_s=60.0)
    task = tasks[0]
    task_id = task["id"]

    # Manager claims the task while active
    _, cl = _claim_task(manager, TENANT_A, task_id, task["version"], expected_status=200)
    claimed = cl["data"]
    assert claimed["status"] == "IN_PROGRESS", claimed

    # Admin revokes manager's membership in TENANT_A and always restores in finally
    member = _find_member(admin, TENANT_A, USERS["manager"])
    _, _, rev_res = api_request(
        "PATCH",
        f"/api/v1/members/{member['id']}",
        token=admin,
        tenant=TENANT_A,
        version=member["version"],
        body={"active": False, "roles": member["roles"]},
        expected_status=200,
    )
    revoked_member = rev_res["data"]
    try:
        api_request(
            "POST",
            f"/api/v1/review/tasks/{task_id}/decide",
            token=manager,
            tenant=TENANT_A,
            version=claimed["version"],
            body={
                "decision": "EXCLUDE_ROW",
                "exclusionCode": "NON_PRODUCT",
                "reason": "Revoked reviewer attempt",
            },
            expected_status=403,
        )
        api_request(
            "POST",
            f"/api/v1/review/tasks/{task_id}/release",
            token=manager,
            tenant=TENANT_A,
            version=claimed["version"],
            body={"reason": "Revoked reviewer release attempt"},
            expected_status=403,
        )
        detail = _get_task_detail(admin, TENANT_A, task_id)
        assert detail["task"]["status"] == "IN_PROGRESS", detail["task"]
        logs.append(f"AT-36 PASS: revoked manager denied 403 on decide & release of task={task_id}")
    finally:
        api_request(
            "PATCH",
            f"/api/v1/members/{revoked_member['id']}",
            token=admin,
            tenant=TENANT_A,
            version=revoked_member["version"],
            body={"active": True, "roles": revoked_member["roles"]},
            expected_status=200,
        )

    write_wp06_log("at36-revoked-reviewer-denial.log", logs)
