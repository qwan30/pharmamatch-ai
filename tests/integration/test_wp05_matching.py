from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.wp03_helpers import (
    AI_ORIGIN,
    TENANT_A,
    TENANT_B,
    WP05_RLS_TABLES,
    api_request,
    compose,
    load_env,
    oidc_token,
    psql_json,
    resolve_service_name,
    upload_and_finalize,
    wait_for_document_matches,
    wait_for_document_status,
    wait_for_job_state,
    workload_jwt,
    write_wp05_log,
)


def _create_sku(
    token: str,
    tenant: str,
    *,
    sku_code: str,
    brand: str,
    components: list[dict[str, str]],
    manufacturer_code: str = "SYN-MFR-01",
    dosage_form: str = "TABLET",
    route: str = "ORAL",
    release_type: str = "IMMEDIATE",
    base_units_per_pack: int = 100,
    blisters: int = 10,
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
            "manufacturerCode": manufacturer_code,
            "dosageForm": dosage_form,
            "route": route,
            "releaseType": release_type,
            "provenance": "synthetic-wp05",
            "status": "ACTIVE",
            "components": components,
            "pack": {
                "orderUnit": "BOX",
                "baseUnit": "TABLET",
                "baseUnitsPerOrderPack": base_units_per_pack,
                "levels": [
                    {"unit": "BOX", "count": blisters, "child": "BLISTER"},
                    {
                        "unit": "BLISTER",
                        "count": max(1, base_units_per_pack // blisters),
                        "child": "TABLET",
                    },
                ],
            },
            "identifiers": [
                {"kind": "GTIN", "value": identifier_value, "verified": True}
            ],
        },
        expected_status=201,
    )
    return res["data"]


