---
name: lateralex
description: Runs the lateralex Plan/Research/Execution multi-agent pipeline for audits, research, and implementation work with a machine-verifiable audit trail. Trigger on "監査"/"コードレビュー"/"公開前チェック"/"audit"/"code review", "調査"/"技術選定"/"比較検討"/"research", "文書作成"/"推敲"/"仕様書"/"writing", "計画レビュー"/"設計レビュー"/"ストレステスト"/"plan review". Supersedes the older single-shot parablex-coding/parablex-research/parablex-writing/parablex-plan skills, which are frozen/reference-only.
---

# lateralex

lateralex is a 3-agent pipeline (Plan → Research → Execution) with JSON Schema
contracts and a deterministic Python router — not a single-shot prompt skill.
Do not answer the triggering request directly; hand off to the orchestration
procedure below.

## What to do

1. Read `${CLAUDE_PLUGIN_ROOT}/adapters/claude-code/DISPATCHER.md` (or
   `DISPATCHER.ja.md` for a Japanese-language session) in full — that is the
   complete hop-loop operating procedure (build input → validate → invoke
   subagent via Agent tool → save hop → validate output → route → repeat).
2. **Path resolution override**: wherever DISPATCHER.md gives a path relative
   to the lateralex repo root (`scripts/...`, `schemas/...`, `core/...`,
   `fixtures/...`), resolve it as `${CLAUDE_PLUGIN_ROOT}/<path>` instead of a
   cwd-relative path — this skill runs as an installed plugin, not from a
   session rooted at the lateralex repo. For Bash invocations of
   `scripts/lateralex` (e.g. `python -m lateralex.validate`, `python -m
   lateralex.route`), run them in a subshell so the main session's own
   working directory is left untouched:
   ```
   (cd "$CLAUDE_PLUGIN_ROOT" && python -m lateralex.validate --kind input --agent plan --file <tmpfile>)
   ```
3. **Log location override**: DISPATCHER.md's `logs/runs/<task_id>/` is
   relative to the lateralex repo in its standalone-dev mode. When invoked as
   a plugin, write hop history under the **target project you are actually
   working on**, not under `${CLAUDE_PLUGIN_ROOT}` (the plugin cache can be
   overwritten on update, so it is not a safe place for an audit trail):
   `<target-project>/.lateralex/logs/runs/<task_id>/`.
4. Subagents (`lateralex-plan`, `lateralex-research`, `lateralex-execution`)
   are auto-discovered from this plugin's `agents/` directory — invoke them
   by name via the Agent tool exactly as DISPATCHER.md describes.

## When not to use this skill

For a single trivial question or a one-hop-sized task, DISPATCHER.md's own
"小タスクバイパス" (small-task bypass) section still applies: Plan can route
straight to Execution and skip Research. There is no separate shortcut that
skips this skill's orchestration entirely — see DISPATCHER.md for why.
