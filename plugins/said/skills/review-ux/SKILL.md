---
name: review-ux
description: >
  SAID/Act per-task verification gate for <PROJECT> feature work.
  Resolves the lane's `SAID.reviewers:` and runs the surface's agent-form Checker on a just-completed task: the `web-ux` Checker (the Playwright-driven `said:web-ux-reviewer` against the surface's UX checklist), returning a structured pass/fail report; on a doc lane it runs nothing. Triggered ONLY by the explicit command "/said:review-ux <task-id>" — or "/said:review-ux <feature-id> fast-track F<NN>" at a fast-track run's close — never auto-selected. NOT for a doc lane's editorial read or any other read of a whole feature (that is `/said:review-feature`).
---

# Feature Review UX — Act per-task Verification Gate

Run the surface's agent-form Checker on a just-completed feature task, **before** the task is closed in the FEATURE.tasks.md log file. On a `web` lane that is the `said:web-ux-reviewer`: it reads `docs/ux/feature-ux-checklist.md`, filters rules by screen shape, runs each `verify:` action, and returns a structured report.

**Reviewer resolution.** This gate reads `SAID.reviewers:` (from the `## Lane` block; see the engine README — a list read WHOLE) and **runs each declared Checker whose `said-governs` matches the feature's `Surface`** (a `said-governs`-less Checker governs any; the oracle applies the same filter) — a uniform applicability filter, **not** a per-medium engine branch. Each Checker owns its own capture + judge: the shipped `web-ux` Checker spawns the Playwright-driven `said:web-ux-reviewer` for screen-shape + comparative parity (the Steps below); a schema Checker runs its own `verify:` actions instead — invocation + output assertions for a CLI, schema conformance / contract-tests / curl for an API, handshake + schema probes for an MCP tool — with no browser walk, and the agent's screen-shape + Playwright steps below do not apply. The load-bearing rule: the gate resolves the declared reviewers, not a hardcoded browser assumption — so an `api` lane is gated by its schema Checker and never reported "env-blocked" for a dev server it never needed. A `cli` lane's gate is its own tests, run by `/said:review-qa`: with an empty `reviewers:` nothing runs here. Any other surface-bearing lane with omitted / empty `reviewers:` -> FAIL (*declare `reviewers:`, or set `surface: none`*).

## When this fires

The user invokes one of:

- `/said:review-ux <task-id>` — run QA on the named task.
- `/said:review-ux` — run QA on the most recently touched task; resolve from the latest entry in `SAID.task-log:` (`## Lane` block; no key -> HALT).
- `/said:review-ux <feature-id> fast-track F<NN>` -- the **run scope**, at a fast-track run's close (see **Run scope (fast-track)**). A trailing `fast-track F<NN>` selects the run scope: strip it, then the remaining id must resolve an existing `<feature-id>.tasks.md`; a task id before it BLOCKs. A feature id with no `fast-track` BLOCKs: no Checker of this skill reads a whole feature.

**Which arm.** Read `SAID.reviewers:` WHOLE. `web-ux` -> the web arm (Steps 1, 1.5, 2). `doc-editorial` -> nothing runs here, at a task or at a run's close: print `review-ux: doc-editorial is read once a feature, by /said:review-feature; nothing to run` and stop, with no verdict file. No close waits on it.

## Run scope (fast-track)

A fast-track run is a `## Fast-track F<NN>` block in the tasks log whose `closed:` line is empty; `/said:add-task` opens it and owns its grammar. Its listed set is the ids on its `tasks:` line plus every task carrying `**Fast-track:** F<NN>`. The run scope is the per-task review its listed tasks deferred, run once at the close.

1. **Preconditions.** BLOCK when the log has no open `## Fast-track F<NN>` block (absent, or its `closed:` filled), and when a listed task is neither `Status: Done` nor Canceled (redirect to `/said:impl`); a Canceled one is set aside.
2. **Which Checkers.** `web-ux` is the one Checker this skill runs; an oracle Checker is recomputed in `/said:review-qa` and never run here. When the lane does not declare `web-ux`, the run scope runs nothing and writes no verdict: print `review-ux: no agent-form Checker declared, nothing to run at the close` and stop.
3. **Web arm: once per screen shape the listed tasks touch.** Gather Step 1's inputs per shape across the listed tasks (one entity and feature-url per shape, the task ids that touch it), pre-stage once (Step 1.5), and spawn the agent once per shape (Step 2).
4. **The verdict.** One verdict per web-ux Checker, `docs/working/<feature-id>/review-<checker-id>-<feature-id>-F<NN>.md`; `verdict:` reads PASS only when every shape passes, and a missing file is a FAIL of this gate. The verdict is the run's, never a task's or the feature's; while it is the newest at HEAD, the reviewer gate reads it for that Checker, as intended.
   - **Written by main,** after every shape's report is in: first the reports verbatim to `capture-web-ux-<feature-id>-F<NN>.md` in the same folder, then the verdict with a five-key header, each key on its own line between `---` lines: `checker-id: web-ux`, `target-sha: <HEAD at the run>`, `capture-evidence-ref: capture-web-ux-<feature-id>-F<NN>.md`, `verdict: PASS|FAIL`, `timestamp: <UTC ISO>`, then a body summarizing each shape.
   - **Each shape's report maps:** READY-TO-CLOSE -> `verdict: PASS`, BLOCKED-ON-FIXES -> `verdict: FAIL`; NEEDS-OPERATOR-ANSWER writes no verdict and holds the run's close as an operator question; after the operator answers, re-run the run scope.

## Step 1: Gather inputs

Before spawning the agent, collect — by reading sources, NOT by asking the user — these five inputs:

1. **task-id** — from the slash-command argument or, if absent, the most recent task in `docs/features/{FEATURE}.tasks.md` whose status is "In Progress" or "Pending Review".
2. **entity** — the feature directory NAME (e.g., `<entity>`). Resolve from the task's spec entry or extract from `git log --name-only <task-range>` — look for `*/src/features/<name>/` paths and take the leaf segment. The actual project-root prefix (`<feature-path>/`, `web/`, etc.) lives in the QA checklist's `verify:` actions; the agent doesn't need it here.
3. **screen-shape** — the task's shape, drawn from the loaded checklist's shape vocabulary (the `applies-to` values at the top of the surface's `feature-ux-checklist.md`; do not enumerate shapes inline). Infer from the task's spec entry or ask user if unknown or vague. If the task has multiple shapes, run QA once per shape.
4. **feature-url** — from the task's spec or, if missing, infer from the entity name (`/<entity>s`, `/app/<entity>`, etc.). Confirm by `curl -sI <url>` returning 200 from the running dev server. If the dev server is down, ask the user to start it before proceeding.
5. **reference-url** — the named reference screen for visual parity. These are the <PROJECT> reference fixtures mounted under `/app/reference/*` in a repo:
   - list-table -> `/app/reference/tasks`
   - form (create) -> `/app/reference/projects/new`
   - detail-with-tabs -> `/app/reference/projects/<id>`
   - dashboard / cards -> `/app/reference/dashboard`
  If the task spec names a different reference, use that instead.

If any input cannot be resolved without guessing, ask the user **one focused question per missing input** (not five at once). Wait for the answer before spawning the agent.

## Step 1.5: Pre-stage artifacts (the speedup)

The agent is configured to trust pre-staged artifacts so it skips the auth dance, the quality-gate re-runs, and the checklist git-log lookup. The skill does all of that work in parallel BEFORE spawning the agent. This is the single biggest speedup lever; do not skip it. (The gate rules `R-GATE-*` are resolved only from the skill's own re-run in `/tmp/qa-gates.json` -- never pre-cleared from the task's `### Fix` text; a gate is not satisfiable by builder-written claims.)

Run all three sub-steps in parallel (one assistant message, three Bash tool calls):

1. **Mint JWT to `/tmp/qa-jwt.txt`.** Reuse if the file exists and is < 8 hours old; else mint via the dev-bypass endpoint. The minting command depends on the project (typically `curl -X POST http://localhost:3001/api/v1/auth/dev-bypass` after setting an `email` payload, or a local seed script). If the project has no documented dev-bypass path, write an empty file so the agent reports `BLOCKED` for `R-WIRE-*` instead of hanging.

   ```bash
   if [ ! -f /tmp/qa-jwt.txt ] || [ -n "$(find /tmp/qa-jwt.txt -mmin +480 2>/dev/null)" ]; then
     # Project-specific JWT mint — adjust per project. Example for <PROJECT>:
     curl -s -X POST -H 'Content-Type: application/json' \
       -d '{"email":"<dev-bypass-email>"}' \
       http://localhost:3001/auth/token | jq -r '.accessToken // empty' > /tmp/qa-jwt.txt
   fi
   ```

2. **Run quality gates in parallel; capture exit codes to `/tmp/qa-gates.json`.** All four gate commands run as background jobs; the skill waits for all and writes the consolidated result. ~20s wall-clock for the slowest gate (typecheck) — fully overlapped with the JWT mint and other pre-stage work. Resolve each concrete gate command (typecheck / test / lint / knip) at runtime the same way `/said:review-qa` Step 0 does; the `<gate-cmd>` tokens below stand in for those resolved commands.

   ```bash
   cd <feature-path>
   ( <typecheck-gate-cmd> > /tmp/qa-tsc.log 2>&1 ; echo $? > /tmp/qa-tsc.exit ) &
   ( <test-gate-cmd> > /tmp/qa-test.log 2>&1 ; echo $? > /tmp/qa-test.exit ) &
   ( <lint-gate-cmd> > /tmp/qa-lint.log 2>&1 ; echo $? > /tmp/qa-lint.exit ) &
   ( <knip-gate-cmd> > /tmp/qa-knip.log 2>&1 ; echo $? > /tmp/qa-knip.exit ) &
   wait
   jq -n --argjson tsc  "$(cat /tmp/qa-tsc.exit)" \
         --argjson test "$(cat /tmp/qa-test.exit)" \
         --argjson lint "$(cat /tmp/qa-lint.exit)" \
         --argjson knip "$(cat /tmp/qa-knip.exit)" '
     {tsc:  {exit:$tsc,  log_path:"/tmp/qa-tsc.log"},
      test: {exit:$test, log_path:"/tmp/qa-test.log"},
      lint: {exit:$lint, log_path:"/tmp/qa-lint.log"},
      knip: {exit:$knip, log_path:"/tmp/qa-knip.log"}}' > /tmp/qa-gates.json
   ```

3. **Capture checklist git-sha to `/tmp/qa-checklist-sha.txt`.**

   ```bash
   git -C $(git rev-parse --show-toplevel) log -1 --format=%h docs/ux/feature-ux-checklist.md > /tmp/qa-checklist-sha.txt
   ```

If pre-staging fails for one artifact (e.g. JWT mint fails because the backend is down), continue with the others — the agent handles missing artifacts by reporting BLOCKED on the dependent rules. Do not block the QA run on pre-stage failures.

## Step 2: Spawn the QA agent

Spawn `said:web-ux-reviewer` (which now runs on Sonnet by default — ~2× faster output than Opus) with the five resolved inputs PLUS pointers to the pre-staged artifacts. The agent reads the checklist, filters by screen-shape, runs every `verify:` action, and returns its structured report. Pass the inputs as a self-contained prompt — the agent has no memory of this conversation.

Example prompt to the agent:

```
Run feature QA against docs/ux/feature-ux-checklist.md for this task.

- task-id: <task-id>
- entity: <entity-name>
- screen-shape: <screen-shape>
- feature-url: <feature-url>
- reference-url: <reference-url>

Pre-staged artifacts (read, do not recompute):
- /tmp/qa-jwt.txt — bearer token for /api/v1/* against the real backend
- /tmp/qa-gates.json — {tsc,test,lint,knip} exit codes + log paths
- /tmp/qa-checklist-sha.txt — git short-sha for the report header

Filter the checklist to rules whose `applies-to` matches `list-table` or `any`.
Always run the wire-contract probes (R-WIRE-*). Translate R-GATE-* directly
from /tmp/qa-gates.json — do NOT re-run gates.

Follow your operating contract's seven-turn procedure (one mega-batch per
turn; no narration between tools). Return the structured report.
Read-only — do not edit code, specs, or task logs.
```

If the task has multiple screen shapes (e.g. ships both a browser list and a queue list, or a list + a sheet form), spawn the agent once per shape in parallel and present both reports together. Pre-stage runs once; the agent invocations reuse the same `/tmp/qa-*` artifacts.

## Step 3: Present the report

Output the agent's structured report verbatim, followed by:

- a one-paragraph operator summary distilling the verdict (READY-TO-CLOSE / BLOCKED-ON-FIXES / NEEDS-OPERATOR-ANSWER),
- a numbered FAIL list with file:line pointers (so the operator can click straight to each finding),
- the recommended next step:
  - all PASS -> "Task is ready to close. Update status in `docs/features/{FEATURE}.tasks.md` and add a `### Fix` line."
  - any FAIL on a hard rule -> "Fix the FAIL list, then re-run /said:review-ux <task-id>."
  - SOFT-FLAGs only -> "Soft flags do not block close: the session fixes each now or leaves it."
- At run scope: all PASS -> "Continue the run's close: `/said:accept <feature-id> fast-track F<NN>`." SOFT-FLAGs only at run scope -> the verdict is PASS and the flags are listed in its body; continue the close the same way. Any FAIL -> "The run stays open: add a fix task under it (`/said:add-task`), build it, then re-run the run's close."

## Step 4: Do NOT auto-fix

The skill stops at the report. If the user wants the FAILs fixed, they re-run feature-dev or invoke a normal edit pass. The QA agent and this skill are deliberately read-only — the bug pattern this guards against is "implementation agent declares done, QA agent rubber-stamps, regression ships." Separating verification from implementation keeps the gate honest.

## Anti-patterns

- **Skipping pre-stage (Step 1.5).** This is the speedup. Spawning the agent without pre-staged artifacts forces it to mint its own JWT, re-run quality gates, and grep the task log itself — easily adds 4-5 minutes of wall-clock per run.
- **Pre-staging sequentially.** The three sub-steps in 1.5 are independent — run them in one assistant message with three parallel Bash tool calls. Sequential pre-stage defeats the purpose.
- **Trusting `/tmp/qa-*` from a previous run blindly.** JWTs expire (8h TTL); quality gates go stale on every commit. Always re-run quality gates as part of pre-stage — they're fast in parallel.
- Inferring screen-shape from filename guesses without consulting the task's spec entry.
- Spawning the agent before the dev server is up — wire probes will BLOCK and the report will be uninformative.
- Editing the checklist file itself during a QA run — the checklist is versioned; updates go through a normal commit, not a QA pass.
- Asking the user the full five-input questionnaire when most inputs are resolvable from the task log and `git log`.
