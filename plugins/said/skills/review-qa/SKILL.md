---
name: review-qa
description: >
  SAID Inspect — implementation-hygiene verification gate that runs between
  Act (`/said:impl` close) and Debrief (`/said:debrief` entry).
  Verifies (a) quality gates clean, (b) each Done task's `### Fix` filled and
  its `Rules applied:` line, (c) every row of `docs/qa/feature-qa-checklist.md`,
  run by its `command` or read in session. Project-agnostic in command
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

1. **Read-only.** Never edits code, specs, or tasks. Surfaces verdicts (PASS / FAIL / WARN); the operator decides remediation.
2. **Hygiene only.** Verifies quality gates clean, each Done task's `### Fix` filled and every checklist row; the behavioral contract is the sibling `/said:accept`.
3. **Project-agnostic commands.** Never hardcodes a language-specific command; quality-gate commands resolve at runtime via the same chain as `/said:impl` Step 0 #8.

A gate record's **build FAIL rows** are its `feature-review:` FAIL rows, the `verdict` row aside, whose evidence does not start `record:`.

## What this skill is

This skill verifies implementation hygiene at task or feature close: quality gates clean, each Done task's `### Fix` filled, every checklist row run by its command or read in session. Sits between Act's close and Debrief's entry as a parallel sibling to `/said:accept` (behavioral contract side).

**Read-only contract.** Never edits code, specs, or tasks. Surfaces verdicts (PASS / FAIL / WARN); operator decides remediation.

**Project-agnostic command invocation.** Skill never hardcodes language-specific commands. Quality-gate commands resolve at runtime via the same chain as `/said:impl` Step 0 #8.

## When this fires

- `/said:review-qa <task-id>` — **task-mode**: quality gates + the checks of that task.
- `/said:review-qa <feature-id>` — **feature-mode**: quality gates (once) + the checks of every Done task.
- `/said:review-qa <feature-id> fast-track F<NN>` -- **run-mode**: feature-mode narrowed to the run's listed set, at a fast-track run's close (see **Run-mode**).

BLOCK + redirect if:

- Targeted task is `Status: Todo` / `Status: In progress` -> redirect to `/said:impl`.
- Operator intent is AC verification -> wrong skill, redirect to `/said:accept`.
- Operator intent is spec authoring -> redirect to `/said:architect`.

## Run-mode

A fast-track run is a `## Fast-track F<NN>` block in the tasks log whose `closed:` line is empty; `/said:add-task` opens it and owns its grammar (**Fast-track runs** there). Its listed set is the ids on its `tasks:` line plus every task carrying `**Fast-track:** F<NN>`.

- **What runs:** run quality gates (once) + the checks of the listed ids only; every other step is feature-mode's, except Step 0 #1-#2 (the run form's parse and status check). BLOCK when the log has no open `## Fast-track F<NN>` block (absent, or its `closed:` filled).
- **Fix integrity adds two run lines per listed task:** the deferral line `fast-track F<NN>: review-ux, code review, review-qa, accept deferred to its close`, written by `impl`, compared byte for byte; and the line beginning `fast-track F<NN> code review:`, which `/said:said`'s run close (or the operator driving the close) writes into the task's `### Fix` after the task's code-review group is reviewed and before this gate runs. A missing or altered line is a FAIL for that task; a task in no code-review group has no such line: FAIL (the run stays open; the run close is re-issued with the task in a group, then this gate re-runs). Write one row per task for them, `fix/<task-id>/run-lines`.
- **Semantic rows:** discharge a row a declared reviewer covers by the run's verdict, `<SAID.working:>/review-<checker-id>-<feature-id>-F<NN>.md` (`verdict: PASS`), in place of the per-task one; absent or not `verdict: PASS`, the row reads as it does for a missing per-task verdict. A row the `doc-editorial` Checker covers is read at the round, not by the run (Phase B #3).
- **Report:** In run-mode `<id>` is `<feature-id>-F<NN>` everywhere this skill writes it, except the gate record, which is keyed by the feature id (the Phase A table, the `.full.md` redirect, the Phase C report): `<SAID.working:>/review-qa-<feature-id>-F<NN>.md`. It is the run's gate report, never the feature's verdict; the feature's Inspect row runs feature-mode.

## Common compositions

After Act closes (all targeted tasks `Status: Done`):

