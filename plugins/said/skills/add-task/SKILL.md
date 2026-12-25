---
name: add-task
description: >
  SAID/Act, the Architect step — appends a new task entry to an existing
  feature's append-only tasks log, in the form `/said:architect` writes, with
  no question form: for tasks discovered mid-implementation, such as bugs
  surfaced by code review or runtime, scope-creep additions, follow-ups from
  close-of-task leak scans. A requirement the spec misses is added to the spec
  in the same edit. Emits task IDs in the project's canonical shape — single-lane
  `<PREFIX><NN>-<NN>` or per-lane `<PREFIX><NN>-<LANE>-<NN>` (2-digit
  zero-padded task counter) via `lane=` flag. The id template is `SAID.id-shape:`;
  the legal lane set is the declared `SAID.lanes:` registry, read when `lane=` is
  given — never derived from example IDs.
  Triggered ONLY by the explicit command "/said:add-task <feature-id>
  [bug] [lane=<LANE>]", or its
  fast-track forms "/said:add-task <feature-id> fast-track "<task ids>""
  (open a run) and "/said:add-task <feature-id> fast-track F<NN> closed"
  (record a run's close). NOT for INITIAL spec
  + tasks creation — that's `/said:architect`. NOT for implementation
  — that's `/said:impl`.
---

# Feature Add Task — Act, the Architect step: append a task

## Contract

1. **Append-only, one writer.** Append a task entry, a fast-track block or its `closed:` line to an existing tasks log. Don't modify or reorder existing tasks, and never fill a gap in the numbers; the exceptions are a status change with its `### Fix`, which the close owns, and the `closed:` line below. Run in the main context only; a task found in a subagent or an arm returns as an owed item.
2. **The template is the form.** Only the fields and sections of `docs/features/template-tasks.md`; what has nothing to say is left out. A template still in an older form (`Files`, `Priority`, `Refs`, `### Problem`, `### Approach`) -> write the form of Step 2. Never write what the builder finds by reading the code: a list of files to change or to read, a way of building, a step, a signature.
3. **No form.** Write the task from the request, the code and the spec. Ask only when neither says what is wrong or what should be true instead, and only that. A wish or a FAIL mark on a closed feature (one whose log has a `## Debrief close`) is its own answer: nothing is shown, asked or waited for, save that the third FAIL of one cause is held all the same.
4. **The spec stays true.** A requirement the spec misses is added to the spec in the same edit, or put to the operator when an agent found the need (Step 1); a task that contradicts the spec goes to the operator and nothing is written, unless the request is his own word (Step 1).
5. **Never implement.** The run ends at the append: no code edit, no coding agent; `/said:impl` is a separate call.

## When this fires

- `/said:add-task <feature-id>` — one task for each separate thing: several findings in one message become several tasks, each with its own id, unless one change mends them all or the operator asks for one task. `<feature-id>` in any case; read as UPPERCASE.
- `bug` — the entry's `### Why` names the cause, with `file:line` when it is found; set only by the flag, never guessed from words in the request.
- `lane=<LANE>` — the task belongs to that lane of a multi-lane feature.
- `/said:add-task <feature-id> fast-track "<task ids>"` and `/said:add-task <feature-id> fast-track F<NN> closed` — see **Fast-track runs**.

`short`, `auto` and `priority=` from older notes are accepted and change nothing.

No tasks log for the feature -> redirect: "No tasks file at `<path>` — this is an INITIAL Architect step case. Use `/said:architect` to author the spec + initial tasks log first." A request to change an existing task -> say that the log is append-only and offer a new task.

## Step 0 — Preflight

1. **Tasks log** from `SAID.task-log:` on the `## Lane` block; no key -> HALT, never a guessed path. File absent -> look for `<feature-id>*.tasks.md` in the same folder: one -> use it; several -> ASK; none -> the redirect above.
2. **Companion spec** from `SAID.feature-spec:`; no key -> HALT. File absent -> look for `<feature-id>*.md` in the same folder; not exactly one -> ASK.
3. **Read** the tasks log in full, the spec's requirements (an older spec: its functional requirements and acceptance criteria), and `docs/features/template-tasks.md`.
4. **Lane, only with `lane=`:** read the `SAID.lanes:` registry WHOLE with `python3 ${CLAUDE_SKILL_DIR}/../board/said_status.py --registry --root <root>` (`<root>` = the directory whose `CLAUDE.md` declares it); echo its token and count. `refused:` -> HALT with that reason and point at `/said:setup`. A lane it does not declare, or no registry -> BLOCK and name the declared lanes.
5. **Next id**, by `SAID.id-shape:` (no key -> HALT): the highest number among the headings of this feature (with `lane=`, of this feature and lane) + 1, two digits, from `01`. A heading of another shape and a `## Fast-track F<NN>` heading do not count.
6. **A surface-governed task (a screen/UI shape):** run Step 0.SC, find the shape in the loaded registry, read in full the rule bundles it routes the shape to, and cite the rule ids that apply. A shape two rows could fit -> ASK.

## Step 0.SC — Load the surface contract (SC-STUB v3)

Run this ONLY when about to reason over a surface-shape rule — the shape vocabulary is the loaded registry's own `applies-to` values, never a list recalled without it. A structural, data-layer, or non-surface task skips it entirely. Then, only if this lane ships a rule registry:

1. Registry path = key-grep `SAID.docs-root:` (scalar) on the `## Lane` block + `/ux/feature-ux-rules.md`. No `SAID.docs-root:` key -> HALT.
2. Registry absent -> bearing-gated: a **surface-bearing** lane (`SAID.surface: <medium>`) FAILs with a named redirect (ship the surface contract) — it cannot proceed with a hollow gate; a `SAID.surface: none` lane SKIPs (proceed without one, never HALT, never invent a rule).
3. Present -> LOAD it WHOLE; echo its `SC-HEADER` `token, N rules`. A missing or malformed header, or a count other than the rows read, is a printed remark; the rows read stand. Never grep a single row.
4. Reason over the LOADED registry only; cite rule ids. Never restate or re-derive a mapping from memory.

## Step 1 — Check it against the spec

- **Covered:** a requirement states it -> the task covers that `R<n>`. A bug is covered as a rule: the spec was right, the code is not.
- **On a closed feature** a FAIL mark, and a wish a requirement covers in part, are covered.
- **Missing:** no requirement states it. On a closed feature write nothing and return `no requirement states it: a new feature` to the caller. Else, on a wish of the operator's own, add the requirement to the spec with the next number (`- **R<n> - <end state>.**` and one to three `- [ ]` acceptance lines; in an older spec, a line in the form its requirements have) and cover it. A need an agent found waits for his yes when no record answers it: leave the spec as it is, append the task held on that question (below) with no `**Covers:**` for it, and put the exact requirement line into `### Why` and the report.
- **Contradicts:** the task would make a stated requirement false -> write nothing, show both lines and, when no record answers it (`/said:precedent`, **Before an operator question**), ask the operator which stands. The operator's own words asking for the change are the answer: edit the requirement's line in place and go on. On a closed feature the wish is that word: append the task, and the run's close corrects the spec line.

A choice only the operator can make that the task depends on does not stop the append: write the field `**Blocked-on question:** <id>`.

## Step 2 — Append

Append after a `---` separator:

```
## <new-task-id>: <the outcome, in one line>

**Status:** Todo (YYYY-MM-DD)
[optional] **Covers:** <R1, R3 and ledger ids>
[optional] **Fast-track:** F<NN>
[optional] **Blocked-on question:** <id>

### Why
<what is wrong or missing, and for whom; for a bug its cause, if known>

[optional] ### Decisions
- <what is already decided and the code does not show, with its source>

### Acceptance
- [ ] <the surface, and what to observe there>
```

- **Covers:** the line right after the status: the requirements it builds, then the ids of the lane's ledgers where it keeps them (`DL-`, `CL-`, `@<ms>`, `<rules-file>#<rule-id>`, `<file>#<heading-id>`), separated by `, `. In an older spec with no `R<n>` ids, cover the requirement by `<spec file>#<heading-id>`. No requirement built -> no line. Never a bare `R-` id: that is an earned rule. Never mint an id.
- **Fast-track:** when the feature has an open run (a block with an empty `closed:`), the new task joins it with this field.
- **Blocked-on question:** only when no record answers it (`/said:precedent`, **Before an operator question**); a field, never a `###` section; the id is the scope's §D id, else the next `Q-<n>` free in every open feature of the lane, explicit and never inferred from prose; the question's own text goes into `### Why` and the report, with its options one line each, `- <id>-A: <option>`, one marked `(recommended)`. The task is held until a line in the log's `## Lifted holds` section lifts it (`/said:impl`, `phase-a.md` step 9).
- **Decisions:** the operator's decisions, a boundary that must not be crossed, what is left out, a source outside the repo the builder must read. His name stands only after what he said; a conclusion of your own never carries it, and the report names it as yours. A way of building goes here only when the operator decided it; a code sample only when the sample is itself the decision.
- **First real run:** a task that changes something that can run gets the line `- First real run: owed` in `### Decisions` (`/said:impl` Phase B makes the run), unless an earlier task of the same open run carries it.
- **Surfaces:** the Acceptance has one line for every surface the task changes (a screen, a command, an endpoint, a file format, a document), the surfaces that show the same value today included: look for them in the code before you write. The lines of the covered requirement are not repeated: `accept` reads them with these; they say it all -> `- [ ] R2 as the spec states it.`
- **Acceptance** also carries what applies of: the rule ids the shape must satisfy; for a changed wire method, the response matches captured bytes; for a reshaped screen, the reference it must match; a public surface that must stay. No general "gates green" line.

## A task that fixes a gate FAIL

One task for each failing row of a gate run, with all its defects; rows that fail for one defect share one task. The cause is named by its rows, never by a reading of why they failed: `### Why` carries one line `Gate FAIL: <gate> <row>` for each of them, in the same words each time. That is the gate (`review-feature`, `review-qa`, `review-ux`, `accept`, `debrief`, a run's `code-review`, `uat`), then the id of what failed: the feature-read row, the acceptance line (`R2.1`, `<task-id>.2`), the halt, the `uat` step; a `code-review` finding by its file and function; a rule or a checklist row, which can fail in many places, with its place (`UX-04 /app/users`, `R-QA-02 src/api.ts`); for a red command the test, file or lint rule with its file it names, and the command itself only when it names none. Count before the append:

```
awk '{sub(/[ \t]+$/,"")} /^## /{t=$2;c=0} /^## Debrief close/{split("",n)} /^\*\*Status:\*\* Canceled/{c=1} /^Gate FAIL: /&&!c{print ++n[$0],t,$0}' <tasks log>
```

It prints every FAIL with its task and its running count since the debrief close above it, a Canceled task aside. Below the last close take the last line of each row of this task, and go by the highest count. On a closed feature take off that count each FAIL whose run has a filled `closed:` line when its own gate has passed that row since; a row still waiting for the operator's mark has not passed. After the append run it again: each new line must print.

- **Not there:** a plain fix task.
- **There once (the second FAIL):** the check or the fix is redesigned, never repeated. `### Decisions` says what was tried and which of the two is rebuilt: a check that accepts only the known-good forms, with a test over generated variants, or a fix that goes another way.
- **There twice or more (the third FAIL):** the task is written held on a `**Blocked-on question:**` with an id the log does not hold yet (an old lift would free an old id), whose text names the three attempts (the first build and both fixes: the task, what it tried, what failed) and the options, such as another way, a change of the requirement or rule that fails, or taking that part out with its requirement; never a FAIL left standing, which every later gate would find again. No record answers it; other ready work goes on.

## Fast-track runs

A fast-track run defers a named set of tasks' per-task gates (review-ux, the code review, review-qa, accept) to one close over the set. On an open feature only the operator's words open a run; a session or a worker may propose one in one line and opens nothing. On a closed feature the session opens it itself, with no question (**A task on a closed feature**). Both forms run in the main context only, like every write to the log. Of the preflight, the fast-track forms run Step 0 items 1-3 (tasks log, companion spec, the read of the log in full); they parse no other flag and read no lane registry. Task ids given to the open form are normalized to UPPERCASE, as the feature id is.

**Open: `fast-track "<task ids>"`.** Skip Steps 1 and 2 (no task entry is authored). Append, after a `---` separator:

```
## Fast-track F01
feature: PROJ-01
opened: 2026-01-15, HEAD 1a2b3c4
operator: "fast-track 03 and 04, one close for both" (2026-01-15)
tasks: PROJ-01-03, PROJ-01-04
closed:
```

- The fields are `feature:`, `opened:`, `operator:`, `tasks:` and `closed:`, in that order. `opened:` is the date and the HEAD the run opened on (`<date>, HEAD <sha>`, read with `git rev-parse --short HEAD`; the sha is the base the run's code review diffs from). There is no `dirty` at open: work already uncommitted at open falls inside the run's diff and is reviewed with it. When HEAD cannot be read (not a git tree, no commit yet), refuse the open and write nothing. `closed:` is empty at open.
- `operator:` is his words quoted, with their date; without them the open on an open feature is refused and nothing is written. On a closed feature the field is left out.
- Run ids are `F01`, `F02` per feature: next = the highest `## Fast-track F<NN>` in the log + 1, two digits, never gap-filled.
- Refuse, write nothing and name the reason when: a run of the feature is already open (a block with an empty `closed:`); an id is already listed in a run (its `tasks:` line or a task's `**Fast-track:**` field); an id has no `## <id>:` heading in the log; an id is already at `Status: Done`. An id listed in a closed run is never listed again: work on it after its close is a new task.
- **A task on a closed feature.** When the log has a `## Debrief close`, every other task below the last one sits in a closed run (a Canceled or Backlog one aside) and no run is open, append the run block right after the task entry, listing it: the task's checks are that run's close. A later task joins through its field.
- A run ends only with its close, never by every task being Done.

**Membership.** A run's listed set is the ids on its `tasks:` line plus every task carrying `**Fast-track:** F<NN>`. The `tasks:` line is never rewritten; a task added while the run is open joins through its own field (Step 2). A listed task that is Canceled is set aside: no gate of the close reads it and it is owed nothing.

**Close: `fast-track F<NN> closed`.** Refuse when the log has no `## Fast-track F<NN>` block, and when the run's `closed:` is already filled. Then, before reading any report, refuse when any task in the run's listed set is neither `Status: Done` nor Canceled: name the ids and write nothing. With every listed task Canceled no report is required: write the `closed:` line with `reports none`. The required reports are `review-qa-<feature>-F<NN>.md`, `accept-<feature>-F<NN>.md`, and one `review-<checker>-<feature>-F<NN>.md` for each Checker in `SAID.reviewers:` (read WHOLE) that `review-ux` runs, an agent-form Checker; a lane whose list has none (empty, or only an oracle Checker) requires the two, and a `doc-editorial` Checker is not required (its read is the round's feature-review verdict, or on a closed feature the run's code review; `review-ux` writes no run report for it). For a run whose block stands below a `## Debrief close` the accept report is `accept-<feature>.md`, read at its last verdict section; a listed id that no `- Tasks:` line of the file names refuses. Read each in the feature's working folder: a missing required report refuses, and a report reads PASS only when its verdict line says PASS (`Verdict:` in a gate report, the `verdict:` header in a Checker verdict). An accept report that reads MANUAL-PENDING closes the run too: its open items hold the merge, not the close, and the exit names them. The form refuses on any other verdict. Then write the one `closed:` line in place, the only edit to the block:

```
closed: 2026-01-16, HEAD 1a2b3c4, reports review-qa-PROJ-01-F01.md, accept-PROJ-01-F01.md
```

Record the date, HEAD, plus `dirty` after the sha when the tree has uncommitted changes (`HEAD 1a2b3c4 dirty`), and the names of exactly the reports read. The gates that wrote the reports stay read-only; this skill is the log's one writer.

## Step 3 — Report

A fast-track form reports the run id and the ids listed (open), or the `closed:` line written (close), or the refusal and its reason; a reply that says what the close will need names exactly the close form's report set.

For each task: its id, title and what it covers; the requirement line added to the spec, if any; the question it is held on, if any; and the uncovered ids: the requirements of the spec and the `DL-` and `CL-` ids it cites that no task's `**Covers:**` names, or `none`. Next step: "Run `/said:impl <new-task-id>`."
