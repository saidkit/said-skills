# impl — Phase B procedure (Build) + Step 0.SC + the anti-patterns

Read from the spine (`SKILL.md` Contract rule 1) at the moment it names; every rule here is standing for the whole phase.

## Phase B — Build

> **Stance: turn `[ ]` into `[x]` rule-by-rule. New behaviour gets its test in the same unit; work `per profile.carve-out` needs none. The `## Earned rules` briefing comes before every unit (Contract rule 3). One rule, one line of evidence in chat. NO "I'll defer X to a Pass 2" thinking. `<typecheck>` after every changed file.**

## Step 0.SC — Load the surface contract (SC-STUB v3)

Run this ONLY when about to reason over a surface-shape rule — the shape vocabulary is the loaded registry's own `applies-to` values, never a list recalled without it. A structural, data-layer, or non-surface task skips it entirely. Otherwise:

1. Registry path = key-grep `SAID.docs-root:` (scalar) on the `## Lane` block + `/ux/feature-ux-rules.md`. No `SAID.docs-root:` key -> HALT.
2. Registry absent -> bearing-gated: a **surface-bearing** lane (`SAID.surface: <medium>`) FAILs with a named redirect (ship the surface contract) — it cannot proceed with a hollow gate; a `SAID.surface: none` lane SKIPs (proceed without one, never HALT, never invent a rule).
3. Present -> LOAD it WHOLE; echo its `SC-HEADER` `token, N rules`. A missing or malformed header, or a count other than the rows read, is a printed remark; the rows read stand. Never grep a single row.
4. Reason over the LOADED registry only; cite rule ids. Never restate or re-derive a mapping from memory.

Procedure:

1. **For a surface-governed task, order rules by blast radius per the loaded registry** (Step 0.SC) — cheapest first (a non-surface task skips it). The bundle + ordering come from the loaded registry (cross-cutting rules first -> entity-shape deepest -> wire-contract reshape -> visual-parity last), not hardcoded `docs/ux/*.md` filenames.
   - Wire-contract reshape — response-schema rewrite per Phase A captured bytes.
   - Parity gaps — DEFERRED to the Phase C check `per profile.parity`; don't pre-tune.

2. **Build each unit until its check passes.** New behaviour gets its test in the same unit; the order of the two is yours, and no test has to be seen failing first. Where tests live and what may be mocked are the lane's `## Earned rules`: apply the ids briefed for this unit (Contract rule 3), never a convention recalled from memory.
   - **While you build, run `<typecheck>` and only the tests of what changed, by file.** The full test set and the lane's quality checks run once, in main, at the close. Build the product only when a test or a look at the screen needs it.
   - **A covered requirement with a `Breaks when:` line** gets a test that tries to bring that outcome about and finds that it does not come. The task that builds the part it can come through writes it. The test carries the requirement's full id, in its name or in the comment above it, and lists by itself what it must cover (every page with a form, every collection that holds an address) from the running product or the schema, never from a list typed by hand. What no test can reach is named in the close report.
   - **A repaired fault is looked for everywhere else** before the unit closes: search the code for the same fault. A copy that the Acceptance or a covered requirement reaches is repaired here; every other one becomes a task of its own (`/said:add-task <feature-id> bug`; an arm returns it as an owed item), never only a note or a line in the report.

3. **Structural work (`per profile.carve-out`):** change the source, run `<typecheck>` + the tests of what changed to verify no regression (skip either where the profile leaves it unbound). A change that turns out to add behaviour gets its test.

4. **After each rule satisfied** — one line in chat: file:line of change + which Acceptance `[ ]` bullet flips to `[x]` + `<typecheck>` result; then the next rule, with no wait.

5. **The first real run**, owed by a task whose `### Decisions` says `First real run: owed`, and, in an open fast-track run (look for its block in the tasks log) where no listed task says it, by the first listed task that changes something that can run. As soon as one part of the work runs by itself, and before more is built on it, run it as its user will: the lane's own command or the real surface, a real input. A step that is the operator's (a send, a spend, a change of data others use) is left out or made on a copy. A fresh read-only agent then gets the command, the input, the output, the Acceptance and the covered requirements, no opinion of yours, and names what is wrong or missing; fix that first.
   - Log one line in `### Fix`: `First real run: <command, input>; found <n>: <what, in a few words each>.`
   - Nothing here can be run: `First real run: none, <why>.` A remark, never a refusal; the build goes on.
   - No agent can be started: make the run all the same. An arm returns the command, the input and the output as an owed item, and main has them read at the close; anyone else reads the output himself and ends the line `Read by its builder.`

