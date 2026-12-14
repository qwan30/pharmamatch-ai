import json
import re
import runpy
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def config(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


class Configuration(unittest.TestCase):
    def test_operator_log_omits_payload_and_per_entity_labels(self):
        notification = runpy.run_path(str(ROOT / "alerts/log.py"))["notification"]
        alert = {
            "commonLabels": {
                "alertname": "ApiErrorRatio",
                "severity": "critical",
                "actor_id": "sensitive",
            },
            "status": "firing",
            "commonAnnotations": {"details": "sensitive"},
            "alerts": [{"labels": {"tenant_id": "sensitive"}}],
        }
        self.assertEqual(
            notification(alert),
            {"alert": "ApiErrorRatio", "severity": "critical", "status": "firing"},
        )
        alert["commonLabels"]["alertname"] = "invalid\nsynthetic"
        with self.assertRaises(ValueError):
            notification(alert)

    def test_alert_coverage(self):
        groups = config("alerts/rules.yaml")["groups"]
        required, telemetry = groups
        expected = {
            "ApiErrorRatio",
            "PendingJobTooOld",
            "DeadLetterJob",
            "LeaseExpirationsRising",
            "OutboxLag",
            "IndexStale",
            "ProviderErrors",
            "BudgetNearlyExhausted",
            "StockMismatch",
            "TenantDenials",
            "DatabaseDiskPressure",
            "BackupFailed",
            "PolicyRegression",
        }
        rules = required["rules"]
        self.assertEqual({rule["alert"] for rule in rules}, expected)
        self.assertEqual(len(rules), len(expected))
        self.assertIn("up{", telemetry["rules"][0]["expr"])
        for rule in rules + telemetry["rules"]:
            self.assertNotRegex(rule["expr"], "tenant_id|actor_id|user_id|document_id")
            self.assertIn(rule["labels"]["severity"], ("warning", "critical"))
            self.assertTrue(
                (ROOT.parents[1] / rule["annotations"]["runbook"]).is_file()
            )
        fixtures = config("tests/alerts.yaml")["tests"]
        exercised = {
            test["alertname"]
            for fixture in fixtures
            for test in fixture["alert_rule_test"]
            if test.get("exp_alerts")
        }
        self.assertEqual(exercised, expected | {"TraceDeliveryStalled"})

    def test_provisioned_dashboards(self):
        sources = config("grafana/datasources/local.yaml")["datasources"]
        self.assertEqual({s["uid"] for s in sources}, {"pm-metrics", "pm-traces"})
        files = list((ROOT / "dashboards").glob("*.json"))
        self.assertEqual(len(files), 6)
        identifiers = set()
        for path in files:
            dashboard = json.loads(path.read_text(encoding="utf-8"))
            identifiers.add(dashboard["uid"])
            self.assertGreaterEqual(len(dashboard["panels"]), 3)
            for panel in dashboard["panels"]:
                self.assertEqual(panel["datasource"]["uid"], "pm-metrics")
                for target in panel["targets"]:
                    self.assertTrue(target["expr"])
                    self.assertNotRegex(
                        target["expr"], "tenant_id|actor_id|document_id"
                    )
        self.assertEqual(len(identifiers), 6)

    def test_network_and_redaction(self):
        services = config("compose.yaml")["services"]
        for service in services.values():
            self.assertNotIn(":latest", service["image"])
            for port in service.get("ports", []):
                self.assertTrue(port.startswith("127.0.0.1:"))
        collector = config("collector/config.yaml")
        for signal, pipeline in collector["service"]["pipelines"].items():
            processors = pipeline["processors"]
            self.assertLess(
                processors.index("transform/privacy"), processors.index("batch")
            )
            policy = collector["processors"]["transform/privacy"]
            self.assertEqual(policy["error_mode"], "propagate")
            self.assertIn("keep_keys", str(policy[signal[:-1] + "_statements"]))
        self.assertEqual(collector["exporters"]["debug"]["verbosity"], "basic")
        prom = config("prometheus.yaml")
        self.assertTrue(prom["alerting"]["alertmanagers"])
        for job in prom["scrape_configs"]:
            for group in job["static_configs"]:
                for target in group["targets"]:
                    hostname = re.sub("^http://", "", target).split(":")[0]
                    self.assertIn(
                        hostname, set(services) | {"keycloak", "ai", "dispatcher"}
                    )
