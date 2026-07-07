import json

import pytest

from lateralex.route import DEFAULT_COUNTERS, decide
from lateralex.validate import validate_output
from lateralex.vocab import REPO_ROOT

RULES = json.loads((REPO_ROOT / "scripts" / "lateralex" / "rules.json").read_text())


def counters(**overrides):
    c = DEFAULT_COUNTERS.copy()
    c.update(overrides)
    return c


def call_decide(**kwargs):
    """decide() wrapper that fills in the task_id/hop the dispatcher would
    normally track via the run directory, so individual test cases only need
    to specify what they're actually testing."""
    kwargs.setdefault("task_id", "lx-20260707-000000-test")
    kwargs.setdefault("hop", 1)
    return decide(**kwargs)


def envelope(agent, payload, *, hop=1, status="ok", route_next="execution", human_decisions=None, errors=None):
    return {
        "schema_version": "2.0.0",
        "task_id": "lx-20260707-000000-test",
        "hop": hop,
        "agent": agent,
        "timestamp": "2026-07-07T00:00:00+09:00",
        "status": status,
        "confidence": "high",
        "route_request": {"next": route_next, "reason": "test"},
        "human_decisions": human_decisions or [],
        "errors": errors or [],
        "payload": payload,
    }


MINIMAL_PLAN_PAYLOAD = {
    "purpose": "x", "verdict": "Go", "success_criteria": [], "constraints": [],
    "assumptions": [], "risks": [], "work_units": [], "open_questions": [],
    "research_needed": False, "research_requests": [],
}

MINIMAL_RESEARCH_PAYLOAD = {
    "answers": [], "unresolved": [],
    "plan_impact": {"level": "none", "rationale": "n/a"},
    "fabrication_check": True,
}

MINIMAL_EXECUTION_PAYLOAD = {
    "deliverables": [], "diffs": [], "test_results": [],
    "self_review": {"severity_findings": [], "strengths": []},
    "red_team_result": {"passed": True, "issues": [], "fixes": []},
    "open_items": [], "scope_check": {"within_plan": True, "exceptions": []},
    "completed_work_units": [], "remaining_work_units": [],
}


# ---------- common guards ----------

def test_schema_invalid_first_time_retries_same_agent():
    d = call_decide(agent="plan", schema_valid=False, envelope=None, counters=counters(), rules=RULES)
    assert d["outcome"] == "retry_same_agent"
    assert d["next"] == "plan"
    assert "E_SCHEMA" in d["errors"]


def test_schema_invalid_after_retry_exhausted_escalates_to_human():
    d = call_decide(agent="plan", schema_valid=False, envelope=None,
               counters=counters(schema_retries=RULES["max_schema_retries"]), rules=RULES)
    assert d["outcome"] == "human"
    assert "E_SCHEMA" in d["errors"]


def test_max_hops_reached_escalates_to_human():
    env = envelope("plan", MINIMAL_PLAN_PAYLOAD)
    d = call_decide(agent="plan", schema_valid=True, envelope=env,
               counters=counters(hops=RULES["max_hops"]), rules=RULES)
    assert d["outcome"] == "human"
    assert "E_LOOP_LIMIT" in d["errors"]


def test_status_error_escalates_to_human():
    env = envelope("plan", MINIMAL_PLAN_PAYLOAD, status="error", errors=[{"code": "E_TOOL_FAILURE", "message": "boom"}])
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"
    assert "E_TOOL_FAILURE" in d["errors"]


def test_human_decisions_pending_escalates_to_human():
    env = envelope("plan", MINIMAL_PLAN_PAYLOAD, human_decisions=[
        {"id": "HD1", "question": "q?", "options": ["a", "b"], "context": "c"}
    ])
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"


# ---------- plan branch ----------

def test_plan_verdict_redesign_escalates_to_human():
    payload = {**MINIMAL_PLAN_PAYLOAD, "verdict": "要再設計"}
    env = envelope("plan", payload)
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"