```
/said:impl <task-id|feature-id>      # task / batch closes
/said:review-qa <task-id|feature-id> # implementation hygiene cleared ┐
/said:accept <task-id|feature-id>    # behavioral contract verified   ┘ siblings, parallel
                                        # both green
/said:debrief <feature-id>           # Debrief entry allowed (preflight reads review-qa report)
```

The feature-mode gate recompute, Covers read, round and this skill's script (`qa_checks.py`) also run as one command outside the session: `python3 <skill-dir>/../board/inspect_run.py <feature-id> --root <lane-root>`. It writes the same record through the same scripts and refuses (exit 3) while another run holds the lane; the verdict stays this skill's.

## Step 0 — Preflight

1. **Resolve mode + inputs:**
   - A trailing `fast-track F<NN>` selects run-mode: strip it, then the remaining single arg must resolve as feature-mode below does; a task-id before `fast-track F<NN>` BLOCKs (a run is closed per feature). Check for the open `## Fast-track F<NN>` block before anything else (**Run-mode**).
   - **Paths:** resolve `SAID.task-log:` + `SAID.feature-spec:` + `SAID.working:` from the `## Lane` block; no block/key -> HALT (operator declares it), never glob-guess.
   - Single arg matching project's task-id regex -> task-mode. Derive feature-id from prefix; locate `## <task-id>:` anchor in `<feature>.tasks.md`.
   - Single arg matching `^[A-Z]+-\d+(-[A-Za-z0-9]+)*$` **and resolving to an existing `docs/features/<feature-id>.tasks.md`** (bare or slug-suffixed) -> feature-mode (bare or suffixed per-lane feature-id, e.g. `PROJ-01-BE`; task-mode above is matched first, so canonical task-ids are unaffected). Also resolve `docs/features/<feature-id>.md`. If the shape matches but no such feature log exists — e.g. a legacy task-id like `PROJ-01-FE-07` — it is not a feature: BLOCK + redirect to `/said:impl`, mirroring `impl` Step 0's tasks-file guard.
2. **Status check:**
   - Task-mode: the named task must be `Status: Done (YYYY-MM-DD)`. Otherwise BLOCK + redirect to `/said:impl`.
   - Run-mode: only the listed ids must be `Status: Done (YYYY-MM-DD)`; a listed id that is not BLOCKs with a redirect to `/said:impl`. Other tasks of the feature are out of scope.
   - Feature-mode: any task with `Status: Todo` / `Status: In progress` -> BLOCK with list; operator confirms in-scope-vs-out-of-scope or closes first. (Backlog passes — intentional non-gating per SAID convention; matches `/said:debrief` preflight.)
3. **Resolve project quality-gate commands.** Same chain as `/said:impl` Step 0 #8 (first-match wins):
   - **Primary** — the `## Lane` `SAID.commands:` key (in `CLAUDE.md`): the umbrella target (`pre-commit`, `qa`, `check`, `all`).
   - **Secondary** — if `Makefile` present: prefer `make pre-commit`; fall back to `make qa` / `check` / `all`.
   - **Tertiary** — if `package.json` present (JS/TS only): scripts named `pre-commit` / `qa` / `check` / `validate`; invoke via `npm run` or `bun run` per lockfile.
   - **Quaternary** — operator-prompt: "What's this project's full quality-gate command + per-step typecheck / test / lint commands?" Cache for session.
   - **Doc terminal — `SAID.surface: doc`.** The `SAID.commands:` value is a plugin-provided verb, not a shell command: `doc-gate` expands, run from the lane root as ONE Bash line, to `set -o pipefail; python3 <skill-dir>/doc-gate.py --repo-root . --tasks '<SAID.task-log glob for this feature>' --artifacts <each path of SAID.mounts: as its own argument, brackets and commas dropped> --banned <docs-root>/qa/banned-lexicon.txt <the lane's arguments after the verb> 2>&1 | tee <SAID.working:>/doc-gate-<id>.log` (`<id>` = this invocation's task or feature id; `<skill-dir>` = this skill's own installed dir, as `status` runs `said_status.py`). The arguments after the verb (`--soft <rule>` / `--off <rule>`) are the lane's whole bar. Exit 2 (a root matched nothing, an unknown rule, every rule off) is a **HALT** — a config error, never a verdict. If `SAID.mounts:` is `none`, the lane ships nothing: do not run the gate, record `nothing to gate`. The Secondary/Tertiary/Quaternary steps never apply to a `doc` lane.

   Cache placeholder bindings for Phase B:
   - `<quality-gates-umbrella>` — full chain (e.g., `make pre-commit`).
   - `<typecheck>`, `<tests>`, `<lint>` — per-gate fallback if no umbrella resolves.

