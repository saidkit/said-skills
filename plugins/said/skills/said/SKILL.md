---
name: said
description: >
  Single-feature SAID orchestrator. Drives ONE feature through the full SAID phase chain — Scope -> Act -> Inspect -> Debrief — in one session, invoking the real said:* skill at each phase and self-publishing a `goal: done|continue|stop` control line every turn so a plain `/goal implement <id> as said!!` runs it to closure with no hand-written condition.
  Triggered ONLY by the explicit command "/said:said <feature-id> [checkpoint]", or by the `said!!` operator macro (which calls Skill(said:said)). Do NOT trigger on general implementation, planning, or orchestration requests. For a feature spanning 2 or more SAID lanes use said:flow, not this.
---

# said:said — Single-feature SAID orchestrator

Drives one feature through its whole SAID cycle in a single session, each phase governed by its real `said:*` skill. `/said:impl` drives the *tasks* in a phase; this drives the *phases* of one feature; `said:flow` drives the *lanes* — this is its single-lane twin.

## Contract — holds every run

- **Never emulate a `said:*` skill.** Every phase, Scope, Act, Inspect and Debrief, runs through the real commands. Caught writing a spec or task by hand -> stop and invoke. (A fast-track run close's per-group `### Fix` line is a recorded close outcome, not task authoring: **Run close**.)
- **Reconstruct the phase by inspection, every invocation** (Step 1). Never read a stored phase/state file back as truth — re-derive from the feature's artifacts. This is what makes the skill re-entrant across compaction: a compaction is not a stop; re-enter and continue.
- **Main-context; never spawn to decide.** The governed cycle runs in the main context; verify inline. The one spawn of its own is the read-only code reviewer of a fast-track run's close, which decides nothing (**Run close**). A depth-1 invocation (e.g. `said!!` under `/goal` + an autonomy macro) is **tolerated, not an error**: it verifies inline, and the `said:*` skills it invokes do their own read-only spawning **one level down**. The real per-subagent limits are *no operator* (a subagent can't hold a decision) and no ability to orchestrate a background build — not "no nested spawning"; every operator question returns as data.
- **Single-lane only.** ≥2 lanes carry the feature's SAID artifacts -> **BLOCK + redirect to `flow!!` / `/said:flow`** (Step-1 route guard). A mount is not a lane.
- **Classify the request first (Step 0).** A bug / tweak / follow-up that fits an existing feature takes the SHORT path (`triage -> add-task -> impl -> inspect -> debrief`), never a from-scratch Scope->Act walk. A Closed feature + a new ask is never `goal: done`: it takes the short route there or starts a new feature, by the test of Step 0, and neither is asked about.
- **Closure = footer AND gates, published as the `goal:` line every turn.** `said closed: yes` (<=> `goal: done`) ONLY when the tasks log has a `## Debrief close` footer AND every gate passed (or a recorded, operator-confirmed skip), and every fast-track run closed (**Run close**, Step 3). Emit the Output contract — the `goal:` line especially — on every invocation, including `status` mode and a no-action turn.
- **Contradict a premature "done".** Never write "done"/"closed"/"nothing left" while the block says `no`; if an outer orchestrator declared the work finished and the block says `no`, say so and contradict it.
- **Loop, not one-shot.** While the `goal:` line reads `continue`, the only correct next action is to re-invoke `/said:said <feature-id>`, or the feature the line names, — never tick a step done or move on.
- **A question holds only its own task.** Announce it once, with the options and one recommendation, in the turn it comes up; the task gets its `**Blocked-on question:** <id>` field and waits. The session goes on by itself with the next ready unit, in this order: another task of this feature that does not depend on the answer; a ready task of another open feature of the lane; a feature the operator already ordered. At most three features are open at a time: with three open, no new one starts.
- **Held here, ready elsewhere:** print `goal: continue — <id> held on <tasks>, next /said:said <other id>` and invoke that; `goal: stop` + `OPERATOR-QUESTION-HELD` comes only when nothing is ready anywhere.
- **No routine waits.** Nothing waits for a "go", "next" or "proceed": not the path, not the checklist, not a phase or a task boundary. The operator is asked for a choice of behaviour, his yes to a text he guards (once, after its review), a push, a merge, a budget and a deletion; nothing else.
- **`stop` is surfaced, not enforced — announce once, then hold.** `/goal`'s evaluator is binary (only *met* ends the loop); it **re-fires after a `goal: stop`** because the feature is not `done`. So an operator question the agent must not answer itself — an aesthetic sign-off, any human judgment — is announced **exactly once** -- the `goal: stop` line carries the marker `OPERATOR-QUESTION-HELD` -- with the operator question, the options, and how to unblock (reply the answer, or `/goal clear` to release the loop). On every re-fire after that, **hold** — no new work, no manufactured verdict, no repeated "still waiting". Faking the judgment, or re-emitting until the Stop-hook block-cap force-kills the turn, is the failure this rule prevents (the HITL livelock).
- **Context checkpoint at a phase boundary.** The check is off by default: it runs only in a session that switched it on, with the environment variable `SAID_CONTEXT_CHECKPOINT` set to `on` or with the opt-in word `checkpoint` in the said!! directive (`said!! <feature-id> checkpoint`; an opt-in, never a grant). On seeing the word, write an empty file `checkpoint-on` in this session's scratchpad (a `/clear` drops it, so the re-issue carries the word). At the boundary read both first, with one call `echo "${SAID_CONTEXT_CHECKPOINT:-unset}"; test -e <scratchpad>/checkpoint-on && echo marker || echo no-marker`; either source means on, and an unset or any other value with no marker means no check, no stop and no notice -- proceed. When it is on: at Act->Inspect (before `review-feature`, or instead before a due run's close) and again before `debrief`, read `context.json` in this session's scratchpad (written by the plugin's statusline script). If its `total_input_tokens` exceeds the lane's `SAID.context-checkpoint:` (optional scalar key; default 300000 when absent), print `CONTEXT-CHECKPOINT -- safe point: /clear, then said!! <feature-id> (resumes at <phase>)` and stop; when the marker is set and the variable is not `on`, the printed directive carries the word: `/clear, then said!! <feature-id> checkpoint`. That `/clear` line has one exception, checked first. Run `python3 ${CLAUDE_SKILL_DIR}/first_reading.py --session-id <session_id from context.json>`; it prints `first-reading: <N>`, N the context size of this session's first model call, or `first-reading: none`. Substitute the numbers: <threshold> is the effective `SAID.context-checkpoint` value, <sum> is N + 10000 (the tokens the said skill itself adds), a lower bound, because the reading keeps growing after the skill loads. If it printed `first-reading: <N>` and <sum> exceeds <threshold>, print instead `CONTEXT-CHECKPOINT -- threshold unreachable: SAID.context-checkpoint <threshold> is below <sum>; a fresh session is at least <sum> when it reaches this check; raise SAID.context-checkpoint above <sum>, then said!! <feature-id>` (append ` checkpoint` after <feature-id> under the same condition as the `/clear` line) and stop: the same operator-action stop. Any other outcome (`first-reading: none`, an error, no output) keeps the `/clear` line. A missing `context.json` (or a null value) -> skip the check and proceed, never a block; the first such skip in a session prints one line `context checkpoint inactive: run /said:setup statusline` (once, best effort: a compaction may repeat it; the notice is never a stop and never a `goal:` line); never read the file from an older session. Under `/goal` the threshold stop above is the line `goal: stop -- CONTEXT-CHECKPOINT: /clear, then re-issue the directive`, and the unreachable stop is `goal: stop -- CONTEXT-CHECKPOINT: threshold unreachable, raise SAID.context-checkpoint above <sum>`: announce once, then hold on every re-fire (no new work, no repeated print). It is an operator action, not an operator question, so it carries no `OPERATOR-QUESTION-HELD`. After the `/clear`, the re-issued directive re-derives the phase from disk (Step 1) and continues; an Inspect or Debrief resume starts at the first gate without a recorded pass (Step 1 **Gate results**), so a checkpoint before `debrief` resumes at `debrief` and never re-runs a passed gate.
- **The SAID map is authoritative, not this file.** Phase->skill selection, gate order, and branch points come from the plugin README + each skill's description (Step 2). Project conventions (task-id shape, tasks-file location, QA-artifact names) come from the project's `CLAUDE.md` / stencils — read them at Step 1; never assume shapes.

