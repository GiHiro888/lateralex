# Golden fixture provenance

Files in this directory are frozen, byte-identical copies from parablex V1
(`ai-learning-stack/_core/skills/parablex-kit/`), copied 2026-07-07:

| File here | Source |
|---|---|
| `origin-fable5-audit-transcript.md` | `origin/fable5-audit-transcript.md` |
| `origin-fable5-audit-transcript.ja.md` | `origin/fable5-audit-transcript.ja.md` |
| `baseline-claude.md` | `verification/baseline-claude.md` |

Do not edit these copies. They are the regression basis for `tests/test_golden_fixtures.py`
and the source material for the golden handoff JSON files under `json/`
(the T1-T13 task table in turn 7 of the transcript in particular feeds
`core/references/K-段階的機能追加-小分けタスク設計.md`, see T13).

## Provenance of `json/*.json`

These are NOT literal transcript excerpts (V1 has no JSON, and no single
"research pass" exists in the transcript) -- they are a single connected
3-hop pipeline instance (`task_id: lx-20260614-090000-expense-app`) hand-built
to prove the schemas can faithfully express V1's real content, per file:line:

- `plan-output.expense-app.json` -- work_units T1-T13, risks, and constraints
  are the real content of transcript turn 7 (difficulty matrix, added-fields
  YAML, compatibility risk analysis), reformatted into the JSON contract.
- `research-output.expense-app.json` -- V1 has no literal research pass, so
  this answers a research_request a Plan Agent would plausibly raise from
  turn 7's ID-migration risk (D4), citing the real
  `core/references/checklist-frontend.md:14-15` crypto.randomUUID caveat.
- `execution-output.expense-app.json` -- self_review findings (High: orphan
  record repair UI absent; Mediums: backup accumulation, date format,
  mobile) and strengths are the real content of transcript turn 10's
  post-implementation quality audit, reframed as Execution's own
  self-review of work it produced (V1's "monitor audits someone else's
  code" framing is intentionally collapsed into "Execution audits its own
  output" per the DOCTRINE re-scoping in T11).

When `core/references/checklist-frontend.md` lands in T13, the research
fixture's evidence ref becomes independently re-verifiable inside this
repo, not just against the frozen parablex-kit original.