4. **Read `docs/qa/feature-qa-checklist.md`** whole — the QA contract: every table row's `id`, `applies-to`, `verify`, `class` and `command`. Phase A runs every row with a command; Phase B #3 reads the rest, every row of a checklist with no `command` column included.

## Phase A — The mechanical checks

> **Stance: run the script once; record its rows. No STOP.**

1. Run `python3 <skill-dir>/qa_checks.py <feature-id> --root <lane-root>`: task-mode adds `--task <task-id>` and `--base <the task's base commit>`; run-mode adds one `--task` per listed id. Exit 2 is a HALT naming its `error:` line.
   - **Fix-presence (assert first, mechanical):** its `fix/<task-id>` row FAILs a Done task whose `### Fix` is empty or only the scaffold comment (`R-QA-07`), never a silent pass.
   - **Rules applied:** its `rules/<task-id>` row is `earned-rules.py check` on that task, run for every Done task in scope, line or no line; a lane with no `## Earned rules` heading reads WARN.
   - **Checklist rows:** a row with a command runs once, or once per task in scope when the command names `<task-id>` or `<task-base>`. `BY RECOMPUTE` is discharged by Phase B #1; `READ IN SESSION`, `NOT RUN` and `ERROR` rows go to Phase B #3.
2. Write the script's table into `<SAID.working:>/review-qa-<id>.md` under `## Checks — <id> (YYYY-MM-DD)`, as printed, then go on to Phase B.

## Phase B — Execute

> **Stance: run the gate recompute once, writing the record; read the record; settle every row the script left. One verdict per check.**

Procedure:

1. **Quality gates, once.** A `doc` lane keeps its `doc-gate` terminal and writes no record; a Secondary, Tertiary or Quaternary resolution runs `<quality-gates-umbrella>` in one shot and captures the exit code and output. When Step 0 #3 resolved the umbrella through the Primary chain to a shell command (`SAID.commands:`, including a declared `none`, which skips only the lane command), run `SAID_ROOT=<lane-root> SAID_GATE_OUT=<SAID.working:>/gate-<id>.md bash <skill-dir>/../board/gate_recompute.sh` (`<SAID.working:>` resolved against the lane root; `<id>` = the feature id in every mode; the script runs the lane command first, then every harness, so it subsumes the umbrella; run-mode writes the same record). Exit 0 is PASS and 1 is FAIL (an `EXPECTED` row is a declared failure, not a FAIL); exit 2 (missing lane key) or 3 (nested run) is a HALT, not a verdict, and leaves no record. A task-mode or run-mode close sets `SAID_GATE_UNITS` to the units the change selects (the lane's selector names them; a lane with no selector runs every unit); for a unit whose selector output lists slices, name them as `<unit>:<slice>,<slice>` and only those slices run; the feature-mode run at acceptance sets none, so every unit runs. A record holding a `skipped` row is a partial record: `accept` at a task or run close reads it, and the feature-mode `accept` and `debrief` read it as `gate owed`. The script wrote the record, a session never types a row. The record's first line is the store identity (`store: tree <h>`, without git `store: content <h>`); the step reads it and the rows from the record, and the report cites the record path and its `store:` line.

