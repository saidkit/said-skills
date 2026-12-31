---
name: debrief
description: "The said:debrief skill."
---

# Debrief: the short close of a feature

`/said:debrief <feature-id>` runs after Inspect: every task Done, then `/said:review-feature`, `/said:review-qa` and `/said:accept` passed. It writes the feature spec, the tasks log, by a script the span file and the report page (Step 3), and, for a real defect, one todo line; never the backlog. A document the operator owns (the lane `CLAUDE.md`, an ADR, a UX spec, another spec) gets a proposal, never an edit, also where a note in the log holds his order to write it at the debrief: his yes is his answer to the wording proposed. It keeps no working file but that page, waits for no answer after step 1; what it wrote, the page aside, is committed as the lane's commit rule (`R-COMMIT-01`) says, by the operator where the lane has none.

## Step 1 - Check once

Resolve the spec, the tasks log and the working folder from `SAID.feature-spec:`, `SAID.task-log:` and `SAID.working:` of the `## Lane` block; a missing key is a HALT, never a guess. The scope is what the log holds below its last `## Debrief close` heading (all of it when there is none). Nothing Done below that heading but tasks of closed fast-track runs, and no `## Reopen` heading there: say `already closed on <date>, nothing new` and end, writing nothing.

1. **Tasks.** A task that is still open -> BLOCK: "Cannot debrief, N task(s) still open", with the ids and `/said:impl <feature-id>`. A `## Fast-track F<NN>` block with an empty `closed:` line -> BLOCK: "Close run `F<NN>` first" (`/said:add-task <feature-id> fast-track F<NN> closed`).
2. **The gate record.** Run `python3 ${CLAUDE_SKILL_DIR}/../board/gate_record.py check --root <lane-root> --record <SAID.working:>/gate-<id>.md --reads gate-recompute,feature-review`. It passes on `current` with no `gate-recompute:` row whose status is FAIL (`EXPECTED` is fine). A `remark:` line (a lane outside git, where no feature read can be made) holds nothing: repeat it in the closing message. Nothing is rerun here; a release after the record (only version fields and CHANGELOG headings changed) leaves it current.
   - A lane whose gate command is no `SAID.commands:` shell command (a `doc-gate` lane) has no test rows in its record: check `--reads feature-review` alone, then resolve and run the gate as `/said:review-qa` Step 0 does, and halt on red.
   - `gate owed`, or a row that reads `skipped` -> halt: `gate owed: run /said:review-qa <id>` (with no unit selected).
   - `Inspect owed:` naming `feature-review` -> halt: `feature review owed: run /said:review-feature <id>`; naming it with its verdict, as in `Inspect owed: feature-review FAIL` -> halt: `feature review FAIL: send the gate record's build FAIL rows to /said:add-task <id>` (its `feature-review:` FAIL rows, the `verdict` row aside).
   - `Inspect owed: gate-recompute`, an `error:` line or a FAIL row -> halt with that line.