def test_plan_blocking_human_question_escalates():
    payload = {**MINIMAL_PLAN_PAYLOAD, "open_questions": [
        {"id": "Q1", "question": "q?", "blocking": True, "suggested_method": "human"}
    ]}
    env = envelope("plan", payload)
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"


def test_plan_research_needed_routes_to_research():
    payload = {**MINIMAL_PLAN_PAYLOAD, "research_needed": True,
               "research_requests": [{"id": "RR1", "question": "q?", "why": "y"}]}
    env = envelope("plan", payload, route_next="research")
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "research"
    assert d["overridden"] is False


def test_plan_research_needed_but_limit_reached_escalates():
    payload = {**MINIMAL_PLAN_PAYLOAD, "research_needed": True,
               "research_requests": [{"id": "RR1", "question": "q?", "why": "y"}]}
    env = envelope("plan", payload, route_next="research")
    d = call_decide(agent="plan", schema_valid=True, envelope=env,
               counters=counters(research_entries=RULES["max_research_entries"]), rules=RULES)
    assert d["outcome"] == "human"
    assert "E_LOOP_LIMIT" in d["errors"]


def test_plan_with_work_units_routes_to_execution():
    payload = {**MINIMAL_PLAN_PAYLOAD, "work_units": [
        {"id": "T1", "title": "t", "description": "d", "depends_on": [], "agent_hint": "execution", "acceptance": "a"}
    ]}
    env = envelope("plan", payload)
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "execution"


def test_plan_empty_plan_escalates():
    env = envelope("plan", MINIMAL_PLAN_PAYLOAD, route_next="execution")
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"
    assert "E_EMPTY_PLAN" in d["errors"]


# ---------- research branch ----------

