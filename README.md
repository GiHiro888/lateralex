# lateralex

> *A three-agent (Plan / Research / Execution) reconstruction of [parablex](../BUSkills/parablex/), with JSON contracts and deterministic routing in place of a single Markdown skill.*

**English** | [日本語](README.ja.md)

lateralex is the V2 successor to [parablex](../BUSkills/parablex/): the same audit/research/writing discipline, restructured as a pipeline of three cooperating agents that hand off structured JSON instead of one skill producing one Markdown report.

parablex itself is **frozen and kept as a reference** — its DOCTRINE, checklists, and the real Fable 5 audit transcript that originated it are copied into [`fixtures/golden/`](fixtures/golden/) as golden regression material for this project.

## Why a rebuild, not an edit

parablex is a single Markdown prompt-skill: read input, follow fixed headings, produce one Markdown report. That's enough for a human running one skill at a time, but it doesn't compose — there's no machine-checkable contract between "figure out what to do," "go verify the facts," and "produce the deliverable," and no way to route between them automatically. lateralex splits those three concerns into agents with JSON Schema contracts, so:
- a **deterministic Python router** decides the next hop from explicit predicates — not a model's mood
- every handoff is schema-validated and logged, so a run can be audited or resumed
- the model-agnostic core (`core/`) stays portable to other runtimes; only `.claude/agents/` is Claude Code-specific

## Architecture

```
Plan Agent  --route_request-->  Research Agent  --route_request-->  Execution Agent
    |                                  |                                   |
    +---------------- all hops validated + logged by scripts/lateralex ----+
```

| | Plan | Research | Execution |
|---|---|---|---|
| Does | Structures the request into purpose / constraints / success criteria / work units; flags risks | Gathers evidence, analyzes existing code, hunts counter-evidence | Writing + coding combined: produces deliverables, diffs, test results |
| Won't do | Execute anything | Fabricate; rewrite the plan | Touch work outside the plan's scope |
| Inherits from parablex | `parablex-plan` + coding's feature-plan mode | `parablex-research` | `parablex-coding` (security/final-quality) + `parablex-writing` |

Routing is a decision function, not a suggestion: each agent proposes a `route_request`, but `scripts/lateralex/route.py` — driven by `scripts/lateralex/rules.json` — has final authority, with loop guards and human escalation on repeated disagreement.

## Layout
```
lateralex/
  core/                     # model-agnostic — DOCTRINE, agent prompts, checklists, VERIFICATION
    DOCTRINE.md / .ja.md
    agents/{plan,research,execution}/prompt.md + capabilities.json
    references/             # checklist-*.md (from parablex), K-note
    VERIFICATION.md
  schemas/                  # JSON Schema — the actual contracts
    vocab.json, envelope.schema.json, {plan,research,execution}.{input,output}.schema.json,
    routing.decision.schema.json
  scripts/lateralex/        # Python: vocab.py, validate.py, route.py, rules.json, logger.py, pipeline_dryrun.py
  .claude/agents/           # thin Claude Code adapters (only read when cwd = lateralex/)
  adapters/claude-code/DISPATCHER.md   # orchestration runbook (main session <-> Python split)
  fixtures/
    golden/                 # frozen parablex transcript + baseline; golden handoff JSON
    smoke/                  # minimal 2-3 hop examples for fast manual checks
    invalid/                # negative fixtures per schema
  tests/                    # pytest: vocab / validate / route / golden fixtures
  logs/runs/                # per-run JSONL + hop files (gitignored; promote good runs to fixtures/golden)
```

## Usage (Claude Code)
Start Claude Code with `cwd = works/lateralex/` so `.claude/agents/` loads. Follow [`adapters/claude-code/DISPATCHER.md`](adapters/claude-code/DISPATCHER.md): the main session assembles input, invokes a subagent via the Agent tool, saves the handoff JSON, then runs `python -m lateralex.route` to get the next hop — deterministically, not by asking the model what it wants to do next.

## Capability fallback
On a weaker model, a human runs `validate.py`/`route.py` by hand and checks each hop's JSON directly — the schema is the verification protocol either way.

## Status
Architecture, contracts, and routing predicates are implemented; portability to other model runtimes (Codex/Gemini) beyond the `core/` split is un-verified (see `adapters/README.md` when it lands).

## License
MIT — see [LICENSE](LICENSE). © 2026 GiHiro888.
