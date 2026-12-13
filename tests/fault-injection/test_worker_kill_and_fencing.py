from __future__ import annotations

import hashlib
import json
import subprocess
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
    CLEAN_POST_SCAN_STATUSES,
    TENANT_A,
    api_request,
    compose,
    load_env,
    make_clean_pdf,
    make_clean_png,
    make_clean_xlsx,
    make_traceparent,
    oidc_token,
    psql,
    psql_json,
    redis_broker,
    resolve_service_name,
    upload_and_finalize,
    wait_for_document_status,
    wait_for_job_state,
    workload_jwt,
    write_wp03_log,
)


def _db_job_snapshot(job_id: str, doc_id: str) -> dict[str, Any]:
    sql = f"""
    SELECT json_build_object(
      'job', (SELECT row_to_json(j) FROM (
        SELECT id, state, generation, fence_token, attempt_count, max_attempts,
               lease_owner, lease_until, due_at, last_dispatched_at, version
        FROM jobs WHERE id = '{job_id}'
      ) j),
      'attempts', COALESCE((SELECT json_agg(row_to_json(a) ORDER BY a.attempt_no) FROM (
        SELECT attempt_no, fence_token, worker_id, outcome, error_code
        FROM job_attempts WHERE job_id = '{job_id}'
      ) a), '[]'::json),
      'document', (SELECT row_to_json(d) FROM (
        SELECT id, status, version, sha256, detected_mime
        FROM documents WHERE id = '{doc_id}'
      ) d),
      'scan_results_count', (SELECT count(*) FROM file_scan_results WHERE document_id = '{doc_id}'),
      'scan_verdicts', COALESCE((SELECT json_agg(verdict ORDER BY created_at) FROM file_scan_results WHERE document_id = '{doc_id}'), '[]'::json),
      'outbox', COALESCE((SELECT json_agg(row_to_json(o) ORDER BY o.created_at) FROM (
        SELECT event_type, status, publish_attempts, created_at FROM outbox_events WHERE aggregate_id = '{doc_id}'
      ) o), '[]'::json),
      'doc_jobs_count', (SELECT count(*) FROM jobs WHERE entity_id = '{doc_id}')
    );
    """
    data = psql_json(sql)
    assert isinstance(data, dict), f"Unexpected snapshot payload: {data!r}"
    return data


