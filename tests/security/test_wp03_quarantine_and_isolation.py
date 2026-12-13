from __future__ import annotations

import hashlib
import sys
import threading
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.wp03_helpers import (
    AI_ORIGIN,
    CLEAN_POST_SCAN_STATUSES,
    CORE_ORIGIN,
    TENANT_A,
    TENANT_B,
    USERS,
    WP03_RLS_TABLES,
    api_request,
    capability_get,
    capability_put,
    load_env,
    make_clean_csv,
    make_clean_pdf,
    make_clean_png,
    make_clean_xlsx,
    make_eicar_payload,
    make_encrypted_pdf,
    make_external_link_xlsx,
    make_html_polyglot_bytes,
    make_js_pdf,
    make_macro_xlsx,
    make_malformed_pdf,
    make_member_bomb_xlsx,
    make_pixel_bomb_png,
    make_spoofed_pe_bytes,
    make_traceparent,
    make_xml_bomb_xlsx,
    make_zip_bomb_xlsx,
    oidc_token,
    psql_json,
    upload_and_finalize,
    wait_for_document_status,
    workload_jwt,
    write_wp03_log,
)


def _assert_zero_downstream_jobs(doc_id: str) -> None:
    rows = psql_json(
        f"SELECT COALESCE(json_agg(row_to_json(j)), '[]'::json) FROM ("
        f"SELECT id, stage, state, attempt_count FROM jobs WHERE entity_id = '{doc_id}'"
        f") j;"
    )
    assert isinstance(rows, list) and len(rows) >= 1, f"Expected scan job for {doc_id}: {rows!r}"
    non_scan = [r for r in rows if r["stage"] != "DOCUMENT_SCAN"]
    assert not non_scan, f"Rejected document {doc_id} spawned downstream jobs: {non_scan!r}"
    for r in rows:
        assert r["attempt_count"] <= 1, f"Permanent rejection retried blindly: {r!r}"