def _create_verified_supplier_mapping(
    token: str,
    verifier_token: str,
    tenant: str,
    *,
    tag: str,
    sku_id: str,
    sku_revision_id: str,
    supplier_sku_code: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    _, _, sup_res = api_request(
        "POST",
        "/api/v1/suppliers",
        token=token,
        tenant=tenant,
        body={
            "code": f"SUP-{tag}",
            "name": f"Synthetic Supplier {tag}",
            "status": "ACTIVE",
            "leadDays": 2,
        },
        expected_status=201,
    )
    supplier = sup_res["data"]
    _, _, map_res = api_request(
        "POST",
        f"/api/v1/suppliers/{supplier['id']}/mappings",
        token=token,
        tenant=tenant,
        body={
            "supplierSkuCode": supplier_sku_code,
            "skuId": sku_id,
            "skuRevisionId": sku_revision_id,
            "source": "synthetic-wp05",
        },
        expected_status=201,
    )
    mapping = map_res["data"]
    _, _, ver_res = api_request(
        "POST",
        f"/api/v1/suppliers/{supplier['id']}/mappings/{mapping['id']}/verify",
        token=verifier_token,
        tenant=tenant,
        version=mapping["version"],
        body={"reason": "Verified synthetic WP05 mapping"},
        expected_status=200,
    )
    return supplier, ver_res["data"]


def _rebuild_and_wait_active(token: str, tenant: str, reason: str) -> dict[str, Any]:
    _, _, reb = api_request(
        "POST",
        "/api/v1/catalog/index/rebuild",
        token=token,
        tenant=tenant,
        body={"reason": reason},
        expected_status=202,
    )
    job_id = reb["data"]["id"]
    generation = reb["data"]["entityId"]
    wait_for_job_state(token, tenant, job_id, ("SUCCEEDED",), timeout_s=90.0)
    deadline = time.monotonic() + 30.0
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        _, _, st = api_request(
            "GET",
            "/api/v1/catalog/index/status",
            token=token,
            tenant=tenant,
            expected_status=200,
        )
        last = st["data"]
        if last.get("status") == "ACTIVE" and last.get("activeGenerationId") == generation:
            return last
        time.sleep(0.5)
    raise TimeoutError(f"Catalog index did not become ACTIVE for {tenant}: {last!r}")


def _csv_quote(rows: list[tuple[str, str, str, str]]) -> bytes:
    lines = ["supplier_sku_code,description,qty_packs,unit_price_vnd"]
    for code, desc, qty, price in rows:
        lines.append(f'{code},"{desc}",{qty},{price}')
    return ("\n".join(lines) + "\n").encode()


def test_at34_and_at01_catalog_index_rebuild_mismatch_preservation_and_qdrant_isolation() -> None:
    """AT-34 & AT-01: Catalog index rebuild, interrupted/count-mismatch preservation, Qdrant tenant isolation & 41 FORCE RLS."""
    env = load_env()
    admin_a = oidc_token("admin", env)
    buyer_a = oidc_token("buyer", env)
    south_b = oidc_token("south", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-34 & AT-01 INDEX REBUILD & QDRANT ISOLATION (run={tag}) ==="]

    # RBAC: Buyer cannot trigger catalog index rebuild
    api_request(
        "POST",
        "/api/v1/catalog/index/rebuild",
        token=buyer_a,
        tenant=TENANT_A,
        body={"reason": "unauthorized buyer"},
        expected_status=403,
    )

    # Seed distinct synthetic SKU in Tenant B only (unique secret brand never in Tenant A)
    secret_b_brand = f"SAIGONONLYPHARMA-{tag}"
    sku_b = _create_sku(
        south_b,
        TENANT_B,
        sku_code=f"SYN-B-{tag}",
        brand=secret_b_brand,
        components=[
            {
                "ingredientCode": "ING-A",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        identifier_value=f"GTIN-B-{tag}",
    )

    status_a = _rebuild_and_wait_active(admin_a, TENANT_A, f"WP05 rebuild A {tag}")
    status_b = _rebuild_and_wait_active(south_b, TENANT_B, f"WP05 rebuild B {tag}")
    prev_gen_id = status_a["activeGenerationId"]
    prev_gen_num = status_a["activeGeneration"]
    assert status_a["indexedSkuCount"] >= 1 and status_b["indexedSkuCount"] >= 1
    logs.append(
        f"rebuilt ACTIVE A(gen={prev_gen_num}, count={status_a['indexedSkuCount']}) "
        f"B(gen={status_b['activeGeneration']}, count={status_b['indexedSkuCount']})"
    )

    page_url = f"/internal/v1/catalog/index-snapshot?tenantId={TENANT_A}&limit=1"
    idx_token = workload_jwt(env, "catalog.index")
    _, _, first = api_request("GET", page_url, token=idx_token, expected_status=200)
    cursor = first["data"]["items"][0]["skuId"]
    _, _, second = api_request("GET", f"{page_url}&cursor={cursor}", token=idx_token, expected_status=200)
    assert len(first["data"]["items"]) == len(second["data"]["items"]) == 1
    assert second["data"]["items"][0]["skuId"] > cursor
    assert second["data"]["checksum"] == first["data"]["checksum"]
    logs.append("AT-34 exclusive cursor and full-catalog digest across pages PASS")

    # AT-34: Simulate interrupted rebuild & count-mismatch promotion -> preserves previous active generation
    _, _, rep_int = api_request(
        "POST",
        "/ai/v1/index/rebuild",
        base=AI_ORIGIN,
        token=workload_jwt(env, "catalog.index", aud="pm-ai"),
        body={
            "tenantId": TENANT_A,
            "jobId": str(uuid.uuid4()),
            "generationId": str(uuid.uuid4()),
            "workerId": "verify-index-probe",
            "fenceToken": 1,
            "simulateInterrupt": True,
        },
        expected_status=200,
    )
    data_int = rep_int["data"]
    assert data_int["preservedPrevious"] is True, data_int
    assert data_int["status"] != "ACTIVE", data_int
    logs.append(f"AT-34 simulateInterrupt PASS: status={data_int['status']} preservedPrevious=True")

    match_svc = resolve_service_name("worker-match", "worker_match", "match-worker")
    compose("stop", match_svc)
    try:
        _, _, mm_reb = api_request(
            "POST",
            "/api/v1/catalog/index/rebuild",
            token=admin_a,
            tenant=TENANT_A,
            body={"reason": f"AT-34 count mismatch probe {tag}"},
            expected_status=202,
        )
        mm_job_id = mm_reb["data"]["id"]
        _, _, mm_claim = api_request(
            "POST",
            f"/internal/v1/jobs/{mm_job_id}/claim",
            token=workload_jwt(env, "jobs.worker"),
            body={"workerId": "verify-index-probe", "queue": "index", "leaseSeconds": 60},
            expected_status=200,
        )
        assert mm_claim["data"]["claimed"] is True, mm_claim["data"]
        mm_fence = mm_claim["data"]["fenceToken"]
        mm_gen_id = mm_claim["data"].get("entityId") or (mm_claim["data"].get("payload") or {}).get(
            "generationId"
        )
        assert mm_gen_id, mm_claim["data"]

        _, _, rep_mm = api_request(
            "POST",
            "/ai/v1/index/rebuild",
            base=AI_ORIGIN,
            token=workload_jwt(env, "catalog.index", aud="pm-ai"),
            body={
                "tenantId": TENANT_A,
                "jobId": mm_job_id,
                "generationId": mm_gen_id,
                "workerId": "verify-index-probe",
                "fenceToken": mm_fence,
                "simulateCountMismatch": True,
            },
            expected_status=200,
        )
        data_mm = rep_mm["data"]
        assert data_mm["preservedPrevious"] is True, data_mm
        assert data_mm["status"] != "ACTIVE", data_mm
        logs.append(
            f"AT-34 simulateCountMismatch PASS: gen={mm_gen_id} status={data_mm['status']} preservedPrevious=True"
        )

        api_request(
            "POST",
            f"/internal/v1/jobs/{mm_job_id}/fail",
            token=workload_jwt(env, "jobs.worker"),
            body={
                "workerId": "verify-index-probe",
                "fenceToken": mm_fence,
                "errorCode": "INDEX_COUNT_MISMATCH",
                "errorMessage": "Simulated count mismatch verification probe",
                "retryable": False,
            },
            expected_status=(200, 409),
        )

        _, _, rebuild = api_request(
            "POST", "/api/v1/catalog/index/rebuild", token=admin_a, tenant=TENANT_A,
            body={"reason": f"AT-34 same-count stale checksum {tag}"}, expected_status=202,
        )
        job_id = rebuild["data"]["id"]
        _, _, claim = api_request(
            "POST", f"/internal/v1/jobs/{job_id}/claim", token=workload_jwt(env, "jobs.worker"),
            body={"workerId": "verify-index-probe", "queue": "index", "leaseSeconds": 60}, expected_status=200,
        )
        assert claim["data"]["claimed"] is True
        generation = claim["data"]["entityId"]
        fence = claim["data"]["fenceToken"]
        count = first["data"]["activeSkuCount"]
        _, _, rejected = api_request(
            "POST", f"/internal/v1/catalog/index/generations/{generation}/promote",
            token=workload_jwt(env, "catalog.index"),
            body={
                "tenantId": TENANT_A, "jobId": job_id, "workerId": "verify-index-probe",
                "fenceToken": fence,
                "collectionName": f"pm_catalog_v2_gen_{uuid.UUID(generation).hex}_{fence}",
                "expectedActiveCount": count, "indexedCount": count, "checksum": "0" * 64,
            },
            expected_status=200,
        )
        assert rejected["data"]["status"] == "FAILED" and rejected["data"]["preservedPrevious"]
        failed = wait_for_job_state(admin_a, TENANT_A, job_id, ("DEAD_LETTER",), timeout_s=5)
        assert failed["job"]["lastErrorCode"] == "INDEX_CHECKSUM_MISMATCH"
        logs.append("AT-34 matching counts with stale checksum rejected and prior index preserved PASS")
    finally:
        compose("up", "-d", match_svc, check=False)

    _, _, after_status_a = api_request(
        "GET", "/api/v1/catalog/index/status", token=admin_a, tenant=TENANT_A, expected_status=200
    )
    assert after_status_a["data"]["activeGenerationId"] == prev_gen_id
    assert after_status_a["data"]["activeGeneration"] == prev_gen_num
    logs.append(f"AT-34 active generation preserved unchanged: {prev_gen_id}")

    # AT-01: Upload Tenant A document referencing Tenant B's unique SKU brand -> 0 cross-tenant candidates
    csv_probe = _csv_quote([(f"NO-MAP-{tag}", f"{secret_b_brand} 500mg H100", "10", "85000")])
    _, _, fin_a = upload_and_finalize(
        admin_a,
        TENANT_A,
        filename=f"iso-vec-{tag}.csv",
        content_type="text/csv",
        content=csv_probe,
    )
    doc_a = fin_a[2]["data"]["document"]["id"]
    matches_a = wait_for_document_matches(admin_a, TENANT_A, doc_a, timeout_s=90.0)
    for row in matches_a["rows"]:
        assert row["selectedSkuId"] != sku_b["id"], f"CROSS-TENANT MATCH LEAK: {row}"
        for cand in row["candidates"]:
            assert cand["skuId"] != sku_b["id"] and cand["skuCode"] != sku_b["skuCode"], (
                f"CROSS-TENANT QDRANT CANDIDATE LEAK: {cand}"
            )

    # Cross-tenant /matches 404 indistinguishable from unknown UUID
    _, _, err_b = api_request(
        "GET", f"/api/v1/documents/{doc_a}/matches", token=south_b, tenant=TENANT_B, expected_status=404
    )
    _, _, err_u = api_request(
        "GET", f"/api/v1/documents/{uuid.uuid4()}/matches", token=south_b, tenant=TENANT_B, expected_status=404
    )
    assert {k: v for k, v in err_b.items() if k != "request_id"} == {
        k: v for k, v in err_u.items() if k != "request_id"
    }
    logs.append(f"AT-01 Qdrant vector & /matches isolation PASS (0 Tenant B hits for {secret_b_brand})")

    # Verify PostgreSQL >= 41 FORCE RLS tables (all 4 WP05 tables forced, 0 BYPASSRLS)
    rls_info = psql_json(
        """
        SELECT json_build_object(
          'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
          'wp05_tables', (SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
                          FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN ('catalog_index_generations','match_runs','match_candidates','match_decisions')),
          'bypass_roles', (SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
                           FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login'))
        );
        """
    )
    assert rls_info["restricted_tables"] >= 41, rls_info
    found = {r["table"] for r in (rls_info["wp05_tables"] or []) if r["rls"] and r["force"]}
    assert found == set(WP05_RLS_TABLES), rls_info
    assert all(not r["bypassrls"] for r in (rls_info["bypass_roles"] or [])), rls_info
    logs.append(f"WP05 FORCE RLS PASS: restricted_tables={rls_info['restricted_tables']} wp05=4/4 bypass=0")

    write_wp05_log("at34-at01-index-and-vector-isolation.log", logs)


def test_at07_exact_verified_identifier_fast_path() -> None:
    """AT-07 & INV-12: Exact verified supplier identifier fast-path auto-matches without semantic retrieval."""
    env = load_env()
    admin = oidc_token("admin", env)
    manager = oidc_token("manager", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-07 EXACT VERIFIED IDENTIFIER FAST-PATH (run={tag}) ==="]
    barcode = str(uuid.uuid4().int % 10**13 + 10**13)
    other_barcode = str(int(barcode) + 1)
    brand = f"Pana Fast Extra {tag}"

    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"FAST-{tag}",
        brand=brand,
        components=[
            {
                "ingredientCode": "ING-A",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            },
            {
                "ingredientCode": "ING-B",
                "amount": "65",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            },
        ],
        base_units_per_pack=100,
        blisters=10,
        identifier_value=barcode,
    )
    _create_sku(
        admin,
        TENANT_A,
        sku_code=f"OTHER-FAST-{tag}",
        brand=f"Other verified {tag}",
        components=[{
            "ingredientCode": "ING-A", "amount": "500", "unit": "mg",
            "denominatorAmount": "1", "denominatorUnit": "tablet",
        }],
        identifier_value=other_barcode,
    )
    sup_code = f"SUP-FAST-{tag}"
    supplier, _ = _create_verified_supplier_mapping(
        manager,
        admin,
        TENANT_A,
        tag=tag,
        sku_id=sku["id"],
        sku_revision_id=sku["revisionId"],
        supplier_sku_code=sup_code,
    )

    csv_bytes = _csv_quote([
        (sup_code, brand, "20", "95000"),
        (f"UNMAPPED-{tag}", f"{brand} 500mg/tablet + 65mg/tablet {barcode}", "20", "95000"),
        (sup_code, f"{brand} 500mg/tablet + 65mg/tablet {other_barcode}", "20", "95000"),
    ])
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at07-fast-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
        supplier_id=supplier["id"],
    )
    doc_id = fin[2]["data"]["document"]["id"]
    matches = wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    assert len(matches["rows"]) == 3, matches
    mapped, gtin, conflicting = sorted(matches["rows"], key=lambda row: row["sourceRowKey"])
    for row in (mapped, gtin):
        assert row["decision"] == "AUTO_MATCHED", row
        assert row["selectedSkuId"] == sku["id"], row
        assert row["selectedSkuRevisionId"] == sku["revisionId"], row
        assert row["usedExactFastPath"] is True, row
        assert row["usedSemanticRetrieval"] is False, row
        assert row["calibratedPBps"] is None, f"INV-12: exact rule path must have calibratedPBps=null: {row}"
    assert conflicting["decision"] == "REJECTED_CONFLICT", conflicting
    assert conflicting["selectedSkuId"] is None, conflicting

    logs.append(
        f"PASS AT-07 doc={doc_id} sku={sku['id']} decision=AUTO_MATCHED "
        f"exactFastPath=True semantic=False calibratedPBps=None"
    )
    write_wp05_log("at07-exact-fast-path.log", logs)


def test_at08_hard_negatives_blocked_and_at09_ambiguous_unknown_needs_review() -> None:
    """AT-08 & AT-09 & INV-01: Hard negatives (500 vs 650 mg, form, release, pack) and unknown rows never auto-match."""
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-08 HARD NEGATIVES & AT-09 AMBIGUOUS/UNKNOWN (run={tag}) ==="]

    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"PARA650-{tag}",
        brand=f"Para HardNeg {tag}",
        components=[
            {
                "ingredientCode": "ING-A",
                "amount": "650",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        dosage_form="TABLET",
        route="ORAL",
        release_type="IMMEDIATE",
        base_units_per_pack=100,
        blisters=10,
        identifier_value=f"GTIN-HN-{tag}",
    )
    _rebuild_and_wait_active(admin, TENANT_A, f"AT-08 index {tag}")

    csv_bytes = _csv_quote(
        [
            (f"HN-STR-{tag}", f"Para HardNeg {tag} 500mg tablet oral immediate BOX 100 SYN-MFR-01", "50", "65000"),
            (f"HN-FRM-{tag}", f"Para HardNeg {tag} 650mg capsule oral immediate BOX 100 SYN-MFR-01", "20", "65000"),
            (f"HN-REL-{tag}", f"Para HardNeg {tag} 650mg tablet oral extended XR BOX 100 SYN-MFR-01", "20", "65000"),
            (f"HN-PCK-{tag}", f"Para HardNeg {tag} 650mg tablet oral immediate BOX 10 SYN-MFR-01", "20", "15000"),
            (f"AMB-UNK-{tag}", "VIT EXAMPLE C 500", "15", "45000"),
        ]
    )
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at08-at09-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
    )
    doc_id = fin[2]["data"]["document"]["id"]
    matches = wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    assert matches["summary"]["autoMatchedCount"] == 0, (
        f"INV-01 VIOLATION: hard negative or ambiguous row was AUTO_MATCHED! {matches}"
    )
    assert len(matches["rows"]) == 5, matches
    for row in matches["rows"]:
        assert row["decision"] != "AUTO_MATCHED", row
        assert row["selectedSkuId"] is None, row
        logs.append(f"row={row['sourceRowKey']} decision={row['decision']} reasons={row['reasonCodes']}")

    detail = wait_for_document_status(admin, TENANT_A, doc_id, ("NEEDS_REVIEW", "READY"), timeout_s=20.0)
    assert detail["document"]["status"] == "NEEDS_REVIEW", detail["document"]
    logs.append(f"PASS AT-08/AT-09 sku={sku['id']} doc={doc_id} autoMatched=0 status=NEEDS_REVIEW")
    write_wp05_log("at08-at09-hard-negatives-and-review.log", logs)


def test_at10_typo_accent_loss_and_calibrated_auto_disabled_policy() -> None:
    """AT-10 & INV-12: Typo/accent-loss retrieves candidate; CALIBRATED_AUTO_ENABLED=false forces NEEDS_REVIEW."""
    env = load_env()
    admin = oidc_token("admin", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-10 TYPO/ACCENT LOSS & CALIBRATED_AUTO_ENABLED=false (run={tag}) ==="]

    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"TYPO-{tag}",
        brand=f"Panadol Diacritic {tag}",
        components=[
            {
                "ingredientCode": "ING-A",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        base_units_per_pack=100,
        blisters=10,
        identifier_value=f"GTIN-TYPO-{tag}",
    )
    _rebuild_and_wait_active(admin, TENANT_A, f"AT-10 index {tag}")

    # Typo + Vietnamese accent loss without verified supplier code
    csv_bytes = _csv_quote(
        [("", f"Panadl Diacritc {tag} 500mg vien nen uong hop 100 SYN-MFR-01", "10", "95000")]
    )
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at10-typo-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
    )
    doc_id = fin[2]["data"]["document"]["id"]
    matches = wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    assert matches["calibratedAutoEnabled"] is False, matches
    assert len(matches["rows"]) == 1, matches
    row = matches["rows"][0]
    assert row["decision"] in ("NEEDS_REVIEW", "UNMATCHED"), row
    assert row["decision"] != "AUTO_MATCHED", f"CALIBRATED_AUTO_ENABLED=false must block semantic auto-match: {row}"
    cand_ids = [c["skuId"] for c in row["candidates"]]
    assert sku["id"] in cand_ids, f"Expected typo SKU {sku['id']} in retrieved candidates: {row['candidates']}"

    logs.append(
        f"PASS AT-10 doc={doc_id} retrieved_sku={sku['id']} in_candidates=True "
        f"calibratedAutoEnabled=False decision={row['decision']}"
    )
    write_wp05_log("at10-typo-and-policy-gate.log", logs)


def test_at11_archived_sku_qdrant_outage_and_core_policy_guard() -> None:
    """AT-11: Archived SKU rejected by G09/G10, Qdrant outage safe degradation, rematch, and Go 422 MATCH_POLICY_MISMATCH."""
    env = load_env()
    admin = oidc_token("admin", env)
    manager = oidc_token("manager", env)
    tag = uuid.uuid4().hex[:8].upper()
    logs: list[str] = [f"=== AT-11 ARCHIVED SKU, QDRANT OUTAGE & POLICY GUARD (run={tag}) ==="]

    sku = _create_sku(
        admin,
        TENANT_A,
        sku_code=f"ARCH-{tag}",
        brand=f"Archived Drug {tag}",
        components=[
            {
                "ingredientCode": "ING-A",
                "amount": "500",
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
        ],
        base_units_per_pack=100,
        blisters=10,
        identifier_value=f"GTIN-ARCH-{tag}",
    )
    sup_code = f"SUP-ARCH-{tag}"
    supplier, _ = _create_verified_supplier_mapping(
        manager,
        admin,
        TENANT_A,
        tag=tag,
        sku_id=sku["id"],
        sku_revision_id=sku["revisionId"],
        supplier_sku_code=sup_code,
    )
    _rebuild_and_wait_active(admin, TENANT_A, f"AT-11 pre-archive {tag}")

    # Archive the SKU after indexing (stale index scenario)
    api_request(
        "POST",
        f"/api/v1/catalog/skus/{sku['id']}/archive",
        token=admin,
        tenant=TENANT_A,
        version=sku["version"],
        body={},
        expected_status=200,
    )

    csv_bytes = _csv_quote(
        [(sup_code, f"Archived Drug {tag} 500mg tablet oral immediate BOX 100 SYN-MFR-01", "10", "55000")]
    )
    _, _, fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"at11-arch-{tag}.csv",
        content_type="text/csv",
        content=csv_bytes,
        supplier_id=supplier["id"],
    )
    doc_id = fin[2]["data"]["document"]["id"]
    matches = wait_for_document_matches(admin, TENANT_A, doc_id, timeout_s=90.0)
    assert matches["summary"]["autoMatchedCount"] == 0, f"Archived SKU was AUTO_MATCHED! {matches}"
    assert matches["rows"][0]["decision"] != "AUTO_MATCHED", matches["rows"][0]
    logs.append(f"AT-11 archived SKU blocked PASS: decision={matches['rows'][0]['decision']}")

    # Rematch + Qdrant outage safe degradation + Go Core 422 MATCH_POLICY_MISMATCH guard
    match_svc = resolve_service_name("worker-match", "worker_match", "match-worker")
    compose("stop", match_svc)
    try:
        _, _, doc_detail = api_request(
            "GET", f"/api/v1/documents/{doc_id}", token=admin, tenant=TENANT_A, expected_status=200
        )
        doc_ver = doc_detail["data"]["document"]["version"]
        _, _, rem_res = api_request(
            "POST",
            f"/api/v1/documents/{doc_id}/rematch",
            token=admin,
            tenant=TENANT_A,
            version=doc_ver,
            body={"reason": "AT-11 Qdrant outage & policy guard probe"},
            expected_status=202,
        )
        rematch_job_id = rem_res["data"]["id"]

        _, _, claimed = api_request(
            "POST",
            f"/internal/v1/jobs/{rematch_job_id}/claim",
            token=workload_jwt(env, "jobs.worker"),
            body={"workerId": "verify-match-probe", "queue": "match", "leaseSeconds": 60},
            expected_status=200,
        )
        assert claimed["data"]["claimed"] is True, claimed["data"]
        fence_token = claimed["data"]["fenceToken"]
        run_id = claimed["data"]["runId"]
        input_hash = claimed["data"]["inputHash"]

        # 1. Qdrant outage via /ai/v1/match simulateQdrantOutage=True -> retrievalDegraded=True, 0 unsafe auto-match
        _, _, q_out = api_request(
            "POST",
            "/ai/v1/match",
            base=AI_ORIGIN,
            token=workload_jwt(env, "documents.match", aud="pm-ai"),
            body={
                "documentId": doc_id,
                "jobId": rematch_job_id,
                "runId": run_id,
                "tenantId": TENANT_A,
                "workerId": "verify-match-probe",
                "fenceToken": fence_token,
                "policyVersion": "policy-v1",
                "calibratedAutoEnabled": False,
                "simulateQdrantOutage": True,
            },
            expected_status=200,
        )
        assert q_out["data"]["retrievalDegraded"] is True, q_out["data"]
        assert q_out["data"]["summary"]["autoMatchedCount"] == 0, q_out["data"]
        logs.append("AT-11 simulateQdrantOutage PASS: retrievalDegraded=True autoMatched=0")

        # 2. Go Core independent gate & policyVersion verification rejects spoofed AUTO_MATCHED with 422 MATCH_POLICY_MISMATCH
        row_info = matches["rows"][0]
        _, _, mismatch_err = api_request(
            "POST",
            f"/internal/v1/documents/{doc_id}/match-result",
            token=workload_jwt(env, "documents.match"),
            body={
                "jobId": rematch_job_id,
                "runId": run_id,
                "workerId": "verify-match-probe",
                "fenceToken": fence_token,
                "inputHash": input_hash,
                "policyVersion": "spoofed-policy-v999",
                "indexGeneration": "gen-1",
                "modelVersion": "stub-match-v1",
                "retrievalDegraded": False,
                "rows": [
                    {
                        "rowId": row_info["rowId"],
                        "rowRevisionId": row_info["rowRevisionId"],
                        "sourceRowKey": row_info["sourceRowKey"],
                        "decision": "AUTO_MATCHED",
                        "decisionReason": "spoofed",
                        "selectedSkuId": sku["id"],
                        "selectedSkuRevisionId": sku["revisionId"],
                        "calibratedPBps": None,
                        "usedExactFastPath": True,
                        "usedSemanticRetrieval": False,
                        "reasonCodes": [],
                        "candidates": [],
                    }
                ],
            },
            expected_status=422,
        )
        assert mismatch_err["code"] == "MATCH_POLICY_MISMATCH", mismatch_err
        logs.append(f"Go Core independent gate guard PASS: 422 {mismatch_err['code']}")

        api_request(
            "POST",
            f"/internal/v1/jobs/{rematch_job_id}/fail",
            token=workload_jwt(env, "jobs.worker"),
            body={
                "workerId": "verify-match-probe",
                "fenceToken": fence_token,
                "errorCode": "MATCH_POLICY_MISMATCH",
                "errorMessage": "Policy guard probe cleanup",
                "retryable": False,
            },
            expected_status=(200, 409),
        )
    finally:
        compose("up", "-d", match_svc, check=False)

    write_wp05_log("at11-stale-sku-qdrant-degradation.log", logs)
