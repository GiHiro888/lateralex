"""Deterministic routing: decide() is the sole authority over the next hop.

An agent's own `route_request` in its handoff envelope is a PROPOSAL. This
module's `decide()` is the actual decision -- a pure function of (was the
handoff schema-valid, which agent produced it, its content, run counters,
loop-guard rules). No LLM call, no hidden state: same inputs, same output,
every time. That is what makes a run auditable and resumable.

CLI:
    python -m lateralex.route --agent plan --handoff hop-01.plan.json --counters counters.json

Exit codes: 0 = decision computed (see printed JSON for outcome, including
"human"/"retry_same_agent" -- those are normal outcomes, not CLI failures).
Non-zero only for usage errors (bad args, unreadable counters file).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lateralex.validate import load_json_file, validate_output

DEFAULT_COUNTERS = {
    "hops": 0,
    "plan_entries": 0,
    "research_entries": 0,
    "execution_batches": 0,
    "schema_retries": 0,
    "consecutive_overrides": 0,
}


def load_rules() -> dict:
    path = Path(__file__).resolve().parent / "rules.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _unresolved_is_blocking(item: dict) -> bool:
    return item.get("reason") != "out_of_scope"


def decide(
    *,
    agent: str,
    task_id: str,
    hop: int,
    schema_valid: bool,
    envelope: dict | None,
    counters: dict,
    rules: dict,
) -> dict:
    """Compute the authoritative next-hop decision.

    `task_id`/`hop` are supplied by the caller (the dispatcher tracks these
    authoritatively via the run directory), not read from `envelope` -- a
    malformed handoff may not have a trustworthy task_id/hop field at all,
    and decide() must still produce a schema-valid decision in that case.

    `counters` reflects state BEFORE this hop (how many times each agent has
    already been entered, hops seen so far, etc.) -- decide() does not mutate
    it; the caller updates counters for the *next* call based on this
    decision's outcome (see logger.py in T10).
    """
    route_request = None
    if envelope and isinstance(envelope.get("route_request"), dict):
        route_request = envelope["route_request"]
    proposed_next = route_request.get("next") if route_request else None

    def result(outcome: str, next_: str, reason: str, errors: list[str] | None = None) -> dict:
        overridden = proposed_next is not None and next_ != proposed_next
        return {
            "task_id": task_id,
            "hop": hop,
            "outcome": outcome,
            "next": next_,
            "reason": reason,
            "proposed_next": proposed_next,
            "overridden": overridden,
            "counters": counters,
            "errors": errors or [],
        }

    # --- common guards, evaluated before any agent-specific logic ---
    if not schema_valid:
        if counters.get("schema_retries", 0) < rules["max_schema_retries"]:
            return result("retry_same_agent", agent, "schema validation failed; retrying same agent with error feedback", ["E_SCHEMA"])
        return result("human", "human", "schema validation failed after retry; escalating", ["E_SCHEMA"])

    if counters.get("hops", 0) >= rules["max_hops"]:
        return result("human", "human", "max_hops reached", ["E_LOOP_LIMIT"])

    if envelope.get("status") == "error":
        codes = [e.get("code", "E_TOOL_FAILURE") for e in envelope.get("errors", [])] or ["E_TOOL_FAILURE"]
        return result("human", "human", "agent reported status=error", codes)

    if envelope.get("status") == "needs_input" or envelope.get("human_decisions"):
        return result("human", "human", "human decision(s) pending")

    payload = envelope.get("payload", {})
    tentative: dict

    if agent == "plan":
        p = payload
        if p.get("verdict") == "要再設計":
            tentative = result("human", "human", "plan verdict is 要再設計 (redesign required)")
        elif any(q.get("blocking") and q.get("suggested_method") == "human" for q in p.get("open_questions", [])):
            tentative = result("human", "human", "blocking open question requires human input")
        elif p.get("research_needed") and p.get("research_requests"):
            if counters.get("research_entries", 0) >= rules["max_research_entries"]:
                tentative = result("human", "human", "research entry limit reached", ["E_LOOP_LIMIT"])
            else:
                tentative = result("route", "research", "plan requests research")
        elif p.get("work_units"):
            tentative = result("route", "execution", "plan has work units, no research needed")
        else:
            tentative = result("human", "human", "plan produced no work units", ["E_EMPTY_PLAN"])

    elif agent == "research":
        r = payload
        if r.get("plan_impact", {}).get("level") == "replan_required":
            if counters.get("plan_entries", 0) >= rules["max_plan_entries"]:
                tentative = result("human", "human", "plan re-entry limit reached", ["E_LOOP_LIMIT"])
            else:
                tentative = result("route", "plan", "research findings require replanning")
        elif any(_unresolved_is_blocking(u) for u in r.get("unresolved", [])):
            tentative = result("human", "human", "unresolved research question(s) require human input")
        else:
            tentative = result("route", "execution", "research complete, no blocking unresolved items")

    elif agent == "execution":
        x = payload
        if any(i.get("reason") == "needs_research" for i in x.get("open_items", [])):
            if counters.get("research_entries", 0) >= rules["max_research_entries"]:
                tentative = result("human", "human", "research entry limit reached", ["E_LOOP_LIMIT"])
            else:
                tentative = result("route", "research", "execution flagged an item needing research")
        elif x.get("remaining_work_units") and not x.get("open_items"):
            if counters.get("execution_batches", 0) >= rules["max_execution_batches"]:
                tentative = result("human", "human", "execution batch limit reached", ["E_LOOP_LIMIT"])
            else:
                tentative = result("route", "execution", "more work units remain, no blocking open items")
        elif (
            not x.get("remaining_work_units")
            and all(t.get("status") != "fail" for t in x.get("test_results", []))
            and x.get("scope_check", {}).get("within_plan")
        ):
            tentative = result("done", "done", "all work units complete, no failing tests, within scope")
        else:
            tentative = result("human", "human", "incomplete or failed execution state")

    else:
        tentative = result("human", "human", f"unknown agent: {agent}")

    # --- override-escalation guard: a route_request that keeps losing to the
    # predicate is a signal something is off, not something to route past ---
    if tentative["outcome"] == "route" and tentative["overridden"]:
        consecutive = counters.get("consecutive_overrides", 0) + 1
        if consecutive >= rules["override_escalation_threshold"]:
            return result(
                "human", "human",
                f"route_request overridden {consecutive} times consecutively (agent proposed {proposed_next!r}, predicate says {tentative['next']!r})",
            )

    return tentative


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, choices=["plan", "research", "execution"])
    parser.add_argument("--handoff", required=True, type=Path)
    parser.add_argument("--task-id", help="fallback task_id when the handoff fails to parse; otherwise read from the handoff itself")
    parser.add_argument("--hop", type=int, help="fallback hop number when the handoff fails to parse; otherwise read from the handoff itself")
    parser.add_argument("--counters", type=Path, help="JSON file with prior counters; defaults to zeros")
    args = parser.parse_args(argv)

    envelope, parse_err = load_json_file(args.handoff)
    counters = DEFAULT_COUNTERS.copy()
    if args.counters:
        counters_data, counters_err = load_json_file(args.counters)
        if counters_err:
            parser.error(f"--counters file unreadable: {counters_err}")
        counters.update(counters_data)

    if parse_err is not None:
        if not args.task_id or args.hop is None:
            parser.error("--task-id and --hop are required when the handoff file fails to parse")
        decision = decide(
            agent=args.agent, task_id=args.task_id, hop=args.hop,
            schema_valid=False, envelope=None, counters=counters, rules=load_rules(),
        )
    else:
        result = validate_output(args.agent, envelope)
        decision = decide(
            agent=args.agent,
            task_id=args.task_id or envelope.get("task_id", "unknown"),
            hop=args.hop if args.hop is not None else envelope.get("hop", counters.get("hops", 0) + 1),
            schema_valid=result.valid, envelope=envelope,
            counters=counters, rules=load_rules(),
        )

    print(json.dumps(decision, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_main())
