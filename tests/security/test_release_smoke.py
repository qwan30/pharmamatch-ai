import json
import unittest
from unittest.mock import patch

from scripts.smoke import run


class SmokeTargets(unittest.TestCase):
    @patch.dict("os.environ", {"APP_ENV": "production"}, clear=True)
    def test_missing_cluster_never_falls_back_to_local(self):
        with (
            patch.object(run, "checked", side_effect=AssertionError("local request")),
            self.assertRaises(RuntimeError),
        ):
            run.smoke()

    def test_synthetic_cloud_smoke_uses_verified_context_and_origins(self):
        for env, namespace in (
            ("staging", "pm-staging"),
            ("production", "pm-production-demo"),
        ):
            settings = {
                "APP_ENV": env,
                "PM_SMOKE_WEB": "https://web.example.invalid",
                "PM_SMOKE_CORE": "https://core.example.invalid",
                "PM_SMOKE_ISSUER": "https://oidc.example.invalid/realms/synthetic",
                "PM_SMOKE_PASSWORD": "synthetic",
            }
            calls = []

            def response(url, *args, calls=calls, **kwargs):
                calls.append(url)
                if url.endswith("/login"):
                    return b"<html>"
                if url.endswith("/token"):
                    return b'{"access_token":"test"}'
                return b'{"data":[{}]}'

            with (
                patch.dict("os.environ", settings, clear=True),
                patch.object(run, "checked", side_effect=response),
                patch("subprocess.check_output") as cluster,
            ):
                cluster.side_effect = ["unrelated"]
                with self.assertRaises(RuntimeError):
                    run.smoke()
                self.assertFalse(calls)
                names = [
                    "ai-api",
                    "worker-extract",
                    "worker-general",
                    "worker-index",
                    "worker-match",
                    "worker-ocr",
                    "worker-scan",
                ]
                ready = [
                    {
                        "metadata": {"name": name, "generation": 2},
                        "spec": {"replicas": 1},
                        "status": {
                            "availableReplicas": 1,
                            "replicas": 1,
                            "readyReplicas": 1,
                            "updatedReplicas": 1,
                            "observedGeneration": 2,
                        },
                    }
                    for name in names
                ]
                for bad in (
                    ready[:-1],
                    ready[:-1]
                    + [dict(ready[-1], status={**ready[-1]["status"], "replicas": 2})],
                    ready[:-1] + [dict(ready[-1], status={"availableReplicas": 0})],
                ):
                    cluster.side_effect = [namespace, json.dumps({"items": bad})]
                    with self.assertRaises(RuntimeError):
                        run.smoke()
                    self.assertFalse(calls)
                cluster.side_effect = [namespace, json.dumps({"items": ready})]
                self.assertTrue(run.smoke()["cross_tenant_denial"])
                self.assertIn(namespace, cluster.call_args.args[0])
                self.assertEqual(
                    {url.split("/")[2] for url in calls},
                    {
                        "core.example.invalid",
                        "web.example.invalid",
                        "oidc.example.invalid",
                    },
                )