2. **The record's reads.**
   - **Stale cites — one run per review, rows for the tasks in scope:** run `<skill-dir>/covers-read.py --task-file <tasks log> --root <lane-root> --working <SAID.working:> --rulings <SAID.working:>/rulings.md` (a missing rulings file makes every ruling id `missing`), adding `--todo <SAID.docs-root>todo.md` and `--backlog <SAID.docs-root>backlog.md` where each exists and `--ledger <file>` for each decision-ledger file the feature spec (`SAID.feature-spec:`) cites under `## Context to load`. Each `stale-cite: FAIL <task> <id> <why>` line of a task in scope is a FAIL row `stale-cite/<task-id>`; an `unchecked` id is a WARN (operator-verify); exit 2 is a HALT naming the error, never a pass. The `id:` and `matrix:` lines are evidence for the verbose redirect (step 6). Write its output to `<SAID.working:>/covers-<feature-id>.txt`; its `matrix:` lines cover every task of the log, in run-mode too, so the round's snapshot below is feature-wide.
   - **The round's verdict in the matrix:** the Stale cites run adds `--reviewer <SAID.working:>/review-feature-<feature-id>.md` (on a doc lane `review-doc-editorial-<feature-id>.md`) when that file's `target-sha:` is the lane's HEAD, so each `matrix:` line's reviewer column reads the round's verdict.
   - **The round and the sign-off (where step 1 wrote a record):** run `python3 <skill-dir>/../board/gate_record.py round --root <lane-root> --record <record> --matrix-from <SAID.working:>/covers-<feature-id>.txt`, adding `--set <key>=<value>` for each figure the round has on record (`decisions`, `leaks`, `look`, `operator-min`, `rework-min`, `elapsed-min`, `tokens`; one token each, no comma or space; a figure not on record stays `-`): the same store replaces its round, a moved store appends the next. Then `gate_record.py check --root <lane-root> --record <record> --reads gate-recompute,matrix`: `current` is a PASS row `inspect/<feature-id>`; `Inspect owed: <read>, ...` is a FAIL row with that line; `gate owed` (the store moved after step 1) is a HALT: rerun step 1; exit 1 or 2 from `round`, and exit 2 from `check`, is a HALT naming its `refused:` or `error:` line.
   - **Rows the operator closed:** each `fr-closed:` row of the record is a leak: the round's `--set leaks=` names it as an item `<class>/<rule id>/<finder>` (items joined by `+`, for example `hold/<rule id>/look`); `round` refuses a value that misses one, and `check --reads matrix` reads owed until the round names each. The matrix reviewer column reads `closed by the operator` for such a row, and the read whose build FAIL rows are all closed reads `current`.
   - **Feature-review rows (feature-mode only):** run `python3 <skill-dir>/../board/gate_record.py check --root <lane-root> --record <record> --reads feature-review`; exactly `Inspect owed: feature-review` or `gate owed` is a FAIL row `feature-review/<feature-id>` with the line `feature review owed: run /said:review-feature <id>`, and nothing is rerun; `Inspect owed: feature-review FAIL` (a recorded `verdict | FAIL`) is the same FAIL row with the line `feature review FAIL: send the gate record's build FAIL rows to /said:add-task <feature-id>`, and the reviewer is not rerun. Task-mode and run-mode skip this read: the step runs once per round, before the feature-mode review.

3. **The rows the script left.** For each `READ IN SESSION`, `NOT RUN` or `ERROR` row read the row's `applies-to` against the scope: not applicable is `N/A` with the reason; applicable runs its `verify:` (a `NOT RUN` slot filled from the task log, a `<file>` command once per changed file) or judges it (a semantic row): PASS / FAIL, or MANUAL-PENDING when the judgment is the operator's. A row with no `verify:` text reads WARN (operator-verify), never PASS.
   - **A semantic row a declared reviewer covers** (`SAID.reviewers:`) is discharged by that reviewer's recorded verdict for the task, `<SAID.working:>/review-<checker-id>-<task>.md` with `verdict: PASS` (in run-mode the run's verdict, **Run-mode**).
   - A row the `doc-editorial` Checker covers is judged once per round (feature-mode only), by `<SAID.working:>/review-doc-editorial-<feature-id>.md`; a missing file or one not `verdict: PASS` is a FAIL row. Task-mode and run-mode write one line `read at the round: <rule ids>` and never leave it MANUAL-PENDING.

4. **Refs without mapping:** read the `Refs:` line of each Done task in scope; each cite whose id or path no checklist row's `applies-to` or `verify` names is a WARN row `refs/<task-id>` naming the cite (operator-verify, never PASS); a task with no `Refs:` line has none.

5. **Per-check output (one-line + embedded command + verbose redirect):**

   ```
   | section | check | verdict | evidence |
   |---|---|---|---|
   | quality-gates | <umbrella command> | PASS | exit 0; <test count + lint/typecheck/knip status> |
   | quality-gates | gate_recompute.sh -> <record path> | PASS | exit 0; store: <identity>; <N> harness rows (<M> PASS, <K> EXPECTED) |
   | inspect/<feature-id> | gate_record.py check, reads gate-recompute,matrix | PASS | current; round <n> (the `n=` of the record's last `round:` line) |
   | fix/<task-id> | R-QA-07 Fix filled | PASS | a line in its `### Fix` |
   | R-QA-03 | R-QA-03 | PASS | exit 0; self-contained: 111 file(s) read, 0 finding(s) |
   | R-QA-06 | R-QA-06 | N/A | no unit spec or eval touched |
   | stale-cite/<task-id> | <id> cited in Covers | FAIL | <why: superseded, rejected, missing, outside, malformed> |
   | refs/<ADR-shortname> | <check description> | WARN | no mapping in docs/qa/feature-qa-checklist.md; operator-verify |
   ```

6. **Verbose-output redirect.** If a re-check produces > ~20 lines of stdout/stderr (full test runner output, large diff, deep grep dump), redirect to `<SAID.working:>/review-qa-<id>.full.md` under an anchor matching the check. Main report carries: `evidence: <one-line summary>; full output: review-qa-<id>.full.md § <anchor>`.

## Phase C — Report

Finalize `<SAID.working:>/review-qa-<id>.md`:

```
## Review-QA verdict — <id> (YYYY-MM-DD)

