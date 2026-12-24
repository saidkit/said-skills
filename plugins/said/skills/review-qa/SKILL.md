---
name: review-qa
description: >
  SAID Inspect — implementation-hygiene verification gate that runs between
  Act (`/said:impl` close) and Debrief (`/said:debrief` entry).
  Verifies (a) quality gates clean, (b) every row of
  `docs/qa/feature-qa-checklist.md` that names a command. Project-agnostic in command
  invocation — resolves commands at runtime, primary from the `## Lane`
  `SAID.commands:` key (in `CLAUDE.md`), then `Makefile` -> `package.json` ->
  operator-prompt as fallback (same chain as `/said:impl` Step 0 #8).
  Read-only by contract; never edits code, specs, or tasks.
  Sibling skill `/said:accept` covers behavioral contract (AC items) —
  this skill covers hygiene only.
  Triggered ONLY by the explicit command "/said:review-qa
  <task-id|feature-id>", or its run form "/said:review-qa <feature-id>
  fast-track F<NN>". NOT for spec authoring (`/said:architect`,
  Act's Architect step). NOT for implementation (`/said:impl`, Act's impl step). NOT for AC
  verification (`/said:accept`, sibling).
---

# Feature Review-QA — Implementation Hygiene Verification Gate

## Contract

1. **Read-only.** Never edits code, specs, or tasks. Surfaces verdicts (PASS / FAIL / WARN); the caller routes a FAIL. The one write besides the report is the gate record its scripts produce.
2. **Hygiene only.** Runs the full test run and the checklist rows that name a command; the behavioral contract is the sibling `/said:accept`.
3. **Project-agnostic commands.** Never hardcodes a language-specific command; quality-gate commands resolve at runtime via the same chain as `/said:impl` Step 0 #8.
4. **A record never refuses.** Only a wrong behaviour, a new red test, a failed build or a failed command is a FAIL. A missing or malformed line of a log, a record or a field, a task or spec in an older form or with a field too many, a stale cite and a wrong number are remarks, printed in the report. A check that never ran is still owed.

## When this fires

- `/said:review-qa <task-id>` — **task-mode**: quality gates + the checklist rows of that task.
- `/said:review-qa <feature-id>` — **feature-mode**: quality gates (once) + the checklist rows of every Done task.
- `/said:review-qa <feature-id> fast-track F<NN>` -- **run-mode**: feature-mode narrowed to the run's listed set, at a fast-track run's close (see **Run-mode**).

BLOCK + redirect if:

- Targeted task is `Status: Todo` / `Status: In progress` -> redirect to `/said:impl`.
- Operator intent is AC verification -> wrong skill, redirect to `/said:accept`.
- Operator intent is spec authoring -> redirect to `/said:architect`.

## Run-mode

A fast-track run is a `## Fast-track F<NN>` block in the tasks log whose `closed:` line is empty; `/said:add-task` opens it and owns its grammar (**Fast-track runs** there). Its listed set is the ids on its `tasks:` line plus every task carrying `**Fast-track:** F<NN>`.

- **What runs:** quality gates (once) + the checklist rows of the listed ids only; every other step is feature-mode's, except Step 0 #1-#2 (the run form's parse and status check). BLOCK when the log has no open `## Fast-track F<NN>` block (absent, or its `closed:` filled).
- **The code review ran:** a listed task whose `### Fix` holds no line beginning `fast-track F<NN> code review:` was not reviewed: a FAIL row `code-review/<task-id>`, a check that never ran. The run stays open; the run close is re-issued with the task in a group.
- **Reviewer verdicts:** a row a declared reviewer covers takes the run's verdict, `<SAID.working:>/review-<checker-id>-<feature-id>-F<NN>.md`, in place of the per-task one. On a run opened after the feature's `## Debrief close` no feature read follows, so its code review reads the `doc-editorial` rows (`/said:said`, **Run close**).
- **Report:** In run-mode `<id>` is `<feature-id>-F<NN>` everywhere this skill writes it, except the gate record, which is keyed by the feature id: `<SAID.working:>/review-qa-<feature-id>-F<NN>.md`. It is the run's gate report, never the feature's verdict; the feature's Inspect row runs feature-mode.

