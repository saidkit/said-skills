---
name: architect
description: "The said:architect skill."
---

# Feature Architect — Act, the Architect step: spec + tasks

## Contract

1. **Initial authoring only.** Writes a feature spec and its tasks log from a `scope.md`, as two files, never one; adding a task to an existing feature is `/said:add-task`, propagating new info is a surgical edit (When this fires).
2. **Scope must be settled.** Section D empty, or resolved with an operator-attributed record (Step 0.2, cite-and-verify); otherwise BLOCK.
3. **One pass, no stop.** Write both files, check them, report once. Ask only for a choice of how the feature behaves that the scope leaves open. The form of the text is never a question, nor is a name the scope leaves open (a command, a label, a file): choose it after its neighbours and report it. A choice of behaviour that is cheap to undo holds nothing either: write the recommended option, and report it with the other options.
4. **The spec says what is true once the feature is built; the tasks log cuts it into pieces that land on their own.** Neither says which files change or how to build: the builder reads that from the code. A way of building the operator decided is a task's `### Decisions`.
5. **Never implement.** The run ends at spec + tasks: no code edit, no coding agent; `/said:impl` is a separate call.

## When this fires

- `/said:architect` — the scope of the most recent `docs/working/<feature>/` holding a `scope.md`.
- `/said:architect <scope-path>` — that `scope.md`.
- `/said:architect [<scope-path>] output-name=<custom>` — `<custom>` in place of `<feature>` in both output names (a sub-phase: `output-name=<feature-id>-phaseB`).

**A new task for a feature that has its spec** ("add a task for X") -> redirect to `/said:add-task`.

