import unittest

from scripts.load.profile import schedule
from scripts.load.report import summarize


def fixture():
    host = {
        "profile": "full",
        "schedule": schedule("full"),
        "exit_code": 0,
        "started": "2026-01-01T00:00:00+00:00",
        "finished": "2026-01-01T00:45:36+00:00",
        "resource_samples": [{"queued": {"scan": 0, "extract": 1}}],
    }
    metrics = {
        "invalid_reads": {"values": {"passes": 0, "fails": 20000}},
        "http_req_failed": {"values": {"passes": 0}},
        "rate_limited": {"values": {"count": 0}},
    }
    for stage in host["schedule"][1:]:
        for path in ("catalog_skus", "purchase_orders", "inventory_stock"):
            name = stage["name"] + "_" + path
            metrics[name] = {
                "values": {
                    "count": 1300,
                    "med": 18,
                    "p(95)": 30,
                    "p(99)": 45,
                    "max": 65,
                }
            }
            metrics[name + "_samples"] = {"values": {"count": 1300}}
    return host, metrics


class Report(unittest.TestCase):
    def test_separates_valid_reads_from_invalid_events(self):
        host, metrics = fixture()
        report = summarize(host, metrics)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["valid_reads_including_warmup"], 20000)
        self.assertEqual(report["peak_sampled_queued"], 1)
        metrics["invalid_reads"]["values"]["passes"] = 1
        self.assertEqual(summarize(host, metrics)["status"], "FAIL")

    def test_p95_counts_exit_and_duration_are_required(self):
        for key, value in (("p(95)", 301), ("count", 1), ("p(95)", float("nan"))):
            host, metrics = fixture()
            metrics["soak_inventory_stock"]["values"][key] = value
            self.assertEqual(summarize(host, metrics)["status"], "FAIL")
        host, metrics = fixture()
        host["exit_code"] = 99
        self.assertEqual(summarize(host, metrics)["status"], "FAIL")
        host, metrics = fixture()
        host["finished"] = host["started"]
        self.assertEqual(summarize(host, metrics)["status"], "FAIL")

    def test_refuses_partial_profiles(self):
        host, metrics = fixture()
        host["schedule"].pop()
        with self.assertRaises(ValueError):
            summarize(host, metrics)

    def test_warmup_and_ramps_must_have_observations(self):
        for stage in ("ramp_5", "ramp_20"):
            host, metrics = fixture()
            metrics[stage + "_purchase_orders"]["values"]["count"] = 0
            self.assertEqual(summarize(host, metrics)["status"], "FAIL")
        host, metrics = fixture()
        metrics["invalid_reads"]["values"]["fails"] = 15 * 1300
        self.assertEqual(summarize(host, metrics)["status"], "FAIL")
