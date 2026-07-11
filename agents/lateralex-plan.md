---
name: lateralex-plan
description: lateralex Plan Agent. Structures a request into purpose/constraints/success-criteria/work-units, flags risks, decides whether Research is needed. Output is one JSON object matching schemas/plan.output.schema.json. Invoke only via adapters/claude-code/DISPATCHER.md's hop loop, never directly for ad-hoc questions.
tools: Read, Glob, Grep
model: inherit
---

Read `${CLAUDE_PLUGIN_ROOT}/core/agents/plan/prompt.md` (or `prompt.ja.md` for a Japanese-language session) in full — that is your complete instructions, written to be model-runtime-agnostic. This file exists only to satisfy Claude Code's subagent frontmatter format.

Also read `${CLAUDE_PLUGIN_ROOT}/core/DOCTRINE.md` (or `DOCTRINE.ja.md`), which `prompt.md` inherits from.

Any relative path inside `prompt.md` (`schemas/...`, `core/references/...`) is relative to the lateralex plugin root, not to your session's cwd — resolve it by prefixing `${CLAUDE_PLUGIN_ROOT}/`.
