import json

from lateralex.logger import (
    append_event,
    init_run,
    load_counters,
    process_hop,
    save_counters,
    save_decision,
    save_hop,
    update_counters_after_decision,
)
from lateralex.pipeline_dryrun import run_pipeline
from lateralex.route import DEFAULT_COUNTERS
from lateralex.vocab import REPO_ROOT

SMOKE = REPO_ROOT / "fixtures" / "smoke"


def test_init_run_creates_layout(tmp_path):
    run_dir = init_run("lx-test-001", runs_dir=tmp_path)
    assert run_dir.is_dir()
    assert (run_dir / "artifacts").is_dir()
    # idempotent
    run_dir2 = init_run("lx-test-001", runs_dir=tmp_path)
    assert run_dir2 == run_dir


def test_append_event_writes_jsonl_lines(tmp_path):
    run_dir = init_run("lx-test-001", runs_dir=tmp_path)
    append_event(run_dir, {"event": "handoff_received", "hop": 1, "agent": "plan"})
    append_event(run_dir, {"event": "routing_decision", "hop": 1, "agent": "plan"})
    lines = (run_dir / "run.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["event"] == "handoff_received" and "ts" in first


def test_save_hop_and_decision_roundtrip(tmp_path):
    run_dir = init_run("lx-test-001", runs_dir=tmp_path)
    envelope = {"agent": "plan", "hop": 1}
    hop_path = save_hop(run_dir, 1, "plan", envelope)
    assert hop_path.name == "hop-01.plan.json"
    assert json.loads(hop_path.read_text()) == envelope

    decision = {"outcome": "done", "hop": 1}
    decision_path = save_decision(run_dir, 1, decision)
    assert decision_path.name == "decision-01.json"
    assert json.loads(decision_path.read_text()) == decision


def test_counters_persist_roundtrip(tmp_path):
    run_dir = init_run("lx-test-001", runs_dir=tmp_path)
    assert load_counters(run_dir) == DEFAULT_COUNTERS
    custom = {**DEFAULT_COUNTERS, "hops": 3}
    save_counters(run_dir, custom)
    assert load_counters(run_dir) == custom


def test_update_counters_increments_hops_and_agent_entry():
    c = update_counters_after_decision(DEFAULT_COUNTERS, "plan", {"outcome": "route", "overridden": False})
    assert c["hops"] == 1
    assert c["plan_entries"] == 1
    assert c["research_entries"] == 0
    assert c["schema_retries"] == 0
    assert c["consecutive_overrides"] == 0


def test_update_counters_retry_same_agent_increments_schema_retries_not_agent_entry():
    c = update_counters_after_decision(DEFAULT_COUNTERS, "plan", {"outcome": "retry_same_agent", "overridden": False})
    assert c["hops"] == 1
    assert c["schema_retries"] == 1
    assert c["plan_entries"] == 0  # a retry is not a new plan entry


def test_update_counters_tracks_consecutive_overrides():
    c = update_counters_after_decision(DEFAULT_COUNTERS, "plan", {"outcome": "route", "overridden": True})
    assert c["consecutive_overrides"] == 1
    c2 = update_counters_after_decision(c, "research", {"outcome": "route", "overridden": True})
    assert c2["consecutive_overrides"] == 2
    c3 = update_counters_after_decision(c2, "execution", {"outcome": "route", "overridden": False})
    assert c3["consecutive_overrides"] == 0


def test_process_hop_valid_writes_hop_and_decision_files(tmp_path):
    run_dir = init_run("lx-test-002", runs_dir=tmp_path)
    hop_file = SMOKE / "writing-only" / "hop-01.plan.json"
    decision = process_hop(run_dir, "lx-test-002", 1, "plan", hop_file)
    assert decision["outcome"] == "route" and decision["next"] == "execution"
    assert (run_dir / "hop-01.plan.json").exists()
    assert (run_dir / "decision-01.json").exists()
    events = [json.loads(l) for l in (run_dir / "run.jsonl").read_text().strip().splitlines()]
    assert any(e["event"] == "handoff_received" for e in events)
    assert any(e["event"] == "routing_decision" for e in events)
    assert load_counters(run_dir)["plan_entries"] == 1


def test_process_hop_malformed_writes_invalid_file_and_retries(tmp_path):
    run_dir = init_run("lx-test-003", runs_dir=tmp_path)
    hop_file = SMOKE / "failure" / "malformed.json"
    decision = process_hop(run_dir, "lx-test-003", 1, "execution", hop_file)
    assert decision["outcome"] == "retry_same_agent"
    assert (run_dir / "hop-01.execution.invalid.json").exists()
    assert not (run_dir / "hop-01.execution.json").exists()
    assert load_counters(run_dir)["schema_retries"] == 1


def test_process_hop_human_escalation_is_logged(tmp_path):
    run_dir = init_run("lx-test-004", runs_dir=tmp_path)
    hop_file = SMOKE / "failure" / "hop-01.execution.needs-research.json"
    process_hop(run_dir, "lx-test-004", 1, "execution", hop_file)
    events = [json.loads(l) for l in (run_dir / "run.jsonl").read_text().strip().splitlines()]
    # needs-research open item with zero prior research_entries routes to research, not human
    assert any(e["event"] == "routing_decision" and e["next"] == "research" for e in events)


def test_run_pipeline_three_hop_smoke_sequence_reaches_done(tmp_path):
    hops = [
        ("plan", SMOKE / "coding-research" / "hop-01.plan.json"),
        ("research", SMOKE / "coding-research" / "hop-02.research.json"),
        ("execution", SMOKE / "coding-research" / "hop-03.execution.json"),
    ]
    decisions = run_pipeline("lx-test-005", hops, runs_dir=tmp_path)
    assert [d["outcome"] for d in decisions] == ["route", "route", "done"]
    assert [d["next"] for d in decisions] == ["research", "execution", "done"]


def test_run_pipeline_writing_only_two_hop_sequence_reaches_done(tmp_path):
    hops = [
        ("plan", SMOKE / "writing-only" / "hop-01.plan.json"),
        ("execution", SMOKE / "writing-only" / "hop-02.execution.json"),
    ]
    decisions = run_pipeline("lx-test-006", hops, runs_dir=tmp_path)
    assert [d["outcome"] for d in decisions] == ["route", "done"]