**New info for a feature that has its spec** (a handoff result, a scope change, a discovery mid-build, a debrief's decisions, "process X and update spec + tasks") -> do not bounce; it is a direct edit, not a new authoring. Read the source, list the deltas, edit only the lines they touch, in the form each file already has:

- Spec: change the requirement's line (mended wording keeps the id, a requirement turned around gets a new one), or add one with the next number; a number is never reused. A line that carries a recorded decision ends with `ruling: <id>`.
- Tasks: an uncommitted task is amended in place, its `### Decisions` and `### Acceptance`; for a committed one append a new task id.
- The caller named the spec alone -> leave the log alone.

Then run the self-test (Step 4) on the edited spec and report the diff. A fact from outside (a limit, a format, another team's reply) is written into the spec at once; only the choice it leaves open is asked, or chosen, by Contract 3. A change that turns a stated requirement around goes to the operator first, unless the source is the operator's own decision.

## Step 0 — Preflight

1. **Scope path.** Given: `ls <path>`; missing -> BLOCK and ask. Not given: list the `scope.md` files the `SAID.working:` value names (a path holding `<id>`), with `*` for `<id>` (no `SAID.working:` key on the `## Lane` block -> HALT); exactly one -> use it; several or none -> ASK which feature.
2. **Section D resolved.** Read `scope.md`, find `## §D`. It passes when EITHER (a) it is empty (or every item is marked "defer to the Architect step" with reasoning), OR (b) it is **resolved WITH an operator-attributed record**: every item cites an operator/user turn.
   - **Cite-and-verify:** open each cited turn; it must be an operator/user role AND actually carries a decision for that item. A role alone is not enough, and no marker stands in for the turn.
   - A cite that is made up, has no role or only mentions the item -> BLOCK. A `scope.md` with a `DRAFT:` line under its title -> BLOCK: its questions are still being asked, go on with `/said:scope-grill <feature>`. An open item with no resolution, or no `scope.md` -> BLOCK: "scope.md §D unresolved (Scope incomplete). Resolve §D items via `/said:scope-refine` regenerate or hand-edit, or supply the operator-attributed resolution record, then re-run `/said:architect`."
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
- **Sources** — at most five: the documents that rule the feature, each with why. The lane's decision ledger and the specs of sibling features go here when they rule the feature: the feature reader opens every file named here.
- **Requirements** — each with an id `REQ-<feature>-<NN>-<two to five words>`, the feature id without its dash, `REQ-PROJ01-02-list-shows-the-owner`. The id is written in full wherever it is named; an acceptance line of it is `<id>.<n>`. A message to the operator says it in words, with the id where he needs it. Its number is never used again; mended wording leaves it as it is, a requirement turned around gets a new one. In the spec of a unit it stands under the same id. An id it had outside is kept beside it, unchanged: `REQ-PROJ01-03-list-exports-to-excel (FR-12)`. One line each: the end state seen from outside, present tense, every surface where it shows (a screen, a command, an endpoint, a file format, a document), with the anchor of the rule that governs it (`<ux-spec>#<rule>`, never a paraphrase). Under it first the line `- Breaks when: <...>` (**How it breaks**), then one to three `- [ ]` acceptance lines, each a thing to observe: what a user does and sees, what a caller sends and gets, a number with its limit. Every surface the requirement names is in one of them.

The requirements cover each of these the scope touches:

- every user path that is new or changes, with its near miss;
- every surface where a changed value shows, those that show it today included: find them in the code, not in the scope alone;
- every endpoint, file format or other contract with another lane or feature: its name and the document that holds its shape, never the shape itself;
- a public surface another feature consumes and this one must keep.

**How it breaks.** The `Breaks when:` line says, in at most 40 words, what a user, a caller or the operator sees, gets or loses when the requirement does not hold: the outcome for that person, never the fault in the code. Write the outcome that a build with green tests would most likely let through, not the acceptance lines turned round. Look for it where they do not: another person's data or another door to it, a second or late press, a slow or missing script, a failed neighbour, another build or setting, an older page the change also reaches.

**An inner document is no requirement.** What a document that only the project's builders and agents read (a `CLAUDE.md`, a roadmap, a decision record, a rule registry, a checklist) must say goes into a task, its `### Decisions` and `### Acceptance`, never into the spec, unless changing it is what the feature is for. A document its users or its operator work by (a privacy page, an email, a runbook) is a surface of the product: what it must say is a requirement.

Leave out how it is built: file paths, signatures, order of work, folder trees, status. No section of the spec or of a task cites a `docs/working/` path or a line of a talk: that folder is transient. An operator's answer is cited `(operator, <date>)`, or by its decision id. A requirement carries no date and no source but a decision id and the anchor of its rule: a fact from outside stands there as a plain fact, and who gave it, and when, in the task's `### Decisions`.

**An outline exists (`uxtoc`).** When the feature bears a surface (not `**Surface:** none`) and `docs/working/<feature>/toc.md` exists, read it as input, as you read `scope.md`, and add one acceptance line per unit (each `## <unit> <ID> — ...` section) under the requirement it belongs to: the unit's designed elements are present or accounted for. The line cites the durable UX spec the unit cites, never the `toc.md` path. Into the front matter of each durable unit folded this way write `last-revised: <feature-id>`. No outline, or `none`: no such line.

## Step 0.SC — Load the surface contract (SC-STUB v3)

Run this ONLY when about to reason over a surface-shape rule — the shape vocabulary is the loaded registry's own `applies-to` values, never a list recalled without it. A structural, data-layer, or non-surface task skips it entirely. Otherwise:

1. Registry path = key-grep `SAID.docs-root:` (scalar) on the `## Lane` block + `/ux/feature-ux-rules.md`. No `SAID.docs-root:` key -> HALT.
2. Registry absent -> bearing-gated: a **surface-bearing** lane (`SAID.surface: <medium>`) FAILs with a named redirect (ship the surface contract) — it cannot proceed with a hollow gate; a `SAID.surface: none` lane SKIPs (proceed without one, never HALT, never invent a rule).
3. Present -> LOAD it WHOLE; echo its `SC-HEADER` `token, N rules`. A missing or malformed header, or a count other than the rows read, is a printed remark; the rows read stand. Never grep a single row.
4. Reason over the LOADED registry only; cite rule ids. Never restate or re-derive a mapping from memory.

## Step 2 — Decide the tasks

1. **Cut.** Small tasks, each one change that lands and is checked on its own; by default one per piece of §B, plus what the spec needs before or after (a preparation, a removal).
2. **The first real run.** One task, right after the first part that works by itself, runs the product on real data the way its user will; its `### Decisions` says `- First real run: owed` (`/said:impl` Phase B makes the run). A feature with nothing to run (`**Surface:** none`, a document) has none.
3. **Order.** A task that needs what another builds stands after it; two that change the same surface stand one after the other.
4. **Ids.** The form is `SAID.id-shape:`, the counter two digits.
   - One lane: `<PREFIX><NN>-<NN>`, from `01`.
   - Two or more lanes: `<PREFIX><NN>-<LANE>-<NN>`, a counter from `01` for each lane, one task for each lane a piece touches. The legal lanes are the `SAID.lanes:` registry, read WHOLE by `python3 ${CLAUDE_SKILL_DIR}/../board/said_status.py --registry --root <root>` (`<root>` = the directory whose `CLAUDE.md` declares it); echo its token and count. `refused:` -> HALT with that reason and point at `/said:setup`; never read the lanes off the line, a glob or example ids. A lane the feature needs and the registry lacks -> ASK.
5. **A surface-governed task:** run Step 0.SC once, find the task's shape in the loaded registry, read in full each rule bundle the registry routes that shape to, and cite the rule ids that apply in the task's Acceptance. A shape two rows could fit -> ASK. A task with no surface shape skips this.
6. **An early look at a heavy screen, only where it is needed.** Every screen is looked at once, when the feature is built. On a lane whose `SAID.reviewers:` names `web-ux`, a task that builds a UX-heavy screen (many states or steps, or a layout that later tasks build on) may also say `- UX review: owed` in its `### Decisions` (`/said:impl` Phase C runs it). Never by default, never on a plain screen; the report names the task.

## Step 3 — Write the tasks log

The file header: the title, a line that the log is append-only (never overwrite an entry; a status change edits the `Status:` line only; a new task is appended), and one line pointing to `docs/features/template-tasks.md` and to the spec. No summary table: the board prints the status from the log.

Each task is `## <task-id>: <the outcome, in one line>` in the form of `docs/features/template-tasks.md`, no other `###` header; what does not apply is left out, never written empty. A template still in an older form (`Files`, `Priority`, `Refs`, `### Problem`, `### Approach`) -> write the form below. **Never write what the builder finds by reading the code:** a list of files to change or to read, a way of building, a step, a signature.

- **Status:** `Todo (YYYY-MM-DD)`.
- **Covers:** the line right after the status: the requirements it builds, `REQ-PROJ01-01-list-has-a-search, REQ-PROJ01-02-list-shows-the-owner`, then the ids of the lane's ledgers where it keeps them (`DL-`, `CL-`, `@<ms>`, `<rules-file>#<rule-id>`, `<file>#<heading-id>`), separated by `, `. Nothing covered -> no line. Never a bare `R-` id: that is an earned rule. Never mint an id.
- **Blocked-on question (optional field):** emit `**Blocked-on question:** <id>` as a FIELD (a peer of Status, never a `###` section) when the task depends on an operator question the scope left open (a §D item he let stand, or a choice of behaviour where a wrong guess is costly to undo: data lost, money, other people see it; never a name, Contract 3); the id is the §D item's, else the next `Q-<n>` free in every open feature of the lane. It follows that dependency, never a guess; `### Why` holds the question and its options, one line each, `- <id>-A: <option>`, one marked `(recommended)`; the task is held until the question is lifted. When the question is his yes to a text the feature ships, write its words now, in `### Why` and in the report of Step 5, never "shown once it is built"; if the build changes a fact in them, only the changed words are asked again.
- **Why:** what is wrong or missing today, and for whom; for a bug, its cause, if known.
- **Decisions (optional section):** only what is already decided and the code does not show, each with its source: the operator's decisions of §D, a boundary that must not be crossed, what is left to another task, a source outside the repo the builder must read. A code sample only when the sample is itself the decision (a config literal, a folder layout). Nothing decided -> no section.
- **Acceptance:** `- [ ]` lines, each a thing to observe that names the surface where it shows, one for every surface the task changes, citing anchors. The lines of the covered requirement are not repeated: `accept` reads them with these. They say it all -> one line, `- [ ] REQ-PROJ01-02-list-shows-the-owner as the spec states it.`; the task builds a part -> the line says which.
  - Where it applies: the rule ids the shape must satisfy; for a wire method that is new or changed, the response matches captured bytes; for a reshaped screen, the reference it must match; a public surface that must stay. A check only this feature needs is a line here. No general "gates green" line.

## Step 4 — Self-test

Answer the three from the two files, not from memory:

1. **Does each piece of the scope have a requirement?** Walk §B and §C: every piece, boundary and constraint is in a requirement or a non-goal, or, for an inner document, in a task.
2. **Does each requirement have its `Breaks when:` line, acceptance lines a stranger can check, and a task that covers it?** Every requirement is in a `**Covers:**` line; every id a task covers is in the spec.
3. **Is every surface checked?** Every surface a requirement names is in one of its acceptance lines, and each task says what to observe on the surfaces it changes.

Run `ls` on every path the two files name: it exists, or the line says the task creates it. A **no** -> add the missing line and test again. Still no because the scope does not say: BLOCK and report "scope.md is silent on `<gap>`. Need a scope update before `/said:impl`."

## Step 5 — Report

Both files are written by now. Report once and end: the spec's path with its requirement count, the log's path with its tasks (`<id>: <title>`, covers), a task held on a question, a gap you filled from a source and which one, a name or a behaviour you chose; a requirement named to the operator is said in words.

Next step for the operator: "Run `/said:impl <feature-id>` to drive every `Status: Todo` task in order, or `/said:impl <task-id>` for one."