3. **The reports.** Read the newest `review-qa-*.md` of the working folder, and the last verdict of `accept-<id>.md` and of every `accept-*.md` newer than it (a later per-task PASS never hides an open item of the feature report); a name ending `-F<NN>.md` is a run's report, never the feature's gate.
   - **A Done task in scope that no `accept` verdict covers** (no `- Tasks:` line names it, or it is Done after that verdict's date, or was reopened since it; `said_status.py` prints `accept owed: <ids>`) -> halt: `accept owed: run /said:accept <id>`, which checks those tasks only.
   - The `review-qa` report ran on other code: `python3 ${CLAUDE_SKILL_DIR}/../board/gate_record.py stands --root <lane-root> --record <SAID.working:>/gate-<id>.md --report <that report>` prints a `gate owed:` line -> halt: `gate owed: run /said:review-qa <id>`; `current` passes.
   - A report is missing -> halt and name its command; only the operator's word skips it, and the close line then says so.
   - A Checker of `SAID.reviewers:` that `/said:review-ux` runs has no verdict file `review-<checker-id>-*.md` -> halt: a check that never ran is not passed. The operator's recorded `[N/A]` passes, and so does a lane that ships nothing (`SAID.mounts: none`).
   - One of these verdicts is FAIL -> BLOCK with redirect: "Resolve `/said:review-qa` / `/said:accept` failures before debrief." Only the operator's word that waives that failure passes it (a plain order to close waives nothing): close with no further check or question, name the failed check and his waiver on the close line, and leave the report's verdict as it is.
   - **One of the `accept` verdicts is MANUAL-PENDING**, none FAIL -> go on. Name the open items on the close line and in the closing message, with `the merge waits for your marks` and what to do for each. Run a command of the report before you repeat it to him, and give it as it works, with every argument; one that sends or changes something you do not run but check against the program's usage. Never promote it yourself and never merge over it.

## Step 2 - Make the spec true

1. **False lines.** Read `### Notes` and `### Decisions` of the tasks in scope and their `## Lifted holds` lines (an older task: `### Deviations` and `### Gotchas`). Correct each spec line that the build or an answer made false; tick no box, sync no table, rewrite nothing else. Where the task does not settle which of the two is wrong, the spec or the product, that is a product or scope call, and a product or scope call stays an operator question when no record answers it (`/said:precedent`, **Before an operator question**): leave that line and name it in the closing message and on the close line; the merge waits for the answer.
2. **Decisions.** Run `python3 ${CLAUDE_SKILL_DIR}/rulings-read.py uncarried <SAID.working:>/rulings.md <spec>`. For the `uncarried` lines invoke `/said:architect` once, in its propagate path and on the spec alone, with each id, its line of the list read whole, and its evidence; it writes each decision under the clause it governs, the line ending `ruling: <id>`. The rulings list is read only.
   - Run the reader again: an id it still prints goes into the closing message with the prompt `/said:architect` propagate `<id>`.
   - `warn: no rulings list` means there is nothing to carry. An `error:` line (the list cannot be read) -> halt with it: decisions would be lost. A `malformed line` is named in the closing message; it holds nothing.

## Step 3 - Write the close

1. **Lessons.** At most three, one line each, under `## Lessons (<feature-id>)`, a new section at the end of the tasks log for each close: `- **<statement>**. Why: <reason>. Source: <task id>.` None is a good answer: then write no heading. A lesson becomes no task, no proposal and no todo line.
2. **The close line,** at the end of the tasks log, below the lessons, one per close and never one per task; an earlier one is never rewritten. `<n>` counts the close headings, this one included:

   ```
   ## Debrief close (YYYY-MM-DD)
   - Close <n>: <first close, <count> tasks | reopen of <the task ids closed below the last close>>[; gate skipped or waived on the operator's word: <which, why>][; open question: <the spec line, what each side says>, the merge waits][; open mark: <the manual items>, the merge waits]; caught: inventory <n>, leak scan <n>, matrix <n>
   ```

   `caught:` counts three checks on trial, so the operator can decide each after ten features: the sums of the `Caught:` figures in the scope's `### Fix` lines, and the ids the matrix of `<SAID.working:>/covers-<feature-id>.txt` did not read `live` that were then put right. Zero is written as zero.
3. **The report page.** Run `python3 ${CLAUDE_SKILL_DIR}/../report-spend/spans.py <feature-id> --root <lane-root> --page` (the script, not `/said:report-spend`); a later close makes the page anew. The span file is committed with the close. An error of the script never stops the close.

## Step 4 - The closing message

One message: what closed, a link to the report page with its sum in one line (no page was made: the script's line instead), the `caught:` counts, the spec lines corrected, the decisions carried, the requirements that are not proven, each in a few plain words with what was not tried (the `Requirements:` line of the last `accept` report), whatever step 2 left open, the drafts of guarded texts, and at most three proposals, one line each. The drafts are every line of `<SAID.working:>/guarded-drafts.md`, and every other draft of this feature for a text the operator guards, that he has not answered, one line each: the file, what changes, and a link to the exact words, which the message does not repeat. They count toward no limit and hold nothing; on his yes each is applied as it stands. A proposal is a real defect (the product works wrongly, or a shipped text states something untrue), or a rule with two cases on record, with its target document and its worth: the tasks that went wrong without it, or what goes wrong if it stays. Do not wait for an answer and file no proposal anywhere; it is applied only on the operator's yes.

- **A real defect**, one among the soft flags of the `review-ux` verdict included, also gets one plain line, every one of them and not only the three listed, at the end of the first section of the lane's `todo.md`, where that file exists: `- [ ] [<YYYY-MM-DD>] <statement> (from the <feature-id> debrief) ~@agent @<id>`. The words are one line of at most 285 characters less the author word (277 with ` ~@agent`), with no middle dot; the id is the Unix time in ms (13 digits), raised by one until the file does not hold it.
