---
name: architect
description: >
  SAID/Act, the Architect step — turns a refined `scope.md` (Scope output)
  into a feature spec (purpose, non-goals, sources, numbered requirements with
  their acceptance lines) + an append-only tasks log, in one pass. Triggered
  ONLY by the explicit command
  "/said:architect [<scope-path>] [output-name=<custom>]".
  NOT for incremental updates to an already-architected feature — those use
  direct task append per `docs/features/template-tasks.md` discipline.
---

# Feature Architect — Act, the Architect step: spec + tasks

## Contract

1. **Initial authoring only.** Writes a feature spec and its tasks log from a `scope.md`, as two files, never one; adding a task to an existing feature is `/said:add-task`, propagating new info is a surgical edit (When this fires).
2. **Scope must be settled.** Section D empty, or resolved with an operator-attributed record (Step 0.2, cite-and-verify); otherwise BLOCK.
3. **One pass, no stop.** Write both files, check them, report once. Ask only for a choice of how the feature behaves that the scope leaves open; the form of the text is never a question.
4. **The spec says what is true once the feature is built, the tasks log says how.** A line the reader cannot check from outside belongs to a task.
5. **Never implement.** The run ends at spec + tasks: no code edit, no coding agent; `/said:impl` is a separate call.

## When this fires

- `/said:architect` — the scope of the most recent `docs/working/<feature>/` holding a `scope.md`.
- `/said:architect <scope-path>` — that `scope.md`.
- `/said:architect <scope-path> output-name=<custom>` — `<custom>` in place of `<feature>` in both output names (a sub-phase: `output-name=<feature-id>-phaseB`).

**A new task for a feature that has its spec** ("add a task for X") -> redirect to `/said:add-task`.

