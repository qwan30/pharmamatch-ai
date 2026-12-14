from __future__ import annotations

import json
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.scripts.register import RESULTS, RUNS, pins
from tests.wp03_helpers import (
    TENANT_A,
    TENANT_B,
    api_request,
    load_env,
    oidc_token,
    workload_jwt,
)


def test_admin_only_pinned_eval_result_is_immutable_and_scoped() -> None:
    env = load_env()
    admin, buyer, south = (
        oidc_token(name, env) for name in ("admin", "buyer", "south")
    )
    suite = json.loads((ROOT / "evaluation/configs/comparison.yaml").read_text())
    metrics = {
        "uniquely_matchable": 1,
        "review_rows": 0,
        "retrieved_without_unique_label": 0,
        "rows": 1,
        "top_1": 0,
        "recall_at_k": 0,
        "mrr": 0,
    }
    manifest = {
        **suite,
        "candidate_gate": "NOT_ELIGIBLE",
        "safety_verdict": "FAIL",
        "config_sha256": "0" * 64,
        "dataset_sha256": "1" * 64,
        "commit_sha": "2" * 40,
        "model": "synthetic-registry-test",
        "runner_sha256": "3" * 64,
        "runtime_sha256": "4" * 64,
        "gates_sha256": "5" * 64,
        "data_lock_sha256": "6" * 64,
        "compute_latency_ms": {"p50": 1, "p95": 2},
        "tokens": 0,
        "provider_calls": 0,
        "decision_paths": {
            "VERIFIED_IDENTIFIER": {
                "decisions": 1,
                "errors": 1,
                "precision": 0,
                "independent_components": 1,
                "component_failures": 1,
                "missed_exact": 0,
                "cp95_lower": 0,
                "group_bootstrap_lower": 0,
            },
            "CALIBRATED_AUTO": {"decisions": 0, "precision": None},
        },
        "variants": {
            v: {"overall": row, "slices": {"case_type:exact": row}}
            for v in suite["variants"]
            for row in [
                {
                    **metrics,
                    "review_rows": int(v not in ("exact_only", "calibrated_policy")),
                }
            ]
        },
    }
    raw = json.dumps(manifest)
    data = pins(raw.encode())
    api_request("GET", RUNS, token=buyer, tenant=TENANT_A, expected_status=403)
    api_request(
        "POST", RUNS, token=buyer, tenant=TENANT_A, body=data, expected_status=403
    )
    key = str(uuid.uuid4())

    def submit():
        return api_request(
            "POST",
            RUNS,
            token=admin,
            tenant=TENANT_A,
            body=data,
            idempotency_key=key,
            expected_status=202,
        )[2]["data"]

    run = submit()
    assert run == submit() and run["state"] == "PENDING"
    path = RUNS + "/" + run["id"]
    api_request("GET", path, token=south, tenant=TENANT_B, expected_status=(403, 404))
    body = {"runId": run["id"], "tenantId": TENANT_A, "manifest": raw}
    token = workload_jwt(env, "evaluation.record", sub="worker-eval")
    clean = {
        "safety_verdict": "PASS",
        "decision_paths": {
            **manifest["decision_paths"],
            "VERIFIED_IDENTIFIER": {
                **manifest["decision_paths"]["VERIFIED_IDENTIFIER"],
                "errors": 0,
                "precision": 1,
                "component_failures": 0,
                "cp95_lower": 0.05,
                "group_bootstrap_lower": 1,
            },
        },
    }
    for changes in (
        clean,
        {
            "variants": {
                **manifest["variants"],
                "exact_only": {
                    "overall": {**metrics, "review_rows": 1},
                    "slices": {"case_type:exact": metrics},
                },
            }
        },
        {"safety_verdict": "PASS"},
        {"decision_paths": {}},
        {"runner_sha256": "invalid"},
        {"input_mode": "oracle-structured"},
        {"input_mode": None},
        {"Release_Eligible": True},
    ):
        malformed = json.dumps({**manifest, **changes})
        invalid = api_request(
            "POST",
            RUNS,
            token=admin,
            tenant=TENANT_A,
            body=pins(malformed.encode()),
            expected_status=202,
        )[2]["data"]
        api_request(
            "POST",
            RESULTS,
            token=token,
            body={**body, "runId": invalid["id"], "manifest": malformed},
            expected_status=422,
        )
    for wrong in (
        admin,
        workload_jwt(env, "evaluation.record"),
        workload_jwt(env, "jobs.worker", sub="worker-eval"),
    ):
        api_request("POST", RESULTS, token=wrong, body=body, expected_status=401)
    api_request(
        "POST",
        RESULTS,
        token=token,
        body={**body, "tenantId": TENANT_B},
        expected_status=404,
    )
    api_request(
        "POST",
        RESULTS,
        token=token,
        body={**body, "manifest": raw + " "},
        expected_status=409,
    )

    def record(_):
        return api_request("POST", RESULTS, token=token, body=body)[2]["data"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(record, range(2))
    assert first == second and first["manifestSha256"] == data["manifestSha256"]
    api_request(
        "POST",
        RESULTS,
        token=token,
        body={**body, "manifest": "{}"},
        expected_status=409,
    )
    detail = api_request("GET", path, token=admin, tenant=TENANT_A)[2]["data"]
    assert detail["state"] == "RECORDED" and detail["version"] == 2
    assert detail["manifest"] == manifest

    prior_manifest = dict(manifest)
    prior_manifest.pop("input_mode")
    historical = json.dumps(prior_manifest)
    prior_run = api_request(
        "POST",
        RUNS,
        token=admin,
        tenant=TENANT_A,
        body=pins(historical.encode()),
        expected_status=202,
    )[2]["data"]
    api_request(
        "POST",
        RESULTS,
        token=token,
        body={**body, "runId": prior_run["id"], "manifest": historical},
    )
    assert all(
        "manifest" not in item
        for item in api_request("GET", RUNS, token=admin, tenant=TENANT_A)[2]["data"]
    )