def _wait_broker_ready(timeout_s: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            if redis_broker("ping") == "PONG":
                return
        except (subprocess.SubprocessError, OSError) as exc:
            last_err = exc
        time.sleep(0.5)
    raise TimeoutError(f"Redis broker did not recover PONG in time: {last_err}")


def _wait_outbox_published(doc_id: str, timeout_s: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last: Any = None
    while time.monotonic() < deadline:
        last = psql_json(
            f"SELECT COALESCE(json_agg(row_to_json(o)), '[]'::json) FROM ("
            f"SELECT event_id, event_type, status, publish_attempts FROM outbox_events "
            f"WHERE aggregate_id = '{doc_id}' AND event_type = 'document.upload.finalized.v1'"
            f") o;"
        )
        if last and last[0]["status"] == "PUBLISHED":
            return last[0]
        time.sleep(0.4)
    raise TimeoutError(f"Outbox finalized event for {doc_id} never reached PUBLISHED: {last!r}")


def _ensure_services_started(*services: str) -> None:
    for svc in services:
        compose("up", "-d", svc, check=False)


def test_async_at32_stale_fence_and_expired_lease_pre_reconciler() -> None:
    """AT-32: Stale fence & expired lease (pre-reconciler) return 409 STALE_FENCE with zero writes."""
    env = load_env()
    admin = oidc_token("admin", env)
    worker_svc = resolve_service_name("worker-scan", "worker_scan", "scan-worker")
    dispatcher_svc = resolve_service_name("dispatcher", "core-dispatcher")
    logs: list[str] = ["=== AT-32 STALE FENCE & EXPIRED LEASE PRE-RECONCILER ==="]

    tag = f"at32-fence-{uuid.uuid4().hex[:8]}"
    pdf_bytes = make_clean_pdf(tag)
    pdf_sha = hashlib.sha256(pdf_bytes).hexdigest()

    compose("stop", worker_svc)
    try:
        _, _, fin_tuple = upload_and_finalize(
            admin,
            TENANT_A,
            filename=f"{tag}.pdf",
            content_type="application/pdf",
            content=pdf_bytes,
        )
        fin_data = fin_tuple[2]["data"]
        doc_id = fin_data["document"]["id"]
        job_id = fin_data["job"]["id"]
        logs.append(f"finalized doc={doc_id} job={job_id} status={fin_data['document']['status']}")

        jwt_worker = workload_jwt(env, "jobs.worker")
        jwt_scan = workload_jwt(env, "documents.scan")

        # Claim lease as controlled fault worker
        _, _, claim_res = api_request(
            "POST",
            f"/internal/v1/jobs/{job_id}/claim",
            token=jwt_worker,
            body={"workerId": "fault-worker-a", "queue": "scan", "leaseSeconds": 20},
            expected_status=200,
        )
        claim = claim_res["data"]
        assert claim["claimed"] is True, claim
        f1 = claim["fenceToken"]
        input_hash = claim["inputHash"]
        assert f1 >= 1 and claim["attemptNo"] == 1
        logs.append(f"claimed job={job_id} worker=fault-worker-a fence={f1} attempt={claim['attemptNo']}")

        # Valid heartbeat succeeds
        _, _, hb_ok = api_request(
            "POST",
            f"/internal/v1/jobs/{job_id}/heartbeat",
            token=jwt_worker,
            body={"workerId": "fault-worker-a", "fenceToken": f1, "leaseSeconds": 20},
            expected_status=200,
        )
        assert hb_ok["data"]["fenceToken"] == f1
        logs.append(f"heartbeat ok fence={f1} leaseUntil={hb_ok['data']['leaseUntil']}")

        # Wrong owner rejected with 409 STALE_FENCE
        _, _, wrong_owner = api_request(
            "POST",
            f"/internal/v1/jobs/{job_id}/heartbeat",
            token=jwt_worker,
            body={"workerId": "rogue-worker", "fenceToken": f1, "leaseSeconds": 20},
            expected_status=409,
        )
        assert wrong_owner["code"] == "STALE_FENCE", wrong_owner
        logs.append(f"wrong-owner heartbeat rejected: 409 {wrong_owner['code']}")

        # Stop dispatcher briefly to prove Go Core rejects expired lease BEFORE reconciler runs
        compose("stop", dispatcher_svc)
        try:
            # Force lease expiry at live DB clock boundary (<= clock_timestamp()) WITHOUT advancing fence_token
            psql(
                f"UPDATE jobs SET lease_until = clock_timestamp() - interval '1 second' "
                f"WHERE id = '{job_id}';"
            )
            pre_snap = _db_job_snapshot(job_id, doc_id)
            assert pre_snap["job"]["state"] == "RUNNING"
            assert pre_snap["job"]["fence_token"] == f1
            assert pre_snap["scan_results_count"] == 0

            # 1. Expired lease heartbeat with STILL-CURRENT fenceToken -> 409 STALE_FENCE
            _, _, exp_hb = api_request(
                "POST",
                f"/internal/v1/jobs/{job_id}/heartbeat",
                token=jwt_worker,
                body={"workerId": "fault-worker-a", "fenceToken": f1, "leaseSeconds": 20},
                expected_status=409,
            )
            assert exp_hb["code"] == "STALE_FENCE", exp_hb
            logs.append(f"pre-reconciler expired-lease heartbeat rejected: 409 {exp_hb['code']}")

            # 2. Expired lease scan-result with STILL-CURRENT fenceToken -> 409 STALE_FENCE
            _, _, exp_scan = api_request(
                "POST",
                f"/internal/v1/documents/{doc_id}/scan-result",
                token=jwt_scan,
                body={
                    "jobId": job_id,
                    "workerId": "fault-worker-a",
                    "fenceToken": f1,
                    "inputHash": input_hash,
                    "verdict": "CLEAN",
                    "detectedMime": "application/pdf",
                    "serverSha256": pdf_sha,
                    "sizeBytes": len(pdf_bytes),
                    "pageCount": 1,
                    "reasonCodes": [],
                    "scannerVersion": "fault-test-v1",
                    "retryable": False,
                },
                expected_status=409,
            )
            assert exp_scan["code"] == "STALE_FENCE", exp_scan
            logs.append(f"pre-reconciler expired-lease scan-result rejected: 409 {exp_scan['code']}")

            # 3. Expired lease complete with STILL-CURRENT fenceToken -> 409 STALE_FENCE
            _, _, exp_comp = api_request(
                "POST",
                f"/internal/v1/jobs/{job_id}/complete",
                token=jwt_worker,
                body={
                    "workerId": "fault-worker-a",
                    "fenceToken": f1,
                    "inputHash": input_hash,
                    "outputSchemaVersion": 1,
                    "resultDigest": pdf_sha,
                    "artifacts": [],
                    "result": {"verdict": "CLEAN"},
                },
                expected_status=409,
            )
            assert exp_comp["code"] == "STALE_FENCE", exp_comp
            logs.append(f"pre-reconciler expired-lease complete rejected: 409 {exp_comp['code']}")

            # 4. Expired lease quarantine-content fetch rejected
            qc_status, _, qc_body = api_request(
                "GET",
                f"/internal/v1/documents/{doc_id}/quarantine-content?jobId={job_id}&fenceToken={f1}&workerId=fault-worker-a",
                token=jwt_scan,
                expected_status=(403, 409),
            )
            logs.append(f"pre-reconciler expired-lease quarantine-content rejected: {qc_status} {qc_body}")

            # Verify ZERO writes occurred before reconciler ran
            after_exp_snap = _db_job_snapshot(job_id, doc_id)
            assert after_exp_snap["scan_results_count"] == 0, after_exp_snap
            assert after_exp_snap["document"]["status"] == "QUARANTINED", after_exp_snap
            assert after_exp_snap["job"]["state"] == "RUNNING", after_exp_snap
            assert after_exp_snap["job"]["fence_token"] == f1, after_exp_snap
            assert len(after_exp_snap["outbox"]) == len(pre_snap["outbox"]), after_exp_snap
            assert after_exp_snap["doc_jobs_count"] == 1, after_exp_snap
            logs.append("verified 0 scan results, 0 outbox writes, 0 next-stage jobs pre-reconciler")
        finally:
            _ensure_services_started(dispatcher_svc)

        # Restart live worker-scan so real reconciler reclaims expired lease and redrives cleanly
        _ensure_services_started(worker_svc)
        final_job = wait_for_job_state(admin, TENANT_A, job_id, ("SUCCEEDED",), timeout_s=105.0)
        final_doc = wait_for_document_status(admin, TENANT_A, doc_id, CLEAN_POST_SCAN_STATUSES, timeout_s=20.0)
        assert final_doc["document"]["status"] in CLEAN_POST_SCAN_STATUSES
        assert final_job["job"]["fenceToken"] > f1
        assert final_job["job"]["attemptCount"] >= 2

        # Old worker retrying with stale fence f1 AFTER reclaim/completion still gets 409 STALE_FENCE
        jwt_worker2 = workload_jwt(env, "jobs.worker")
        jwt_scan2 = workload_jwt(env, "documents.scan")
        _, _, stale_hb = api_request(
            "POST",
            f"/internal/v1/jobs/{job_id}/heartbeat",
            token=jwt_worker2,
            body={"workerId": "fault-worker-a", "fenceToken": f1, "leaseSeconds": 20},
            expected_status=409,
        )
        assert stale_hb["code"] == "STALE_FENCE", stale_hb
        _, _, stale_scan = api_request(
            "POST",
            f"/internal/v1/documents/{doc_id}/scan-result",
            token=jwt_scan2,
            body={
                "jobId": job_id,
                "workerId": "fault-worker-a",
                "fenceToken": f1,
                "inputHash": input_hash,
                "verdict": "CLEAN",
                "detectedMime": "application/pdf",
                "serverSha256": pdf_sha,
                "sizeBytes": len(pdf_bytes),
                "pageCount": 1,
                "reasonCodes": [],
                "scannerVersion": "fault-test-v1",
                "retryable": False,
            },
            expected_status=409,
        )
        assert stale_scan["code"] == "STALE_FENCE", stale_scan

        end_snap = _db_job_snapshot(job_id, doc_id)
        assert end_snap["scan_results_count"] == 1, end_snap
        assert end_snap["scan_verdicts"] == ["CLEAN"], end_snap
        assert len(end_snap["attempts"]) >= 2, end_snap
        fences = [a["fence_token"] for a in end_snap["attempts"]]
        assert fences == sorted(set(fences)), f"Non-monotonic fence tokens: {fences}"
        assert end_snap["attempts"][0]["outcome"] == "LEASE_EXPIRED", end_snap["attempts"]
        assert end_snap["attempts"][-1]["outcome"] == "SUCCEEDED", end_snap["attempts"]
        logs.append(f"reclaimed & completed: final_fence={final_job['job']['fenceToken']} attempts={end_snap['attempts']}")
        logs.append("PASS: AT-32 stale fence & pre-reconciler expired lease")
    finally:
        _ensure_services_started(dispatcher_svc, worker_svc)
        write_wp03_log("at32-stale-fence.log", logs)


def test_async_at31_worker_kill_pre_commit_and_post_commit_pre_ack() -> None:
    """AT-31: Worker SIGKILL pre-commit recovers cleanly; post-commit pre-ack replay is a zero-dup no-op."""
    env = load_env()
    admin = oidc_token("admin", env)
    worker_svc = resolve_service_name("worker-scan", "worker_scan", "scan-worker")
    logs: list[str] = ["=== AT-31 WORKER SIGKILL PRE-COMMIT & POST-COMMIT PRE-ACK ==="]

    tag = f"at31-kill-{uuid.uuid4().hex[:8]}"
    xlsx_bytes = make_clean_xlsx(tag)

    compose("stop", worker_svc)
    try:
        _, _, fin_tuple = upload_and_finalize(
            admin,
            TENANT_A,
            filename=f"{tag}.xlsx",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            content=xlsx_bytes,
        )
        fin_data = fin_tuple[2]["data"]
        doc_id = fin_data["document"]["id"]
        job_id = fin_data["job"]["id"]
        logs.append(f"finalized doc={doc_id} job={job_id}")

        # Phase A: Worker claims lease (10s) and gets killed pre-commit (no scan-result written)
        jwt_worker = workload_jwt(env, "jobs.worker")
        _, _, claim_res = api_request(
            "POST",
            f"/internal/v1/jobs/{job_id}/claim",
            token=jwt_worker,
            body={"workerId": "worker-killed-pre-commit", "queue": "scan", "leaseSeconds": 10},
            expected_status=200,
        )
        f1 = claim_res["data"]["fenceToken"]
        assert claim_res["data"]["claimed"] is True and f1 >= 1
        logs.append(f"phaseA claimed pre-commit fence={f1} lease=10s")

        # Exercise real SIGKILL + restart on the Compose worker-scan container
        compose("up", "-d", worker_svc)
        time.sleep(1.5)
        kill_proc = compose("kill", "-s", "SIGKILL", worker_svc, check=False)
        logs.append(f"phaseA docker compose kill -s SIGKILL {worker_svc} rc={kill_proc.returncode}")
        compose("up", "-d", worker_svc)
        logs.append(f"phaseA restarted {worker_svc}; waiting for lease expiry & reconciler recovery")

        # Real reconciler expires the 10s lease and redrives to restarted worker-scan
        recovered_job = wait_for_job_state(admin, TENANT_A, job_id, ("SUCCEEDED",), timeout_s=110.0)
        recovered_doc = wait_for_document_status(admin, TENANT_A, doc_id, CLEAN_POST_SCAN_STATUSES, timeout_s=20.0)
        assert recovered_doc["document"]["status"] in CLEAN_POST_SCAN_STATUSES
        assert recovered_job["job"]["fenceToken"] > f1
        assert recovered_job["job"]["attemptCount"] >= 2

        snap_after_a = _db_job_snapshot(job_id, doc_id)
        assert snap_after_a["scan_results_count"] == 1, snap_after_a
        assert snap_after_a["scan_verdicts"] == ["CLEAN"], snap_after_a
        assert snap_after_a["attempts"][0]["outcome"] == "LEASE_EXPIRED", snap_after_a["attempts"]
        assert snap_after_a["attempts"][-1]["outcome"] == "SUCCEEDED", snap_after_a["attempts"]
        logs.append(
            f"phaseA PASS: recovered doc=QUEUED job=SUCCEEDED fence={recovered_job['job']['fenceToken']} "
            f"scan_results=1 attempts={len(snap_after_a['attempts'])}"
        )

        # Phase B: Simulate worker crash post-commit / pre-ack -> duplicate Celery task redelivery
        jwt_ai = workload_jwt(env, "jobs.dispatch", aud="pm-ai")
        _, tp = make_traceparent()
        _, _, redispatch = api_request(
            "POST",
            "/ai/v1/jobs/dispatch",
            base=AI_ORIGIN,
            token=jwt_ai,
            body={
                "eventId": str(uuid.uuid4()),
                "jobId": job_id,
                "tenantId": TENANT_A,
                "stage": "DOCUMENT_SCAN",
                "queue": "scan",
                "generation": recovered_job["job"]["generation"],
                "schemaVersion": 1,
                "traceparent": tp,
            },
            expected_status=202,
        )
        assert redispatch["data"]["accepted"] is True
        logs.append(f"phaseB re-dispatched already-SUCCEEDED job taskId={redispatch['data']['taskId']}")

        # Direct claim check must also report claimed=false
        _, _, re_claim = api_request(
            "POST",
            f"/internal/v1/jobs/{job_id}/claim",
            token=workload_jwt(env, "jobs.worker"),
            body={"workerId": "worker-post-commit-replay", "queue": "scan", "leaseSeconds": 20},
            expected_status=200,
        )
        assert re_claim["data"]["claimed"] is False, re_claim

        # Give live worker-scan time to consume and no-op the redelivered Celery task
        time.sleep(5.0)
        snap_after_b = _db_job_snapshot(job_id, doc_id)
        assert snap_after_b["scan_results_count"] == 1, snap_after_b
        assert snap_after_b["job"]["attempt_count"] == snap_after_a["job"]["attempt_count"]
        assert snap_after_b["job"]["fence_token"] == snap_after_a["job"]["fence_token"]
        assert snap_after_b["document"]["version"] >= snap_after_a["document"]["version"]
        scan_passed_events = [
            o for o in snap_after_b["outbox"] if o["event_type"] == "document.scan.passed.v1"
        ]
        assert len(scan_passed_events) == 1, snap_after_b["outbox"]
        logs.append("phaseB PASS: post-commit pre-ack replay produced 0 duplicate scan results/attempts/outbox events")
    finally:
        _ensure_services_started(worker_svc)
        write_wp03_log("at31-worker-kill-recovery.log", logs)


def test_async_at32_broker_loss_flushdb_and_restart_outbox_recovery() -> None:
    """AT-32: Broker FLUSHDB + restart after outbox PUBLISHED is recovered by reconciler redrive."""
    env = load_env()
    admin = oidc_token("admin", env)
    worker_svc = resolve_service_name("worker-scan", "worker_scan", "scan-worker")
    logs: list[str] = ["=== AT-32 BROKER LOSS (FLUSHDB + RESTART) OUTBOX RECOVERY ==="]

    tag = f"at32-broker-{uuid.uuid4().hex[:8]}"
    png_bytes = make_clean_png(tag)

    # Stop worker-scan so message sits in broker after outbox_events becomes PUBLISHED
    compose("stop", worker_svc)
    try:
        _, _, fin_tuple = upload_and_finalize(
            admin,
            TENANT_A,
            filename=f"{tag}.png",
            content_type="image/png",
            content=png_bytes,
        )
        fin_data = fin_tuple[2]["data"]
        doc_id = fin_data["document"]["id"]
        job_id = fin_data["job"]["id"]
        logs.append(f"finalized doc={doc_id} job={job_id} (worker-scan paused)")

        # Wait until dispatcher relays outbox_events -> PUBLISHED
        published_row = _wait_outbox_published(doc_id, timeout_s=35.0)
        snap_before_loss = _db_job_snapshot(job_id, doc_id)
        assert snap_before_loss["job"]["state"] == "PENDING", snap_before_loss
        logs.append(f"outbox confirmed PUBLISHED: {json.dumps(published_row)}")

        # Inject total broker data loss: FLUSHDB + container restart
        flush_out = redis_broker("FLUSHDB")
        assert flush_out == "OK", flush_out
        compose("restart", "broker")
        _wait_broker_ready(timeout_s=30.0)
        dbsize = redis_broker("DBSIZE")
        logs.append(f"injected broker loss: FLUSHDB={flush_out}, restart=OK, DBSIZE={dbsize}")

        # Bring worker-scan back online; broker queue is empty so ONLY reconciler redrive can complete the job
        compose("up", "-d", worker_svc)
        logs.append(f"restarted {worker_svc}; waiting for reconciler redrive of unclaimed PENDING job")

        final_job = wait_for_job_state(admin, TENANT_A, job_id, ("SUCCEEDED",), timeout_s=130.0)
        final_doc = wait_for_document_status(admin, TENANT_A, doc_id, CLEAN_POST_SCAN_STATUSES, timeout_s=20.0)
        assert final_doc["document"]["status"] in CLEAN_POST_SCAN_STATUSES

        snap_after = _db_job_snapshot(job_id, doc_id)
        assert snap_after["scan_results_count"] == 1, snap_after
        assert snap_after["scan_verdicts"] == ["CLEAN"], snap_after
        assert snap_after["job"]["fence_token"] >= 1
        assert snap_after["job"]["last_dispatched_at"] is not None
        logs.append(
            f"reconciler redrive PASS: doc=QUEUED job=SUCCEEDED fence={final_job['job']['fenceToken']} "
            f"scan_results=1"
        )
    finally:
        _ensure_services_started("broker", worker_svc)
        _wait_broker_ready(timeout_s=30.0)
        # Merge stale-fence + broker-loss logs into the canonical WP03 AT-32 artifact
        stale_log_path = ROOT / "artifacts/wp03/at32-stale-fence.log"
        combined: list[str] = []
        if stale_log_path.is_file():
            combined.extend(stale_log_path.read_text(encoding="utf-8").splitlines())
            combined.append("")
        combined.extend(logs)
        write_wp03_log("at32-broker-loss-stale-fence.log", combined)
