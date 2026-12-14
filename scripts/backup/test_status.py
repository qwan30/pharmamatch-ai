import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.backup import run


class BackupStatus(unittest.TestCase):
    def test_snapshot_time_only_after_success(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            with patch.object(run, "capture", return_value={"path": "synthetic"}):
                run.capture_with_status(directory / "snapshot", directory / "metrics")
            marker = directory / "metrics" / "backup"
            self.assertGreater(int(marker.read_text()), 0)
            with (
                patch.object(run, "capture", side_effect=ValueError("failed")),
                self.assertRaises(ValueError),
            ):
                run.capture_with_status(directory / "snapshot", directory / "metrics")
            self.assertEqual(marker.read_text(), "0")
            self.assertEqual(list(marker.parent.iterdir()), [marker])

    def test_status_failure_does_not_mask_snapshot_error(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "file"
            file.touch()
            with (
                patch.object(run, "capture", side_effect=ValueError("snapshot")),
                self.assertRaisesRegex(ValueError, "snapshot"),
            ):
                run.capture_with_status(Path(folder), file)
