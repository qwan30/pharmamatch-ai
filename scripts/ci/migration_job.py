"""Bind a one-shot migration to the Core image from the verified rollout."""

import re
import sys
from pathlib import Path

import yaml


def render_job(rendered: str, template: str, namespace: str) -> dict:
    deployments = [
        doc
        for doc in yaml.safe_load_all(rendered)
        if doc
        and doc.get("kind") == "Deployment"
        and doc["metadata"]["name"] == "core-api"
    ]
    (core,) = deployments
    (container,) = core["spec"]["template"]["spec"]["containers"]
    image = container["image"]
    if not re.fullmatch(r"[^@\s]+/core-api@sha256:[0-9a-f]{64}", image):
        raise ValueError("Core image must be pinned by digest")
    job = yaml.safe_load(template)
    meta = job["metadata"]
    if (
        namespace not in {"pm-staging", "pm-production-demo"}
        or core["metadata"]["namespace"] != namespace
        or meta["namespace"] != namespace
    ):
        raise ValueError("Migration namespace differs from rollout")
    pod = job["spec"]["template"]["spec"]
    (migration,) = pod["containers"]
    if (
        job["kind"] != "Job"
        or meta.get("name") != "pharmamatch-migrate"
        or pod.get("initContainers")
        or migration["image"] != "core-api:unconfigured"
        or migration["command"] != ["/migrate"]
        or migration.get("args")
    ):
        raise ValueError("Unexpected migration template")
    meta["generateName"] = meta.pop("name") + "-"
    migration["image"] = image
    return job


if __name__ == "__main__":
    rendered_path, target = sys.argv[1:]
    yaml.safe_dump(
        render_job(
            Path(rendered_path).read_text(encoding="utf-8"), sys.stdin.read(), target
        ),
        sys.stdout,
    )
