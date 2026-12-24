# impl — Phase B procedure (Build) + Step 0.SC + the anti-patterns

Read from the spine (`SKILL.md` Contract rule 1) at the moment it names; every rule here is standing for the whole phase.

## Phase B — Build

> **Stance: turn `[ ]` into `[x]` rule-by-rule. New behaviour gets its test in the same unit; work `per profile.carve-out` needs none. The `## Earned rules` briefing comes before every unit (Contract rule 3). One rule, one line of evidence in chat. NO "I'll defer X to a Pass 2" thinking. `<typecheck>` after every changed file.**

## Step 0.SC — Load the surface contract (SC-STUB v3)

Run this ONLY when about to reason over a surface-shape rule — the shape vocabulary is the loaded registry's own `applies-to` values, never a list recalled without it. A structural, data-layer, or non-surface task skips it entirely. Then, only if this lane ships a rule registry:

1. Registry path = key-grep `SAID.docs-root:` (scalar) on the `## Lane` block + `/ux/feature-ux-rules.md`. No `SAID.docs-root:` key -> HALT.
2. Registry absent -> bearing-gated: a **surface-bearing** lane (`SAID.surface: <medium>`) FAILs with a named redirect (ship the surface contract) — it cannot proceed with a hollow gate; a `SAID.surface: none` lane SKIPs (proceed without one, never HALT, never invent a rule).
3. Present -> LOAD it WHOLE; echo its `SC-HEADER` `token, N rules`. A missing or malformed header, or a count other than the rows read, is a printed remark; the rows read stand. Never grep a single row.
4. Reason over the LOADED registry only; cite rule ids. Never restate or re-derive a mapping from memory.

Procedure:

1. **For a surface-governed task, order rules by blast radius per the loaded registry** (Step 0.SC) — cheapest first (a non-surface task skips it). The bundle + ordering come from the loaded registry (cross-cutting rules first -> entity-shape deepest -> wire-contract reshape -> visual-parity last), not hardcoded `docs/ux/*.md` filenames.
   - Wire-contract reshape — response-schema rewrite per Phase A captured bytes.
   - Parity gaps — DEFERRED to the Phase C check `per profile.parity`; don't pre-tune.

2. **Build each unit until its check passes.** New behaviour gets its test in the same unit; the order of the two is yours, and no test has to be seen failing first. Where tests live and what may be mocked are the lane's `## Earned rules`: apply the ids briefed for this unit (Contract rule 3), never a convention recalled from memory.

3. **Structural work (`per profile.carve-out`):** change the source, run `<typecheck>` + the tests of what changed to verify no regression (skip either where the profile leaves it unbound). A change that turns out to add behaviour gets its test.

4. **After each rule satisfied** — one line in chat: file:line of change + which Acceptance `[ ]` bullet flips to `[x]` + `<typecheck>` result; then the next rule, with no wait.

5. **Tag changed callsites `per profile.tag`** — the slot says whether this family tags at all, and what carries no tag.

6. **A message from the operator** is taken at once: finish the current `<typecheck>`, then do what it says. It stops the build only when it says so.

Phase B continues until all Acceptance `[ ]` bullets except the parity bullet are flipped and every acceptance line of a covered requirement this task brings holds. Parity bullets close in Phase C `per profile.parity`.

## Anti-patterns