## Step 0 — Preflight

1. **Resolve mode + inputs:**
   - A trailing `fast-track F<NN>` selects run-mode: strip it, then the remaining single arg must resolve as feature-mode below does; a task-id before `fast-track F<NN>` BLOCKs (a run is closed per feature). Check for the open `## Fast-track F<NN>` block before anything else (**Run-mode**).
   - **Paths:** resolve `SAID.task-log:` + `SAID.feature-spec:` + `SAID.working:` from the `## Lane` block; no block/key -> HALT (operator declares it), never glob-guess.
   - Single arg matching project's task-id regex -> task-mode. Derive feature-id from prefix; locate `## <task-id>:` anchor in `<feature>.tasks.md`.
   - Single arg matching `^[A-Z]+-\d+(-[A-Za-z0-9]+)*$` **and resolving to an existing `docs/features/<feature-id>.tasks.md`** (bare or slug-suffixed) -> feature-mode (bare or suffixed per-lane feature-id, e.g. `PROJ-01-BE`; task-mode above is matched first, so canonical task-ids are unaffected). Also resolve `docs/features/<feature-id>.md`. If the shape matches but no such feature log exists — e.g. a legacy task-id like `PROJ-01-FE-07` — it is not a feature: BLOCK + redirect to `/said:impl`, mirroring `impl` Step 0's tasks-file guard.
2. **Status check:**
   - Task-mode: the named task must be `Status: Done (YYYY-MM-DD)`. Otherwise BLOCK + redirect to `/said:impl`.
   - Run-mode: only the listed ids must be `Status: Done (YYYY-MM-DD)`; a Canceled one is set aside, any other BLOCKs with a redirect to `/said:impl`. Other tasks of the feature are out of scope.
   - Feature-mode: any task with `Status: Todo` / `Status: In progress` -> BLOCK with the list + redirect to `/said:impl`; no question: `/said:debrief` stops on the same task. One that is out of scope is set Backlog or Canceled on the operator's word. (Backlog passes.)
3. **Resolve project quality-gate commands.** Same chain as `/said:impl` Step 0 #8 (first-match wins):
   - **Primary** — the `## Lane` `SAID.commands:` key (in `CLAUDE.md`): the umbrella target (`pre-commit`, `qa`, `check`, `all`).
   - **Secondary** — if `Makefile` present: prefer `make pre-commit`; fall back to `make qa` / `check` / `all`.
   - **Tertiary** — if `package.json` present (JS/TS only): scripts named `pre-commit` / `qa` / `check` / `validate`; invoke via `npm run` or `bun run` per lockfile.
   - **Quaternary** — operator-prompt: "What's this project's full quality-gate command + per-step typecheck / test / lint commands?" Cache for session.
   - **Doc terminal — `SAID.surface: doc`.** The `SAID.commands:` value is a plugin-provided verb, not a shell command: `doc-gate` expands, run from the lane root as ONE Bash line, to `set -o pipefail; python3 <skill-dir>/doc-gate.py --repo-root . --tasks '<SAID.task-log glob for this feature>' --artifacts <each path of SAID.mounts: as its own argument, brackets and commas dropped> --banned <docs-root>/qa/banned-lexicon.txt <the lane's arguments after the verb> 2>&1 | tee <SAID.working:>/doc-gate-<id>.log` (`<id>` = this invocation's task or feature id; `<skill-dir>` = this skill's own installed dir, as `status` runs `said_status.py`). The arguments after the verb (`--soft <rule>` / `--off <rule>`) are the lane's whole bar. Exit 2 (a root matched nothing, an unknown rule, every rule off) is a **HALT** — a config error, never a verdict. If `SAID.mounts:` is `none`, the lane ships nothing: do not run the gate, record `nothing to gate`. The Secondary/Tertiary/Quaternary steps never apply to a `doc` lane.

   Cache placeholder bindings for Phase B:
   - `<quality-gates-umbrella>` — full chain (e.g., `make pre-commit`).
   - `<typecheck>`, `<tests>`, `<lint>` — per-gate fallback if no umbrella resolves.