def test_at06_clean_uploads_and_adversarial_quarantine_rejection() -> None:
    """AT-06 & INV-11: Clean files pass quarantine; malicious/invalid files are rejected with 0 parser/model jobs."""
    env = load_env()
    admin = oidc_token("admin", env)
    run_tag = uuid.uuid4().hex[:8]
    logs: list[str] = [f"=== AT-06 QUARANTINE & ISOLATED SCANNER MATRIX (run={run_tag}) ==="]

    # 1. Synchronous upload-url guardrails (unsupported MIME, oversize > 25 MiB, zero bytes)
    for label, payload in [
        (
            "unsupported-exe-mime",
            {
                "filename": "dropper.exe",
                "contentType": "application/x-msdownload",
                "sizeBytes": 128,
                "declaredType": "SUPPLIER_QUOTE",
            },
        ),
        (
            "unsupported-xlsm-mime",
            {
                "filename": "macros.xlsm",
                "contentType": "application/vnd.ms-excel.sheet.macroEnabled.12",
                "sizeBytes": 1024,
                "declaredType": "SUPPLIER_QUOTE",
            },
        ),
        (
            "unsupported-zip-mime",
            {
                "filename": "archive.zip",
                "contentType": "application/zip",
                "sizeBytes": 1024,
                "declaredType": "SUPPLIER_QUOTE",
            },
        ),
        (
            "oversize-25mib-plus-1",
            {
                "filename": "huge.pdf",
                "contentType": "application/pdf",
                "sizeBytes": 26214401,
                "declaredType": "SUPPLIER_QUOTE",
            },
        ),
        (
            "zero-byte-file",
            {
                "filename": "empty.pdf",
                "contentType": "application/pdf",
                "sizeBytes": 0,
                "declaredType": "SUPPLIER_QUOTE",
            },
        ),
    ]:
        st, _, err = api_request(
            "POST",
            "/api/v1/documents/upload-url",
            token=admin,
            tenant=TENANT_A,
            body=payload,
            expected_status=(400, 413, 422),
        )
        logs.append(f"sync-reject {label}: HTTP {st} code={err.get('code') if isinstance(err, dict) else err}")

    # 2. Capability PUT tamper & oversize enforcement
    _, _, probe_init = api_request(
        "POST",
        "/api/v1/documents/upload-url",
        token=admin,
        tenant=TENANT_A,
        body={
            "filename": f"cap-probe-{run_tag}.csv",
            "contentType": "text/csv",
            "sizeBytes": 16,
            "declaredType": "SUPPLIER_QUOTE",
        },
        expected_status=201,
    )
    cap_upload = probe_init["data"]["upload"]
    bad_tok_upload = dict(cap_upload, path=cap_upload["path"] + "tampered")
    st_bad, _, _ = capability_put(bad_tok_upload, b"0123456789abcdef", expected_status=(401, 403, 404))
    st_big, _, _ = capability_put(cap_upload, b"X" * 64, expected_status=(400, 413, 422))
    logs.append(f"capability-put tamper={st_bad}, oversize-vs-declared={st_big}")

    # 3. Clean synthetic uploads pass quarantine -> QUEUED + byte-exact authorized preview download
    clean_cases = [
        (
            "clean-xlsx",
            f"quote-{run_tag}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            make_clean_xlsx(run_tag),
        ),
        ("clean-pdf", f"invoice-{run_tag}.pdf", "application/pdf", make_clean_pdf(run_tag)),
        ("clean-png", f"photo-{run_tag}.png", "image/png", make_clean_png(run_tag)),
        ("clean-csv", f"list-{run_tag}.csv", "text/csv", make_clean_csv(run_tag)),
    ]
    clean_doc_ids: dict[str, str] = {}
    for label, fname, ctype, raw in clean_cases:
        expected_sha = hashlib.sha256(raw).hexdigest()
        _, _, fin_res = upload_and_finalize(
            admin, TENANT_A, filename=fname, content_type=ctype, content=raw
        )
        doc_id = fin_res[2]["data"]["document"]["id"]
        detail = wait_for_document_status(
            admin, TENANT_A, doc_id, (*CLEAN_POST_SCAN_STATUSES, "REJECTED", "FAILED"), timeout_s=60.0
        )
        assert detail["document"]["status"] in CLEAN_POST_SCAN_STATUSES, f"{label} failed scan: {detail}"
        assert detail["document"]["sha256"] == expected_sha
        assert detail["scanResults"], f"Missing scanResults for {label}"
        latest = detail["scanResults"][-1]
        assert latest["verdict"] == "CLEAN", latest
        assert latest["serverSha256"] == expected_sha

        # Preview URL -> authorized download matches bytes & carries no-store
        _, _, preview_res = api_request(
            "GET",
            f"/api/v1/documents/{doc_id}/preview-url",
            token=admin,
            tenant=TENANT_A,
            expected_status=200,
        )
        dl_st, dl_hdrs, dl_bytes = capability_get(preview_res["data"], expected_status=200)
        assert dl_st == 200 and dl_bytes == raw
        assert "no-store" in dl_hdrs.get("cache-control", ""), dl_hdrs
        clean_doc_ids[label] = doc_id
        logs.append(
            f"CLEAN PASS {label}: doc={doc_id} detectedMime={latest['detectedMime']} sha={expected_sha[:12]} preview=exact"
        )

    # 4. Duplicate SHA-256 detection (same clean XLSX bytes in Tenant A)
    dup_bytes = make_clean_xlsx(run_tag)
    dup_init, _, dup_fin = upload_and_finalize(
        admin,
        TENANT_A,
        filename=f"quote-dup-{run_tag}.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        content=dup_bytes,
        allow_duplicate=False,
        expected_finalize_status=(202, 409),
    )
    if dup_fin[0] == 409:
        assert "DUPLICATE" in str(dup_fin[2].get("code", "")).upper(), dup_fin[2]
        _, _, dup_allowed = api_request(
            "POST",
            f"/api/v1/documents/{dup_init['document']['id']}/finalize",
            token=admin,
            tenant=TENANT_A,
            version=dup_init["document"]["version"],
            body={"sha256": hashlib.sha256(dup_bytes).hexdigest(), "allowDuplicate": True},
            expected_status=202,
        )
        assert dup_allowed["data"]["duplicateOfId"] == clean_doc_ids["clean-xlsx"], dup_allowed
        logs.append(f"DUPLICATE PASS: 409 then allowDuplicate=true -> duplicateOfId={dup_allowed['data']['duplicateOfId']}")
    else:
        assert dup_fin[2]["data"]["duplicateOfId"] == clean_doc_ids["clean-xlsx"], dup_fin[2]
        logs.append(f"DUPLICATE PASS: 202 surfaced duplicateOfId={dup_fin[2]['data']['duplicateOfId']}")

    # 5. Adversarial quarantine fixtures (ALL must transition QUARANTINED -> REJECTED with 0 downstream jobs)
    malicious_cases = [
        ("spoofed-pe-as-pdf", f"fake-{run_tag}.pdf", "application/pdf", make_spoofed_pe_bytes(run_tag)),
        ("html-polyglot-as-png", f"poly-{run_tag}.png", "image/png", make_html_polyglot_bytes(run_tag)),
        ("eicar-malware-csv", f"eicar-{run_tag}.csv", "text/csv", make_eicar_payload(run_tag)),
        (
            "xlsx-zip-bomb-155mib",
            f"zipbomb-{run_tag}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            make_zip_bomb_xlsx(155),
        ),
        (
            "xlsx-member-bomb-5050",
            f"memberbomb-{run_tag}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            make_member_bomb_xlsx(5050),
        ),
        (
            "xlsx-vba-macro",
            f"macro-{run_tag}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            make_macro_xlsx(run_tag),
        ),
        (
            "xlsx-external-link",
            f"extlink-{run_tag}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            make_external_link_xlsx(run_tag),
        ),
        (
            "xlsx-xml-entity-bomb",
            f"xmlbomb-{run_tag}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            make_xml_bomb_xlsx(run_tag),
        ),
        (
            "pdf-javascript-openaction",
            f"jspdf-{run_tag}.pdf",
            "application/pdf",
            make_js_pdf(run_tag, "/OpenAction << /S /JavaScript /JS (app.alert(1)) >>"),
        ),
        (
            "pdf-launch-embeddedfile",
            f"launchpdf-{run_tag}.pdf",
            "application/pdf",
            make_js_pdf(run_tag, "/Names << /EmbeddedFiles 9 0 R >> /AA << /O << /S /Launch >> >> /EmbeddedFile true"),
        ),
        ("pdf-encrypted", f"enc-{run_tag}.pdf", "application/pdf", make_encrypted_pdf(run_tag)),
        ("pdf-malformed", f"corrupt-{run_tag}.pdf", "application/pdf", make_malformed_pdf(run_tag)),
        ("png-pixel-bomb-36mp", f"pixelbomb-{run_tag}.png", "image/png", make_pixel_bomb_png(6000, 6000)),
    ]

    rejected_ids: list[str] = []
    for label, fname, ctype, raw in malicious_cases:
        _, _, fin_res = upload_and_finalize(
            admin,
            TENANT_A,
            filename=fname,
            content_type=ctype,
            content=raw,
            allow_duplicate=True,
        )
        doc_id = fin_res[2]["data"]["document"]["id"]
        detail = wait_for_document_status(admin, TENANT_A, doc_id, ("REJECTED", "QUEUED", "FAILED"), timeout_s=60.0)
        assert detail["document"]["status"] == "REJECTED", (
            f"SECURITY FAILURE: {label} was NOT rejected! status={detail['document']['status']} detail={detail}"
        )
        assert detail["scanResults"], f"Missing scanResults for rejected {label}"
        latest = detail["scanResults"][-1]
        assert latest["verdict"] == "REJECTED", latest
        assert len(latest["reasonCodes"]) >= 1, f"Expected reasonCodes for {label}: {latest}"
        _assert_zero_downstream_jobs(doc_id)

        # Preview URL for rejected malicious blob MUST be blocked
        api_request(
            "GET",
            f"/api/v1/documents/{doc_id}/preview-url",
            token=admin,
            tenant=TENANT_A,
            expected_status=(403, 404, 409, 422),
        )
        rejected_ids.append(doc_id)
        logs.append(
            f"REJECTED PASS {label}: doc={doc_id} reasons={latest['reasonCodes']} downstream_jobs=0 preview=blocked"
        )

    logs.append(f"PASS: AT-06 all {len(clean_cases)} clean passed, all {len(malicious_cases)} malicious rejected before parse/model")
    write_wp03_log("at06-quarantine-rejections.log", logs)


