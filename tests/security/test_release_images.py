from __future__ import annotations

import ast
import json
import re
import unittest
from collections import Counter
from pathlib import Path

import yaml

from scripts.ci.release_gate import REQUIRED_SERVICES

ROOT = Path(__file__).resolve().parents[2]


class ReleaseImages(unittest.TestCase):
    def test_deploy_matrix_build_inputs_and_runtime_users(self) -> None:
        workflow = yaml.safe_load(
            (ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
        )
        job = workflow["jobs"]["build-and-attest-images"]
        services = job["strategy"]["matrix"]["service"]
        self.assertCountEqual([s["name"] for s in services], REQUIRED_SERVICES)
        for service in services:
            with self.subTest(service=service["name"]):
                context = ROOT / service["context"]
                recipe = (ROOT / service["dockerfile"]).read_text(encoding="utf-8")
                stages = re.findall(r"^FROM (\S+)", recipe, re.MULTILINE)
                self.assertTrue(stages)
                for stage in stages:
                    if stage != "scratch":
                        self.assertRegex(stage, r"@sha256:[0-9a-f]{64}$")
                final_stage = recipe.rsplit("\nFROM ", 1)[-1]
                users = re.findall(r"^USER (\S+)", final_stage, re.MULTILINE)
                self.assertRegex(users[-1], r"^[1-9]\d*:[1-9]\d*$")
                self.assertRegex(final_stage, r"(?m)^HEALTHCHECK .*CMD \[")
                for copy in re.findall(
                    r"^COPY (?!.*--from=)(.+)$", recipe, re.MULTILINE
                ):
                    for source in copy.split()[:-1]:
                        self.assertTrue((context / source).exists(), source)

    def test_each_dispatch_queue_has_one_release_consumer(self) -> None:
        schemas = ROOT / "services/ai/app/schemas.py"
        tree = ast.parse(schemas.read_text(encoding="utf-8"))
        queues = next(
            node.value.slice.elts
            for node in tree.body
            if isinstance(node, ast.Assign) and node.targets[0].id == "JobQueue"
        )
        expected = Counter(q.value for q in queues)
        actual: Counter[str] = Counter()
        for service in REQUIRED_SERVICES:
            if service.startswith("worker-"):
                path = ROOT / f"infra/docker/{service}.Dockerfile"
                recipe = path.read_text(encoding="utf-8")
                cmd = json.loads(
                    re.search(r"^CMD (.+)$", recipe, re.MULTILINE).group(1)
                )
                self.assertIn("pharmamatch.workers.celery_app", cmd)
                actual.update(cmd[cmd.index("-Q") + 1].split(","))
        self.assertEqual(actual, expected)