4. **Read `docs/qa/feature-qa-checklist.md`** whole — the QA contract: every table row's `id`, `applies-to`, `verify`, `class` and `command`.

## Phase A — The checklist commands

> **Stance: run the script once; record its rows. No STOP.**

First, before any check, take the lane's store: `python3 <skill-dir>/../board/gate_record.py store --root <lane-root> --record <SAID.working:>/gate-<feature-id>.md` prints one `store: ...` line, on every lane. The report keeps it word for word; `/said:debrief` compares it with the code as it then stands.

Run `python3 <skill-dir>/qa_checks.py <feature-id> --root <lane-root>`: task-mode adds `--task <task-id>` and `--base <the task's base commit>`; run-mode adds one `--task` per listed id; feature-mode adds `--base <rev>`, the base its `/said:review-feature` ran with, which fills `<feature-base>`: a row that names it is due once a feature, and is `N/A` at a task or a run of an open feature. On a run opened after the feature's `## Debrief close` the session runs such a row itself with the block's `opened:` sha. Exit 2 is a HALT naming its `error:` line. A row with a command runs once, or once per task in scope when the command names `<task-id>` or `<task-base>`; a row whose command is `-` is a judgment: the script leaves it out on a lane that declares no `SAID.reviewers:`, else prints it `READ IN SESSION`. `BY RECOMPUTE` is discharged by Phase B #1; `READ IN SESSION`, `NOT RUN` and `ERROR` rows go to Phase B #3. Write the script's table into `<SAID.working:>/review-qa-<id>.md` under `## Checks — <id> (YYYY-MM-DD)`: its counts and the rows that are not `PASS`; the whole table is printed in the session.

## Phase B — Execute

> **Stance: run the gate recompute once, writing the record; run every command the script left. One verdict per check.**

1. **Quality gates, once.** A `doc` lane keeps its `doc-gate` terminal and writes no record; a Secondary, Tertiary or Quaternary resolution runs `<quality-gates-umbrella>` in one shot and captures the exit code and output. When Step 0 #3 resolved the umbrella through the Primary chain to a shell command (`SAID.commands:`, including a declared `none`, which skips only the lane command), run `SAID_ROOT=<lane-root> SAID_GATE_OUT=<SAID.working:>/gate-<id>.md bash <skill-dir>/../board/gate_recompute.sh` (`<SAID.working:>` resolved against the lane root; `<id>` = the feature id in every mode; the script runs the lane command first, then every harness, so it subsumes the umbrella; run-mode writes the same record). Exit 0 is PASS and 1 is FAIL, unless step 2 finds every red one old (an `EXPECTED` row is no FAIL); exit 2 (missing lane key) or 3 (nested run) is a HALT, not a verdict, and leaves no record. A task-mode or run-mode close sets `SAID_GATE_UNITS` to the units the change selects (the lane's selector names them; a lane with no selector runs every unit); for a unit whose selector output lists slices, name them as `<unit>:<slice>,<slice>` and only those slices run; the feature-mode run at acceptance, and the close of a run opened after the feature's `## Debrief close`, set none: every unit runs. A record holding a `skipped` row is a partial record, and `debrief` reads it as `gate owed`. A session never types a row. The record's first line is the store identity (`store: tree <h>`, without git `store: content <h>`); the report cites the record path and that line.
   - A printed `left out:` line names uncommitted files that are not the feature's own: leave them and repeat the line in the report. A later change of any file under the mounts, whoever makes it, makes the record old.

