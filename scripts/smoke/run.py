"""Smoke checks for synthetic accounts on local, recovery or rollout targets."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID, uuid4

TENANTS = {
    "admin": "11111111-1111-4111-8111-111111111111",
    "south": "22222222-2222-4222-8222-222222222222",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


HTTP = build_opener(ProxyHandler({}), NoRedirect())
LOCAL = "http://127.0.0.1"
CLUSTERS = {"staging": "pm-staging", "production": "pm-production-demo"}
AI_DEPLOYMENTS = {
    "ai-api",
    "worker-extract",
    "worker-general",
    "worker-index",
    "worker-match",
    "worker-ocr",
    "worker-scan",
}


def endpoint(key, local):
    env = os.getenv("APP_ENV", "local")
    if env in {"local", "development", "test"}:
        return local
    value = os.getenv("PM_SMOKE_" + key, "").rstrip("/")
    parsed = urlsplit(value)
    if (
        env not in CLUSTERS
        or parsed.scheme != "https"
        or not parsed.hostname
        or parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.query
        or parsed.fragment
        or (key != "ISSUER" and parsed.path)
    ):
        raise RuntimeError("Missing or invalid smoke endpoint for " + key)
    return value


def check_cluster(namespace):
    context = subprocess.check_output(
        ["kubectl", "config", "current-context"], text=True, timeout=15
    ).strip()
    if context != namespace:
        raise RuntimeError("Unexpected Kubernetes context")
    deployments = json.loads(
        subprocess.check_output(
            [
                "kubectl",
                "--context",
                namespace,
                "-n",
                namespace,
                "get",
                *("deployment/" + name for name in sorted(AI_DEPLOYMENTS)),
                "-o",
                "json",
            ],
            text=True,
            timeout=15,
        )
    )
    ready = set()
    for deployment in deployments.get("items", []):
        metadata = deployment["metadata"]
        desired = deployment["spec"]["replicas"]
        status = deployment.get("status", {})
        if (
            desired > 0
            and status.get("replicas") == desired
            and status.get("readyReplicas") == desired
            and status.get("observedGeneration") == metadata["generation"]
            and status.get("updatedReplicas") == desired
            and status.get("availableReplicas") == desired
            and status.get("unavailableReplicas", 0) == 0
        ):
            ready.add(metadata["name"])
    if ready != AI_DEPLOYMENTS:
        raise RuntimeError(
            "AI deployments not ready: " + ", ".join(sorted(AI_DEPLOYMENTS - ready))
        )


def checked(url, expected=200, **kwargs):
    try:
        response = HTTP.open(Request(url, **kwargs), timeout=15)
    except HTTPError as error:
        response = error
    with response:
        if response.status != expected:
            raise RuntimeError(f"Unexpected HTTP {response.status} for {url}")
        return response.read()


def sign_in(name):
    issuer = endpoint("ISSUER", LOCAL + ":8180/realms/pharmamatch")
    if os.getenv("APP_ENV") in CLUSTERS:
        password = os.getenv("PM_SMOKE_PASSWORD")
        if not password:
            raise RuntimeError("Synthetic smoke credentials missing")
    elif os.getenv("PM_RESTORE_PROBE") == "1":
        password = os.environ["PM_USER_PASSWORD"]
    else:
        from tests.wp03_helpers import load_env

        password = load_env()["PM_USER_PASSWORD"]
    form = urlencode(
        {
            "username": name,
            "password": password,
            "grant_type": "password",
            "client_id": "pm-integration",
        }
    )
    url = issuer + "/protocol/openid-connect/token"
    return json.loads(checked(url, data=form.encode()))["access_token"]


def core(token, tenant, path, expected=200, body=None):
    headers = {"Authorization": "Bearer " + token, "X-Organization-Id": tenant}
    if body is not None:
        headers.update(
            {"Content-Type": "application/json", "Idempotency-Key": str(uuid4())}
        )
    raw = checked(
        endpoint("CORE", LOCAL + ":8181") + "/api/v1/" + path,
        expected,
        headers=headers,
        data=json.dumps(body).encode() if body is not None else None,
    )
    return json.loads(raw)


def smoke():
    web = endpoint("WEB", LOCAL + ":3180")
    api = endpoint("CORE", LOCAL + ":8181")
    namespace = CLUSTERS.get(os.getenv("APP_ENV"))
    if namespace:
        check_cluster(namespace)
    else:
        ai = "http://ai" if os.getenv("PM_RESTORE_PROBE") == "1" else LOCAL
        checked(ai + ":8182/health/ready")
    checked(api + "/health/ready")
    if b"<html" not in checked(web + "/login"):
        raise RuntimeError("Expected rendered sign-in page")
    counts = {}
    for name, tenant in TENANTS.items():
        token = sign_in(name)
        counts[name] = {}
        for path in ["catalog/skus", "purchase-orders", "inventory/stock"]:
            data = core(token, tenant, path + "?limit=5")["data"]
            if not isinstance(data, list) or len(data) > 5:
                raise RuntimeError(f"Invalid result for {path}")
            counts[name][path] = len(data)
        if not counts[name]["catalog/skus"]:
            raise RuntimeError("Expected synthetic catalog data")
    core(token, TENANTS["admin"], "catalog/skus?limit=1", 403)
    return {
        "core": True,
        "web": True,
        "ai": True,
        "oidc": True,
        "cross_tenant_denial": True,
        "rows": counts,
    }


def restore_probe(mode):
    if os.getenv("PM_RESTORE_PROBE") != "1":
        raise RuntimeError("Rebuild is available only in the private drill")
    result = {}
    for name, tenant in TENANTS.items():
        token = sign_in(name)
        if mode == "enqueue":
            job = core(
                token,
                tenant,
                "catalog/index/rebuild",
                202,
                {"reason": "Synthetic isolated recovery drill"},
            )["data"]
            result[name] = str(UUID(job["id"]))
        else:
            status = core(token, tenant, "catalog/index/status")["data"]
            if status["status"] != "ACTIVE" or status["indexedSkuCount"] < 1:
                raise RuntimeError("Index did not become active")
            generation = UUID(status["activeGenerationId"])
            collection = "pm_catalog_v1_gen_" + generation.hex[:12]
            points = json.loads(
                checked("http://qdrant:6333/collections/" + collection)
            )["result"]["points_count"]
            if points != status["indexedSkuCount"]:
                raise RuntimeError("Qdrant point count differs from Core")
            result[name] = {
                "collection": collection,
                "generation": str(generation),
                "points": points,
            }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=["smoke", "enqueue", "index"], nargs="?", default="smoke"
    )
    args = parser.parse_args()
    output = smoke() if args.mode == "smoke" else restore_probe(args.mode)
    if os.getenv("PM_RESTORE_PROBE") != "1":
        target = Path("artifacts/wp12/smoke.json")
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output))
