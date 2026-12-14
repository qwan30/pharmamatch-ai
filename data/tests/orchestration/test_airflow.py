import subprocess
from uuid import uuid4

import pytest
from scripts.data import airflow


def test_host_only_accepts_the_fixed_fixture_command(monkeypatch):
    release = str(uuid4())
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(
            command, 0, '{"release_id":"' + release + '","metadata":"never send this to XCom"}'
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert airflow.run_fixtures() == release
    assert calls == [[airflow.sys.executable, "-m", "pharmamatch_data.cli", "run"]]


@pytest.mark.parametrize("status,value", [(0, "{}"), (0, '{"release_id":"../bad"}'), (1, "BLOCK")])
def test_permanent_failure_is_not_retried(monkeypatch, status, value):
    monkeypatch.setattr(
        subprocess, "run", lambda *args, **kw: subprocess.CompletedProcess([], status, value)
    )
    assert airflow.run_fixtures() == "blocked"


def test_timeout_is_retryable(monkeypatch):
    def timed_out(*args, **kwargs):
        raise subprocess.TimeoutExpired("run", 1)

    monkeypatch.setattr(subprocess, "run", timed_out)
    assert airflow.run_fixtures() == "retry"


def test_result_is_bound_to_the_current_release():
    release = str(uuid4())
    data = {"release_id": release, "state": "success", "xcom_count": 1}
    assert airflow.check_report(data, release) == data
    for bad in ({"state": "failed"}, {"release_id": str(uuid4())}, {"xcom_count": 2}):
        with pytest.raises(ValueError):
            airflow.check_report({**data, **bad}, release)


def test_container_teardown_errors_invalidate_success(tmp_path):
    log = tmp_path / "airflow.log"
    report = 'DAG_REPORT={"state":"success"}\n'
    log.write_text(report, encoding="utf-8")
    assert airflow.read_report(log) == {"state": "success"}
    log.write_text(report + "[error    ] Exception closing connection\n", encoding="utf-8")
    with pytest.raises(RuntimeError):
        airflow.read_report(log)