2. **A red run: is it old?** Only a new red refuses.
   - **Compare.** When step 1 wrote a record with a FAIL row, run `python3 <skill-dir>/old_red.py --root <lane-root> --record <record> --baseline <SAID.working:>/baseline-<feature-id>.md`: a unit whose every failing test already fails in the baseline becomes `EXPECTED` in the record; exit 0 is PASS, exit 1 names each new red, a FAIL. A unit the baseline does not hold, a crash, a timeout and the lane command stay red.
   - **A run opened after the feature's `## Debrief close`** has its own baseline, `baseline-<feature-id>-F<NN>.md`, of the block's `opened:` commit.
   - **The baseline.** With no baseline file, make it once: check out into a git worktree the commit before the feature (the `--base` its `/said:review-feature` ran with, else the parent of the commit that added the tasks log) (with the lane's links, and the docs repo at its own commit before the feature where docs are a repo of their own) and run step 1's command with `SAID_ROOT=<the lane root inside that worktree>`, `SAID_GATE_OUT` naming the baseline file and no `SAID_GATE_UNITS`. A baseline that cannot be made leaves the red a FAIL.

3. **The rows the script left.** For each `READ IN SESSION`, `NOT RUN` or `ERROR` row read the row's `applies-to` against the scope: not applicable is `N/A` with the reason; applicable runs the command its `command` or `verify:` names (a `NOT RUN` slot filled from the task log or git, a `<file>` command once per changed file): PASS or FAIL by its exit. A command that cannot be run is a FAIL row `owed: <row id>`, never a pass. A row that names no command is a judgment and gets no row in the report, unless a declared reviewer covers it:
   - **A semantic row a declared reviewer covers** (`SAID.reviewers:`) is discharged by that reviewer's recorded verdict for the task, `<SAID.working:>/review-<checker-id>-<task>.md` with `verdict: PASS` (in run-mode the run's verdict, **Run-mode**).
   - A row the `doc-editorial` Checker covers gets no row here: `/said:review-feature` judges it once a feature.
   - **A lane that lists `completeness` in `SAID.reviewers:`** brings its own recompute: this plugin ships none. Its checklist row runs in Phase A, a FAIL there a FAIL here; with no such row, on a feature whose `**Surface:**` is not `none`, run the Checker's `said-recompute` once as the row `completeness`, with `SAID_ROOT`, `SAID_WORKDIR`, `SAID_GRAMMAR`, `SAID_SURFACE` and `SAID_PLUGIN_ROOT` set. Either way, no command or no script on disk: the row reads `SKIPPED`, never `owed`, refuses nothing, and the session prints `remark: completeness not checked: <no command | no file at <path>>`.

4. **The record's writes, where step 1 wrote a record.**
   - **The Covers read, one run per review:** run `<skill-dir>/covers-read.py --task-file <tasks log> --root <lane-root> --working <SAID.working:> --rulings <SAID.working:>/rulings.md` (an id of a missing list reads `unchecked`) and write its output to `<SAID.working:>/covers-<feature-id>.txt`. Exit 2 is a remark, `covers not read: <the error>`, with no round for it. An `id:` line that does not read `live` is a remark, never a row and never a FAIL.
   - **Its stores:** add `--todo <SAID.docs-root>todo.md` and `--backlog <SAID.docs-root>backlog.md` where each exists and `--ledger <file>` for each decision-ledger file the feature spec (`SAID.feature-spec:`) cites under `## Sources` (an older spec: `## Context to load`). The `matrix:` lines cover every task of the log, in run-mode too, so the round's snapshot below is feature-wide.
   - **The round's verdict in the matrix:** the Covers read adds `--reviewer <SAID.working:>/review-feature-<feature-id>.md` (on a doc lane `review-doc-editorial-<feature-id>.md`) when that file's `target-sha:` is the lane's HEAD, so each `matrix:` line's reviewer column reads the round's verdict.
   - **The round:** run `python3 <skill-dir>/../board/gate_record.py round --root <lane-root> --record <record> --matrix-from <SAID.working:>/covers-<feature-id>.txt`, adding `--set <key>=<value>` for each figure the round has on record (`decisions`, `leaks`, `look`, `operator-min`, `rework-min`, `elapsed-min`, `tokens`; one token each, no comma or space; a figure not on record stays `-`): the same store replaces its round, a moved store appends the next. Exit 1 or 2 is a remark with its `refused:` or `error:` line: the round is a figure, not a check.
   - **The sign-off:** run `gate_record.py check --root <lane-root> --record <record> --reads gate-recompute`: `current` is a PASS row `inspect/<feature-id>`, `Inspect owed: gate-recompute` a FAIL row, `gate owed` (the code changed after step 1) means rerun step 1, exit 2 is a HALT naming its `error:` line.