6. **Tag changed callsites `per profile.tag`** — the slot says whether this family tags at all, and what carries no tag.

7. **A message from the operator** is taken at once: finish the current `<typecheck>`, then do what it says. It stops the build only when it says so.

Phase B continues until all Acceptance `[ ]` bullets except the parity bullet are flipped and every acceptance line of a covered requirement this task brings holds. Parity bullets close in Phase C `per profile.parity`.

## Anti-patterns

- **Reference comments, where the profile tags at all: the forms of `profile.tag` only.** Never words on what the code does.
- **Don't run on `Status: Done` tasks.** BLOCK; for follow-ups on COMMITTED Done tasks (`git log --all --grep <task-id>` non-empty), redirect to `/said:add-task`. Pre-commit Done tasks MAY be amended in place per template-tasks.md pre-commit carve-out, by the mid-flight rule below.
- **Don't silently fold mid-flight scope additions.** When operator's message during any phase introduces a requirement the task does not state, classify it, say which it is, and go on:
   - **Within scope** (the Acceptance or a covered requirement implies it) -> proceed.
   - **Scope-creep, task uncommitted** (`git log --all --grep <task-id>` empty) -> amend `### Decisions` (his words, with the date) and `### Acceptance` in place; check the new requirement as `/said:add-task` Step 1 does. His message is the word for it.
   - **Scope-creep, task committed** -> `/said:add-task <feature-id>` for the new requirement. Current task stays as shipped.
- **Operator questions wait, and hold only their own task.** There are five: an Acceptance that only a change of it, of a requirement or of an operator's decision satisfies (`phase-a.md` step 8); work that would change what the product does in a way no requirement states; a fault met while building (in this task's work or in the code it touches) with two mends that give a different product, where no requirement, decision or record says which (one that differs only in how it is built is yours: mend it and go on); a task carrying an unresolved `Blocked-on question <id>` marker; a cause that failed a gate three times (`phase-c.md` step 2), whatever way is left to try. For each, `impl` **classifies it as an operator question**, never decides it under a blanket autonomy grant (a grant covers how-to-build choices only) and never folds it silently: search the records first, the last aside (`/said:precedent`, **Before an operator question**), apply and report what they answer, and else write the task's `**Blocked-on question:** <id>` field with question, options and a recommendation in `### Why` (`phase-a.md` step 9), leave the task `Todo`, name it in the report and go on with the next task that does not depend on it. The hold is enforced twice: a marked task is not **started** (`phase-a.md` step 9), and never **closed** -- Phase C runs the bundled `hold-gate.py` on it, and a HOLD/FAIL is a close blocker. `impl` **emits no `goal:` line and coins no `OPERATOR-QUESTION-HELD`**: the orchestrator that owns the `goal:` line does. A soft review finding, a split of a task and a choice of how to build are never operator questions: the session decides and reports.
   - **List the mends before you choose one or ask,** for a fault and for an Acceptance that contradicts itself or the code. Such a fault lies between two places: one does what the other does not reckon with. Write down a mend for each of the two, the one that changes this place and leaves the other as it is, also when it changes what a command does today, breaks a test of today's behaviour, or is not the one you would pick.
   - Strike out a mend only when it leaves the fault, fails the Acceptance, or a requirement, a decision, a record or the project's documentation rules it out. That it is larger, or keeps less of today's behaviour, is a reason to recommend another one, never to leave it out or to choose for him.
   - One left, or several whose results the user cannot tell apart: mend it and go on. Two or more left: an operator question, and every one of them is an option of it, in `### Why` and in the final answer, each in the words of what the user would see, one recommended.
- **Don't extend or wrap a generic multi-pass feature-development skill.** `/said:impl` supersedes them for any feature with `docs/features/<feature>.tasks.md`.
- **Don't silently skip Phase C code-review.** It runs `per profile.code-review`; skip ONLY as that slot allows, or when a structural carve-out was declared at Phase A, or on an operator override — always with the reason logged in chat, never silently; or deferred to the close of an open fast-track run, logged by its `### Fix` line (`phase-c.md`, **Fast-track run**).
- **Don't spawn fan-out arms from inside this skill.** `said:said` starts the builders, one for each task. An arm **never runs Phase C**: the gate decision is main's (**Fan-out forms**).
