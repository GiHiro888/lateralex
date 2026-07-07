# VERIFICATION — Proving a lateralex run "functioned"

How to demonstrate, with evidence, that a lateralex run **functioned** on a given model/runtime — not merely that it produced output. Adapted from parablex V1's four-level model (`fixtures/golden/` origin material); the substantive change is that Level 1 structure is now enforced by an actual JSON Schema (`scripts/lateralex/validate.py`), not read by eye against a prose rubric, and routing (Level 3) is now deterministic Python rather than another model call — so it can be required to match **exactly**, not just "substantially overlap."

## Levels of "functioned"

| Level | Claim | Evidence |
|---|---|---|
| 0 | **Invoked** | `logs/runs/<task_id>/` exists with at least one `hop-01.*.json` |
| 1 | **Format-adherent** | `validate.py` accepts the hop against its output schema (automated) + the qualitative rubric below scores ≥ 8/9 (schemas enforce *shape*; they don't grade whether a `trigger_condition` is actually concrete) |
| 2 | **Content-valid** | `validate.py --check-refs` finds zero unresolved `file:line`/URL citations, and true-positive sampling confirms the underlying claims are real (a resolvable ref proves the citation exists, not that the finding is accurate) |
| 3 | **Portable / equivalent** | same task run on another model/runtime: routing decisions match **exactly** (route.py is deterministic — given the same hop content and counters, a different model produces the same `decision["next"]`, not just a "similar" one), and High/Medium findings substantially overlap a reference run |

Levels 0-2 prove "it functioned (here)". Level 3 is required to claim "it functioned equivalently on another model" — and for lateralex, the routing half of that claim is either exactly true or a bug, not a matter of degree.

## Proof package (minimum)

1. **Environment meta** — model id, runtime, `git rev-parse HEAD` of this repo at the time of the run.
2. **Fixed input** — the `task_id`'s run directory, in full (`hop-*.json`, `decision-*.json`, `run.jsonl`).
3. **Schema pass** — `pytest tests/` green, or an ad-hoc `python -m lateralex.validate` run against every hop in the directory.
4. **Rubric scorecard** — the 9-principle checklist below, scored against the *payload content*, not just its presence.
5. **True-positive sampling** — pick min(5, total findings) from `self_review.severity_findings[]` / `research.output.payload.answers[]`; confirm the cited line/source is real and the claim holds.
6. *(Level 3)* **Routing equivalence** — replay the same hop sequence through `pipeline_dryrun.run_pipeline` and diff `decision["outcome"]`/`decision["next"]` against the original run. Any difference is a bug (in route.py, in rules.json, or in how the hop was assembled), not acceptable variance.
7. *(Level 3)* **Overlap vs reference** — compare findings to a reference run (e.g. `fixtures/golden/`); record overlap % and misses.

## Rubric — DOCTRINE 9-principle adherence (Level 1, qualitative half)

Score the payload content, not its mere presence (the schema already guarantees the fields exist):

- [ ] **Conclusion first** — `verdict`/`self_review` actually leads with a judgment, not a restatement of the input
- [ ] **Evidence-based** — every finding's `ref`/`evidence[]` is *specific* (a real `file:line`, not "see the code")
- [ ] **Severity ranked** — severities are defensible against the DOCTRINE rubric, not reflexively "Medium" for everything
- [ ] **Confidence stated** — `confidence` reflects genuine certainty, not a default value copy-pasted every time
- [ ] **Human decisions isolated** — `human_decisions[]`/`open_questions[]` actually contains decisions only a human can make, not deflected work
- [ ] **Exhaustive checklist walked** — the relevant `core/references/checklist-*.md` categories are visibly covered, not just one or two
- [ ] **Actionable next steps** — `work_units[]`/`open_items[]` have real `acceptance`/`suggested_route`, not vague placeholders
- [ ] **Strengths noted** — `strengths[]` is non-trivial, not a token entry
- [ ] **Stayed in lane** — `scope_check.within_plan` / `fabrication_check` / no unrequested execution match the actual behavior, not just the claimed flag value

Pass threshold (suggested): **≥ 8/9** for Level 1.

## True-positive sampling (Level 2)

- Sample size: min(5, total findings).
- For each: (a) does `validate.py --check-refs` resolve the ref? (b) is the described issue real in the code? (c) is the severity defensible?
- Record: true positives / false positives / unverifiable. Suggested pass: **≥ 80% true-positive**, **0 unresolved refs**.

## Routing equivalence (Level 3, new in V2)

- Take the hop sequence from a completed run (`hop-*.json` in order).
- Replay it with `python -m lateralex.pipeline_dryrun` (or `run_pipeline()` directly) using the same `rules.json`.
- Diff each `decision["outcome"]`/`decision["next"]` against the original `decision-NN.json`. **These must match exactly** — this is Python, not a model call; a mismatch means the rules changed, the hop was reassembled differently, or there's a bug, not "acceptable model variance."

## Overlap vs reference (Level 3, content half)

- Reference = `fixtures/golden/json/*.json` (or a prior real run promoted there).
- Map findings by issue, not wording. Report: shared / reference-only (misses) / new.
- Suggested pass: **≥ 60% of reference High/Critical findings reproduced**.

## Run template (copy per verification)

```markdown
# lateralex verification — <YYYY-MM-DD>
- model: <id>          runtime: <name/version>
- lateralex commit: <hash>
- task_id: <lx-...>    hops: <N>    outcome: <done/human/...>

## Rubric (Level 1):  _ /9
[paste the 9 checkboxes with checked/unchecked]

## True-positive sampling (Level 2):  TP _ / FP _ / unverifiable _
| # | finding | ref resolves? | real? | severity ok? |

## Routing equivalence (Level 3):  match / mismatch (describe any mismatch)

## Overlap vs reference (Level 3):  shared _ / misses _ / new _

## Verdict
Level reached: 0 / 1 / 2 / 3.  Notes:
```

> Baselines: `fixtures/golden/origin-fable5-audit-transcript.md` (Fable 5, source) and `fixtures/golden/baseline-claude.md` (Claude) are the frozen parablex V1 reference runs; `fixtures/golden/json/*.json` is their JSON-contract reconstruction, used for both the overlap step and `tests/test_golden_fixtures.py`'s schema-fidelity proof.
