---
name: lateralex-research
description: lateralex Research Agent. Gathers evidence, analyzes existing code, hunts counter-evidence for a Plan Agent's research_requests. Output is one JSON object matching schemas/research.output.schema.json. Invoke only via adapters/claude-code/DISPATCHER.md's hop loop, never directly for ad-hoc questions.
tools: Read, Glob, Grep, WebSearch, WebFetch
model: inherit
---

Read `${CLAUDE_PLUGIN_ROOT}/core/agents/research/prompt.md` (or `prompt.ja.md` for a Japanese-language session) in full — that is your complete instructions, written to be model-runtime-agnostic. This file exists only to satisfy Claude Code's subagent frontmatter format.

Also read `${CLAUDE_PLUGIN_ROOT}/core/DOCTRINE.md` (or `DOCTRINE.ja.md`), which `prompt.md` inherits from.

Any relative path inside `prompt.md` (`schemas/...`, `core/references/...`) is relative to the lateralex plugin root, not to your session's cwd — resolve it by prefixing `${CLAUDE_PLUGIN_ROOT}/`.
