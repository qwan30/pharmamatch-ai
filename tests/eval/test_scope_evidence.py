import pytest


def test_evidence_requires_executed_test(tmp_path):
    from pharmamatch_data.verification import summarize

    xml = tmp_path / "results.xml"
    xml.write_text(
        '<testsuites><testsuite><testcase name="test_one"><skipped/></testcase></testsuite></testsuites>'
    )
    assert summarize(xml)["passed"] == 0
    assert summarize(xml)["skipped"] == 1
    xml.write_text(
        '<testsuite><testcase name="test_ok"/><testcase name="test_bad"><failure/></testcase></testsuite>'
    )
    assert summarize(xml)["failed"] == 1
    assert summarize(xml)["passed"] == 1


def test_scope_cannot_be_narrowed_by_parent_environment(monkeypatch, tmp_path):
    from pharmamatch_data.verification import _suite

    monkeypatch.setenv("PYTEST_ADDOPTS", "-k type_preservation")
    result = _suite("dp05", tmp_path / "scope")
    assert result["verified"] and result["passed"] >= 7


def test_scopes_cover_every_gate():
    from pharmamatch_data.verification import requirements

    rows = requirements()
    assert set(rows) == {
        *(f"DAT-{i:02}" for i in range(1, 37)),
        *(f"DQ-{i:02}" for i in range(1, 18)),
    }
    assert rows["DAT-02"]["status"] == "blocked_permission"
    assert rows["DAT-25"]["status"] == "blocked_environment"
    assert all(r["status"] != "release_verified" for r in rows.values())


@pytest.mark.parametrize(
    "payload", [{}, {"release_eligible": True}, {"profile": "local-synthetic"}]
)
def test_self_assertion_cannot_certify_release(payload):
    from pharmamatch_data.verification import release_blockers

    assert release_blockers(payload)