def test_research_replan_required_routes_to_plan():
    payload = {**MINIMAL_RESEARCH_PAYLOAD, "plan_impact": {"level": "replan_required", "rationale": "r"}}
    env = envelope("research", payload, route_next="plan")
    d = call_decide(agent="research", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "plan"


def test_research_replan_required_but_limit_reached_escalates():
    payload = {**MINIMAL_RESEARCH_PAYLOAD, "plan_impact": {"level": "replan_required", "rationale": "r"}}
    env = envelope("research", payload, route_next="plan")
    d = call_decide(agent="research", schema_valid=True, envelope=env,
               counters=counters(plan_entries=RULES["max_plan_entries"]), rules=RULES)
    assert d["outcome"] == "human"


def test_research_unresolved_blocking_escalates():
    payload = {**MINIMAL_RESEARCH_PAYLOAD, "unresolved": [
        {"request_id": "RR1", "reason": "no_source_found", "suggestion": "ask a human"}
    ]}
    env = envelope("research", payload)
    d = call_decide(agent="research", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"


def test_research_unresolved_out_of_scope_is_not_blocking():
    payload = {**MINIMAL_RESEARCH_PAYLOAD, "unresolved": [
        {"request_id": "RR1", "reason": "out_of_scope", "suggestion": "skip"}
    ]}
    env = envelope("research", payload)
    d = call_decide(agent="research", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "execution"


def test_research_clean_routes_to_execution():
    env = envelope("research", MINIMAL_RESEARCH_PAYLOAD)
    d = call_decide(agent="research", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "execution"


# ---------- execution branch ----------

def test_execution_needs_research_routes_to_research():
    payload = {**MINIMAL_EXECUTION_PAYLOAD, "open_items": [
        {"id": "OI1", "statement": "s", "reason": "needs_research", "suggested_route": "research"}
    ]}
    env = envelope("execution", payload, route_next="research")
    d = call_decide(agent="execution", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "research"


def test_execution_needs_research_but_limit_reached_escalates():
    payload = {**MINIMAL_EXECUTION_PAYLOAD, "open_items": [
        {"id": "OI1", "statement": "s", "reason": "needs_research", "suggested_route": "research"}
    ]}
    env = envelope("execution", payload, route_next="research")
    d = call_decide(agent="execution", schema_valid=True, envelope=env,
               counters=counters(research_entries=RULES["max_research_entries"]), rules=RULES)
    assert d["outcome"] == "human"


def test_execution_more_work_units_routes_to_execution():
    payload = {**MINIMAL_EXECUTION_PAYLOAD, "remaining_work_units": ["T2"]}
    env = envelope("execution", payload, route_next="execution")
    d = call_decide(agent="execution", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route" and d["next"] == "execution"


def test_execution_batch_limit_reached_escalates():
    payload = {**MINIMAL_EXECUTION_PAYLOAD, "remaining_work_units": ["T2"]}
    env = envelope("execution", payload, route_next="execution")
    d = call_decide(agent="execution", schema_valid=True, envelope=env,
               counters=counters(execution_batches=RULES["max_execution_batches"]), rules=RULES)
    assert d["outcome"] == "human"


def test_execution_all_done_is_done():
    env = envelope("execution", MINIMAL_EXECUTION_PAYLOAD, route_next="done")
    d = call_decide(agent="execution", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "done" and d["next"] == "done"


def test_execution_failing_test_with_no_remaining_units_escalates():
    payload = {**MINIMAL_EXECUTION_PAYLOAD, "test_results": [
        {"name": "t", "command": "c", "status": "fail", "evidence_ref": "r"}
    ]}
    env = envelope("execution", payload, route_next="done")
    d = call_decide(agent="execution", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"


def test_execution_out_of_scope_exception_escalates():
    payload = {**MINIMAL_EXECUTION_PAYLOAD, "scope_check": {"within_plan": False, "exceptions": ["touched unrelated file"]}}
    env = envelope("execution", payload, route_next="done")
    d = call_decide(agent="execution", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "human"


# ---------- override escalation ----------

def test_override_escalation_when_agent_proposal_disagrees_repeatedly():
    payload = {**MINIMAL_PLAN_PAYLOAD, "work_units": [
        {"id": "T1", "title": "t", "description": "d", "depends_on": [], "agent_hint": "execution", "acceptance": "a"}
    ]}
    # agent proposes "research" but the predicate says "execution" (no research_needed) -> override
    env = envelope("plan", payload, route_next="research")
    d = call_decide(agent="plan", schema_valid=True, envelope=env,
               counters=counters(consecutive_overrides=RULES["override_escalation_threshold"] - 1), rules=RULES)
    assert d["outcome"] == "human"
    assert "overridden" in d["reason"]


def test_single_override_does_not_yet_escalate():
    payload = {**MINIMAL_PLAN_PAYLOAD, "work_units": [
        {"id": "T1", "title": "t", "description": "d", "depends_on": [], "agent_hint": "execution", "acceptance": "a"}
    ]}
    env = envelope("plan", payload, route_next="research")
    d = call_decide(agent="plan", schema_valid=True, envelope=env, counters=counters(), rules=RULES)
    assert d["outcome"] == "route"
    assert d["overridden"] is True


# ---------- decision itself is schema-valid ----------

def test_every_branch_decision_matches_routing_decision_schema():
    from lateralex.validate import validate_against
    cases = [
        call_decide(agent="plan", schema_valid=False, envelope=None, counters=counters(), rules=RULES),
        call_decide(agent="plan", schema_valid=True, envelope=envelope("plan", MINIMAL_PLAN_PAYLOAD), counters=counters(), rules=RULES),
        call_decide(agent="research", schema_valid=True, envelope=envelope("research", MINIMAL_RESEARCH_PAYLOAD), counters=counters(), rules=RULES),
        call_decide(agent="execution", schema_valid=True, envelope=envelope("execution", MINIMAL_EXECUTION_PAYLOAD, route_next="done"), counters=counters(), rules=RULES),
    ]
    for d in cases:
        result = validate_against("routing.decision.schema.json", d)
        assert result.valid, (d, result.errors)