A gate record's **build FAIL rows** are its `feature-review:` FAIL rows, the `verdict` row aside.

## Invocation

- `/said:said <feature-id>` — do the next thing for this feature, then emit the Output contract.
- `/said:said <feature-id> status` — reconstruct and report the phase only; take no action.
- Trailing token `checkpoint` (exact spelling, after the feature-id, never read from task text): see the Context checkpoint rule; ignored in `status` mode; a feature-id plus the token is still a bare feature-id (Step 0).

Preconditions — any failure BLOCKS with a named redirect:

- **Single-lane only.** Feature carries SAID artifacts (`scope.md`, spec, or task log) in ≥2 lanes — declaration-first: the lanes the root's `SAID.lanes:` registry names where one is declared, else each tree's `CLAUDE.md` `## Lane` block, glob fallback -> **BLOCK + redirect to `flow!!` / `/said:flow`**. (A mount, where a lane's production lands, is not a lane; one feature may touch several mounts and stay single-lane.)
- **Pick the entry (Step 0).** Classify the directive first — a bare feature-id resumes where it sits; a change/bug/follow-up on an existing feature takes the short path; a novel capability starts at Scope.

## Output contract

Every invocation ends with this block. No exceptions — including `status` mode and a no-action turn.

```
feature: <id>
phase: <Scope|Act|Inspect|Debrief|Closed> — <n> Todo
gates: review-feature <pass|fail|owed|->, review-qa <pass|fail|deferred (F<NN>)|—>, review-ux <pass|fail|deferred (F<NN>)|—>, accept <pass|fail|deferred (F<NN>)|—>
said closed: yes|no
goal: done | continue | stop — <reason>   # /goal reads this line: done|stop end the run, continue = re-invoke; an operator-question stop carries OPERATOR-QUESTION-HELD
```

`said closed: yes` is permissible ONLY with the `## Debrief close` footer present AND every gate passed (or a recorded, confirmed skip). The footer is the last thing debrief writes, after its one gate check clears. Anything short of footer-plus-gates is `no`. **A MANUAL-PENDING accept does not hold the close, it holds the merge**: print `said closed: yes, merge held: <the manual items>`, never auto-promote it to passed, and merge only after the operator's marks. Likewise a declared reviewer whose verdict could not be produced is a check that never ran, not a passed gate: withhold `said closed: yes` until it runs; an operator `[N/A]` is passed. The verdict of a declared `completeness` Checker is its row in `/said:review-qa`, where a lane that brings no recompute reads `SKIPPED`, which holds nothing.

The `goal:` line is the loop oracle — a plain directive (`/goal implement <id> as said!!`) drives it, no hand-written condition:
- `done` = `said closed: yes` (footer present AND gates passed AND every fast-track run closed).
- `stop` = blocked, for one of two kinds of reason: (a) the operator owes an **answer** -- an unconfirmed omission (mandatory stage skipped without a recorded confirmation) or an operator question; grant consumption (below) applies only to this kind; (b) blocked on an operator **action** or a gate -- a gate this session cannot clear (**Gate FAIL**), a context checkpoint (`CONTEXT-CHECKPOINT`, Contract), or a no-progress HALT (Step 5); no grant releases these. When the `stop` is specifically an **operator question** (not a failing gate or omission), the `goal: stop` line carries the marker **`OPERATOR-QUESTION-HELD`** -- a full-token string the unchanged engine never prints (identical spelling in the magic arm); it signals the held state once and keeps it derivable by `status`/`board`. A confirmation or form-choice stop carries no such marker. **Grant consumption:** before an operator question holds, check whether the directive **names** it -- a **named advance decision covers only its named class** (it pre-answers every operator question in that one named class and nothing outside it -> an in-class question proceeds, reported; any question outside the named class still holds), while a **blanket** grant (an autonomy macro naming no class) covers **how-to-build choices only** and **never covers an operator question** (it does not relax the hold; name the reserved class to pre-answer it).
- `continue` = a phase still has work that no question holds (name the held tasks in the reason), or a fast-track run is open: the goal line reads `goal: continue` while a run is open (its close is work still owed; a held operator question in the close is a `stop`, which wins).
`done` ends the `/goal` loop — the evaluator, reading the transcript, sees closure. `stop` is your **terminal intent**, but `/goal` is binary and **re-fires anyway**: phrase the `<reason>` so the evaluator can release (state the block is operator-owned and autonomous progress is exhausted) and the operator can act (reply the answer, or `/goal clear`). On a re-fire, **hold** — announce once, then no new work (Contract). `continue` re-invokes.

---

## Step 0 — Classify the request -> pick the path

Before reconstructing anything, decide which entry the directive needs (first match wins). The test that splits SHORT from NEW: **does this work need its own scope + spec, or does it fit as a task on an existing feature?**

| The directive is... | Path | Entry |
|---|---|---|
| a bare feature-id; feature **in-flight** (Todo>0 / phase < Closed) | **RESUME** | Step 1 -> drive the chain from its phase |
| a bare feature-id; feature **Closed** (no open fast-track run), no new ask | **DONE** | report Closed -> `goal: done`; take no action |
| a change / bug / follow-up that **fits an existing feature's scope** (feature **open**) | **SHORT** | `triage` -> `add-task` -> Act (Step 3 front door); Scope and the Architect step skipped |
| a change / bug / follow-up on a **Closed** feature that falls under a requirement its spec already states, or a FAIL mark on one of its manual items | **SHORT (closed)** | Step 3 front door, one run, its **Run close**; no question |
| a **novel capability**, or an ask on a Closed feature that no requirement of its spec states | **NEW** | a new feature id at Scope, the full chain; no question |
| **trivial** — one-liner, obvious named location | **TINY** | `add-task` + `impl` directly (or `impl` a known task) |

**The short route on a Closed feature** (one whose log has a `## Debrief close`, a run open or not). Name the spec line the ask falls under, in one line, and go on: the wish itself opens the run. Its tasks get one check at the run's close and one full test run; no feature read, no debrief, and the feature reads Closed again. An ask no spec line states is never stretched to fit one: it is a new feature.

State the chosen path and why in one line, and go on.

## Step 1 — Reconstruct the phase by inspection

Derive the phase, every time, from the feature's own artifacts (rooted at the feature's docs root — lane-agnostic; operate on "a feature in a docs root", never a hardcoded repo layout).

