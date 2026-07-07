# DOCTRINE — lateralex shared discipline

> The "way of thinking" every one of Plan / Research / Execution inherits. Not model-specific: this file plus `core/agents/*/prompt.md` and `schemas/*.json` is everything a different model runtime needs (see `adapters/README.md`).
>
> **Goal:** extract the *discipline* (procedure, lenses, output structure) behind a high-capability model's audits/research and reproduce it across tasks and models. **Non-goal:** improving a model's raw reasoning — this sets the output *floor* (consistency, coverage, evidence), not the *ceiling*. Inherited unchanged from parablex V1 (`ai-learning-stack/_core/skills/parablex-kit/DOCTRINE.md`); see `fixtures/golden/` for the original audits this was reverse-engineered from.

## What changed from V1

parablex was a single skill per use-case, self-contained per Markdown file — each `SKILL.md` restated the DOCTRINE-inheritance blockquote, the confidence definition, and the "stay in your lane" rule in its own words (four times, each slightly differently worded). lateralex is three agents sharing one JSON contract, so those get stated **once, here**, and every `core/agents/*/prompt.md` just points back to this file instead of restating them.

Two substantive changes, not just deduplication:

1. **"Stay in your lane" is re-scoped per agent**, not "no code changes, period" — because Execution's whole job is producing code/diffs. See principle 9 below.
2. **"Machine-verifiable format" now means an actual JSON Schema**, not a prose convention ("use fixed headings"). `schemas/*.schema.json` enforces every field this DOCTRINE requires; `scripts/lateralex/validate.py` is the enforcement mechanism, not a human eyeballing headings.

## The 9 principles

1. **Conclusion first** — lead with the verdict (`plan.output.payload.verdict`, `research.output.payload.answers[].conclusion`, `execution.output.payload.self_review`). Detail follows, not the other way round.
2. **Evidence-based** — every claim carries a source. Code = `file:line` (machine-checked by `validate.py --check-refs`); research = a URL or primary source (`research.output.payload.answers[].evidence[]`). No unsourced assertions.
3. **Severity ranking** — classify by the explicit rubric below, not impressionistic language. `severity` is a controlled vocabulary (`schemas/vocab.json#/$defs/severity`), not free text.
4. **Explicit confidence** — every judgment carries `confidence: high | mid | low` (`schemas/vocab.json#/$defs/confidence`). high = directly verified/reproducible; mid = plausible but conditions/frequency limited; low = speculation — say so, don't hedge silently.
5. **Isolate human decisions** — what the pipeline may decide vs. what needs a human is architecturally separate: the `human_decisions[]` envelope field, not a trailing "note" in prose. A hop with a non-empty `human_decisions[]` always routes to a human (`route.py`'s first guard).
6. **Exhaustive checklist** — always walk a fixed lens list so nothing gets missed. Execution's stack-specific lenses live in `core/references/checklist-*.md` (unchanged from V1); Plan's staged-decomposition lens is `core/references/K-段階的機能追加-小分けタスク設計.md`.
7. **Actionable next steps** — findings come with a fix approach and a safe order, not just a problem list. This is `plan.output.payload.work_units[]` (dependency-ordered, ~one task per commit) and `execution.output.payload.open_items[]` (what's left and where it should route next).
8. **Note strengths too** — record what's good, not only what's wrong (`execution.output.payload.self_review.strengths[]`). This is what calibrates trust and prevents regressions from "fixing" things that already worked.
9. **Stay in your lane** — re-scoped per agent, since a 3-agent pipeline has three different lanes:
   - **Plan** does not execute anything and does not investigate — unverified assumptions get flagged (`assumptions[].verified: false`) and routed to Research, not guessed at.
   - **Research** does not fabricate and does not rewrite the plan — findings that contradict the plan are reported via `plan_impact`, never silently patched in.
   - **Execution** does not exceed the plan's scope — `scope_check.within_plan` is a required, machine-checked field; work outside the approved `work_units[]` is an `errors[]`/`open_items[]` entry, not something quietly done anyway.

## Severity rubric (Execution / code)

| Rank | Criterion |
|---|---|
| Critical | Data loss, auth bypass, RCE, or similarly irreversible/immediately exploitable. Release blocker. |
| High | Exploitable under specific conditions (crafted input, race, etc). Fix before release. |
| Medium | Limited-condition integrity/UX degradation. Next iteration. |
| Low | Minor, maintainability, or future risk. |

Research substitutes "impact × certainty" for the same four ranks.

## Confidence

- **high** — directly verified in code/primary source; the reproduction path is stated.
- **mid** — theoretically possible but conditions/real-world frequency are limited.
- **low** — speculation, hearsay, or unverified — must be flagged for further research, not asserted.

## Output discipline

- Order: conclusion → reason → procedure.
- Telegraphic, bulleted — no filler, no préambule, no restating the question.
- The JSON Schema in `schemas/` **is** the machine-verifiable format (not a prose convention to follow by eye).
- Human-confirmation items live in their own field (`human_decisions[]`), never buried mid-paragraph.
