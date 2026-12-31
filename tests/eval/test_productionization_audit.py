from scripts.productionization_audit import (
    browser_evidence_consistency,
    ci_inventory,
    parse_json_command_output,
    required_command_failures,
    security_suite_summary,
)


def _evidence(*returncodes: int) -> list[dict[str, object]]:
    commands = (
        "python -m pytest tests/eval/test_dataset.py",
        "python -m evaluation.scripts.run_eval",
        "python scripts/provider_smoke.py --allow-live",
        "python scripts/ci/preflight.py --repo-root . --event-name local",
        "mingw32-make dataset-verify",
        "mingw32-make dp-lint dp-test",
    )
    return [
        {"command": command, "returncode": returncode}
            for command, returncode in zip(commands, returncodes)
    ]


def test_required_audit_commands_pass_when_all_return_zero() -> None:
    assert required_command_failures(_evidence(0, 0, 0, 0, 0, 0)) == []


def test_required_audit_commands_fail_closed_on_data_pipeline_error() -> None:
    assert required_command_failures(_evidence(0, 0, 0, 0, 0, 2)) == [
        "required command failed: dp-lint dp-test"
    ]


def test_required_audit_commands_fail_closed_when_synthetic_eval_fails() -> None:
    assert required_command_failures(_evidence(0, 2, 0, 0, 0, 0)) == [
        "required command failed: evaluation.scripts.run_eval"
    ]


def test_parse_json_command_output_accepts_only_successful_object() -> None:
    item = {"returncode": 0, "output": '{"verdict":"PASS","release_eligible":false}' }
    assert parse_json_command_output(item) == {
        "verdict": "PASS",
        "release_eligible": False,
    }
    assert parse_json_command_output({"returncode": 1, "output": item["output"]}) == {}
    assert parse_json_command_output({"returncode": 0, "output": "not json"}) == {}


def test_ci_inventory_records_workflows_and_missing_hosted_observation() -> None:
    result = ci_inventory(_evidence(0, 0, 0, 0, 0), "2026-01-01T00:00:00Z")
    assert len(result["workflows"]) >= 4
    assert result["current_branch_pr_observed"] is False
    assert result["hosted_ci_evidence"] == "not observed for current branch"


def test_browser_evidence_consistency_fails_when_ledger_and_artifact_disagree(
    tmp_path, monkeypatch
) -> None:
    artifact = tmp_path / "test-results.json"
    artifact.write_text(
        '{"name":"catalog","status":"failed","steps":[{"status":"passed"}]}',
        encoding="utf-8",
    )
    monkeypatch.setattr("scripts.productionization_audit.ROOT", tmp_path)
    result = browser_evidence_consistency(
        [
            {
                "scope": "catalog",
                "status": "passed",
                "passed_steps": 10,
                "step_count": 10,
                "path": "test-results.json",
            }
        ],
        revision="expected-revision",
    )
    assert result["status"] == "inconsistent"
    assert "catalog" in result["mismatches_by_scope"]


def test_security_suite_summary_parses_failed_and_passed_counts(tmp_path, monkeypatch) -> None:
    log = tmp_path / "artifacts" / "wp01" / "security-scenarios.log"
    log.parent.mkdir(parents=True)
    log.write_text("================ 3 failed, 7 passed, 12 subtests passed in 30.20s ================\n", encoding="utf-8")
    monkeypatch.setattr("scripts.productionization_audit.ROOT", tmp_path)
    result = security_suite_summary()
    assert result["status"] == "failed"
    assert result["failures"] == 3
    assert result["tests"] == 7
    assert result["subtests"] == 12
