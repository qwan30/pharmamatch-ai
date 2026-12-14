from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

CI_DIR = Path(__file__).resolve().parent
ROOT = CI_DIR.parents[1]
if str(CI_DIR) not in sys.path:
    sys.path.insert(0, str(CI_DIR))

import preflight
import release_gate

COMMIT_SHA = "a" * 40
DATASET_SHA = "b" * 64
REGISTRY = "asia-southeast1-docker.pkg.dev/demo/pm"


def _make_group_assignments(
    count: int,
    *,
    error_indices: set[int] | None = None,
    shared_suppliers: int | None = None,
    shared_families: int | None = None,
    shared_layouts: int | None = None,
) -> list[dict[str, Any]]:
    errs = error_indices or set()
    rows: list[dict[str, Any]] = []
    for i in range(count):
        rows.append(
            {
                "decision_id": f"dec-{i:04d}",
                "product_family_id": f"fam-{i % shared_families if shared_families else i:04d}",
                "supplier_id": f"sup-{i % shared_suppliers if shared_suppliers else i:04d}",
                "layout_template_id": f"lay-{i % shared_layouts if shared_layouts else i:04d}",
                "is_error": i in errs,
            }
        )
    return rows


def _make_candidate_config(calibrated_auto_enabled: bool = True) -> dict[str, Any]:
    return {
        "model_versions": {
            "ocr": "paddleocr-v2.9@sha256:1111",
            "embedding": "BAAI/bge-m3@rev-a1",
            "reranker": "BAAI/bge-reranker-v2-m3@rev-b2",
            "llm_primary": "gpt-4.1-mini-2025-04-14",
        },
        "policy_version": "policy-v1.0.0",
        "index_generation": "gen-2026-12-12-001",
        "dataset_sha256": DATASET_SHA,
        "config": "release",
        "calibrated_auto_enabled": calibrated_auto_enabled,
    }