**New info for a feature that has its spec** (a handoff result, a scope change, a discovery mid-build, a debrief's decisions, "process X and update spec + tasks") -> do not bounce; it is a direct edit, not a new authoring. Read the source, list the deltas, edit only the lines they touch, in the form each file already has:

- Spec: change the requirement's line, or add one with the next number; a number is never reused. A line that carries a recorded decision ends with `ruling: <id>`.
- Tasks: an uncommitted task is amended in place with a `### Deviations` note; for a committed one append a new task id.
- The caller named the spec alone -> leave the log alone.

Then run the self-test (Step 4) on the edited spec and report the diff. A change that turns a stated requirement around goes to the operator first, unless the source is the operator's own decision.

## Step 0 — Preflight

1. **Scope path.** Given: `ls <path>`; missing -> BLOCK and ask. Not given: list the `scope.md` files the `SAID.working:` value names (a path holding `<id>`), with `*` for `<id>` (no `SAID.working:` key on the `## Lane` block -> HALT); exactly one -> use it; several or none -> ASK which feature.
2. **Section D resolved.** Read `scope.md`, find `## §D`. It passes when EITHER (a) it is empty (or every item is marked "defer to the Architect step" with reasoning), OR (b) it is **resolved WITH an operator-attributed record**: every item cites an operator/user turn.
   - **Cite-and-verify:** open each cited turn; it must be an operator/user role AND actually carries a decision for that item. A role alone is not enough, and no marker stands in for the turn.
   - A cite that is made up, has no role or only mentions the item -> BLOCK. An open item with no resolution, or no `scope.md` -> BLOCK: "scope.md §D unresolved (Scope incomplete). Resolve §D items via `/said:scope-refine` regenerate or hand-edit, or supply the operator-attributed resolution record, then re-run `/said:architect`."
3. **Surface.** Read `SAID.surface:` from the `## Lane` block; an omitted key HALTs, never a default.
4. **Feature name.** The last folder of the scope path (`docs/working/<feature>/scope.md` -> `<feature>`).
5. **Output paths.** From `SAID.feature-spec:` + `SAID.task-log:` on the `## Lane` block; no key -> HALT. Either file exists -> BLOCK and ask: "Spec exists at `<path>`. Overwrite, suffix `-2`, or abort?"
6. **Read, in parallel:** `docs/features/template.md` (the form of the spec), `docs/features/template-tasks.md` (the form of a task, in full), the lane's `CLAUDE.md`, and the documents the scope names as governing the feature.
7. **A `scope.md` no scope skill wrote** (written by hand): invoke `said:precedent` once on the feature before writing; a record that contradicts the scope goes to the operator. The scope skills have already done this search for a scope they wrote.

## Step 1 — Write the spec

Fill `docs/features/template.md`, its sections in its order; a section the lane added of its own is filled too. A template still in the older form (`## Context to load`, `## What & Why`, `## Acceptance Criteria`, `## Definition of Done`, `## Feature Tasks`, `## Related`) -> write the parts below in place of those, and say in the report that the template is old.

- **`**Surface:**`** — only when the feature differs from the lane: `none` for a feature with no user-visible surface on a surface-bearing lane, or another medium. No line = the lane's medium.
- **Purpose** — one short paragraph from §A: who is stuck, on what, what changes.
- **Non-goals** — what the scope puts out, one line each.
- **Sources** — at most five: the documents that rule the feature, each with why. Never a `docs/working/` path: that folder is transient. The lane's decision ledger and the specs of sibling features go here when they rule the feature: the feature reader opens every file named here.
- **Requirements** — `R1`, `R2`, ... One line each: the end state seen from outside, present tense, with the anchor of the rule that governs it (`<ux-spec>#<rule>`, never a paraphrase). Under it one to three `- [ ]` acceptance lines, each a thing to observe: what a user does and sees, what a caller sends and gets, a number with its limit.

The requirements cover each of these the scope touches:

- every user path that is new or changes, with its near miss;
- every surface (screen, command, tool, page) where a changed value shows;
- every endpoint, file format or other contract with another lane or feature: its name and the document that holds its shape, never the shape itself;
- a public surface another feature consumes and this one must keep.

Leave out how it is built: file paths, signatures, order of work, folder trees, status.

**An outline exists (`uxtoc`).** When the feature bears a surface (not `**Surface:** none`) and `docs/working/<feature>/toc.md` exists, read it as input, as you read `scope.md`, and add one acceptance line per unit (each `## <unit> <ID> — ...` section) under the requirement it belongs to: the unit's designed elements are present or accounted for. The line cites the durable UX spec the unit cites, never the `toc.md` path. Into the front matter of each durable unit folded this way write `last-revised: <feature-id>`. No outline, or `none`: no such line.

## Step 0.SC — Load the surface contract (SC-STUB v3)

Run this ONLY when about to reason over a surface-shape rule — the shape vocabulary is the loaded registry's own `applies-to` values, never a list recalled without it. A structural, data-layer, or non-surface task skips it entirely. Then, only if this lane ships a rule registry:

1. Registry path = key-grep `SAID.docs-root:` (scalar) on the `## Lane` block + `/ux/feature-ux-rules.md`. No `SAID.docs-root:` key -> HALT.
2. Registry absent -> bearing-gated: a **surface-bearing** lane (`SAID.surface: <medium>`) FAILs with a named redirect (ship the surface contract) — it cannot proceed with a hollow gate; a `SAID.surface: none` lane SKIPs (proceed without one, never HALT, never invent a rule).
3. Present -> LOAD it WHOLE; echo its `SC-HEADER` `token, N rules`. A missing or malformed header, or a count other than the rows read, is a printed remark; the rows read stand. Never grep a single row.
4. Reason over the LOADED registry only; cite rule ids. Never restate or re-derive a mapping from memory.

## Step 2 — Decide the tasks

1. **Cut.** Small tasks, each one change that lands and is checked on its own; by default one per piece of §B, plus what the spec needs before or after (a preparation, a removal).
2. **The first real run.** One task, right after the first part that works by itself, runs the product on real data the way its user will and files a fix task for what breaks. A feature with nothing to run (`**Surface:** none`, a document) has none.
3. **Order.** Two tasks that edit the same file are put in order; tasks that share none can be built side by side.
4. **Ids.** The form is `SAID.id-shape:`, the counter two digits.
   - One lane: `<PREFIX><NN>-<NN>`, from `01`.
   - Two or more lanes: `<PREFIX><NN>-<LANE>-<NN>`, a counter from `01` for each lane, one task for each lane a piece touches. The legal lanes are the `SAID.lanes:` registry, read WHOLE by `python3 ${CLAUDE_SKILL_DIR}/../board/said_status.py --registry --root <root>` (`<root>` = the directory whose `CLAUDE.md` declares it); echo its token and count. `refused:` -> HALT with that reason and point at `/said:setup`; never read the lanes off the line, a glob or example ids. A lane the feature needs and the registry lacks -> ASK.
5. **A surface-governed task:** run Step 0.SC once, find the task's shape in the loaded registry, read in full each rule bundle the registry routes that shape to, and cite the rule ids that apply in the task's Approach and Acceptance. A shape two rows could fit -> ASK. A task with no surface shape skips this.

## Step 3 — Write the tasks log

The file header: the title, a line that the log is append-only (never overwrite an entry; a status change edits the `Status:` line only; a new task is appended), and one line pointing to `docs/features/template-tasks.md` and to the spec. No summary table: the board prints the status from the log.

Each task is `## <task-id>: <Title>` in the form of `docs/features/template-tasks.md`, no other `###` header; what does not apply is left out, never written empty. A template still in the older form (`Priority`, `Refs`, `### Problem`) -> write the form below.

- **Status:** `Todo (YYYY-MM-DD)`.
- **Covers:** the line right after the status: the requirements it builds, `R1, R3`, then the ids of the lane's ledgers where it keeps them (`DL-`, `CL-`, `@<ms>`, `<rules-file>#<rule-id>`, `<file>#<heading-id>`), separated by `, `. Nothing covered -> `none`. Never a bare `R-` id: that is an earned rule. Never mint an id.
- **Files:** `edit: <path>, ...; new: <path>; read: <path> (full read)`. Every file the task edits, a document included, then what must be read before the edit. The fan-out cuts tasks into parallel arms by the `edit:` and `new:` paths, so a file left out here is a collision.
- **Blocked-on question (optional field):** emit `**Blocked-on question:** <id>` as a FIELD (a peer of Status, never a `###` section) when the task depends on an operator question the scope left open; the id is the §D item's, else `Q-<n>`. It follows that dependency, never a guess; the task is held until the question is lifted.
  - One line in the log's `## Lifted holds` section lifts it: `- <id> lifted-by: session <session id> -- "<the principal's words>" -- <date> [supersedes: <prior>]`, words from outside the agent in that session (example: `- Q-1 lifted-by: session 0f3c2a9e -- "use the Postgres advisory lock" -- 2026-09-23`).
- **Why:** what is wrong or missing today; for a bug, its cause; what the task leaves out, when a reader would expect it in.
- **Approach:** what to build and the decisions already made, rules cited by anchor. No step list, no signatures; a code sample only when the sample is itself the decision (a config literal, a folder layout).
- **Acceptance:** `- [ ]` lines, each a thing to observe, citing anchors. Where it applies: the rule ids the shape must satisfy; for a wire method that is new or changed, the response matches captured bytes; for a reshaped screen, the reference it must match; a public surface that must stay. A check only this feature needs is a line here. No general "gates green" line.

## Step 4 — Self-test

Answer both from the two files, not from memory:

1. **Does each piece of the scope have a requirement?** Walk §B and §C: every piece, boundary and constraint is in a requirement or a non-goal.
2. **Does each requirement have acceptance lines a stranger can check, and a task that covers it?** Every `R<n>` is in a `**Covers:**` line; every id a task covers is in the spec.

Run `ls` on every path the two files name: it exists, or a task's `new:` names it. A **no** -> add the missing line and test again. Still no because the scope does not say: BLOCK and report "scope.md is silent on `<gap>`. Need a scope update before `/said:impl`."

## Step 5 — Report

Both files are written by now. Report once and end: the spec's path with its requirement count, the log's path with its tasks (`<id>: <title>`, covers), a task held on a question, a gap you filled from a source and which one.

Next step for the operator: "Run `/said:impl <feature-id>` to drive every `Status: Todo` task in order, or `/said:impl <task-id>` for one."