| Fact | Probe |
|---|---|
| **Lane count** (route guard) | Declaration-first: where the root declares a `SAID.lanes:` registry, count the lanes its rows name (`python3 ${CLAUDE_SKILL_DIR}/../board/said_status.py --registry --root <root>`; echo the count; on `refused:` HALT with that reason and point the operator at `/said:setup`) that carry this feature's SAID artifacts; else count trees whose `CLAUDE.md` declares a `## Lane` carrying this feature's SAID artifacts; glob fallback `*/docs/features/<feature>*.tasks.md` + `*/docs/working/<feature>/`. **≥ 2 -> BLOCK, redirect to `flow!!`.** |
| **Feature-id** | the arg, normalized UPPERCASE; the tasks-file stem minus `.tasks` once one exists |
| **Phase** | no `scope.md` and no spec -> **Scope**, `scope.md` or a spec, no tasks log -> **Act** (the Architect step), spec + `Status: Todo` > 0 -> **Act**, spec, `Todo == 0`, **no** `## Debrief close` footer, no `accept` report in the working dir, or a Done task below the last footer that no `accept` verdict covers (`accept owed: <ids>`: `/said:accept` runs for those only) -> **Inspect**, the same with every such task covered -> **Debrief**, footer present, every task below the last one, a Canceled or Backlog one aside, Done in a closed fast-track run -> **Closed** |
| **Work remaining** | count `Status: Todo` in `docs/features/<id>.tasks.md` (bare or slug-suffixed) |
| **Gate results** | the feature-review rows current in the gate record (`gate_record.py check --reads feature-review`); `review-qa` / `review-ux` / `accept` verdicts recorded in the tasks log / QA checklist for this feature, never a `-F<NN>` run report; `—` if that gate hasn't run; `deferred (F<NN>)` while an open run lists Done tasks whose per-task gates it deferred |
| **Fast-track runs** | `## Fast-track F<NN>` blocks in the tasks log (opened by `/said:add-task`; `said_status.py <id> --json` lists the open ones as `fast_track_open`). A run is open while its `closed:` line is empty; its listed set is the `tasks:` ids plus every task carrying `**Fast-track:** F<NN>`. A Done task in an open run's listed set is deferred, not an omission: its review-ux, code review and hand-off wait for the run's close. |
| **Run due** | an open run whose listed tasks are all `Done`, a Canceled one aside (all Canceled: the run closes at once with `reports none`). Step 3 runs its **Run close** before anything else: at Act a due run closes before the next `Todo` task, an open run when Inspect is due closes by its own close first (before `review-feature`; Inspect's chain then runs unchanged), and an open run is not Closed even with a footer present. |
| **Closure** | the `## Debrief close` footer in the tasks log — the single Debrief->Closed transition; after it a run's filled `closed:` line closes the run's own tasks |

> **`Todo == 0` is ambiguous — never key an action on it alone.** A feature never architected looks identical to one that finished. Always pair the count with the phase: **Scope** and Act's Architect step have work; **Inspect** does not.

**Report probe results literally** — actual output, not a summary — so a later invocation or a compaction resume can reproduce the reconstruction. If two probes disagree, trust the **artifact** and say so.

## Step 2 — Emit the stage checklist (first entry)

On the first substantive turn, resolve the ordered stage sequence **from the SAID map — the said plugin README + each skill's description — not from memory** (skills self-select by phase; do not hard-code the chain). Emit it as an explicit checklist, e.g.:

```
SAID cycle for <id> — resolved from the map:
  [ ] Scope      -> /said:scope-refine (handoff) | /said:scope-grill (thin idea)
  [ ] Act        -> the Architect step: /said:architect (optional outline early, re-read late: /said:uxtoc)
                 -> /said:impl (+ /said:review-ux per task on a lane with an agent-form Checker)
  [ ] Inspect    -> /said:review-feature -> /said:review-qa -> /said:accept
  [ ] Debrief    -> /said:debrief
```

Print it and go on, with no wait; every stage and gate still runs.

## Step 3 — Drive the current phase

Deterministic: the same reconstructed phase always yields the same entry. **Never guess a phase's work; invoke its skill.** Resolve `docs/features/<id>` from the feature's own docs root.

| Phase | Entry (invoke; never emulate) |
|---|---|
| **Scope** | `/said:scope-refine <handoff>` — a discovery handoff/branch state is the input. `/said:scope-grill` only for a genuinely thin idea. -> produces `scope.md` (§D resolved). |
| **Act** | No spec or no task log yet (the Architect step): `/said:architect <scope-path>` -> produces the spec + `*.tasks.md`. Then `/said:impl <feature-id>` (whole-feature mode, serial) — **or task-level fan-out** when ≥2 `Todo` tasks are independent (see **Task-level fan-out** below). Compose `/said:review-ux` at task close; it runs each Checker `SAID.reviewers:` declares. A genuine no-surface-contract skip is recorded, never silent. A `Status: Todo` task carrying an unresolved `Blocked-on question <id>` marker is held, not built: excluded from the build set (and from the fan-out), with every task that depends on it, while the others go on; when only held tasks are left, the next unit is the Contract's (**A question holds only its own task**). |
| **Inspect, then Debrief** | (an open fast-track run first takes its **Run close**) `/said:review-feature <id> --base <rev> [--mount-base <mount>=<rev>]... --capture-ref <file\|none> [--ledger <file>]...` -> (FAIL -> its build FAIL rows to `/said:add-task <id>`, `goal: continue`; owed or error -> `goal: stop -- <its last line>`) -> `/said:review-qa <id>` -> `/said:accept <id>`, each FAIL -> **Gate FAIL** -> `/said:debrief <id>`. The `## Debrief close` footer is the Debrief->Closed transition. After a context-checkpoint `/clear`, start at the first gate with no recorded pass. |
| **Run close** | a due run (Step 1 **Run due**) -> the **Run close** procedure below. |
| **Closed** | no in-flight work (an open fast-track run is not Closed: take its **Run close**) -> `said closed: yes` -> `goal: done`. **A new ask on a Closed feature is SHORT or NEW (Step 0), not `done`.** |

**A held task built ahead.** Only `/said:impl <task-id> ahead`, asked for by name, builds a held task, and it leaves the task held; this skill never starts that form itself, and such a task still counts as held in the **Act** row.

**Gate FAIL.** A FAIL of `review-qa` or `accept` goes the way of a feature-read FAIL: each cause this session can fix itself (a failed command, a red test, an unmet acceptance item) goes to `/said:add-task <id>` as a fix task, `goal: continue`. The task is built and committed, then Inspect starts again at its first gate that is not current. `goal: stop` comes only when a cause needs the operator's decision (the requirement itself is in question: an operator question, held as in the Contract) or his action (a missing credential, a lane key he owns).

**Run close (a fast-track run).** It starts as soon as the run is due, with no question. On a run opened on a Closed feature (its block stands below the last `## Debrief close`) step 4 is `/said:accept <id>`, a late run over the new tasks, and on a `doc` lane the code review of step 1 runs even where its slot is off and reads the new text against the lane's QA checklist, since no feature read follows; for the same reason the skill-text rows of `/said:review-feature` Step 1 are read before step 2, once the run's tasks are committed (a commit that is the operator's is asked of him first), with `--base <the block's opened: sha>`. In order:
1. **Code review per group.** First, before the group cut and any spawn, check the block's `opened:` line: said's run close refuses a block whose `opened:` carries no sha, or a sha that does not resolve (`git rev-parse --verify <sha>^{commit}` fails, e.g. after a rebase): print `run F<NN> refused: opened: carries no resolvable HEAD sha`, spawn nothing, `goal: stop` of kind (b), no marker (an operator action: the operator corrects the `opened:` line). The groups are the ones the directive names, else one group of every listed task; a listed task the directive leaves out gets a group of its own. For each group said spawns the generic read-only code reviewer itself (it decides nothing; main does), resolving `SAID.code-review:` and the lane profile's `code-review` slot as `impl` Step 0 #6 does, over the group's diff: `git diff <opened sha> -- <files>`, committed and uncommitted together, over the files of each commit since that sha that carries a grouped task's id, those its `### Fix` names as `Uncommitted:`, its `Files:` or `Refs:` (an older task), and any changed file no other task accounts for, an untracked one read in full; `impl` Phase C step 3's rules on a class of defect hold here. Then this skill writes the line itself, a `### Fix` update the append-only rules allow, one line in each grouped task's `### Fix` beginning `fast-track F<NN> code review:` with the outcome (`PASS`, or the findings and how each was settled; `fast-track F<NN> code review: SKIPPED -- <reason>` when the slot resolves off). A Critical finding names the task(s) and the run stays open, as on a gate FAIL; a soft finding is this session's to fix now or to leave.
2. `/said:review-qa <id> fast-track F<NN>`.
3. `/said:review-ux <id> fast-track F<NN>` (an agent-form Checker declared).
4. `/said:accept <id> fast-track F<NN>` (on a Closed feature `/said:accept <id>`, then Step 2 of `/said:debrief` alone, **Make the spec true**, over the listed tasks: no debrief follows).
5. On every report PASS (accept: PASS or MANUAL-PENDING), `/said:add-task <id> fast-track F<NN> closed`; then print the run's path list and HEAD sha (`git status --short`, `git rev-parse HEAD`; plus `dirty` on an uncommitted tree); the run close makes no commit (impl commits per task, `R-COMMIT-01`).

The lane's declared gates always run; an extra check the operator names is additional. On a FAIL the close stops and the run stays open: the FAIL names the task(s), the fix is a new task added under the run (`/said:add-task`), `goal: continue` (`goal: stop` only as **Gate FAIL** says), then the close re-runs. A MANUAL-PENDING accept does not hold the run's close: the feature-mode accept lists its open items again and the merge waits for the marks. A NEEDS-OPERATOR-ANSWER review holds as an operator question with `OPERATOR-QUESTION-HELD`. On resume, skip a group whose line exists and a gate whose run report reads PASS (accept: or MANUAL-PENDING, naming every listed task), unless a task joined the run after that report.

**Task-level fan-out — arms build, main decides.** When the feature at Act has **≥2 independent `Status: Todo` tasks**, drive the Act row as a fan-out instead of serial whole-feature, two builders at a time (three only when the directive asks to try a third):
1. **Pick in main.** Two tasks are independent when their Acceptance and covered requirements name no surface in common (an API description or a data schema both change is one), neither needs what the other builds, and neither edits the feature's own log/spec (an older task that names files: none in common either). The rest is the **serial set** (a shared root).
   - A task names no files, so this is a choice, not a promise: the arm's look before an edit and main's comparison before the first close (`impl`, **Fan-out forms**) catch a file both reach.
   - A task carrying an unresolved `Blocked-on question <id>` marker is held, never fanned out.
2. **Spawn arms via the Workflow tool.** Just before each round starts, write a start record for each of its arms (`impl` Phase A, **Record the start**) and name its path in the arm's prompt. One `/said:impl <task> arm` **per task**, two at a time under a barrier; the next two start when the first two are closed — the Workflow tool exists only here in the main context, so this is the only place fan-out can happen. Each arm builds under forced autonomy and returns a close block (owed items included); it never writes the log and never decides.
3. **Close serially in main.** After the barrier compare what the arms changed, then `/said:impl <task> close` **per task, serially in main** — apply each returned block, run Phase C, write the append-only log. When no independent pair is left main works the **serial set** itself. Compose, never emulate — every stage invokes the real `/said:impl ... arm|close` by name.
4. **The fan-out spawn turn emits `goal: continue`; the closes land on the completion turn.** The turn does **not** finish its work at the Workflow call — the tool returns a task id and completion arrives as a notification that re-invokes main. On the spawn turn, emit `goal: continue — fan-out: <N> arms building <tasks>` (spawning the workflow **is** this turn's progress, so the Step-5 no-progress HALT does **not** apply — see Step 5); the per-task closes and their own `goal:` line land on the completion turn. Then re-enter Step 1. Decisions — gate verdicts, closes — stay in main.

**With <2 independent tasks, or inside a subagent** (depth-1, no Workflow tool), the Act row is serial: `/said:impl <feature-id>`, whole-feature, never a nested-spawn attempt.

**Change front door (Step-0 SHORT / TINY).** `said:triage <what>` (skip if the location is named) -> `said:add-task <owning-feat> [bug]`. `add-task` creates the `Todo`, so Step 1 then reconstructs **Act** and the table above drives it — **Scope and the Architect step skipped**. On a **Closed** feature `add-task` asks nothing and opens the run with the task.

**Fast-track runs and omission.** A Done task in an open run's listed set is deferred, not omitted: the run block records the deferral, and the run's close is the mandatory stage that discharges it. On a run opened on a Closed feature the feature read and the debrief are not owed, so nothing is omitted.

**Omission is never silent.** A mandatory stage skipped or deferred without an explicit, recorded operator confirmation -> **withhold `said closed: yes` and emit `goal: stop — unconfirmed omission: <stage>`**. Never present a mandatory stage as an optional offer ("if you want..."). This is a wait no autonomy grant drops.

## Step 4 — Gate before end of turn

Both hold (neither skippable under an autonomy macro — autonomy removes waits, not gates):

1. **Unfiled decisions.** Every decision made this turn is written to an artifact (task body / ADR / scope). Nothing load-bearing lives only in the conversation.
2. **Emit the Output contract block** (above), every time — the `goal:` line especially. "Genuine completion" is not a prose judgement; it is `said closed: yes`, true only with footer-plus-gates.

## Step 5 — Progress check, then re-enter

Snapshot before/after every invocation: `Status: Todo` count, artifact file list, gate verdicts, footer presence. If an invocation changes **none** of them -> **HALT** with `goal: stop — no progress: <what was attempted>`; do not re-enter. **Exception — a fan-out spawn turn:** spawning the arms via the Workflow tool is progress (the arms are building; their closes land on the async completion turn, not this one), so that turn emits `goal: continue`, never the no-progress HALT.

Otherwise return to Step 1 and continue. Stop only on: `goal: done` (footer + gates), or `goal: stop` (a gate it cannot clear / unconfirmed omission / operator question / no-progress). Emit the Output contract whether or not it was asked for — if an outer orchestrator invoked this once and moved on, that block is the only thing telling it the feature is not finished.

## Never

- Emulate a `said:*` skill because invoking felt heavy.
- Drive a feature that spans ≥2 lanes — that is `said:flow`; redirect.
- Write `said closed: yes` (or `goal: done`) before the `## Debrief close` footer exists AND gates pass.
- Skip a mandatory stage silently — an unconfirmed omission is `goal: stop`, not a quiet pass.
- Carry the phase, or any decision, only in conversation across a compaction.
- Read a stored phase/state file back as truth in place of re-deriving from artifacts.
- Re-run Scope and the Architect step for a change that fits an existing feature — that is the short path (`triage -> add-task`).
- Answer a new ask on a Closed feature with `goal: done` — classify it (Step 0), never dismiss it.
- Ask where a new ask on a Closed feature lands, or stretch a spec line to fit it: Step 0's test decides.
- Re-do work, fake the verdict, or re-emit "still waiting" when `/goal` re-fires after you already declared `goal: stop` on an operator question — announce once, then hold; only the operator's reply or `/goal clear` releases it (the HITL livelock).
