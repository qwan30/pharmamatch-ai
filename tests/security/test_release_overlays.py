import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts.ci.release_gate import (
    REQUIRED_SERVICES,
    build_expected_image_map,
    verify_rendered_k8s_images,
)

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = "registry.example.invalid/demo/images"


class ReleaseOverlays(unittest.TestCase):
    def test_migration_is_packaged_with_core(self):
        dockerfile = (ROOT / "infra/docker/core-api.Dockerfile").read_text()
        self.assertIn("COPY --from=build /migrate /migrate", dockerfile)
        self.assertIn("COPY --from=migrations / /db/migrations/", dockerfile)
        workflow = (ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
        self.assertIn("migrations=./db/migrations", workflow)
        self.assertEqual(workflow.count("python scripts/ci/migration_job.py"), 2)
        self.assertNotIn("job/pharmamatch-migrate --timeout", workflow)

    def test_real_overlays_and_migration_use_verified_digests(self):
        from scripts.ci.migration_job import render_job

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(ROOT / "infra/k8s", root / "k8s")
            images = []
            for i, service in enumerate(REQUIRED_SERVICES, 1):
                digest = f"sha256:{i:064x}"
                repo = f"{REGISTRY}/{service}"
                (root / f"{service}.digest").write_text(f"{service}={repo}@{digest}")
                images.append(dict(name=service, newName=repo, digest=digest))
            expected = build_expected_image_map(root, "a" * 40, REGISTRY)
            for env in ("staging", "production-demo"):
                with self.subTest(env=env):
                    overlay = root / "k8s/overlays" / env
                    config = overlay / "kustomization.yaml"
                    config.write_text(
                        yaml.safe_dump(
                            dict(yaml.safe_load(config.read_text()), images=images)
                        )
                    )
                    rendered = subprocess.check_output(
                        ["kubectl", "kustomize", str(overlay)], text=True
                    )
                    check = verify_rendered_k8s_images(expected, rendered)
                    self.assertEqual(check["services_verified"], 10, check)
                    queue_clients = set()
                    for item in yaml.safe_load_all(rendered):
                        if item["kind"] != "Deployment":
                            continue
                        container = item["spec"]["template"]["spec"]["containers"][0]
                        if container["name"].startswith("worker-"):
                            probe = container["readinessProbe"]
                            self.assertLessEqual(probe["timeoutSeconds"], 10)
                            command = probe["exec"]["command"][-1]
                            self.assertIn("destination=[node]", command)
                            self.assertIn("reply.get(node)", command)
                        env_vars = {entry["name"]: entry for entry in container["env"]}
                        if "CELERY_BROKER_URL" in env_vars:
                            queue_clients.add(container["name"])
                            self.assertEqual(
                                env_vars["BROKER_CA_PEM"]["valueFrom"]["secretKeyRef"],
                                {"name": "pm-queue", "key": "BROKER_CA_PEM"},
                            )
                    self.assertEqual(len(queue_clients), 7)
                    for unexpected in (
                        rendered.replace(
                            "containers:",
                            "initContainers: [{image: unverified}]\n      containers:",
                            1,
                        ),
                        rendered + "---\nkind: Job\nmetadata: {name: extra}\n",
                        rendered.replace("pm-" + env, "other", 1),
                    ):
                        self.assertEqual(
                            verify_rendered_k8s_images(
                                expected, unexpected, expected_namespace="pm-" + env
                            )["verdict"],
                            "BLOCK",
                        )
                    core = expected["services"]["core-api"]["image"]
                    drift = rendered.replace(core, "core-api:latest")
                    self.assertEqual(
                        verify_rendered_k8s_images(expected, drift)["verdict"], "BLOCK"
                    )
                    template = subprocess.check_output(
                        ["kubectl", "kustomize", str(overlay / "migration-job")],
                        text=True,
                    )
                    job = render_job(rendered, template, "pm-" + env)
                    self.assertEqual(
                        job["metadata"]["generateName"], "pharmamatch-migrate-"
                    )
                    self.assertNotIn("name", job["metadata"])
                    self.assertEqual(
                        job["spec"]["template"]["spec"]["containers"][0]["image"], core
                    )
                    for invalid in (drift, rendered.replace("pm-" + env, "pm-other")):
                        with self.assertRaises(ValueError):
                            render_job(invalid, template, "pm-" + env)
                    with self.assertRaises(ValueError):
                        render_job(
                            rendered,
                            template.replace("core-api:unconfigured", "other:latest"),
                            "pm-" + env,
                        )

    def test_base_k8s_secret_refs_exist_in_terraform(self):
        import re

        tf = (ROOT / "infra/terraform/storage.tf").read_text(encoding="utf-8")
        declared = set(re.findall(r'"(pm-[a-z0-9-]+)"', tf))
        self.assertIn("pm-retrieval", declared)

        def secret_refs(node):
            if isinstance(node, dict):
                ref = node.get("secretKeyRef")
                if isinstance(ref, dict) and "name" in ref:
                    yield ref["name"]
                for value in node.values():
                    yield from secret_refs(value)
            elif isinstance(node, list):
                for item in node:
                    yield from secret_refs(item)

        for manifest in sorted((ROOT / "infra/k8s/base").glob("*.yaml")):
            for doc in yaml.safe_load_all(manifest.read_text(encoding="utf-8")):
                if not doc:
                    continue
                for name in secret_refs(doc):
                    self.assertIn(name, declared, f"{manifest.name}: {name}")
