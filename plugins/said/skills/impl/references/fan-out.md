# impl — Fan-out forms — `arm` and `close`

Read from the spine (`SKILL.md` Contract rule 1) at the moment it names; every rule here is standing for the whole phase.

## Fan-out forms — `arm` and `close`

Two forms by which `said:said` has a helper build a task and main close it (its **Builders**: which tasks, the model, the round folder). One arm has one task; at most two build side by side. This skill never starts an arm. Decisions, gate verdicts, closes, the commit and the append-only log stay in main.

### `/said:impl <task-id> arm` — build under **forced autonomy**, decide nothing
Runs Step 0 + Phase A + Phase B under **forced autonomy** — an arm has no operator and never edits the task log or the spec, never commits; a Step 0 #9 HALT (no `## Earned rules`) is returned immediately as the close block, building nothing:
1. **Take a file before editing it, leave it after.** `<round>` is the round folder main names in the prompt; the start record in it is this arm's, which writes none; `limits-<task-id>.txt` in it, when there, binds the arm like the task's `### Decisions`.
   - Before the first edit of a file, a new or a deleted one too, and each time the arm comes back to it: `python3 ${CLAUDE_SKILL_DIR}/arms.py take --root <lane-root> --round <round> --arm <task-id> <file>...`. After its last edit: the same with `leave`.
   - Exit 1, or an edit refused because the file changed since it was read: the file belongs to the other arm. Leave it as it is, build the rest, and return the work on that file as an **owed item**; never edit it, never revert it. In a round taken up again no other arm is at work: a file refused because a task closed since then changed it is this arm's to edit; it lists the file, and main settles it at `compare`.
2. **Decide nothing — return owed items.** An operator question (`phase-b.md`, **Operator questions**), a change the Acceptance, a decision or the scope needs (`phase-a.md` step 8 and `phase-b.md` amend those in place: an arm does not) and a piece that should be its own task are each **returned as an owed item, never resolved**. Per-rule `<typecheck>` evidence is one line per rule in the block (not a chat confirmation).
3. **No Phase C.** The arm never runs Phase C (the quality gate `per profile.gate`, the parity check `per profile.parity`, code-review, the close). Those run in main at `close`.
4. **Return the close block and nothing else** (below): no report, no output pasted; the arm writes no file of its own in the working folder.
5. **Never sit on a silent command.** One that has printed nothing for ten minutes is stopped and returned as an owed item with the command; never loop on a wait.
6. **A finding main sends back** is mended by the same rules, `take` and `leave` included, and answered with a new close block.

**The arm's re-anchor unit.** With no operator there is no confirmation unit, so the arm re-anchors **per Acceptance item** it works: before each `- [ ]` bullet it re-reads the `## Earned rules` section from disk (the rule lines + the counter) and the lane's profile, echoes `N rules` and `profile: <name>`, and writes the briefing line into its `evidence`. Same rules, same source, one unit = one Acceptance item.

The **close block** the arm returns: `status` (proposed `Done (YYYY-MM-DD)` — main decides + stamps the date), `fix` (one line with the test result, and the `First real run:` line where the arm had the output read), `notes` (optional), `acceptance` (per-bullet `[x]` / `[N/A — reason]`), `owed` (operator questions and other owed items, returned, not resolved), `files` (every file this arm itself changed, created or deleted, by lane-relative path; never a list from `git status`, which shows the other arm's files too), `evidence` (per-rule `<typecheck>` results, test counts). No new `###` headers.

### `/said:impl <task-id> close` — check in **main**, run Phase C
Runs in **main**, one task after another. **Before every close, with one arm too, and again after the last mend**, main runs `python3 ${CLAUDE_SKILL_DIR}/arms.py compare --root <lane-root> --round <round>` with one `--listed <task-id>=<file>` for each file of each block's `files`, and `--settled <file>` for each file main itself or an earlier close wrote since the start (the task log). It reads from git what changed since the arms started:
- **Exit 1** stops every close of the round. A `shared:` file: main reads it whole against both tasks and puts back what one arm took from the other; the first of the two closes reviews the whole file and commits it, and the second's brief names it. An `unlisted:` file: main reads it and gives it to the task it belongs to; one of neither arm stays out, unchanged. Then the same command again with `--settled <file>` for each, until exit 0.
- **Exit 0**: its `files <task-id>:` line, plus the settled files main gave that task, is the task's list below; it replaces the block's own.

**What the arm owes.** An operator question that no record answers (`/said:precedent`, **Before an operator question**): the task is not closed. Write its `**Blocked-on question:** <id>` field and the question in `### Why`, leave it `Todo`, uncommitted, its round kept, and go on with the next task. What a record answers goes to the arm, to be built. A first-run output is read now, in a fast-track run too, by a fresh read-only agent, given the command, the input, the output, the Acceptance and the covered requirements; what it finds is a finding (below), and the `First real run:` line goes into `### Fix`. Work owed because the other arm held the file main does itself, once that other task is closed and before this one is.

**Phase C** then runs as `phase-c.md` says, a task of an open fast-track run by its **Fast-track run**, with three differences:
- **The code review** gets the task's whole change, from the arm's start record `<round>/task-start-<task-id>.txt`, cut to the list above: for each `<tree> <sha>` line `git -C <tree> diff <sha> -- <files>`, a linked docs repo included, and each new file read in full; `<files>` are written relative to that tree (in a docs repo without the docs folder's prefix), else git prints nothing and says nothing. The reviewer is never the arm.
- **A finding that holds the task,** or a red gate, goes back to the arm that built it (SendMessage; an arm that cannot be reached: a fresh one, in the same round). A mend of a few lines in one place main makes itself, with `take` and `leave` as that arm. The same reviewer reads the mend. Each failed try is one line in `<round>/tries-<task-id>.txt`, read before a finding is sent back. **The same check failed twice:** `said:said` starts one fresh arm on `opus`, with the finding. **Failed a third time:** an operator question about this task alone; never a fourth try.
- **The commit** (step 7) takes that list and the files main wrote at the close. A file the start record lists as `dirty`, or as there before the start, stays out, and the brief names it.

Main decides `Status:` and stamps the date. Closes are **serial**: only main writes the append-only log.