def test_at01_cross_tenant_documents_jobs_signed_urls_and_sse() -> None:
    """AT-01 & INV-10: Cross-tenant document/job/signed-URL/SSE isolation, RBAC, and PostgreSQL FORCE RLS."""
    env = load_env()
    admin_a = oidc_token("admin", env)
    buyer_a = oidc_token("buyer", env)
    south_b = oidc_token("south", env)
    run_tag = uuid.uuid4().hex[:8]
    logs: list[str] = [f"=== AT-01 CROSS-TENANT DOCUMENTS, JOBS, SIGNED URLS & SSE ISOLATION (run={run_tag}) ==="]

    # Seed one clean document in Tenant A and one in Tenant B
    _, _, fin_a = upload_and_finalize(
        admin_a, TENANT_A, filename=f"iso-a-{run_tag}.pdf", content_type="application/pdf", content=make_clean_pdf("A-" + run_tag)
    )
    _, _, fin_b = upload_and_finalize(
        south_b, TENANT_B, filename=f"iso-b-{run_tag}.pdf", content_type="application/pdf", content=make_clean_pdf("B-" + run_tag)
    )
    doc_a = fin_a[2]["data"]["document"]["id"]
    job_a = fin_a[2]["data"]["job"]["id"]
    doc_b = fin_b[2]["data"]["document"]["id"]
    job_b = fin_b[2]["data"]["job"]["id"]

    wait_for_document_status(admin_a, TENANT_A, doc_a, CLEAN_POST_SCAN_STATUSES, timeout_s=60.0)
    wait_for_document_status(south_b, TENANT_B, doc_b, CLEAN_POST_SCAN_STATUSES, timeout_s=60.0)
    logs.append(f"seeded doc_a={doc_a} job_a={job_a} | doc_b={doc_b} job_b={job_b}")

    # 1. Cross-tenant document & job IDOR must return indistinguishable 404 (Tenant B ID vs unknown UUID)
    unknown_id = str(uuid.uuid4())
    for method, route_tpl, body, ver in [
        ("GET", "/api/v1/documents/{id}", None, None),
        ("GET", "/api/v1/documents/{id}/preview-url", None, None),
        ("POST", "/api/v1/documents/{id}/cancel", {"reason": "probe"}, 1),
        ("POST", "/api/v1/documents/{id}/retry", {"reason": "probe"}, 1),
    ]:
        _, _, err_b = api_request(
            method, route_tpl.format(id=doc_b), token=admin_a, tenant=TENANT_A, body=body, version=ver, expected_status=404
        )
        _, _, err_u = api_request(
            method, route_tpl.format(id=unknown_id), token=admin_a, tenant=TENANT_A, body=body, version=ver, expected_status=404
        )
        norm_b = {k: v for k, v in err_b.items() if k != "request_id"}
        norm_u = {k: v for k, v in err_u.items() if k != "request_id"}
        assert norm_b == norm_u, f"Existence leak on {method} {route_tpl}: {norm_b} != {norm_u}"
        logs.append(f"idor-404 indistinguishable: {method} {route_tpl}")

    for method, route_tpl, body, ver in [
        ("GET", "/api/v1/jobs/{id}", None, None),
        ("POST", "/api/v1/jobs/{id}/retry", {"reason": "probe"}, 1),
        ("POST", "/api/v1/jobs/{id}/cancel", {"reason": "probe"}, 1),
    ]:
        _, _, err_b = api_request(
            method, route_tpl.format(id=job_b), token=admin_a, tenant=TENANT_A, body=body, version=ver, expected_status=404
        )
        _, _, err_u = api_request(
            method, route_tpl.format(id=unknown_id), token=admin_a, tenant=TENANT_A, body=body, version=ver, expected_status=404
        )
        norm_b = {k: v for k, v in err_b.items() if k != "request_id"}
        norm_u = {k: v for k, v in err_u.items() if k != "request_id"}
        assert norm_b == norm_u, f"Job existence leak on {method} {route_tpl}: {norm_b} != {norm_u}"

    # 2. List endpoints strictly tenant-scoped
    _, _, docs_a = api_request("GET", "/api/v1/documents?limit=100", token=admin_a, tenant=TENANT_A, expected_status=200)
    _, _, docs_b = api_request("GET", "/api/v1/documents?limit=100", token=south_b, tenant=TENANT_B, expected_status=200)
    assert all(d["id"] != doc_b for d in docs_a["data"])
    assert all(d["id"] != doc_a for d in docs_b["data"])

    _, _, jobs_a = api_request("GET", "/api/v1/jobs?limit=100", token=admin_a, tenant=TENANT_A, expected_status=200)
    _, _, jobs_b = api_request("GET", "/api/v1/jobs?limit=100", token=south_b, tenant=TENANT_B, expected_status=200)
    assert all(j["id"] != job_b for j in jobs_a["data"])
    assert all(j["id"] != job_a for j in jobs_b["data"])
    logs.append("list isolation PASS for /documents and /jobs")

    # 3. RBAC: Buyer cannot inspect or mutate jobs (403 + INV-10 audit)
    _, _, buyer_jobs_err = api_request(
        "GET", "/api/v1/jobs", token=buyer_a, tenant=TENANT_A, expected_status=403
    )
    _, _, buyer_cancel_err = api_request(
        "POST",
        f"/api/v1/jobs/{job_a}/cancel",
        token=buyer_a,
        tenant=TENANT_A,
        body={"reason": "unauthorized buyer"},
        version=1,
        expected_status=403,
    )
    _, _, audit_page = api_request("GET", "/api/v1/audit-events?limit=100", token=admin_a, tenant=TENANT_A, expected_status=200)
    audit_rows = list(audit_page["data"])
    while audit_page["meta"].get("has_more") and audit_page["meta"].get("next_cursor"):
        _, _, audit_page = api_request(
            "GET",
            "/api/v1/audit-events?limit=100&cursor=" + audit_page["meta"]["next_cursor"],
            token=admin_a,
            tenant=TENANT_A,
            expected_status=200,
        )
        audit_rows.extend(audit_page["data"])
    denied_reqs = {e["requestId"] for e in audit_rows if e["action"] == "denied" and e["actorId"] == USERS["buyer"]}
    assert buyer_cancel_err["request_id"] in denied_reqs and buyer_jobs_err["request_id"] in denied_reqs, (
        "Expected both Buyer job RBAC denials to be recorded in audit_events"
    )
    logs.append("RBAC PASS: Buyer denied on /jobs with INV-10 audit")

    # 4. Signed capability URL tamper + path traversal guard
    _, _, prev_b = api_request("GET", f"/api/v1/documents/{doc_b}/preview-url", token=south_b, tenant=TENANT_B, expected_status=200)
    tok_b = prev_b["data"]["token"]
    tampered_tok = tok_b[:-2] + ("AA" if not tok_b.endswith("AA") else "BB")
    st_tamper, _, _ = capability_get(f"/api/v1/documents/download/{tampered_tok}", expected_status=(401, 403, 404))
    st_trav, _, _ = capability_get("/api/v1/documents/download/..%2F..%2Fetc%2Fpasswd", expected_status=(400, 401, 403, 404))
    logs.append(f"capability-download tamper={st_tamper}, traversal={st_trav}")

    # Path traversal filename at upload-url -> rejected OR object_key safely confined to TENANT_A without '..'
    trav_st, _, trav_res = api_request(
        "POST",
        "/api/v1/documents/upload-url",
        token=admin_a,
        tenant=TENANT_A,
        body={
            "filename": "../../etc/passwd.pdf",
            "contentType": "application/pdf",
            "sizeBytes": 128,
            "declaredType": "SUPPLIER_QUOTE",
        },
        expected_status=(201, 400, 422),
    )
    if trav_st == 201:
        tid_doc = trav_res["data"]["document"]["id"]
        obj_key = psql_json(f"SELECT to_json(object_key) FROM documents WHERE id = '{tid_doc}';")
        assert isinstance(obj_key, str) and ".." not in obj_key and TENANT_A in obj_key, f"Unsafe object_key: {obj_key!r}"
        logs.append(f"path-traversal filename sanitized safely: object_key={obj_key}")
    else:
        logs.append(f"path-traversal filename rejected synchronously: HTTP {trav_st}")

    # 5. Internal endpoint auth separation (user JWT, wrong audience, wrong scope, expired JWT)
    bad_tokens = [
        ("empty", ""),
        ("user-oidc-jwt", admin_a),
        ("wrong-aud", workload_jwt(env, "jobs.worker", aud="pm-core")),
        ("wrong-scope", workload_jwt(env, "health.read", aud="pm-internal")),
        ("expired", workload_jwt(env, "jobs.worker", aud="pm-internal", ttl=-10)),
    ]
    for name, bad_tok in bad_tokens:
        api_request(
            "POST",
            f"/internal/v1/jobs/{job_a}/claim",
            token=bad_tok or None,
            body={"workerId": "probe", "queue": "scan"},
            expected_status=(401, 403),
        )
        api_request(
            "POST",
            "/ai/v1/jobs/dispatch",
            base=AI_ORIGIN,
            token=bad_tok or None,
            body={
                "eventId": str(uuid.uuid4()),
                "jobId": job_a,
                "tenantId": TENANT_A,
                "stage": "DOCUMENT_SCAN",
                "queue": "scan",
                "generation": 1,
                "schemaVersion": 1,
                "traceparent": make_traceparent()[1],
            },
            expected_status=(401, 403),
        )
    logs.append("internal/ai workload JWT separation PASS (5 negative vectors each)")

    # 6. Live cross-tenant SSE isolation (GET /api/v1/events)
    sse_lines: list[str] = []
    sse_ready = threading.Event()
    sse_err: list[str] = []
    sse_headers: dict[str, str] = {}
    target_doc_a: list[str] = []

    def _consume_sse() -> None:
        try:
            with (
                httpx.Client(trust_env=False, timeout=httpx.Timeout(10.0, read=25.0)) as client,
                client.stream(
                    "GET",
                    f"{CORE_ORIGIN}/api/v1/events",
                    headers={
                        "Authorization": f"Bearer {admin_a}",
                        "X-Organization-Id": TENANT_A,
                        "Accept": "text/event-stream",
                        "X-Request-Id": str(uuid.uuid4()),
                        "traceparent": make_traceparent()[1],
                    },
                ) as resp,
            ):
                    sse_headers.update({k.lower(): v for k, v in resp.headers.items()})
                    if resp.status_code != 200:
                        sse_err.append(f"SSE HTTP {resp.status_code}")
                        sse_ready.set()
                        return
                    for line in resp.iter_lines():
                        if line:
                            sse_lines.append(line)
                            if line.startswith(": connected"):
                                sse_ready.set()
                            if target_doc_a and target_doc_a[0] in line:
                                break
        except httpx.HTTPError as exc:
            sse_err.append(f"{type(exc).__name__}: {exc}")
            sse_ready.set()

    t = threading.Thread(target=_consume_sse, daemon=True)
    t.start()
    assert sse_ready.wait(timeout=10.0), "SSE stream did not connect within 10s"
    assert not sse_err, f"SSE connection error: {sse_err}"
    assert "text/event-stream" in sse_headers.get("content-type", ""), sse_headers
    assert "no-store" in sse_headers.get("cache-control", ""), sse_headers
    time.sleep(0.5)

    # Fire Tenant B document event FIRST while Tenant A SSE is listening, then Tenant A document event
    _, _, sse_b_fin = upload_and_finalize(
        south_b, TENANT_B, filename=f"sse-b-{run_tag}.pdf", content_type="application/pdf", content=make_clean_pdf("SSEB-" + run_tag)
    )
    sse_doc_b = sse_b_fin[2]["data"]["document"]["id"]
    sse_job_b = sse_b_fin[2]["data"]["job"]["id"]
    wait_for_document_status(south_b, TENANT_B, sse_doc_b, CLEAN_POST_SCAN_STATUSES, timeout_s=45.0)

    _, _, sse_a_fin = upload_and_finalize(
        admin_a, TENANT_A, filename=f"sse-a-{run_tag}.pdf", content_type="application/pdf", content=make_clean_pdf("SSEA-" + run_tag)
    )
    sse_doc_a = sse_a_fin[2]["data"]["document"]["id"]
    target_doc_a.append(sse_doc_a)
    wait_for_document_status(admin_a, TENANT_A, sse_doc_a, CLEAN_POST_SCAN_STATUSES, timeout_s=45.0)

    t.join(timeout=15.0)

    joined_sse = "\n".join(sse_lines)
    assert sse_doc_b not in joined_sse and sse_job_b not in joined_sse and TENANT_B not in joined_sse, (
        f"CROSS-TENANT SSE LEAK! Tenant B data appeared on Tenant A stream: {joined_sse[:500]}"
    )
    assert sse_doc_a in joined_sse, (
        f"Expected Tenant A document {sse_doc_a} event on Tenant A SSE stream; received {len(sse_lines)} lines: {sse_lines[:10]}"
    )
    logs.append(f"SSE isolation PASS: Tenant A received doc_a={sse_doc_a} event; 0 Tenant B leaks")

    # 7. PostgreSQL FORCE RLS & zero BYPASSRLS check across all 6 WP03 tables
    rls_info = psql_json(
        """
        SELECT json_build_object(
          'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
          'wp03_tables', (SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
                          FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN ('documents','document_pages','file_scan_results','jobs','job_attempts','outbox_events')),
          'bypass_roles', (SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
                           FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login'))
        );
        """
    )
    assert rls_info["restricted_tables"] >= 30, rls_info
    found_tables = {row["table"] for row in (rls_info["wp03_tables"] or []) if row["rls"] and row["force"]}
    assert found_tables == set(WP03_RLS_TABLES), rls_info
    assert all(not r["bypassrls"] for r in (rls_info["bypass_roles"] or [])), rls_info
    logs.append(f"PostgreSQL FORCE RLS PASS: restricted_tables={rls_info['restricted_tables']}, 6/6 WP03 tables forced, 0 BYPASSRLS")

    write_wp03_log("at01-documents-isolation.log", logs)
