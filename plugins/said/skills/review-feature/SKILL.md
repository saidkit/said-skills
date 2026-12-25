---
name: review-feature
description: >
  SAID Inspect, its first read: the feature-reviewer's one full read of a feature's sources against its build, then
  a recheck of its open findings only, at the Act->Inspect boundary and before `review-qa`. Checks that the gate record reads the read owed, builds
  the brief, spawns the `said:feature-reviewer` agent cold, files its verdict and writes its rows into the feature's
  gate record through the bundled scripts. Triggered ONLY by the explicit command
  "/said:review-feature <feature-id> --base <rev> [--mount-base <mount>=<rev>]... [--docs-base <rev>] --capture-ref <file|none> [--ledger <file>]... [--root <lane-root>]",
  issued by `said` and `flow` at Inspect or by the operator. NOT for a task close (that is `/said:review-qa`), NOT
  for reading a gate record (`review-qa` and `accept` read it).
---

# review-feature: the feature-reviewer's read

## Contract

1. **One full read per feature, then rechecks only.** Spawn the reader only after `review_feature.py prepare` prints `review-feature: ready`. The first run is the full read. After it a run checks only the open FAIL rows, each fixed or not fixed, with no new search. No moved log, spec, rule or store and no later task owes a second full read.
2. **The scripts write; this skill never does.** The brief is the one `prepare` printed, passed verbatim, and on the one re-spawn passed verbatim plus the refusal line (Step 3). `review_feature.py file` runs the row writer and files the verdict only when the writer accepts it: rows are never typed, and the verdict file and the gate record are never edited by hand.
3. **The reader is cold and the only judge.** Spawn `said:feature-reviewer` cold with the printed brief alone, and on the one re-spawn its refusal line (Step 3); this skill judges nothing about the build.
4. **One outcome line ends every run** (**Outcome**); the caller routes it.

## When this fires

- `/said:review-feature <feature-id> --base <rev> [--mount-base <mount>=<rev>]... [--docs-base <rev>] --capture-ref <file|none> [--ledger <file>]... [--root <lane-root>]`
  - `--base`: the feature's base commit.
  - `--mount-base`: the base of a declared mount that is its own git repo, one per such mount; without it `--base` is used when that commit is in the mount repo, else the read is owed. A `--base` found only in a mount repo reads no lane diff, and the brief says so with a `lane diff: none` line.
  - `--docs-base`: on a lane whose docs root is a git repo of its own, the docs repo's base commit; without it the base is the parent of the first docs commit that adds the feature's spec or working dir, and with no such commit the read is owed. The brief then names the docs diff by its command, cited as `docs/<path>`; `--mount-base docs=` stays refused.
  - `--capture-ref`: a non-empty capture file in the feature's `SAID.working:` dir, named relative to it, never the gate record; on a feature with no capture, the literal `none` (the reader then writes its Captures group as `none`).
  - `--ledger`: one per ledger file the spec cites under `## Sources` (an older spec: `## Context to load`); the script adds the working dir's `scope.md` itself when it exists.
  - `--root`: the lane root, the directory whose `CLAUDE.md` holds the lane's `## Lane` block; default the current lane's.

## Step 1 - Prepare

**First, the skill-text rows,** only on a lane whose earned rules require a skill-text review row in the gate record: they are read once a feature, here, never at a task's close.
- Run `python3 ${CLAUDE_SKILL_DIR}/../board/doctor_owed.py --root <lane-root> --record <SAID.working:>/gate-<id>.md --base <rev>`, with `--reviewer <plugin>` where the lane's rule names the plugin that brings the review.
- Its last line reads `skill-doctor: current, ...` -> go on. A `gate owed: ...` line -> the change is not committed: the same stop as an `owed (no read: ...)` line below. A `skill-doctor owed: <file>` line -> the review the lane's rule names, by a reviewer who is not the builder, over the files so named; that reviewer writes the rows.
- `skill-doctor: not reviewed, ...` (that plugin is not installed) -> go on, and repeat its `WARN:` lines to the caller: a remark, it refuses nothing.
- A P1 is fixed and committed, and its file read again, before the brief is built; any other finding is this session's to fix now or to leave.

Run `python3 ${CLAUDE_SKILL_DIR}/review_feature.py prepare <feature-id> --root <lane-root> --base <rev> [--mount-base <mount>=<rev>]... [--docs-base <rev>] --capture-ref <file|none> [--ledger <file>]...`. Route on its first line:

- `review-feature: current` -> end with `review-feature: current`.
- `review-feature: FAIL recorded (not read again)` -> no fix is committed since the read; end with `review-feature: FAIL`.
- `review-feature: owed (no read: <why>)` -> end with `review-feature: owed: no read: <why>`.
- `review-feature: not read (<why>)` -> the lane is outside git: there is no diff, so no reader is started; end with `review-feature: not read: <why>`.
- `error: <why>` (exit 2) -> end with `review-feature: error: <why>`.
- `review-feature: ready` -> its `mode:` line reads `full` or `recheck`; report its `estimate:`, `read set:` and `left out:` lines to the caller, then Step 2. A `left out:` line names uncommitted files that are not the feature's own, some of them shared or only mentioned: leave them as they are; one a task of this feature did change is committed first, then Step 1 again.

## Step 2 - Spawn the reader

With the brief in hand, spawn `said:feature-reviewer` cold (the Agent tool, subagent type `said:feature-reviewer`) with the lines between `--- brief` and `--- end` as its whole prompt, verbatim. On a lane whose `SAID.surface:` is `doc` the brief carries `surface: doc`, and the reader answers for the `doc-editorial` id in the same verdict. Write its reply, unchanged, to a file in the session scratchpad: never into the working dir, never under the verdict file's name.

## Step 3 - File the verdict and write the rows

File first, then fix: from `prepare` to `file` change nothing in the lane outside the working dir and commit nothing, or `file` refuses the reply and the read is lost; fix the FAIL rows only after the verdict is filed.

Run `python3 ${CLAUDE_SKILL_DIR}/review_feature.py file <feature-id> --root <lane-root> --reply <that file> [--ledger <file>]... [--docs-base <rev>]` with the `--ledger` files and the `--docs-base` of Step 1. It runs `gate_record_row.py --kind feature-review` over the reply, which validates the verdict and writes only the rows it produced (it settles what it can itself: the `verdict:` line follows the rows, a bad cite is named in its row), and files the reply only when the writer accepts it, at the `out:` path `prepare` printed, `<SAID.working:>/review-feature-<id>.md`, on a `doc` lane `<SAID.working:>/review-doc-editorial-<id>.md` (the name the reviewer gate reads), never both. It refuses only a reply in which something was not read or could be lost: a missing group, rule or decision, a row it cannot read, another target commit. A refused reply is not filed: it stays in the scratchpad file.

- **Exit 0:** the rows are written; its verdict line reads `feature-review: verdict | <PASS or FAIL> | not-read=<N>`. End with `review-feature: PASS, not-read=<N>` or `review-feature: FAIL, not-read=<N>`.
- **A `left out:` line:** report it; it refuses nothing.
- **Exit 0 with `remark:` lines:** each is a finding that does not block. Fix it at once or leave it: never a task, never a question, never a reason to read again.
- **Exit 1:** nothing written; the writer printed its `feature review owed: <why>` line, or the reply had no verdict line; re-spawn the reviewer once with the same brief plus one last line, `Your last reply was refused by the row writer: <that line>. Keep the Output rules exactly.`, then this step; a second exit 1 ends with `review-feature: owed: <that line>`.
- **Exit 2:** an `error:` line; end with `review-feature: error: <that line>`.

## Outcome

The answer states each remark as a fact ("the log counts 5 tasks, there are 6"), fixed or left. It asks the operator nothing about it: not to check, confirm or choose.

The last line of every run is one of:

- `review-feature: current` or `review-feature: PASS, not-read=<N>`: the caller goes on to `/said:review-qa <id>` and reports `not-read=<N>`.
- `review-feature: not read: <why>`: a remark, nothing is owed; the caller repeats it to the operator and goes on to `/said:review-qa <id>`.
- `review-feature: FAIL` or `review-feature: FAIL, not-read=<N>`: Inspect does not start; the caller sends each build FAIL row of the gate record to `/said:add-task <id>`, and after the fixes are committed this skill runs again as a recheck.
- `review-feature: owed: <why>` or `review-feature: error: <why>`: the caller stops.

**A second FAIL of a row, or of its class of defect,** is redesigned and a third goes to the operator, by `/said:add-task`, **A task that fixes a gate FAIL**; a new row of a class that failed before is counted under the first row's id.

## Anti-patterns

- Typing a row, or editing the verdict file or the gate record.
- Briefing the reader with anything beyond the printed brief and its refusal line, or forking it with this session's context.
- A second full read of a feature, or a recheck before the fixes are committed.
- A task or a new read for a remark.
- Spawning from `said` or `flow` directly: they invoke this skill.
