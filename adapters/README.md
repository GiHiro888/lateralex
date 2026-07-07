# Porting lateralex to another model runtime

> Status: design intent, not a demonstrated fact — nothing in this file has been run against Codex or Gemini. It exists so a future port starts from "here's what's already separated for you" instead of from zero.

## What's model-agnostic (take this, unchanged)

- **`core/DOCTRINE.md` / `.ja.md`** — the 9 principles, severity rubric, confidence scheme. No Claude-specific language.
- **`core/agents/{plan,research,execution}/prompt.md` / `.ja.md`** — each agent's full instructions. Written as "you are told X, you receive Y, you must produce Z" — addressed to a model, not to a particular tool-calling API.
- **`core/agents/*/capabilities.json`** — abstract capability flags (`reads_files`, `writes_files`, `runs_commands`, `web_search`, `web_fetch`), not a tool-name list from any specific runtime.
- **`core/references/checklist-*.md`, `K-段階的機能追加-小分けタスク設計.md`** — pure domain knowledge, no runtime coupling.
- **`schemas/*.schema.json`** — JSON Schema draft 2020-12. Validated with the `jsonschema` Python library here, but the schema files themselves are runtime-agnostic; any JSON Schema validator in any language works.
- **`scripts/lateralex/`** — plain Python (`vocab.py`, `validate.py`, `route.py`, `logger.py`, `pipeline_dryrun.py`). No Claude Code API calls anywhere in this package — it only reads/writes JSON files. This is the actual decision-making engine and needs no porting at all, only a different caller.
- **`fixtures/`** — golden/smoke/invalid JSON, and the frozen parablex transcript. Reusable as-is for the new runtime's own regression tests.

## What's Claude-Code-specific (replace this)

- **`.claude/agents/lateralex-{plan,research,execution}.md`** — thin pointers in Claude Code's subagent frontmatter format (`name`/`description`/`tools`/`model`). A port needs the equivalent construct in the target runtime: Codex's own subagent/tool-definition mechanism, or Gemini's agent config, translating each `capabilities.json` flag into that runtime's actual permission/tool list (see the `tools:` line in each `.claude/agents/*.md` file for the mapping this repo uses as a reference).
- **`adapters/claude-code/DISPATCHER.md`** — the orchestration runbook, written in terms of "the Agent tool," "the main session," Claude Code's specific invocation model. A port needs an equivalent runbook (or equivalent code) for however the new runtime invokes sub-tasks and gets their output back — the *logic* (assemble input → validate → invoke → save hop → validate output → route → follow the decision) carries over unchanged; only the invocation mechanics differ.

## Porting checklist

1. Copy `core/`, `schemas/`, `scripts/`, `fixtures/`, `tests/`, `pytest.ini` unchanged.
2. Verify the decision layer needs nothing runtime-specific: `pytest` should pass identically, since it never touches an LLM.
3. Write the new runtime's agent-definition equivalent of `.claude/agents/*.md`, one per agent, each pointing at the same `core/agents/<name>/prompt.md`.
4. Write the new runtime's equivalent of `DISPATCHER.md` — same hop-loop logic, different invocation calls.
5. Run the golden 3-hop expense-app fixture through the new dispatcher by hand once, and separately through `python -m lateralex.pipeline_dryrun` — per `core/VERIFICATION.md`'s Level 3, the **routing decisions must match exactly** (same JSON in, same `route.py`, so this is actually guaranteed by construction — if it doesn't match, something in the port reassembled a hop differently, not a "runtime difference" to shrug off).
6. Level 3's *content* half (do the new model's actual findings substantially overlap a reference run) is the only part that's genuinely runtime-dependent — that's the real test of the port, not the plumbing.