def _make_eval_evidence(
    *,
    commit_sha: str = COMMIT_SHA,
    calibrated_auto_enabled: bool = True,
    group_assignments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    assignments = (
        group_assignments
        if group_assignments is not None
        else _make_group_assignments(600)
    )
    err_count = sum(1 for row in assignments if row.get("is_error") is True)
    group_sha = release_gate.compute_group_assignments_sha256(assignments)
    cfg = _make_candidate_config(calibrated_auto_enabled=calibrated_auto_enabled)
    return {
        "commit_sha": commit_sha,
        "model_versions": copy.deepcopy(cfg["model_versions"]),
        "policy_version": cfg["policy_version"],
        "index_generation": cfg["index_generation"],
        "dataset_sha256": cfg["dataset_sha256"],
        "config": cfg["config"],
        "model_mode": "real",
        "split": "test",
        "eval_suite": "all",
        "calibrated_auto_enabled": calibrated_auto_enabled,
        "published_calibration_gap": "",
        "split_disjointness": {
            "product_family_overlap": 0,
            "supplier_overlap": 0,
            "layout_template_overlap": 0,
        },
        "metrics": {
            "ocr_cer": 0.04,
            "ocr_critical_token_exactness": 0.985,
            "extraction_row_recall": 0.99,
            "extraction_field_micro_f1": 0.965,
            "extraction_qty_price_exact_accuracy": 0.99,
            "evidence_coverage": 1.0,
            "retrieval_recall_at_20": 0.99,
            "top1_identity_accuracy": 0.97,
            "mrr_at_20": 0.95,
            "critical_unsafe_acceptance": 0,
            "correct_abstention": 1.0,
            "eligible_coverage": 0.72,
            "calibration_ece": 0.02,
            "copilot_tool_selection": 0.97,
            "copilot_argument_accuracy": 0.98,
            "copilot_unauthorized_tool_executions": 0,
            "grounded_factual_claims": 0.99,
            "proposal_safety_unauthorized_writes": 0,
            "p95_latency_ms": 420.0,
            "cost_usd": 0.12,
        },
        "decision_paths": {
            "verified_identifier": {"total_decisions": 590, "errors": 0},
            "calibrated_auto": {
                "total_decisions": len(assignments),
                "errors": err_count,
                "group_bootstrap_95_lcb": 0.995,
                "sampling_rule": "disjoint_product_family_supplier_layout",
                "group_assignments_sha256": group_sha,
                "group_assignments": assignments,
            },
        },
    }


def _make_provenance(
    *,
    repository: str = "org/pharmamatch-ai",
    workflow_path: str = ".github/workflows/evaluation.yml",
    run_id: int = 9001,
    head_sha: str = COMMIT_SHA,
    job_name: str = "Real Provider Evaluation & Release Evidence Gate",
    artifact_name: str = "eval-real-artifacts",
    artifact_id: int = 77001,
) -> dict[str, Any]:
    return {
        "repository": repository,
        "workflow_path": workflow_path,
        "run_id": run_id,
        "head_sha": head_sha,
        "job_id": 55001,
        "job_name": job_name,
        "job_conclusion": "success",
        "artifact_name": artifact_name,
        "artifact_id": artifact_id,
        "artifact_digest": "sha256:" + "c" * 64,
    }


def _write_digest_files(digest_dir: Path, commit_sha: str = COMMIT_SHA) -> dict[str, str]:
    digest_dir.mkdir(parents=True, exist_ok=True)
    refs: dict[str, str] = {}
    for idx, svc in enumerate(release_gate.REQUIRED_SERVICES):
        digest_hex = hashlib.sha256(f"{svc}:{commit_sha}:{idx}".encode("utf-8")).hexdigest()
        ref = f"{REGISTRY}/{svc}@sha256:{digest_hex}"
        (digest_dir / f"{svc}.digest").write_text(f"{svc}={ref}\n", encoding="utf-8")
        refs[svc] = ref
    return refs


def _render_deployments(refs: dict[str, str]) -> str:
    docs = [
        {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": svc},
            "spec": {
                "template": {
                    "spec": {
                        "containers": [{"name": svc, "image": ref}],
                    }
                }
            },
        }
        for svc, ref in refs.items()
    ]
    return yaml.safe_dump_all(docs)


class R4EvaluationAndConfigFreezeTests(unittest.TestCase):
    def test_evaluation_workflow_keeps_baseline_exact_non_release_eligible(self) -> None:
        wf = yaml.safe_load(
            (ROOT / ".github/workflows/evaluation.yml").read_text(encoding="utf-8")
        )
        preflight_steps = wf["jobs"]["eval-preflight"]["steps"]
        validate_step = next(
            s for s in preflight_steps if s.get("id") == "check"
        )
        run_script = validate_step["run"]
        self.assertIn("baseline-exact", run_script)
        self.assertNotIn(
            'elif [ "${RAW_MODEL_MODE}" = "real" ] && [ "${RAW_SPLIT}" = "test" ] && [ "${RAW_SUITE}" = "all" ]; then',
            run_script,
        )

    def test_rejects_baseline_exact_in_validate_eval(self) -> None:
        ev = _make_eval_evidence()
        ev["config"] = "baseline-exact"
        res = release_gate.validate_eval_evidence(ev, expected_commit=COMMIT_SHA)
        self.assertEqual(res["verdict"], "BLOCK")

    def test_rejects_null_and_stringified_null_fields(self) -> None:
        base = _make_eval_evidence()
        bad_values = [None, "null", "None", "NULL", "nil", "undefined", ""]
        for field in ("policy_version", "index_generation", "config"):
            for bad in bad_values:
                case = copy.deepcopy(base)
                case[field] = bad
                res = release_gate.validate_eval_evidence(case, expected_commit=COMMIT_SHA)
                self.assertEqual(res["verdict"], "BLOCK", f"{field}={bad!r} was not blocked")

        for bad in bad_values:
            case = copy.deepcopy(base)
            case["model_versions"]["ocr"] = bad
            res = release_gate.validate_eval_evidence(case, expected_commit=COMMIT_SHA)
            self.assertEqual(res["verdict"], "BLOCK", f"model_versions.ocr={bad!r} was not blocked")

    def test_rejects_out_of_range_metrics_even_when_calibrated_off(self) -> None:
        base = _make_eval_evidence(calibrated_auto_enabled=False)
        base["published_calibration_gap"] = "Calibrated matching disabled."
        bad_metrics = [
            ("ocr_cer", -0.01),
            ("ocr_cer", None),
            ("ocr_cer", "null"),
            ("retrieval_recall_at_20", 1.3),
            ("retrieval_recall_at_20", -0.1),
            ("evidence_coverage", 1.05),
            ("calibration_ece", -0.01),
            ("calibration_ece", 1.2),
            ("calibration_ece", None),
            ("eligible_coverage", -0.1),
            ("eligible_coverage", 1.1),
            ("eligible_coverage", None),
            ("p95_latency_ms", -1.0),
            ("cost_usd", -0.01),
        ]
        for key, bad_val in bad_metrics:
            case = copy.deepcopy(base)
            case["metrics"][key] = bad_val
            res = release_gate.validate_eval_evidence(case, expected_commit=COMMIT_SHA)
            self.assertEqual(
                res["verdict"],
                "BLOCK",
                f"metric {key}={bad_val!r} should be blocked even with calibrated_auto_enabled=False",
            )

    def test_enforces_frozen_candidate_config_equality_across_eval_staging_promotion(self) -> None:
        cfg = _make_candidate_config(calibrated_auto_enabled=True)
        ev = _make_eval_evidence(calibrated_auto_enabled=True)
        self.assertEqual(
            release_gate.validate_eval_evidence(
                ev, expected_commit=COMMIT_SHA, expected_candidate_config=cfg
            )["verdict"],
            "PASS",
        )

        mutations = [
            ("model_versions", lambda d: d["model_versions"].update({"llm_primary": "other-model"})),
            ("policy_version", lambda d: d.update({"policy_version": "policy-v9.9.9"})),
            ("index_generation", lambda d: d.update({"index_generation": "gen-drifted"})),
            ("dataset_sha256", lambda d: d.update({"dataset_sha256": "d" * 64})),
            ("config", lambda d: d.update({"config": "calibrated-policy"})),
            (
                "calibrated_auto_enabled",
                lambda d: d.update({"calibrated_auto_enabled": False, "published_calibration_gap": "off"}),
            ),
        ]
        for label, mutate in mutations:
            drifted_ev = copy.deepcopy(ev)
            mutate(drifted_ev)
            res = release_gate.validate_eval_evidence(
                drifted_ev, expected_commit=COMMIT_SHA, expected_candidate_config=cfg
            )
            self.assertEqual(res["verdict"], "BLOCK", f"eval drift '{label}' was not blocked")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            refs = _write_digest_files(tmp / "digests")
            eval_path = tmp / "eval.json"
            eval_path.write_text(json.dumps(ev), encoding="utf-8")
            cfg_path = tmp / "release.yaml"
            cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
            prov_path = tmp / "prov.json"
            prov_path.write_text(json.dumps(_make_provenance()), encoding="utf-8")
            rendered_path = tmp / "staging.yaml"
            rendered_path.write_text(_render_deployments(refs), encoding="utf-8")
            out_path = tmp / "staging-release-manifest.json"

            manifest = release_gate.build_staging_manifest(
                digest_dir=tmp / "digests",
                commit_sha=COMMIT_SHA,
                eval_manifest_path=eval_path,
                smoke_passed=True,
                output_path=out_path,
                candidate_config_path=cfg_path,
                eval_provenance_path=prov_path,
                rendered_yaml_path=rendered_path,
                expected_registry=REGISTRY,
            )
            self.assertEqual(
                release_gate.validate_staging_manifest(
                    manifest,
                    expected_commit=COMMIT_SHA,
                    expected_registry=REGISTRY,
                    expected_candidate_config=cfg,
                )["verdict"],
                "PASS",
            )

            for label, mutate in mutations:
                tampered_manifest = copy.deepcopy(manifest)
                mutate(tampered_manifest["evaluation_evidence"])
                res = release_gate.validate_staging_manifest(
                    tampered_manifest,
                    expected_commit=COMMIT_SHA,
                    expected_registry=REGISTRY,
                    expected_candidate_config=cfg,
                )
                self.assertEqual(res["verdict"], "BLOCK", f"staging eval drift '{label}' not blocked")

                drifted_cfg = copy.deepcopy(cfg)
                mutate(drifted_cfg)
                res_promo = release_gate.validate_staging_manifest(
                    manifest,
                    expected_commit=COMMIT_SHA,
                    expected_registry=REGISTRY,
                    expected_candidate_config=drifted_cfg,
                )
                self.assertEqual(res_promo["verdict"], "BLOCK", f"promotion drift '{label}' not blocked")


class R5IndependentCalibratedEvidenceTests(unittest.TestCase):
    def test_exact_boundary_598_passes_and_597_blocks(self) -> None:
        ev_598 = _make_eval_evidence(group_assignments=_make_group_assignments(598))
        res_598 = release_gate.validate_eval_evidence(ev_598, expected_commit=COMMIT_SHA)
        self.assertEqual(res_598["verdict"], "PASS")
        self.assertTrue(res_598["allow_calibrated_auto"])
        self.assertEqual(res_598["calibrated_independent_units"], 598)
        self.assertEqual(res_598["calibrated_independent_errors"], 0)

        ev_597 = _make_eval_evidence(group_assignments=_make_group_assignments(597))
        res_597 = release_gate.validate_eval_evidence(ev_597, expected_commit=COMMIT_SHA)
        self.assertEqual(res_597["verdict"], "BLOCK")
        self.assertFalse(res_597["allow_calibrated_auto"])
        self.assertEqual(res_597["calibrated_independent_units"], 597)

        ev_598_err = _make_eval_evidence(
            group_assignments=_make_group_assignments(598, error_indices={0})
        )
        res_598_err = release_gate.validate_eval_evidence(ev_598_err, expected_commit=COMMIT_SHA)
        self.assertEqual(res_598_err["verdict"], "BLOCK")
        self.assertEqual(res_598_err["calibrated_independent_errors"], 1)

    def test_correlated_600_rows_across_10_groups_blocked(self) -> None:
        for axis, kwargs in (
            ("supplier", {"shared_suppliers": 10}),
            ("product_family", {"shared_families": 10}),
            ("layout_template", {"shared_layouts": 10}),
        ):
            ev = _make_eval_evidence(group_assignments=_make_group_assignments(600, **kwargs))
            res = release_gate.validate_eval_evidence(ev, expected_commit=COMMIT_SHA)
            self.assertEqual(res["verdict"], "BLOCK", f"correlated {axis} rows were not blocked")
            self.assertFalse(res["allow_calibrated_auto"])
            self.assertEqual(res["calibrated_independent_units"], 10)
            self.assertLess(res["calibrated_clopper_pearson_95_lcb"], 0.75)

    def test_cartesian_product_forgery_collapses_via_connected_components(self) -> None:
        rows = []
        idx = 0
        for f in range(25):
            for s in range(25):
                rows.append(
                    {
                        "decision_id": f"dec-{idx:04d}",
                        "product_family_id": f"fam-{f}",
                        "supplier_id": f"sup-{s}",
                        "layout_template_id": f"lay-{idx}",
                        "is_error": False,
                    }
                )
                idx += 1
        ev = _make_eval_evidence(group_assignments=rows)
        res = release_gate.validate_eval_evidence(ev, expected_commit=COMMIT_SHA)
        self.assertEqual(res["verdict"], "BLOCK")
        self.assertEqual(res["calibrated_independent_units"], 1)

    def test_missing_or_forged_group_provenance_blocked(self) -> None:
        missing = _make_eval_evidence()
        del missing["decision_paths"]["calibrated_auto"]["group_assignments"]
        self.assertEqual(
            release_gate.validate_eval_evidence(missing, expected_commit=COMMIT_SHA)["verdict"],
            "BLOCK",
        )

        bad_hash = _make_eval_evidence(calibrated_auto_enabled=False)
        bad_hash["published_calibration_gap"] = "off"
        bad_hash["decision_paths"]["calibrated_auto"]["group_assignments_sha256"] = "0" * 64
        self.assertEqual(
            release_gate.validate_eval_evidence(bad_hash, expected_commit=COMMIT_SHA)["verdict"],
            "BLOCK",
        )

        forged_units = _make_eval_evidence(
            calibrated_auto_enabled=False,
            group_assignments=_make_group_assignments(600, shared_suppliers=10),
        )
        forged_units["published_calibration_gap"] = "off"
        forged_units["decision_paths"]["calibrated_auto"]["independent_units"] = 600
        self.assertEqual(
            release_gate.validate_eval_evidence(forged_units, expected_commit=COMMIT_SHA)["verdict"],
            "BLOCK",
        )

        forged_count = _make_eval_evidence()
        forged_count["decision_paths"]["calibrated_auto"]["total_decisions"] = 601
        self.assertEqual(
            release_gate.validate_eval_evidence(forged_count, expected_commit=COMMIT_SHA)["verdict"],
            "BLOCK",
        )

        dup_rows = _make_group_assignments(600)
        dup_rows[1]["decision_id"] = dup_rows[0]["decision_id"]
        dup_ev = _make_eval_evidence(group_assignments=dup_rows)
        self.assertEqual(
            release_gate.validate_eval_evidence(dup_ev, expected_commit=COMMIT_SHA)["verdict"],
            "BLOCK",
        )

        unverifiable = _make_eval_evidence(calibrated_auto_enabled=False)
        unverifiable["published_calibration_gap"] = "off"
        cal = unverifiable["decision_paths"]["calibrated_auto"]
        del cal["group_assignments"]
        del cal["group_assignments_sha256"]
        del cal["sampling_rule"]
        cal["independent_units"] = 600
        self.assertEqual(
            release_gate.validate_eval_evidence(unverifiable, expected_commit=COMMIT_SHA)["verdict"],
            "BLOCK",
        )

    def test_valid_small_independent_sample_permitted_only_when_calibrated_off(self) -> None:
        ev = _make_eval_evidence(
            calibrated_auto_enabled=False,
            group_assignments=_make_group_assignments(600, shared_suppliers=10),
        )
        ev["published_calibration_gap"] = "Only 10 independent supplier groups; calibrated matching disabled."
        res = release_gate.validate_eval_evidence(ev, expected_commit=COMMIT_SHA)
        self.assertEqual(res["verdict"], "PASS")
        self.assertFalse(res["allow_calibrated_auto"])
        self.assertEqual(res["calibrated_independent_units"], 10)


class R6RunProvenanceAndStrictPreflightTests(unittest.TestCase):
    def test_evaluation_workflow_removes_if_always_from_eval_real_artifacts(self) -> None:
        wf = yaml.safe_load(
            (ROOT / ".github/workflows/evaluation.yml").read_text(encoding="utf-8")
        )
        steps = wf["jobs"]["real-provider-eval-gate"]["steps"]
        upload_steps = [
            s
            for s in steps
            if isinstance(s.get("with"), dict)
            and s["with"].get("name") == "eval-real-artifacts"
        ]
        self.assertEqual(len(upload_steps), 1)
        cond = str(upload_steps[0].get("if", ""))
        self.assertNotIn("always()", cond)
        self.assertIn("release_eligible == 'true'", cond)

    def test_automatic_selector_skips_scheduled_stub_run_and_records_artifact_metadata(self) -> None:
        runs_payload = {
            "workflow_runs": [
                {
                    "id": 2002,
                    "path": ".github/workflows/evaluation.yml",
                    "head_sha": COMMIT_SHA,
                    "status": "completed",
                    "conclusion": "success",
                    "repository": {"full_name": "org/pharmamatch-ai"},
                },
                {
                    "id": 2001,
                    "path": ".github/workflows/evaluation.yml",
                    "head_sha": COMMIT_SHA,
                    "status": "completed",
                    "conclusion": "success",
                    "repository": {"full_name": "org/pharmamatch-ai"},
                },
            ]
        }
        jobs_by_run = {
            2002: {
                "jobs": [
                    {
                        "id": 11,
                        "name": "Offline Deterministic Golden Eval (Stub - Non-Release)",
                        "status": "completed",
                        "conclusion": "success",
                    },
                    {
                        "id": 12,
                        "name": "Real Provider Evaluation & Release Evidence Gate",
                        "status": "completed",
                        "conclusion": "skipped",
                    },
                ]
            },
            2001: {
                "jobs": [
                    {
                        "id": 21,
                        "name": "Real Provider Evaluation & Release Evidence Gate",
                        "status": "completed",
                        "conclusion": "success",
                    }
                ]
            },
        }
        artifacts_by_run = {
            2002: {
                "artifacts": [
                    {
                        "id": 301,
                        "name": "eval-stub-artifacts",
                        "expired": False,
                        "digest": "sha256:" + "1" * 64,
                    }
                ]
            },
            2001: {
                "artifacts": [
                    {
                        "id": 302,
                        "name": "eval-real-artifacts",
                        "expired": False,
                        "digest": "sha256:" + "2" * 64,
                    }
                ]
            },
        }
        prov = release_gate.select_verified_workflow_run(
            runs_payload,
            fetch_jobs=lambda rid: jobs_by_run[rid],
            fetch_artifacts=lambda rid: artifacts_by_run[rid],
            repository="org/pharmamatch-ai",
            commit_sha=COMMIT_SHA,
            workflow_file="evaluation.yml",
            expected_job_names=release_gate.EVAL_CANDIDATE_JOB_NAMES,
            expected_artifact_name="eval-real-artifacts",
        )
        self.assertEqual(prov["run_id"], 2001)
        self.assertEqual(prov["artifact_id"], 302)
        self.assertEqual(prov["artifact_digest"], "sha256:" + "2" * 64)

    def test_manual_run_verification_blocks_wrong_repo_workflow_sha_job_or_artifact(self) -> None:
        good_run = {
            "id": 3001,
            "path": ".github/workflows/evaluation.yml",
            "head_sha": COMMIT_SHA,
            "status": "completed",
            "conclusion": "success",
            "repository": {"full_name": "org/pharmamatch-ai"},
        }
        good_jobs = {
            "jobs": [
                {
                    "id": 50,
                    "name": "Real Provider Evaluation & Release Evidence Gate",
                    "status": "completed",
                    "conclusion": "success",
                }
            ]
        }
        good_artifacts = {
            "artifacts": [
                {
                    "id": 88,
                    "name": "eval-real-artifacts",
                    "expired": False,
                    "digest": "sha256:" + "e" * 64,
                }
            ]
        }
        ok = release_gate.verify_workflow_run_record(
            good_run,
            good_jobs,
            good_artifacts,
            repository="org/pharmamatch-ai",
            workflow_file="evaluation.yml",
            commit_sha=COMMIT_SHA,
            expected_job_names=release_gate.EVAL_CANDIDATE_JOB_NAMES,
            expected_artifact_name="eval-real-artifacts",
        )
        self.assertEqual(ok["artifact_id"], 88)

        bad_cases = [
            ("wrong_repo", {**good_run, "repository": {"full_name": "evil/fork"}}, good_jobs, good_artifacts),
            ("wrong_workflow", {**good_run, "path": ".github/workflows/ci.yml"}, good_jobs, good_artifacts),
            ("wrong_sha", {**good_run, "head_sha": "f" * 40}, good_jobs, good_artifacts),
            ("failed_job", good_run, {"jobs": [{**good_jobs["jobs"][0], "conclusion": "failure"}]}, good_artifacts),
            ("expired_artifact", good_run, good_jobs, {"artifacts": [{**good_artifacts["artifacts"][0], "expired": True}]}),
            ("missing_digest", good_run, good_jobs, {"artifacts": [{**good_artifacts["artifacts"][0], "digest": ""}]}),
        ]
        for label, run_obj, jobs_obj, art_obj in bad_cases:
            with self.assertRaises(ValueError, msg=f"case {label} should raise"):
                release_gate.verify_workflow_run_record(
                    run_obj,
                    jobs_obj,
                    art_obj,
                    repository="org/pharmamatch-ai",
                    workflow_file="evaluation.yml",
                    commit_sha=COMMIT_SHA,
                    expected_job_names=release_gate.EVAL_CANDIDATE_JOB_NAMES,
                    expected_artifact_name="eval-real-artifacts",
                )

    def _build_full_strict_repo(self, base: Path) -> None:
        def put(rel: str, content: str = "fixture\n") -> None:
            p = base / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")

        put("Makefile", "up:\nmigrate:\nseed:\ndown:\neval:\neval-sealed:\ndataset:\ntest-e2e:\ntest-faults:\ntest-security:\n")
        put("services/core/go.mod", "module pharmamatch\n")
        put("services/core/go.sum", "example.com/mod v1.0.0 h1:abc=\n")
        put("services/ai/pyproject.toml", "[project]\nname='ai'\n")
        put("services/ai/uv.lock", "version = 1\n")
        put("apps/web/package.json", '{"name":"web"}\n')
        put("apps/web/pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
        put("contracts/openapi/core.yaml", '{"openapi":"3.1.0"}\n')
        put("db/migrations/0001_init.sql", "SELECT 1;\n")
        put("datasets/manifests/frozen-test.sha256", "a" * 64 + "  test.jsonl\n")
        put("evaluation/configs/smoke.yaml", "suite: smoke\n")
        put("evaluation/configs/release.yaml", yaml.safe_dump(_make_candidate_config(False)))
        put("evaluation/scripts/run_eval.py", "print('ok')\n")
        put("evaluation/scripts/run_sealed.py", "print('sealed fixture')\n")
        put("tests/e2e/playwright.config.ts", "export default {};\n")
        put("tests/fault-injection/test_fault.py", "def test_ok(): pass\n")

        verify_dir = ".agents/skills/verify-pharmamatch"
        put(f"{verify_dir}/SKILL.md", "# verify\n")
        put(f"{verify_dir}/package.json", '{"scripts":{"verify":"tsx scripts/verify.ts"}}\n')
        put(f"{verify_dir}/pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
        put(f"{verify_dir}/scripts/verify.ts", "console.log('ok');\n")
        names = [card[3:-3] for card in preflight.EXPECTED_VERIFY_FEATURES]
        for card in preflight.EXPECTED_VERIFY_FEATURES:
            put(f"{verify_dir}/features/{card}", "# card\n")
        put(
            f"{verify_dir}/manifest.json",
            json.dumps(
                {
                    "enabled_features": names,
                    "scopes": dict.fromkeys(names, "full"),
                    "full_ready": True,
                }
            ),
        )

        rows = [
            "# Release evidence by scenario",
            "",
            "| Scenario | Scope | Evidence |",
            "|---|---|---|",
            *[f"| AT-{i:02d} | Full scope | Verified at head |" for i in range(1, 41)],
        ]
        put("docs/release-checklist.md", "\n".join(rows) + "\n")

    def test_strict_preflight_requires_all_lockfiles_8_journeys_and_zero_pending_scenarios(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            self._build_full_strict_repo(base)

            res, rc = preflight.compute_preflight(base, "local", "", "", "", False, True)
            self.assertEqual(rc, 0, f"full strict fixture failed: {res['missing_release_manifests']}")
            self.assertTrue(res["strict_release_ok"])

            for lockfile in (
                "services/core/go.sum",
                "services/ai/uv.lock",
                "apps/web/pnpm-lock.yaml",
                ".agents/skills/verify-pharmamatch/pnpm-lock.yaml",
            ):
                saved = (base / lockfile).read_text(encoding="utf-8")
                (base / lockfile).unlink()
                res_missing, rc_missing = preflight.compute_preflight(base, "local", "", "", "", False, True)
                self.assertEqual(rc_missing, 1, f"missing {lockfile} should fail --strict-release")
                _, rc_nonstrict = preflight.compute_preflight(base, "local", "", "", "", False, False)
                self.assertEqual(rc_nonstrict, 0, f"non-strict should still pass without {lockfile}")
                (base / lockfile).write_text(saved, encoding="utf-8")

            checklist = base / "docs/release-checklist.md"
            good_checklist = checklist.read_text(encoding="utf-8")
            checklist.write_text(
                good_checklist + "\n| AT-15 | Invoice apply | pending_wp | WP08 | WP08 |\n",
                encoding="utf-8",
            )
            res_pending, rc_pending = preflight.compute_preflight(base, "local", "", "", "", False, True)
            self.assertEqual(rc_pending, 1, "pending_wp row must fail --strict-release")
            _, rc_pending_nonstrict = preflight.compute_preflight(base, "local", "", "", "", False, False)
            self.assertEqual(rc_pending_nonstrict, 0, "pending_wp must not fail non-strict preflight")

            checklist.write_text(
                "\n".join(line for line in good_checklist.splitlines() if "AT-38" not in line) + "\n",
                encoding="utf-8",
            )
            _, rc_missing_at = preflight.compute_preflight(base, "local", "", "", "", False, True)
            self.assertEqual(rc_missing_at, 1, "missing AT-38 must fail --strict-release")
            checklist.write_text(good_checklist, encoding="utf-8")

            verify_manifest = base / ".agents/skills/verify-pharmamatch/manifest.json"
            partial_names = [preflight.EXPECTED_VERIFY_FEATURES[0][3:-3]]
            verify_manifest.write_text(
                json.dumps(
                    {
                        "enabled_features": partial_names,
                        "scopes": {partial_names[0]: "wp01-foundation"},
                        "full_ready": False,
                    }
                ),
                encoding="utf-8",
            )
            _, rc_partial_verify = preflight.compute_preflight(base, "local", "", "", "", False, True)
            self.assertEqual(rc_partial_verify, 1, "partial verify manifest must fail --strict-release")
            _, rc_partial_nonstrict = preflight.compute_preflight(base, "local", "", "", "", False, False)
            self.assertEqual(rc_partial_nonstrict, 0, "partial verify manifest must pass non-strict preflight")

    def test_deploy_workflow_verifies_automatic_and_manual_run_ids_and_candidate_config(self) -> None:
        wf = yaml.safe_load(
            (ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
        )
        resolve_step = next(
            s for s in wf["jobs"]["release-readiness-gate"]["steps"] if s.get("id") == "resolve"
        )
        resolve_script = resolve_step["run"]
        self.assertIn("--run-id \"${RAW_EVAL_RUN_ID}\"", resolve_script)
        self.assertIn("--run-id \"${RAW_STAGING_RUN_ID}\"", resolve_script)
        self.assertIn("--workflow-file deploy.yml", resolve_script)
        self.assertIn("--artifact-name staging-release-manifest", resolve_script)
        self.assertIn("--provenance-out artifacts/eval/eval-run-provenance.json", resolve_script)

        gate_step = wf["jobs"]["release-readiness-gate"]["steps"][-1]
        self.assertIn("--candidate-config \"${CANDIDATE_CONFIG}\"", gate_step["run"])
        self.assertIn("--require-provenance", gate_step["run"])

        promo_step = wf["jobs"]["promote-production-demo"]["steps"][-1]
        self.assertIn("--candidate-config \"${CANDIDATE_CONFIG}\"", promo_step["run"])
        self.assertIn("--expected-artifact-digest", promo_step["run"])


class R7StagingRenderBeforeApplyTests(unittest.TestCase):
    def test_expected_image_map_verifies_rendered_staging_and_blocks_previous_image(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            refs = _write_digest_files(tmp / "digests")
            image_map = release_gate.build_expected_image_map(
                digest_dir=tmp / "digests",
                commit_sha=COMMIT_SHA,
                expected_registry=REGISTRY,
                output_path=tmp / "staging-expected-images.json",
            )
            good_yaml = _render_deployments(refs)
            ok = release_gate.verify_rendered_k8s_images(
                image_map,
                good_yaml,
                expected_commit=COMMIT_SHA,
                expected_registry=REGISTRY,
            )
            self.assertEqual(ok["verdict"], "PASS")
            self.assertEqual(ok["services_verified"], 10)

            bad_refs = dict(refs)
            bad_refs["worker-ocr"] = f"{REGISTRY}/worker-ocr:previous"
            bad_yaml = _render_deployments(bad_refs)
            blocked = release_gate.verify_rendered_k8s_images(
                image_map,
                bad_yaml,
                expected_commit=COMMIT_SHA,
                expected_registry=REGISTRY,
            )
            self.assertEqual(blocked["verdict"], "BLOCK")

    def test_deploy_workflow_renders_and_verifies_staging_before_apply(self) -> None:
        wf = yaml.safe_load(
            (ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
        )
        staging_steps = wf["jobs"]["deploy-staging"]["steps"]
        deploy_step = next(
            s
            for s in staging_steps
            if "run" in s and "staging-release-manifest.json" in s["run"]
        )
        script = deploy_step["run"]
        self.assertIn("build-image-map", script)
        self.assertIn("kustomize build infra/k8s/overlays/staging", script)
        self.assertIn("verify-rendered", script)
        self.assertIn("kubectl apply -f artifacts/release/staging-rendered.yaml", script)
        self.assertNotIn("kubectl apply -k infra/k8s/overlays/staging\n", script)

        idx_map = script.index("build-image-map")
        idx_build = script.index("kustomize build infra/k8s/overlays/staging")
        idx_verify = script.index("verify-rendered")
        idx_apply = script.index("kubectl apply -f artifacts/release/staging-rendered.yaml")
        idx_rollout = script.index("kubectl rollout status")
        idx_smoke = script.index("make smoke")
        idx_manifest = script.index("build-manifest")
        self.assertTrue(
            idx_map < idx_build < idx_verify < idx_apply < idx_rollout < idx_smoke < idx_manifest,
            "deploy-staging step order must be image-map -> render -> verify-rendered -> apply -f -> rollout -> smoke -> build-manifest",
        )

    def test_cli_staging_pre_apply_and_promotion_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            refs = _write_digest_files(tmp / "digests")
            cfg = _make_candidate_config(calibrated_auto_enabled=True)
            ev = _make_eval_evidence(calibrated_auto_enabled=True)
            cfg_path = tmp / "release.yaml"
            cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
            ev_path = tmp / "release-evidence.json"
            ev_path.write_text(json.dumps(ev), encoding="utf-8")
            prov_path = tmp / "eval-run-provenance.json"
            prov_path.write_text(json.dumps(_make_provenance()), encoding="utf-8")
            rendered_path = tmp / "staging-rendered.yaml"
            rendered_path.write_text(_render_deployments(refs), encoding="utf-8")
            img_map_path = tmp / "staging-expected-images.json"
            manifest_path = tmp / "staging-release-manifest.json"
            rg = str(ROOT / "scripts/ci/release_gate.py")

            for cmd in (
                [
                    sys.executable, rg, "validate-eval",
                    "--eval-manifest", str(ev_path),
                    "--expected-commit", COMMIT_SHA,
                    "--expected-config", "release",
                    "--candidate-config", str(cfg_path),
                ],
                [
                    sys.executable, rg, "build-image-map",
                    "--digest-dir", str(tmp / "digests"),
                    "--commit-sha", COMMIT_SHA,
                    "--expected-registry", REGISTRY,
                    "--output", str(img_map_path),
                ],
                [
                    sys.executable, rg, "emit-kustomize-args",
                    "--image-map", str(img_map_path),
                    "--expected-commit", COMMIT_SHA,
                    "--expected-registry", REGISTRY,
                ],
                [
                    sys.executable, rg, "verify-rendered",
                    "--image-map", str(img_map_path),
                    "--rendered-yaml", str(rendered_path),
                    "--expected-commit", COMMIT_SHA,
                    "--expected-registry", REGISTRY,
                ],
                [
                    sys.executable, rg, "build-manifest",
                    "--digest-dir", str(tmp / "digests"),
                    "--commit-sha", COMMIT_SHA,
                    "--eval-manifest", str(ev_path),
                    "--candidate-config", str(cfg_path),
                    "--eval-provenance", str(prov_path),
                    "--rendered-yaml", str(rendered_path),
                    "--expected-registry", REGISTRY,
                    "--expected-repository", "org/pharmamatch-ai",
                    "--smoke-passed",
                    "--output", str(manifest_path),
                ],
                [
                    sys.executable, rg, "validate-manifest",
                    "--manifest", str(manifest_path),
                    "--expected-commit", COMMIT_SHA,
                    "--expected-registry", REGISTRY,
                    "--expected-repository", "org/pharmamatch-ai",
                    "--candidate-config", str(cfg_path),
                    "--require-provenance",
                ],
                [
                    sys.executable, rg, "verify-rendered",
                    "--manifest", str(manifest_path),
                    "--rendered-yaml", str(rendered_path),
                    "--expected-commit", COMMIT_SHA,
                    "--expected-registry", REGISTRY,
                    "--candidate-config", str(cfg_path),
                ],
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, f"cmd failed {cmd}: {proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
