"""Register one local, synthetic comparison artifact through the authorized Core APIs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from evaluation.scripts.ablation_report import verified_manifest
from tests.wp03_helpers import TENANT_A, api_request, load_env, oidc_token, workload_jwt

ROOT = Path(__file__).resolve().parents[2]
RUNS = "/api/v1/eval-runs"
RESULTS = "/internal/v1/eval-results"


def pins(raw: bytes) -> dict[str, str]:
    manifest = json.loads(raw)
    return {
        "configSha256": manifest["config_sha256"],
        "datasetSha256": manifest["dataset_sha256"],
        "commitSha": manifest["commit_sha"],
        "manifestSha256": hashlib.sha256(raw).hexdigest(),
    }


def register(path: Path) -> dict[str, str]:
    path = path.resolve(strict=True)
    root = (ROOT / "artifacts/eval/comparison").resolve()
    if (
        path.name != "manifest.json"
        or path.parent.parent != root
        or path.stat().st_size > 524288
    ):
        raise ValueError("expected a local comparison manifest")
    raw = verified_manifest(path.parent)
    data = pins(raw)
    manifest = json.loads(raw)
    env = load_env()
    admin = oidc_token("admin", env)
    run = api_request(
        "POST",
        RUNS,
        token=admin,
        tenant=TENANT_A,
        body=data,
        idempotency_key="eval:" + data["manifestSha256"],
        expected_status=202,
    )[2]["data"]
    body = {"runId": run["id"], "tenantId": TENANT_A, "manifest": raw.decode("utf-8")}
    api_request(
        "POST",
        RESULTS,
        token=workload_jwt(env, "evaluation.record", sub="worker-eval"),
        body=body,
        idempotency_key="eval:" + run["id"],
    )
    result = api_request("GET", RUNS + "/" + run["id"], token=admin, tenant=TENANT_A)[
        2
    ]["data"]
    if result["state"] != "RECORDED" or result["manifest"] != manifest:
        raise RuntimeError("Core did not return the original evaluation")
    return {
        "id": result["id"],
        "manifestSha256": result["manifestSha256"],
        "candidateGate": manifest["candidate_gate"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    print(json.dumps(register(parser.parse_args().manifest)))
