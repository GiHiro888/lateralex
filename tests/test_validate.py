import json

import pytest

from lateralex.validate import check_refs, load_json_file, validate_input, validate_output
from lateralex.vocab import REPO_ROOT

GOLDEN_JSON = REPO_ROOT / "fixtures" / "golden" / "json"
SMOKE = REPO_ROOT / "fixtures" / "smoke"
INVALID = REPO_ROOT / "fixtures" / "invalid"


def _load(path):
    data, err = load_json_file(path)
    assert err is None, err
    return data


@pytest.mark.parametrize("filename", [
    "plan-output.expense-app.json",
    "research-output.expense-app.json",
    "execution-output.expense-app.json",
])
def test_golden_outputs_are_valid(filename):
    data = _load(GOLDEN_JSON / filename)
    result = validate_output(data["agent"], data)
    assert result.valid, result.errors


@pytest.mark.parametrize("subdir,filename", [
    ("writing-only", "hop-01.plan.json"),
    ("writing-only", "hop-02.execution.json"),
    ("coding-research", "hop-01.plan.json"),
    ("coding-research", "hop-02.research.json"),
    ("coding-research", "hop-03.execution.json"),
    ("failure", "hop-01.execution.needs-research.json"),
])
def test_smoke_outputs_are_valid(subdir, filename):
    data = _load(SMOKE / subdir / filename)
    result = validate_output(data["agent"], data)
    assert result.valid, result.errors


def test_malformed_json_is_reported_as_parse_error_not_schema_error():
    data, err = load_json_file(SMOKE / "failure" / "malformed.json")
    assert data is None
    assert "invalid JSON" in err


@pytest.mark.parametrize("filename,expected_error_substring", [
    ("plan.output.missing-verdict.json", "verdict"),
    ("plan.output.bad-verdict-enum.json", "not one of"),
    ("plan.output.research-needed-no-requests.json", ""),
    ("research.output.missing-fabrication-check.json", "fabrication_check"),
    ("execution.output.red-team-failed-no-issues.json", ""),
    ("execution.output.test-pass-no-evidence.json", "evidence_ref"),
    ("envelope.bad-task-id-format.json", "task_id"),
])
def test_invalid_fixtures_are_rejected(filename, expected_error_substring):
    data = _load(INVALID / filename)
    result = validate_output(data["agent"], data)
    assert not result.valid
    if expected_error_substring:
        joined = json.dumps(result.errors)
        assert expected_error_substring in joined


def test_input_schema_accepts_dispatcher_assembled_plan_input():
    result = validate_input("plan", {
        "request_text": "smoke test",
        "context_files": [],
        "constraints": [],
    })
    assert result.valid, result.errors


def test_input_schema_rejects_missing_required_field():
    result = validate_input("plan", {"context_files": [], "constraints": []})
    assert not result.valid


def test_check_refs_flags_missing_file():
    fake = {"payload": {"answers": [{"evidence": [{"ref": "no/such/file.py:1"}]}]}}
    result = check_refs(fake, REPO_ROOT)
    assert not result.valid
    assert result.refs[0]["status"] == "not-found"


def test_check_refs_skips_urls():
    fake = {"payload": {"answers": [{"evidence": [{"ref": "https://example.com/spec"}]}]}}
    result = check_refs(fake, REPO_ROOT)
    assert result.valid
    assert result.refs[0]["status"] == "skipped-url"


def test_check_refs_accepts_real_file_and_line():
    fake = {"payload": {"self_review": {"severity_findings": [
        {"ref": "README.md:1"}
    ]}}}
    result = check_refs(fake, REPO_ROOT)
    assert result.valid, result.refs
    assert result.refs[0]["status"] == "ok"
