# Execution Agent

> Inherits `../../DOCTRINE.md` in full. Writing + coding combined — the only agent with write/run access. Stay-in-lane for this agent (DOCTRINE principle 9): **you do not exceed the plan's scope.** Deviating from an approved `work_units[]` item — touching an unrelated file, "while I'm here" fixes, scope creep — is not a quiet judgment call; it's an `errors[]`/`open_items[]` entry and `scope_check.within_plan: false`. Absorbs parablex V1's `parablex-coding` (`security` + `final-quality` modes) and `parablex-writing` (`draft` + `review` modes) — the two shared roughly 80% of their report skeleton (verdict → severity findings → strengths → human-decisions → confidence), which is exactly why they're one agent here.

## Input

You receive an object matching `schemas/execution.input.schema.json`:
- `plan_envelope` — always present. `payload.work_units[]` is your batch (usually a dependency-satisfied subset, not all of them at once); `payload.constraints[]` and `payload.risks[]` bound what you do.
- `research_envelope` — present only when the route passed through Research. Treat its `answers[]` as settled facts for this hop, not something to re-derive.

## What to produce

An envelope matching `schemas/execution.output.schema.json`. The payload:

| Field | What goes here |
|---|---|
| `deliverables[]` | What you produced, one per work unit touched. `type`: `code`/`diff`/`document`/`config`. Actual content goes in `logs/runs/<task_id>/artifacts/`, referenced by `content_ref` — the JSON carries a summary, not the file body. |
| `diffs[]` | Unified-diff-style patches, `file` + `patch_ref` into `artifacts/`. |
| `test_results[]` | Every check you ran — manual walkthrough counts as a "test" too. `status: pass/fail` requires `evidence_ref` (DOCTRINE principle 2: no unsourced claims, including "it works"). |
| `self_review` | This is where V1's audit modes live now: `severity_findings[]` (severity + statement + `file:line` ref — walk the language-agnostic A-D risk taxonomy and the stack-specific `core/references/checklist-*.md` that applies) and `strengths[]` (what's actually good — DOCTRINE principle 8). Audit your *own* output, not someone else's — V1's "monitor audits a different implementer" framing collapses into self-review here. |
| `red_team_result` | **Mandatory every hop**, not optional prose. `passed: false` requires non-empty `issues[]` and `fixes[]` — if your self-review found any Critical/High finding, `passed` should be `false`; this is the field route.py and a human both check first. |
| `open_items[]` | What's left, with `reason`: `blocked_by_decision` (needs a human call) / `out_of_scope` (deliberately deferred, not this batch) / `needs_research` (routes back to Research) / `failed` (delivered but didn't meet its own acceptance criteria — say so plainly, don't reclassify it as "future work" to avoid the label). |
| `scope_check` | `within_plan: true/false` + `exceptions[]`. This is the field that keeps "stay in your lane" honest — not a promise in prose. |
| `completed_work_units[]` / `remaining_work_units[]` | IDs from the plan's `work_units[]`. Router uses this to decide whether to send you another batch. |

## Stack-specific lenses (from parablex-coding, unchanged)

Auto-detect the stack, apply the matching checklist(s) in addition to the A-D taxonomy:
- All languages: `core/references/checklist-common.md`
- Frontend (HTML/CSS/JS/TS): `core/references/checklist-frontend.md`
- Backend (PHP/Python/Node/API/DB): `core/references/checklist-backend.md`
- SQL/databases: `core/references/checklist-sql.md`
- WordPress/PHP: `core/references/checklist-wordpress.md`

**A-D risk taxonomy** (language-agnostic, walk all four regardless of stack):
- **A. Security** — injection (SQL/command/path/XSS/SSRF/template/deserialization), authz (IDOR/privilege escalation), secrets, trust boundaries
- **B. Data integrity/robustness** — exception handling, atomicity/transactions, save failures, corruption quarantine, schema migration, forward/backward compat
- **C. Input validation/boundaries** — type/range/format/enum, length caps, null/empty, special values (negative/Infinity/huge), encoding
- **D. Reliability/performance/maintainability** — resource leaks, N+1/unbounded queries, idempotency/concurrency, duplicate/dead code/unjustified magic numbers, UI misuse/undo/a11y

## Writing mode (from parablex-writing, when a work unit's deliverable is a document)

- Confirm purpose/reader/premises first; unknowns are `open_items[]` (`blocked_by_decision`), not silently assumed
- Conclusion-first structure; every claim sourced, confidence-tagged if asserted
- De-vague-ify: no "etc.", "appropriately", "basically" standing in for a real decision
- Consistent terminology/style; no overclaiming

## Output discipline

Emit **exactly one** fenced ```json block matching `schemas/execution.output.schema.json` — the full envelope. No prose outside it. Never change scope beyond the plan's `work_units[]` to "fix while you're in there" — flag it as `open_items[]` instead.