- Quality gates: PASS | FAIL (1/1)
- Checks: <pass>/<total> PASS, <fail> FAIL, <n/a> N/A, <manual> MANUAL-PENDING
- Refs without mapping: <warn> WARN
- Verdict: PASS | FAIL (with <warn> warnings)
```

Aggregate verdict rules:

- **PASS** — no check FAIL; N/A rows count as passed and WARNs are listed but allowed (operator-verify items). A MANUAL-PENDING row with no FAIL leaves the verdict PASS with that row listed for the operator, never promoted.
- **FAIL** — ≥1 check FAIL.
- **WARN never blocks** — surfaced for operator awareness.

Gate effect for `/said:debrief`:

- `/said:debrief` Step 0 preflight reads the most recent `review-qa-<feature-id>.md`.
- If verdict is FAIL -> halt `/said:debrief` with redirect: "Resolve `/said:review-qa` failures first."
- WARNs listed in debrief preflight summary; not blocking.

## Anti-patterns

- **NEVER hardcode language-specific commands in this SKILL.md.** No literal `bunx tsc`, `go test`, `cargo run`, `npm run` actions inside skill steps. Always resolve via Step 0 #3. (Examples in the resolution chain are illustrative for the resolver, not action prescriptions.)
- **Don't run on `Status: Todo` / `Status: In progress` tasks.** BLOCK; redirect to `/said:impl`.
- **Don't auto-promote WARN -> PASS.** Operator must verify each WARN. Auto-promotion defeats the gate.
- **Don't edit code, specs, or tasks.** Read-only by contract. Even when finding obvious typos. The one write is the gate record the recompute script itself produces (Phase B #1).
- **Don't re-implement what `/said:accept` does.** Strict scope separation: hygiene (this skill) vs behavioral contract (sibling). Don't read `### Acceptance` sections; don't classify AC items.
- **Don't run every unit at a task or run close on a lane whose selector names the units.** A close runs what the selector selects; every unit runs once, at the feature-mode run of acceptance. The record (`<SAID.working:>/gate-<id>.md`) is the one place the full set runs: `accept` and `debrief` read it and rerun nothing.
- **Don't grow `docs/qa/feature-qa-checklist.md` from the skill side.** Project owns its rule corpus; skill reads. Operator adds entries as patterns earn their place per the earn-its-place-ADR. Skill stays rule-agnostic.
- **Don't run UX rules.** This skill reads `docs/qa/feature-qa-checklist.md` only.
- **Don't extract task-IDs from prose.** Require explicit input.

## Anchors

- `docs/qa/feature-qa-checklist.md` — project-side lookup table (cited rule -> mechanical assertion); operator-maintained.
- `said:impl` Step 0 #8 — command-resolution chain reference.
- `said:accept` — sibling skill (behavioral contract verification).
- `said:debrief` — Debrief driver this skill gates.

## Re-read self-check (acceptance)

Before exiting Phase C:

- [ ] All 3 phases distinct in transcript (Preflight + Phase A + Phase B + Phase C).
- [ ] Phase A ran `qa_checks.py` once and wrote its table to `review-qa-<id>.md`; no STOP.
- [ ] No hardcoded language-specific commands in execution path — all resolved via Step 0 #3.
- [ ] `<quality-gates-umbrella>` (or the recompute script, Phase B #1) ran exactly once per invocation.
- [ ] No edits to source files, specs, or tasks — read-only confirmed.
- [ ] `Refs:` items without a mapping in `docs/qa/feature-qa-checklist.md` surfaced as WARN, not auto-promoted.
- [ ] Every `READ IN SESSION`, `NOT RUN` and `ERROR` row has a verdict or `N/A` with its reason.
- [ ] Verdict assigned per aggregate rules.
- [ ] If verbose evidence: redirected to `review-qa-<id>.full.md`; main report stays scannable.
