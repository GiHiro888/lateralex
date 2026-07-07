"""VERIFICATION.md L0-L2 (and part of L3) applied to the parablex-V1-derived
golden fixtures -- proof that the JSON contracts can faithfully express V1's
real content, not just that isolated schema-conformance holds (test_validate.py
already covers that; this file exercises the fixtures as a connected run).
"""
import json

from lateralex.logger import init_run
from lateralex.pipeline_dryrun import run_pipeline
from lateralex.validate import check_refs, load_json_file
from lateralex.vocab import REPO_ROOT

GOLDEN_JSON = REPO_ROOT / "fixtures" / "golden" / "json"

HOPS = [
    ("plan", GOLDEN_JSON / "plan-output.expense-app.json"),
    ("research", GOLDEN_JSON / "research-output.expense-app.json"),
    ("execution", GOLDEN_JSON / "execution-output.expense-app.json"),
]


def test_l0_l1_golden_pipeline_runs_and_all_hops_are_schema_valid(tmp_path):
    """L0: a run directory with hop >= 1 exists. L1 (automated half): every
    hop passes schema validation -- process_hop would have written a
    hop-NN.<agent>.json (not .invalid.json) for each."""
    decisions = run_pipeline("lx-test-golden-l0l1", HOPS, runs_dir=tmp_path)
    run_dir = init_run("lx-test-golden-l0l1", runs_dir=tmp_path)
    for hop_number, (agent, _) in enumerate(HOPS, start=1):
        assert (run_dir / f"hop-{hop_number:02d}.{agent}.json").exists()
        assert not (run_dir / f"hop-{hop_number:02d}.{agent}.invalid.json").exists()
    assert len(decisions) == 3


def test_l1_qualitative_proxy_severities_are_not_uniform():
    """Cheap automated proxy for the L1 qualitative rubric item 'severity
    ranked, not reflexively Medium for everything': the execution fixture's
    self_review must use more than one severity value."""
    data, _ = load_json_file(GOLDEN_JSON / "execution-output.expense-app.json")
    severities = {f["severity"] for f in data["payload"]["self_review"]["severity_findings"]}
    assert len(severities) > 1, severities


def test_l2_research_fixture_refs_resolve_within_this_repo():
    """L2: validate.py --check-refs finds zero unresolved citations. The
    research fixture cites core/references/checklist-frontend.md, which
    exists in *this* repo after T13 -- so it's independently re-verifiable
    here, not just against the frozen parablex-kit original."""
    data, _ = load_json_file(GOLDEN_JSON / "research-output.expense-app.json")
    result = check_refs(data, REPO_ROOT)
    assert result.valid, result.refs


def test_l2_execution_fixture_refs_point_at_the_audited_project_not_lateralex():
    """The execution fixture's self_review cites expense-app.html -- the
    project Execution was actually auditing, not lateralex's own tree. They
    correctly do NOT resolve against REPO_ROOT here; VERIFICATION.md's
    --check-refs step must be run with --base-dir pointing at that project
    for a real run. This test documents the expectation instead of silently
    treating it as "verified."""
    data, _ = load_json_file(GOLDEN_JSON / "execution-output.expense-app.json")
    result = check_refs(data, REPO_ROOT)
    assert not result.valid
    assert all(r["status"] in ("not-found",) for r in result.refs)


def test_l3_golden_routing_matches_the_narrative_the_fixtures_encode(tmp_path):
    """The golden hops were hand-authored to represent one connected 3-hop
    run (plan -> research -> execution, with a High-severity open item
    blocking auto-continuation). Confirm route.py's deterministic predicate
    actually reproduces that story from the JSON alone -- proof the schema
    captures enough of V1's real content to drive real routing, not just
    validate."""
    decisions = run_pipeline("lx-test-golden-l3", HOPS, runs_dir=tmp_path)
    outcomes = [d["outcome"] for d in decisions]
    nexts = [d["next"] for d in decisions]
    assert outcomes == ["route", "route", "human"]
    assert nexts == ["research", "execution", "human"]
