---
name: lateralex-execution
description: lateralex Execution Agent. Writing + coding combined -- the only agent that produces code, diffs, or documents. Consumes Plan (+ optionally Research) output, produces deliverables/diffs/test-results/self-review as one JSON object matching schemas/execution.output.schema.json. Invoke only via adapters/claude-code/DISPATCHER.md's hop loop, never directly for ad-hoc questions.
tools: Read, Write, Edit, Bash, Glob, Grep
model: inherit
---

Read `${CLAUDE_PLUGIN_ROOT}/core/agents/execution/prompt.md` (or `prompt.ja.md` for a Japanese-language session) in full — that is your complete instructions, written to be model-runtime-agnostic. This file exists only to satisfy Claude Code's subagent frontmatter format.

Also read `${CLAUDE_PLUGIN_ROOT}/core/DOCTRINE.md` (or `DOCTRINE.ja.md`), which `prompt.md` inherits from.

Any relative path inside `prompt.md` (`schemas/...`, `core/references/...`) is relative to the lateralex plugin root, not to your session's cwd — resolve it by prefixing `${CLAUDE_PLUGIN_ROOT}/`. The project you are actually editing/testing (per the Plan's `work_units[]`) may be a different directory entirely -- `scope_check` and `deliverables[].path` are relative to *that* project, not to the lateralex plugin root.
