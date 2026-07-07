"""Replay a fixed sequence of fixture hop files through validate+route with no
LLM call, to exercise the whole routing chain end-to-end in tests or by hand.

CLI:
    python -m lateralex.pipeline_dryrun --task-id lx-test-001 \\
        --hop plan:fixtures/smoke/coding-research/hop-01.plan.json \\
        --hop research:fixtures/smoke/coding-research/hop-02.research.json \\
        --hop execution:fixtures/smoke/coding-research/hop-03.execution.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lateralex.logger import RUNS_DIR, init_run, process_hop


def run_pipeline(task_id: str, hops: list[tuple[str, Path]], runs_dir: Path = RUNS_DIR) -> list[dict]:
    """hops: ordered (agent, hop_file) pairs; hop numbers are assigned 1..N."""
    run_dir = init_run(task_id, runs_dir)
    decisions = []
    for hop_number, (agent, hop_file) in enumerate(hops, start=1):
        decisions.append(process_hop(run_dir, task_id, hop_number, agent, hop_file))
    return decisions


def _parse_hop_arg(value: str) -> tuple[str, Path]:
    agent, _, path = value.partition(":")
    if agent not in ("plan", "research", "execution") or not path:
        raise argparse.ArgumentTypeError(f"expected AGENT:PATH (agent one of plan/research/execution), got {value!r}")
    return agent, Path(path)


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--hop", action="append", type=_parse_hop_arg, required=True, dest="hops")
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    args = parser.parse_args(argv)

    decisions = run_pipeline(args.task_id, args.hops, args.runs_dir)
    print(json.dumps(decisions, ensure_ascii=False, indent=2))
    return 0 if all(d["outcome"] in ("route", "done") for d in decisions) else 1


if __name__ == "__main__":
    sys.exit(_main())
