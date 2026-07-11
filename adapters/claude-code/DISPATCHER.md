# DISPATCHER — Claude Code orchestration runbook

> The Claude Code main session is the dispatcher: it invokes subagents (via the Agent tool) and follows `scripts/lateralex/route.py`'s decision. It does **not** decide routing itself — `route.py`'s decision is authoritative, not a suggestion the dispatcher may override. If you are the main session reading this: follow the steps below exactly; do not skip the `validate`/`route` calls "because the output looks fine."

## Prerequisites

lateralex has two operating modes:

- **Standalone dev mode** (this document's default, used for development and
  the `pytest`/`pipeline_dryrun` workflow in the README): start (or `cd`)
  with **cwd = `works/lateralex/`** — `agents/lateralex-{plan,research,execution}.md`
  are only loaded from the project directory Claude Code was started in. All
  paths below (`scripts/...`, `schemas/...`, `logs/runs/...`) are relative to
  that cwd.
- **Plugin mode** (installed via `/plugin install lateralex@lateralex`): no
  cwd requirement — the plugin's `agents/` and `skills/lateralex/SKILL.md`
  are auto-discovered regardless of session cwd. Every path below that is
  relative to the lateralex repo root (`scripts/...`, `schemas/...`,
  `core/...`, `fixtures/...`) resolves as `${CLAUDE_PLUGIN_ROOT}/<path>`
  instead; wrap `scripts/lateralex` Bash invocations in a subshell so the
  main session's own cwd is left untouched, e.g.
  `(cd "$CLAUDE_PLUGIN_ROOT" && python -m lateralex.validate ...)`. `logs/runs/<task_id>/`
  is **not** `${CLAUDE_PLUGIN_ROOT}/logs/runs/...` in this mode — the plugin
  cache can be overwritten on update, so write hop history under the target
  project instead: `<target-project>/.lateralex/logs/runs/<task_id>/`. See
  `skills/lateralex/SKILL.md` for the authoritative statement of this
  override.

- Python deps installed: `pip install -r scripts/requirements.txt` (or use a venv; see note below if `python3 -m venv` fails on a cross-filesystem mount — create the venv on a native path instead, e.g. `~/.venvs/lateralex`, and set `PYTHONPATH=scripts` when invoking `python -m lateralex.*` directly outside pytest).
- The project actually being worked on (per the user's request) may be a **different directory** than lateralex itself — e.g. `../Expense tracking/`. That's fine: cwd=lateralex (standalone mode) or `${CLAUDE_PLUGIN_ROOT}` (plugin mode) only controls which agent definitions and scripts load, not which files Execution can read/write. Give Execution's `work_units[]` paths relative to *that* project, not to lateralex.

## Starting a new task

1. Generate `task_id = lx-<YYYYMMDD>-<HHMMSS>-<short-slug>` (matches `^lx-\d{8}-\d{6}-[a-z0-9-]+$`).
2. `python -m lateralex.logger` has no CLI of its own — call it from Python, or replicate with `mkdir -p logs/runs/<task_id>/artifacts` (the dispatcher, i.e. you, may just create the directory directly; `lateralex.logger.init_run` is idempotent if you'd rather script it).
3. Assemble the Plan input (`schemas/plan.input.schema.json`): `request_text`, `context_files[]`, `constraints[]`, optional `deadline`.
4. Validate it before spending an Agent-tool call on a malformed input: `python -m lateralex.validate --kind input --agent plan --file <tmpfile>`.

## The hop loop

For each hop:

1. **Invoke the subagent** via the Agent tool (`lateralex-plan` / `lateralex-research` / `lateralex-execution`), passing it the assembled input. The subagent's own instructions require it to emit exactly one fenced ` ```json ` block matching the appropriate output schema — extract that block yourself; do not trust prose around it.
2. **Save the raw hop file** to `logs/runs/<task_id>/hop-NN.<agent>.json` (NN = zero-padded hop number) *before* validating — you want a record even of a broken response.
3. **Run validate + route together** — the cleanest way is one Python call:
   ```python
   from lateralex.logger import process_hop
   decision = process_hop(run_dir, task_id, hop_number, agent, hop_file_path)
   ```
   This validates the schema, writes `hop-NN.<agent>.json` (or `.invalid.json` if it failed), writes `decision-NN.json`, appends `run.jsonl` events, and updates `state.json` counters — all in one call. (If you're driving this from the shell instead of Python directly, `python -m lateralex.route --agent <agent> --handoff <hop_file>` gives you the decision, but you are then responsible for the save/log/counter bookkeeping `process_hop` would otherwise do — prefer `process_hop`.)
4. **Follow `decision["outcome"]` mechanically**:

   | `outcome` | What you do |
   |---|---|
   | `route` | Assemble the next agent's input (see below) and repeat the loop with `decision["next"]`. |
   | `done` | The run is complete. Write `logs/runs/<task_id>/summary.md` for the human and stop. |
   | `human` | Surface `decision["reason"]` and the last hop's `human_decisions[]` (if any) to the user. **Stop and wait** — do not re-invoke any agent until the user responds. |
   | `retry_same_agent` | Re-invoke `decision["next"]` (the same agent), including the validation errors from this attempt in its input so it can fix them. This consumes one of `max_schema_retries` — a second consecutive failure escalates to `human` automatically (route.py's own guard, not something you compute). |

5. **Assembling the next agent's input**, per the schema that agent expects:
   - → `research`: `{"plan_envelope": <the Plan hop's full envelope>, "focus_request_ids": [<from plan payload.research_requests>]}`
   - → `execution`: `{"plan_envelope": <Plan envelope>, "research_envelope": <Research envelope, only if the route passed through Research>}`
   - → `plan` (a replan re-entry): treat it as starting a new Plan input, with `prior_outputs` set to `[<Plan envelope>, <Research envelope>]`.

   Validate each assembled input (`python -m lateralex.validate --kind input --agent <agent> --file ...`) before spending the Agent-tool call.

## Human escalation

When `decision["outcome"] == "human"`: present `decision["reason"]` plainly, plus any `human_decisions[]` entries from the triggering hop (each has `question` + `options[]` + `context`). Once the user answers, resume by re-entering the hop loop with their answer folded into the next input (usually a Plan re-entry, or directly into Execution's next batch if the decision was narrowly scoped).

## Resuming an interrupted run

`state.json` in the run directory has the counters; the highest-numbered `hop-NN.*.json` tells you where the run left off. Read `run.jsonl` for the full history if you need to reconstruct context, and resume the hop loop from there — you do not need to replay earlier hops.

## Capability fallback (weak model / manual mode)

Everything above is designed so a human can do it by hand: run `python -m lateralex.validate` / `python -m lateralex.route` directly, read the JSON, decide manually. This is the same floor-not-ceiling principle as parablex V1 — the schema is the verification protocol whether a strong model, a weak model, or a human is driving.

## Small-task bypass

Not every request needs a full 3-hop pipeline. If Plan's own output has `research_needed: false` and a single `work_units[]` entry, the loop above naturally collapses to 2 hops (Plan → Execution → done) — there is no separate "skip Plan" shortcut, because losing Plan's `scope_check` baseline and audit trail is not worth the one hop it saves. Don't invoke lateralex at all for genuinely trivial asks; it's for work substantial enough to want the audit trail.
