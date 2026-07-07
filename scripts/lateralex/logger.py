"""Run directory layout, JSONL event log, and counter persistence.

Layout under logs/runs/<task_id>/ (see README.md):
    run.jsonl              -- append-only event stream, one JSON object per line
    hop-NN.<agent>.json    -- every handoff, fully saved, as received
    hop-NN.<agent>.invalid.json  -- a hop that failed schema validation
    decision-NN.json       -- route.py's output for that hop
    state.json             -- current counters (input to the next decide() call)
    artifacts/             -- deliverable/diff content referenced by content_ref/patch_ref

Nothing here calls an LLM or route.py's decide() directly except
`process_hop`, which is the single place that wires validate -> decide ->
persist together, used by both pipeline_dryrun.py (tests, no LLM) and, in a
real run, by the Claude Code dispatcher after it saves a subagent's raw
output.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from lateralex.route import DEFAULT_COUNTERS, decide, load_rules
from lateralex.validate import load_json_file, validate_output
from lateralex.vocab import REPO_ROOT

RUNS_DIR = REPO_ROOT / "logs" / "runs"


def init_run(task_id: str, runs_dir: Path = RUNS_DIR) -> Path:
    """Create (or return, if it already exists) logs/runs/<task_id>/."""
    run_dir = runs_dir / task_id
    (run_dir / "artifacts").mkdir(parents=True, exist_ok=True)
    return run_dir


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_event(run_dir: Path, event: dict) -> None:
    event = {"ts": _now(), **event}
    with (run_dir / "run.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def save_hop(run_dir: Path, hop: int, agent: str, envelope: dict) -> Path:
    path = run_dir / f"hop-{hop:02d}.{agent}.json"
    path.write_text(json.dumps(envelope, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def save_invalid_hop(run_dir: Path, hop: int, agent: str, raw_text: str) -> Path:
    path = run_dir / f"hop-{hop:02d}.{agent}.invalid.json"
    path.write_text(raw_text, encoding="utf-8")
    return path


def save_decision(run_dir: Path, hop: int, decision: dict) -> Path:
    path = run_dir / f"decision-{hop:02d}.json"
    path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_counters(run_dir: Path) -> dict:
    state_path = run_dir / "state.json"
    if not state_path.exists():
        return DEFAULT_COUNTERS.copy()
    return json.loads(state_path.read_text(encoding="utf-8"))


def save_counters(run_dir: Path, counters: dict) -> None:
    (run_dir / "state.json").write_text(json.dumps(counters, ensure_ascii=False, indent=2), encoding="utf-8")


def update_counters_after_decision(counters: dict, current_agent: str, decision: dict) -> dict:
    """Pure function: counters BEFORE this hop + the agent that just ran + its
    decision -> counters for the NEXT decide() call. Every agent invocation
    counts toward `hops`, even a schema failure -- a model that keeps
    producing garbage must still trip max_hops eventually.
    """
    c = dict(counters)
    c["hops"] = c.get("hops", 0) + 1
    if decision["outcome"] == "retry_same_agent":
        c["schema_retries"] = c.get("schema_retries", 0) + 1
    else:
        c["schema_retries"] = 0
        if current_agent == "plan":
            c["plan_entries"] = c.get("plan_entries", 0) + 1
        elif current_agent == "research":
            c["research_entries"] = c.get("research_entries", 0) + 1
        elif current_agent == "execution":
            c["execution_batches"] = c.get("execution_batches", 0) + 1
    c["consecutive_overrides"] = c.get("consecutive_overrides", 0) + 1 if decision.get("overridden") else 0
    return c


def process_hop(run_dir: Path, task_id: str, hop: int, agent: str, hop_file: Path) -> dict:
    """Validate a hop file, decide the next step, and persist everything.

    This is the one function that ties validate.py + route.py + the run
    directory together. Returns the decision dict.
    """
    envelope, parse_err = load_json_file(hop_file)
    counters = load_counters(run_dir)
    rules = load_rules()

    if parse_err is not None:
        save_invalid_hop(run_dir, hop, agent, hop_file.read_text(encoding="utf-8", errors="replace"))
        append_event(run_dir, {"event": "validation", "hop": hop, "agent": agent, "valid": False, "detail": parse_err})
        decision = decide(agent=agent, task_id=task_id, hop=hop, schema_valid=False, envelope=None, counters=counters, rules=rules)
    else:
        result = validate_output(agent, envelope)
        append_event(run_dir, {"event": "validation", "hop": hop, "agent": agent, "valid": result.valid, "detail": result.errors})
        if result.valid:
            save_hop(run_dir, hop, agent, envelope)
            append_event(run_dir, {"event": "handoff_received", "hop": hop, "agent": agent})
        else:
            save_invalid_hop(run_dir, hop, agent, json.dumps(envelope, ensure_ascii=False, indent=2))
        decision = decide(agent=agent, task_id=task_id, hop=hop, schema_valid=result.valid, envelope=envelope, counters=counters, rules=rules)

    save_decision(run_dir, hop, decision)
    append_event(run_dir, {
        "event": "routing_decision", "hop": hop, "agent": agent,
        "outcome": decision["outcome"], "next": decision["next"], "overridden": decision["overridden"],
    })
    if decision["outcome"] == "human":
        append_event(run_dir, {"event": "human_escalation", "hop": hop, "agent": agent, "reason": decision["reason"]})

    new_counters = update_counters_after_decision(counters, agent, decision)
    save_counters(run_dir, new_counters)
    return decision