- **Don't merge with `/said:add-task`.** Add-task creates the backlog entry; this skill implements an existing entry. Separate skills, separate phases of the per-task lifecycle.
- **Don't subsume `/said:review-ux`.** The UX gate is deliberately separate; this skill INVOKES it at Phase C, doesn't replace it. The split exists because "implementation agent declares done, QA agent rubber-stamps" is the regression-shipping pattern the separation guards against.
- **Reference comments, where the profile tags at all: `// <task-id>` only.** NOT `// <task-id>: <anything>` — the suffix is what produced the prose problem.
- **Don't wait for a "go", "next" or "proceed".** No boundary between phases, rules or tasks is a question.
- **Don't run on `Status: Done` tasks.** BLOCK; for follow-ups on COMMITTED Done tasks (`git log --all --grep <task-id>` non-empty), redirect to `/said:add-task`. Pre-commit Done tasks MAY be amended in place per template-tasks.md pre-commit carve-out, by the mid-flight rule below.
- **Don't silently fold mid-flight scope additions.** When operator's message during any phase introduces a requirement the task does not state, classify it, say which it is, and go on:
   - **Within scope** (the Acceptance or a covered requirement implies it) -> proceed.
   - **Scope-creep, task uncommitted** (`git log --all --grep <task-id>` empty) -> amend `### Decisions` (his words, with the date) and `### Acceptance` in place; check the new requirement as `/said:add-task` Step 1 does. His message is the word for it.
   - **Scope-creep, task committed** -> `/said:add-task <feature-id>` for the new requirement. Current task stays as shipped.
  Never silently fold; never silently split. The classification IS the discipline.
- **Operator questions wait, and hold only their own task.** There are three: an Acceptance that only a change of it, of a requirement or of an operator's decision satisfies (`phase-a.md` step 8); work that would change what the product does in a way no requirement states; a task carrying an unresolved `Blocked-on question <id>` marker. For each, `impl` **classifies it as an operator question**, never decides it under a blanket autonomy grant (a grant covers how-to-build choices only) and never folds it silently: write the task's `**Blocked-on question:** <id>` field with the question in `### Why`, leave the task `Todo`, name it in the report and go on with the next task that does not depend on it. The hold is enforced twice: a marked task is not **started**, save by the `ahead` form (`phase-a.md` step 9), and never **closed** -- Phase C runs the bundled `hold-gate.py` on it, and a HOLD/FAIL is a close blocker. A `## Lifted holds` record lifts it. `impl` **emits no `goal:` line and coins no `OPERATOR-QUESTION-HELD`**: the orchestrator that owns the `goal:` line does. A soft review finding, a split of a task and a choice of how to build are never operator questions: the session decides and reports.
- **Don't invent new `###` headers when closing tasks.** The section list in template-tasks.md is exhaustive. Any new header is a regression to the multi-pass drift the conformance-fold settlement retired.
- **Don't extend or wrap a generic multi-pass feature-development skill.** Those produce the multi-pass churn this driver escapes. `/said:impl` supersedes them for SAID-architected features (any feature with `docs/features/<feature>.tasks.md`); a generic feature skill stays available for non-SAID one-off feature work.
- **Don't silently skip Phase C code-review.** It runs `per profile.code-review`; skip ONLY as that slot allows, or when a structural carve-out was declared at Phase A, or on an operator override — always with the reason logged in chat, never silently; or deferred to the close of an open fast-track run, logged by its `### Fix` line (`phase-c.md`, **Fast-track run**). Quality gates + `/said:review-ux` together do NOT catch deep logic / security / race-condition bugs — those need a dedicated code-review subagent.
- **Don't spawn fan-out arms from inside this skill.** Fan-out is spawned at SKILL level by `said:said` via the Workflow tool, one arm per task — never from inside impl. The real platform constraints: the **Workflow tool exists only in the main context** (a subagent cannot fan out), and a subagent has **no operator** (`AskUserQuestion` is removed — pauses return as data). Nested subagents ARE permitted (three layers by default), so "cannot spawn" is not the reason; arms simply **never run Phase C** — the umbrella gate needs a quiescent tree, a review-FAIL loop inside an arm has no operator or bound, and the gate decision is main's. The `arm` / `close` forms (**Fan-out forms**) are that fan-out, defined.
- **Don't make a mid-task commit.** The task's one commit is Phase C step 7's, after the close, as the lane's `R-COMMIT-01` rule says; never a commit per rule or per unit.
- **Don't load source UX specs upfront in Step 0.** Phase A step 4 opens what the task cites and what it finds. Pre-loading specs the task doesn't cite is context bloat.
