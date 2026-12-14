import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from infra.observability import snapshot


class SnapshotTests(unittest.TestCase):
    @patch.dict("os.environ", {"DOCKER_HOST": "tcp://example.invalid:2375"})
    def test_no_remote_context(self):
        with self.assertRaises(ValueError):
            snapshot.local_engine()

    @patch.object(snapshot, "local_engine", return_value="unix:///var/run/docker.sock")
    @patch.object(snapshot, "docker")
    def test_resource_labels_are_bounded(self, docker, engine):
        stats = "".join(
            f"pmwp01-{service}-1 125.00% 5.00%\n" for service in snapshot.SERVICES
        )
        disk = "device 1100 250 750 25% /data"
        docker.side_effect = [disk, stats, disk, stats.splitlines()[0]]
        points = snapshot.resources()
        engine.assert_called_once()
        self.assertEqual(
            {call.args[0] for call in docker.call_args_list}, {engine.return_value}
        )
        self.assertEqual(points[0], ("db_disk_used_ratio", 0.25, {}))
        self.assertIn(("pm_container_cpu_cores", 1.25, {"service": "core"}), points)
        self.assertIn(("pm_container_memory_ratio", 0.05, {"service": "web"}), points)
        self.assertEqual(len(snapshot.metrics(points)), 3)
        with self.assertRaises(ValueError):
            snapshot.resources()

    @patch.object(snapshot, "verified_manifest")
    def test_evaluation_keeps_development_scope(self, verified):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(snapshot, "ROOT", root))
        path = root / "artifacts/eval/comparison/test-fixture/manifest.json"
        path.parent.mkdir(parents=True)
        path.touch()
        data = {
            "suite": "matching-comparison",
            "split": "test",
            "top_k": 10,
            "decision_paths": {
                "VERIFIED_IDENTIFIER": {
                    "precision": 1,
                    "errors": 0,
                    "decisions": 20,
                    "independent_components": 2,
                    "component_failures": 0,
                    "cp95_lower": 0.22,
                }
            },
            "variants": {"hybrid_rerank_gates": {"overall": {"recall_at_k": 0.7}}},
        }
        verified.return_value = json.dumps(data).encode()
        points = snapshot.evaluation(path)
        self.assertIn(
            (
                "eval_match_recall_at_10_ratio",
                0.7,
                {"split": "test", "branch": "hybrid_rerank_gates"},
            ),
            points,
        )
        self.assertNotIn("calibrated", str(points))
        data["decision_paths"]["VERIFIED_IDENTIFIER"].update(
            precision=99 / 199,
            decisions=199,
            errors=100,
            independent_components=100,
            component_failures=1,
            cp95_lower=0.953,
        )
        verified.return_value = json.dumps(data).encode()
        self.assertEqual(snapshot.evaluation(path)[-1][1], 0.953)
        for change in ({"top_k": 20}, {"split": "private"}, {"suite": "other"}):
            verified.return_value = json.dumps(data | change).encode()
            with self.assertRaises(ValueError):
                snapshot.evaluation(path)
        verified.side_effect = ValueError("invalid checksum")
        with self.assertRaisesRegex(ValueError, "checksum"):
            snapshot.evaluation(path)

    def test_invalid_samples(self):
        for value in (-1, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                snapshot.sample("measurement", value)
