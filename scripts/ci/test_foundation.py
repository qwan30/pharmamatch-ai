from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import unittest

from preflight import EXPECTED_VERIFY_FEATURES, _detect_manifests
from verify_plan_and_cicd import check_original_user_files, check_preflight_self_test

ROOT = Path(__file__).resolve().parents[2]


class FoundationChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.directory = self.base / ".agents/skills/verify-pharmamatch"

    def put(self, name, contents="fixture"):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")

    def partial(self):
        self.put("Makefile", "up:\nmigrate:\nseed:\ndown:\neval:\ndataset:\n")
        self.put(self.directory / "package.json", '{"scripts":{"verify":"tsx scripts/verify.ts"}}')
        self.put(self.directory / "scripts/verify.ts")
        self.put(self.directory / "SKILL.md")
        self.put(self.directory / "pnpm-lock.yaml")
        for card in EXPECTED_VERIFY_FEATURES:
            self.put(self.directory / "features" / card)

    def test_no_manifest_never_means_all(self):
        self.partial()
        flags, errors = _detect_manifests(self.base)
        self.assertTrue(errors)
        self.assertFalse(flags["has_verify_skill"])

    def test_only_declared_scopes(self):
        self.partial()
        manifest = self.directory / "manifest.json"
        feature = "auth-and-tenant-isolation"
        for names, scopes in [([feature], {}), (["other"], {"other": "full"}),
                              ([feature, feature], {feature: "wp01-foundation"})]:
            self.put(manifest, json.dumps(dict(enabled_features=names, scopes=scopes, full_ready=False)))
            self.assertTrue(_detect_manifests(self.base)[1], names)

    def test_deleted_entrypoint_with_helpers(self):
        self.partial()
        for file in ["services/ai/pyproject.toml", "datasets/manifests/smoke.json",
                     "evaluation/configs/smoke.yaml", "evaluation/scripts/metrics.py"]:
            self.put(file)
        self.assertFalse(_detect_manifests(self.base)[0]["has_eval_smoke"])

    def test_draft_matches_discovery(self):
        self.partial()
        shutil.copytree(ROOT / "scripts/ci", self.base / "scripts/ci", ignore=shutil.ignore_patterns("__pycache__"))
        for name in ["services/ai/pyproject.toml", "datasets/manifests/smoke.json", "evaluation/scripts/run_eval.py"]:
            self.put(name)
        for level in ["partial", "smoke", "full"]:
            names = [x[3:-3] for x in EXPECTED_VERIFY_FEATURES]
            if level != "full":
                names = names[:1]
            scopes = dict.fromkeys(names, "full" if level == "full" else "wp01-foundation")
            self.put(self.directory / "manifest.json", json.dumps(dict(enabled_features=names, scopes=scopes, full_ready=level=="full")))
            if level == "smoke":
                self.put("evaluation/configs/smoke.yaml")
            if level == "full":
                self.put("Makefile", (self.base / "Makefile").read_text() + "eval-sealed:\n")
                self.put("evaluation/scripts/run_sealed.py")
                self.put("evaluation/configs/release.yaml")
                self.put("datasets/manifests/frozen-test.sha256")
            report = check_preflight_self_test(self.base)
            self.assertEqual(report["errors"], [], level + str(report["errors"]))

    def test_duplicate_does_not_replace_original(self):
        name = "scripts/ci/original-inputs.sha256"
        entries = (ROOT / name).read_text(encoding="utf-8").splitlines()
        entries[0] = entries[1]
        self.put(name, "\n".join(entries))
        for entry in entries:
            path = entry.split("  ")[1]
            (self.base / path).parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / path, self.base / path)
        self.assertEqual(check_original_user_files(self.base)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