5. **Report rows, one line each with the command embedded.** Print the full table; the report file gets the rows that are not PASS, or `none`:

   ```
   | section | check | verdict | evidence |
   |---|---|---|---|
   | quality-gates | <umbrella command> | PASS | exit 0; <test count + lint/typecheck/knip status> |
   | quality-gates | gate_recompute.sh -> <record path> | PASS | exit 0; store: <identity>; <N> harness rows (<M> PASS, <K> EXPECTED) |
   | inspect/<feature-id> | gate_record.py check, reads gate-recompute | PASS | current; round <n> (the `n=` of the record's last `round:` line) |
   | R-QA-03 | R-QA-03 | PASS | exit 0; self-contained: 111 file(s) read, 0 finding(s) |
   | R-QA-02 | R-QA-02 | N/A | no unit touched |
   ```

   Output over ~20 lines goes to `<SAID.working:>/review-qa-<id>.full.md` under an anchor matching the check; the row carries `evidence: <one-line summary>; full output: review-qa-<id>.full.md § <anchor>`.

## Phase C — Report

Finalize `<SAID.working:>/review-qa-<id>.md`:

```
## Review-QA verdict — <id> (YYYY-MM-DD)

- Store: <the `store:` line's value, taken before the first check>
- Quality gates: PASS | FAIL (1/1), <old red units> old red
- Checks: <pass>/<total> PASS, <fail> FAIL, <n/a> N/A
- Remarks: <n>, <where: what> | none
- Verdict: PASS | FAIL (with <warn> warnings)
```

- **PASS** — no check FAIL; N/A rows count as passed; WARN rows and remarks are listed and never block.
- **FAIL** — ≥1 check FAIL. `/said:debrief` Step 1 reads the most recent `review-qa-<feature-id>.md` and halts on it: "Resolve `/said:review-qa` failures first."

## Anti-patterns

- **NEVER hardcode language-specific commands in this SKILL.md.** No literal `bunx tsc`, `go test`, `cargo run`, `npm run` actions inside skill steps. Always resolve via Step 0 #3. (Examples in the resolution chain are illustrative for the resolver, not action prescriptions.)
- **Don't re-implement what `/said:accept` does.** Strict scope separation: hygiene (this skill) vs behavioral contract (sibling). Don't read `### Acceptance` sections; don't classify AC items.
- **Don't run every unit at a task or run close on a lane whose selector names the units.** A close runs what the selector selects; every unit runs once, at the feature-mode run of acceptance, or at the close of a run opened after the feature's `## Debrief close`. The record (`<SAID.working:>/gate-<id>.md`) is the one place the full set runs: `debrief` reads it and reruns nothing.
- **Don't grow `docs/qa/feature-qa-checklist.md` from the skill side.** Project owns its rule corpus; skill reads. Operator adds entries as patterns earn their place per the earn-its-place-ADR. Skill stays rule-agnostic.
- **Don't run UX rules.** This skill reads `docs/qa/feature-qa-checklist.md` only.
- **Don't extract task-IDs from prose.** Require explicit input.
