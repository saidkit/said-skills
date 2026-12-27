---
name: review-ux
description: >
  SAID/Inspect UX verification gate for <PROJECT> feature work, once a feature, when it is built.
  Resolves the lane's `SAID.reviewers:` and runs the surface's agent-form Checker on every screen the feature added or changed: the `web-ux` Checker (the Playwright-driven `said:web-ux-reviewer` against the surface's UX checklist), returning a structured pass/fail report; on a doc lane it runs nothing. Triggered ONLY by the explicit command "/said:review-ux <feature-id>" — or "/said:review-ux <feature-id> fast-track F<NN>" at a fast-track run's close, or "/said:review-ux <task-id>" for a look at one task, by hand or where its task asks for one — never auto-selected. NOT for a doc lane's editorial read or the read of a feature against its sources (that is `/said:review-feature`).
---

# Feature Review UX — once a feature

Run the surface's agent-form Checker once, when every task of the feature is Done: not at a task's close, unless the task asks for a look (`UX review: owed`). On a `web` lane that is the `said:web-ux-reviewer`: it reads `docs/ux/feature-ux-checklist.md`, filters rules by screen shape, runs each `verify:` action, and returns a structured report.

**Reviewer resolution.** This gate reads `SAID.reviewers:` (from the `## Lane` block; see the engine README — a list read WHOLE) and **runs each declared Checker whose `said-governs` matches the feature's `Surface`** (a `said-governs`-less Checker governs any; the oracle applies the same filter) — a uniform applicability filter, **not** a per-medium engine branch. Each Checker owns its own capture + judge: the shipped `web-ux` Checker spawns the Playwright-driven `said:web-ux-reviewer` for screen-shape + comparative parity (the Steps below); a schema Checker runs its own `verify:` actions instead — invocation + output assertions for a CLI, schema conformance / contract-tests / curl for an API, handshake + schema probes for an MCP tool — with no browser walk, and the agent's screen-shape + Playwright steps below do not apply. The load-bearing rule: the gate resolves the declared reviewers, not a hardcoded browser assumption — so an `api` lane is gated by its schema Checker and never reported "env-blocked" for a dev server it never needed. A `cli` lane's gate is its own tests, run by `/said:review-qa`: with an empty `reviewers:` nothing runs here. Any other surface-bearing lane with omitted / empty `reviewers:` -> FAIL (*declare `reviewers:`, or set `surface: none`*).

## When this fires

The user invokes one of:

- `/said:review-ux <feature-id>` — the **feature scope**, the feature's one review (see **Feature scope**).
- `/said:review-ux <task-id>` — a look at one task's screens, whenever it is wanted: by hand, or from `/said:impl` for a task whose `### Decisions` says `UX review: owed`. Steps 1 to 3. It writes no verdict and no gate reads it; the feature scope still looks at these screens. Called from `/said:impl` it asks for no input and no tool: a missing one makes the screen NOT-LOOKED-AT, with the reason, and the build goes on; a choice between two mends of a FAIL is put to the operator by `/said:impl`. With no argument it takes the last entry of `SAID.task-log:` (`## Lane` block; no key -> HALT).
- `/said:review-ux <feature-id> fast-track F<NN>` -- the **run scope**, at a fast-track run's close (see **Run scope (fast-track)**). A trailing `fast-track F<NN>` selects the run scope: strip it, then the remaining id must resolve an existing `<feature-id>.tasks.md`; a task id before it BLOCKs.

**Which arm.** Read `SAID.reviewers:` WHOLE. `web-ux` -> the web arm (Steps 1, 1.5, 2). `doc-editorial` -> nothing runs here, at any scope: print `review-ux: doc-editorial is read once a feature, by /said:review-feature; nothing to run` and stop, with no verdict file. No close waits on it.

**No screen, no review.** On the web arm look first at what the work changed. When no page, component, style, or text or data a screen shows is among it, print `review-ux: <id> changed no screen, nothing to run; its close can go ahead` and stop: no question, no agent. At feature scope write that as the verdict (**Feature scope**, item 4), since the debrief waits for the file; at a task write nothing.

## Feature scope

1. **Preconditions.** BLOCK when a task of the log is neither `Status: Done` nor Canceled (redirect to `/said:impl`), and when a fast-track run is open (its close comes first). When the lane does not declare `web-ux`, item 2 of **Run scope** holds.
2. **The screens.** From the spec, the tasks and the feature's diff list every page and dialog the feature added or changed, each with its address; two of one shape are two. Leave out one that a closed run's PASS verdict covers when nothing it shows changed since that verdict's `target-sha`, and say so.
3. **The look.** Gather Step 1's inputs per screen, pre-stage once (Step 1.5), and spawn one agent a screen, side by side (Step 2).
4. **The verdict.** `docs/working/<feature-id>/review-<checker-id>-<feature-id>.md` and `capture-<checker-id>-<feature-id>.md`, written by main and mapped from the reports as **Run scope**, item 4, says, on a recheck by the FAILs item 5 leaves; `verdict: PASS` only when every screen passes. No screen changed: `verdict: PASS`, the body says so, and the capture lists the changed files.
5. **After a fix** the look again is part of the same review. The second look takes the screens that failed and any whose code changed since the verdict's `target-sha`. From the third on it is a recheck: only the places that failed and what their fixes changed, which the agent's brief names, a part several screens share on one of them. There a fault is a FAIL when it is the old one still standing, when a fix made it, when it breaks a line of the spec or when it keeps a visitor from the screen's main action; any other main writes as a soft flag in the verdict's body, whatever the report calls it. The other results stand; both files are written anew, and the body says which look this was.

## Run scope (fast-track)

A fast-track run is a `## Fast-track F<NN>` block in the tasks log whose `closed:` line is empty; `/said:add-task` opens it and owns its grammar. Its listed set is the ids on its `tasks:` line plus every task carrying `**Fast-track:** F<NN>`. The run scope is one review over the screens of its listed tasks, at the close.

1. **Preconditions.** BLOCK when the log has no open `## Fast-track F<NN>` block (absent, or its `closed:` filled), and when a listed task is neither `Status: Done` nor Canceled (redirect to `/said:impl`); a Canceled one is set aside.
2. **Which Checkers.** `web-ux` is the one Checker this skill runs; an oracle Checker is recomputed in `/said:review-qa` and never run here. When the lane does not declare `web-ux`, the run scope runs nothing and writes no verdict: print `review-ux: no agent-form Checker declared, nothing to run at the close` and stop.
3. **Web arm: once per screen shape the listed tasks touch.** Gather Step 1's inputs per shape across the listed tasks (one entity and feature-url per shape, the task ids that touch it), pre-stage once (Step 1.5), and spawn the agent once per shape (Step 2).
4. **The verdict.** One verdict per web-ux Checker, `docs/working/<feature-id>/review-<checker-id>-<feature-id>-F<NN>.md`; `verdict:` reads PASS only when every shape passes, and a missing file means that the check is owed. The verdict is the run's, never a task's or the feature's; while it is the newest at HEAD, the reviewer gate reads it for that Checker, as intended.
   - **Written by main,** after every shape's report is in: first the reports verbatim to `capture-web-ux-<feature-id>-F<NN>.md` in the same folder, then the verdict with a five-key header, each key on its own line between `---` lines: `checker-id: web-ux`, `target-sha: <HEAD at the run>`, `capture-evidence-ref: capture-web-ux-<feature-id>-F<NN>.md`, `verdict: PASS|FAIL`, `timestamp: <UTC ISO>`, then a body summarizing each shape.
   - **Each shape's report maps:** READY-TO-CLOSE -> `verdict: PASS`, BLOCKED-ON-FIXES -> `verdict: FAIL`; NOT-LOOKED-AT writes no verdict and asks nothing (Step 3); NEEDS-OPERATOR-ANSWER writes no verdict and, when no record answers it (`/said:precedent`, **Before an operator question**), holds the close as an operator question; after the answer, his or a record's, re-run the same scope.

## Step 1: Gather inputs

Before spawning the agent, collect — by reading sources, NOT by asking the user — these six inputs:

1. **task-id** — the task or tasks that made or changed the screen: from the argument, or at feature and run scope from the tasks log.
2. **entity** — the feature directory NAME (e.g., `<entity>`). Resolve from the task's spec entry or extract from `git log --name-only <task-range>` — look for `*/src/features/<name>/` paths and take the leaf segment. The actual project-root prefix (`<feature-path>/`, `web/`, etc.) lives in the QA checklist's `verify:` actions; the agent doesn't need it here.
3. **screen-shape** — the task's shape, drawn from the loaded checklist's shape vocabulary (the `applies-to` values at the top of the surface's `feature-ux-checklist.md`; do not enumerate shapes inline). Infer from the task's spec entry or ask user if unknown or vague. If the work has multiple shapes, run QA once per shape, and at feature scope once per screen.
4. **feature-url** — from the task's spec or, if missing, infer from the entity name (`/<entity>s`, `/app/<entity>`, etc.). Confirm by `curl -sI <url>` returning 200 from the running dev server. If the dev server is down, start it with the project's own command and stop it after the review; ask only when it cannot be started here.
5. **reference-url** — the reference screen for visual parity: the one the task's spec names, else the one the checklist names for this shape, else `n/a`.
6. **outline** — the written outline of the screen: the file the spec or the task names, else the feature's `toc.md` from `/said:uxtoc`, else `none`.

If any input cannot be resolved without guessing and no record gives it, ask the user **one focused question per missing input** (not five at once). Wait for the answer before spawning the agent.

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

Spawn `said:web-ux-reviewer` (which now runs on Sonnet by default — ~2× faster output than Opus) with the resolved inputs PLUS pointers to the pre-staged artifacts. The agent reads the checklist, filters by screen-shape, runs every `verify:` action, and returns its structured report. Pass the inputs as a self-contained prompt — the agent has no memory of this conversation.

Example prompt to the agent:

```
Run feature QA against docs/ux/feature-ux-checklist.md for this screen.

- task-id: <task-id, or the ids that changed the screen>
- entity: <entity-name>
- screen-shape: <screen-shape>
- feature-url: <feature-url>
- reference-url: <reference-url>
- outline: <path, or none>
- recheck: <the failed places and what their fixes changed, from the third look on; else none>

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

- a one-paragraph operator summary distilling the verdict (READY-TO-CLOSE / BLOCKED-ON-FIXES / NOT-LOOKED-AT / NEEDS-OPERATOR-ANSWER), with what was not looked at,
- a numbered FAIL list with file:line pointers (so the operator can click straight to each finding),
- the recommended next step:
  - READY-TO-CLOSE -> at feature scope "Continue with `/said:review-qa <feature-id>`"; at a task nothing more is owed.
  - any FAIL -> at feature scope "A fix task per failing row, on a recheck per FAIL that **Feature scope**, item 5, leaves (`/said:add-task <feature-id>`), then re-run /said:review-ux <feature-id>"; at a task "Fix the FAIL list, then re-run".
  - NOT-LOOKED-AT -> no FAIL, nothing to fix: start what was missing (the server, the page) and re-run. Still not seen: report the screen as not looked at and ask nothing; the check stays owed.
  - NEEDS-OPERATOR-ANSWER -> called from `/said:impl`: report the screen as not looked at and ask nothing, in the task's closing message too (not to open the page, not to connect a browser); the feature's review looks at it. Any other call: ask the operator to connect the browser tool, then re-run.
  - SOFT-FLAGs only -> "Soft flags do not block close: the session fixes each now or, always on a recheck, leaves it."
- At run scope: all PASS -> "Continue the run's close with `/said:accept <feature-id> fast-track F<NN>`, or `/said:accept <feature-id>` when the run was opened on a closed feature (its block stands below the last `## Debrief close`)." SOFT-FLAGs only at run scope -> the verdict is PASS and the flags are listed in its body; continue the close the same way. Any FAIL -> "The run stays open: add a fix task under it (`/said:add-task`), build it, then re-run the run's close."

## Step 4: Do NOT auto-fix

The skill stops at the report. If the user wants the FAILs fixed, they re-run feature-dev or invoke a normal edit pass. The QA agent and this skill are deliberately read-only — the bug pattern this guards against is "implementation agent declares done, QA agent rubber-stamps, regression ships." Separating verification from implementation keeps the gate honest.
