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
  .claude-plugin/
    plugin.json              # plugin manifest (name/version/description/repository)
    marketplace.json          # lets this repo double as its own single-plugin marketplace
  core/                     # model-agnostic — DOCTRINE, agent prompts, checklists, VERIFICATION
    DOCTRINE.md / .ja.md
    agents/{plan,research,execution}/prompt.md + capabilities.json
    references/             # checklist-*.md (from parablex), K-note
    VERIFICATION.md
  schemas/                  # JSON Schema (draft 2020-12) — the actual contracts
    vocab.json, envelope.schema.json, rules.schema.json,
    {plan,research,execution}.{input,output}.schema.json, routing.decision.schema.json
  scripts/lateralex/        # Python: vocab.py, validate.py, route.py, rules.json, logger.py, pipeline_dryrun.py
  agents/                   # thin Claude Code subagent adapters (plugin-root default dir; paths use ${CLAUDE_PLUGIN_ROOT})
  skills/lateralex/SKILL.md # Skill-tool entrypoint; triggers on audit/research/plan/writing keywords
  adapters/claude-code/DISPATCHER.md   # orchestration runbook (main session <-> Python split)
  fixtures/
    golden/                 # frozen parablex transcript + baseline; golden handoff JSON (json/)
    smoke/                  # minimal 2-3 hop examples for fast manual checks
    invalid/                # negative fixtures per schema
  tests/                    # pytest: vocab / validate / route / logger / golden fixtures
  pytest.ini                # pythonpath=scripts so `pytest` resolves the lateralex package
  logs/runs/                # per-run JSONL + hop files (gitignored; promote good runs to fixtures/golden)
```

## Usage (Claude Code)

**As a plugin (recommended for general use)** — install from this repo, in any project, no cwd requirement:
```
/plugin marketplace add GiHiro888/lateralex
/plugin install lateralex@lateralex
```
Then trigger it with a request containing an audit/research/planning/writing keyword (see `skills/lateralex/SKILL.md` for the full trigger list). The skill reads [`adapters/claude-code/DISPATCHER.md`](adapters/claude-code/DISPATCHER.md) and resolves all its repo-relative paths against `${CLAUDE_PLUGIN_ROOT}` instead of cwd — see the "Plugin mode" note in DISPATCHER.md's Prerequisites section.

**Standalone dev checkout** (for development, or the `pytest`/`pipeline_dryrun` workflow below): start Claude Code with `cwd = works/lateralex/` so `agents/` loads directly. Follow [`adapters/claude-code/DISPATCHER.md`](adapters/claude-code/DISPATCHER.md): the main session assembles input, invokes a subagent via the Agent tool, saves the handoff JSON, then runs `python -m lateralex.route` to get the next hop — deterministically, not by asking the model what it wants to do next.

## Testing
```
pip install -r scripts/requirements.txt   # jsonschema, pytest
pytest                                     # 69 tests: vocab, schema validation, routing predicate, logger, golden fixtures
python -m lateralex.pipeline_dryrun --task-id lx-demo \
  --hop plan:fixtures/golden/json/plan-output.expense-app.json \
  --hop research:fixtures/golden/json/research-output.expense-app.json \
  --hop execution:fixtures/golden/json/execution-output.expense-app.json
```
(If `python3 -m venv` fails with a symlink error, you're likely on a cross-filesystem mount — create the venv on a native path instead, e.g. `python3 -m venv ~/.venvs/lateralex`.)

## Capability fallback
On a weaker model, a human runs `validate.py`/`route.py` by hand and checks each hop's JSON directly — the schema is the verification protocol either way.

## Status
Schemas, the decision-layer (`validate.py`/`route.py`/`logger.py`), DOCTRINE, all three agent prompts, the DISPATCHER runbook, and VERIFICATION are implemented and tested (69 passing tests, including an end-to-end dry run of the golden 3-hop expense-app fixture). Portability to other model runtimes (Codex/Gemini) beyond the `core/`/`schemas/`/`scripts/` split is un-verified — see [`adapters/README.md`](adapters/README.md) for what's already separated for a port vs. what a port still needs to write. That's the one claim in this README that's still a design intent, not a demonstrated fact.

## License
MIT — see [LICENSE](LICENSE). © 2026 GiHiro888.
