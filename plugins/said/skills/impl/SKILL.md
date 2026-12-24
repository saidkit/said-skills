---
name: impl
description: >
  SAID/Act driver — drives one architected task from `Status: Todo`
  to `Status: Done` through Phase A (Classify + Inventory), Phase B (Build
  rule-by-rule), Phase C (Verify + close-of-task 5-step). Triggered ONLY
  by the explicit command "/said:impl <task-id|feature-id> [<task-id> ...]"; a bare
  feature-id runs whole-feature mode. Two SKILL-level fan-out forms
  "/said:impl <task-id> arm" and "/said:impl <task-id> close" let `said:said` build
  independent tasks concurrently (arms build, main decides). NOT for backlog
  additions — that's `/said:add-task`. NOT for spec authoring — that's `/said:architect`.
---

# Feature Impl — Act: Per-Task Driver

## Contract

Standing for the whole run — the head of this file is what a compaction re-attaches.

1. **Procedure lives beside this file.** At each phase start read that phase's file — `${CLAUDE_SKILL_DIR}/references/phase-a.md`, `${CLAUDE_SKILL_DIR}/references/phase-b.md`, `${CLAUDE_SKILL_DIR}/references/phase-c.md`; the `arm` / `close` forms read `${CLAUDE_SKILL_DIR}/references/fan-out.md` before Phase A. Never run a phase from memory of it; if this spine is missing from context, `Read ${CLAUDE_SKILL_DIR}/SKILL.md` first.
2. **The lane's family lives beside this file too.** `SAID.profile: <name>` on the lane's `## Lane` block names `${CLAUDE_SKILL_DIR}/references/profile-<name>.md`: LOAD it WHOLE at Step 0 and at every phase start, echo `profile: <name>, <N> slots`. Its five slots — `profile.gate`, `profile.carve-out`, `profile.tag`, `profile.parity`, `profile.code-review` — state every by-family decision; this file states none. Key or file absent -> HALT naming `ls ${CLAUDE_SKILL_DIR}/references/profile-*.md`, never a default.
3. **Re-anchor (standing, every unit) — the lane's rules live in the lane.** Before every Phase B unit and at Phase C entry re-read the `## Earned rules` section **from disk** from the lane's `CLAUDE.md` and the lane's profile (rule 2) — the section, not the whole file — echo `N rules` and `profile: <name>` and write one briefing line per applicable rule: `<R-id or line text>: <rule> — applied how: <plan>`. Missing heading -> HALT with the add-section text (Step 0 #9).

## What this skill is

This skill drives an architected task from `Status: Todo` to `Status: Done` through three phases: Phase A classifies + inventories the work against the task's Acceptance checklist; Phase B implements rule-by-rule, each new behaviour with its test; Phase C verifies via the parity check + the quality gate + `/said:review-ux` + the close-of-task 5-step review, each `per profile.<slot>`. The Architect step is the input boundary (this skill reads what `/said:architect` produced); the output boundary is Phase C step 7: it commits, or hands off, as the lane's `R-COMMIT-01` rule says; push and merge stay the operator's, never auto-driven.

The skill itself is the orchestrator — there is NO separate agent. You — the main agent — drive three sequential phases within ONE invocation. Each phase declares its stance up front so verification work and implementation don't blur. **No pause between phases, rules or tasks: report a line and go on.** Only an operator question waits, and it holds this task alone (`references/phase-b.md`, **Operator questions**).

**Single-pass goal.** Multiple "Pass 1 / Pass 2 / Pass 3" entries in a closed task's `### Fix` block = failure mode. The whole point of conformance-fold Acceptance (the Architect step's settlement) + 3-phase driver is to make every task close single-pass. If you find yourself thinking "I'll defer X to a Pass 2" mid-Phase B — STOP. Either widen Phase B to satisfy X now, or split X into a new task via `/said:add-task`; X is an operator question only when it changes what the product does in a way no requirement states.

## When this fires

The user invokes:

- `/said:impl <task-id>` — single-task run; feature-id auto-derived (see Step 0).
- `/said:impl <task-id-1> <task-id-2> ...` — explicit batch; all task-ids must share one feature.
- `/said:impl <feature-id>` — whole-feature mode: drives every `Status: Todo` task in file order, one after another; a task held by an operator question, and one that depends on it, is passed over, built ahead or not. Idempotent — re-running picks up at the next `Status: Todo` after closures.
- `/said:impl <task-id> ahead` — builds one held task on its recommended option and leaves it held: no close (`references/phase-a.md` step 9).
- `/said:impl <task-id> arm` — **fan-out arm** (SKILL-level, issued only by `said:said`): Step 0 + Phase A + Phase B under forced autonomy — no operator, no log write, no commit — returning a close block (owed items included). See **Fan-out forms**.
- `/said:impl <task-id> close` — **fan-out close** (main): apply an arm's returned close block, then run Phase C. See **Fan-out forms**.

If a task ID doesn't resolve, batch task-ids don't share a feature, or a task is already `Status: Done` — BLOCK + redirect (`/said:add-task <feature-id>` for follow-ups, never amend closed tasks; `/said:architect` for new features).

If the operator's request is to plan or architect a NEW feature — this is the WRONG skill. Redirect to `/said:architect`. If to add a new task — redirect to `/said:add-task`.

## Step 0 — Preflight

Resolve inputs and ground in calibration sources before Phase A starts:

1. **Resolve mode + feature-id + tasks file** via SAID-canonical disambiguation:
   - **Normalize** each arg to UPPERCASE before matching (canonical grammar mandates uppercase in docs / tasks files; lets the operator type any case at the command line).
   - **Id shape** — from `SAID.id-shape:` on the `## Lane` block; no key -> HALT (operator declares it), never assume the grammar. The regexes below match that declared shape.
   - Single arg matching `^[A-Z]+-\d+(-[A-Za-z0-9]+)*$` (e.g., `<FEAT>-NN`, or a suffixed per-lane feature-id such as `PROJ-01-BE` / `PROJ-02-BE-widgets`) AND a tasks file resolves (bare `<arg>.tasks.md` OR slug-suffixed `<arg>-*.tasks.md` via the resolver below) -> **whole-feature mode**; build batch = every `Status: Todo` heading in file order. (The "AND a tasks file resolves" guard is load-bearing: a per-task id like `PROJ-01-FE-07` matches the shape but has no `PROJ-01-FE-07.tasks.md`, so it correctly falls through to the task regexes below.)
   - Args matching the canonical new-task regex `^([A-Z]+)(\d+)-.+$` -> feature-id = `${1}-${2}` (dash collapsed inside the feature segment is re-inserted to produce the feature-id); **single-task or explicit batch mode**.
   - Legacy fallback (projects pre-migration): args matching `^([A-Z]+-\d+)-.+$` -> feature-id is the leading captured segment. Post-migration projects won't trigger this path — their task IDs already match the canonical regex above.
   - **Trailing `ahead` word**, after one task-id: the form of `references/phase-a.md` step 9; on a task with no unlifted `Blocked-on question` marker, its own or one it depends on, it is ignored and reported.
   - **Trailing `arm` / `close` word** (fan-out forms, issued only by `said:said`): a single task-id followed by `arm` or `close` selects the fan-out form (see **Fan-out forms**) — `arm` builds under forced autonomy and returns a close block; `close` applies a returned block in main. A bare task-id (no trailing word) is the interactive single-task run above.
   - Resolve tasks file path from `SAID.task-log:` on the `## Lane` block; no key -> HALT (operator declares it), never glob-guess. If the declared file is absent, scan its dir for a slug-suffixed `<feature-id>*.tasks.md` match (slug-suffixed convention, e.g., `TEST-01-tests.tasks.md` for feature `TEST-01`); if exactly one match, use it; if multiple matches, ASK the operator which to use. Symmetric with the companion-spec fallback in step 2.
   - Verify every task arg has a `## <task-id>:` heading in the resolved tasks file. All args in a batch must share one feature.
   - BLOCK + redirect on failure: missing tasks file (no glob match) -> `/said:architect`; missing task heading -> `/said:add-task`.
2. **Resolve companion spec path** from `SAID.feature-spec:` on the `## Lane` block; no key -> HALT; sub-phased features use slug-suffixed names (e.g., `<feature-id>-phaseB.md`). If `<feature-id>.md` missing, scan `docs/features/<feature-id>*.md`; ask operator to confirm.
3. **Read task body in full.** Locate `## <task-id>:` in the tasks file and read the whole entry. Verify `Status:` is `Todo (YYYY-MM-DD)`; BLOCK on Done per "When this fires" redirect.
4. **Read the requirements this task covers** in the companion spec: the lines its `**Covers:**` names, with their acceptance lines (an older spec: the section on this task's piece). Not the whole spec.
5. **Read `docs/features/template-tasks.md`** in full. Phase C's close-of-task 5-step review enforces it.
6. **Resolve surface + reviewers + profile.** Read `SAID.surface:` (the medium; required — an omitted key HALTs, never a last-resort default) and `SAID.reviewers:` (the Checkers, a list read WHOLE) from the `## Lane` block. Read `SAID.code-review:` (scalar; `on` | `off`; optional — absent -> the loaded profile's `code-review` slot decides). Read `SAID.profile:` and LOAD that profile WHOLE per Contract rule 2; echo `profile: <name>, <N> slots`.
7. **Skim project calibration.** Scan `docs/features/*.tasks.md` for the most recent closed task with a multi-pass `### Fix` block (failure mode this driver prevents) and the most recent single-pass close (target shape every task lands on). If the project has no closed tasks yet, skip — the rules below stand on their own.
8. **Resolve the quality gate — `per profile.gate`.** Bind `<typecheck>`, `<tests>`, `<lint>` and `<quality-gates-umbrella>` exactly as the loaded profile's `gate` slot says, from the lane's declared keys. Skill never hardcodes a language-specific command and never invents a binding the slot does not describe; echo each binding (or `unbound`) once. Cache them for Phase B / Phase C reference.

9. **Resolve the lane's implementation rules — `## Earned rules`.** Run the bundled counter from the sibling skill: `python3 ${CLAUDE_SKILL_DIR}/../review-qa/earned-rules.py count <lane-root>/CLAUDE.md`, where `<lane-root>` is the directory holding the `CLAUDE.md` whose `## Lane` block Step 0 #1 read — the root every `SAID.<axis>:` path is relative to. The section is the lines from the anchored heading `^## Earned rules` (leading-words match; canonical form `## Earned rules (full context in linked ADR)`) to the next `^## ` heading or EOF; the rule count `N` is its `^- ` lines (indented sub-bullets do not count); a rule id is the first whole token matching `R-[A-Z]+-[A-Z0-9-]+` on a line — a line without one is applied but uncitable. Echo `N rules` and the ids. Never count or recall the rules yourself — the loaded section is the only source.
   - **No heading (the counter exits 3) -> HALT, vocally:** *add a `## Earned rules` section to the lane's `CLAUDE.md` (one rule per `- ` line, an `R-*` id, a link to its ADR), then re-run.* Never proceed without it, never invent a rule. In the `arm` form the HALT is returned immediately as the close block — the arm builds nothing.
   - **Heading present, `N = 0` -> proceed silently** (nothing earned yet is a valid state).
10. **Resolve the lane's `## Significant ADRs (skill-referenced)` table** — a shortname -> this-lane's-ADR-file lookup, one row per shortname (the names a lane's rule lines or a task cite). Absent table -> the shortnames stay unbound; never a HALT.

Don't load source UX specs upfront: Phase A reads what the task's Acceptance and Decisions cite, and finds the files itself.

## Phase A — Classify + Inventory

> **Stance: read the task. Classify it. Say how it is tested. Inventory current state against the Acceptance checklist with file:line evidence. Verification work, not coding. Report and go on to Phase B.**

Procedure: `Read ${CLAUDE_SKILL_DIR}/references/phase-a.md` (Contract rule 1) and follow it.

## Phase B — Build

> **Stance: turn `[ ]` into `[x]` rule-by-rule. New behaviour gets its test in the same unit; work `per profile.carve-out` needs none. The `## Earned rules` briefing comes before every unit (Contract rule 3). One rule, one line of evidence in chat. NO "I'll defer X to a Pass 2" thinking. `<typecheck>` after every changed file.**

Procedure: `Read ${CLAUDE_SKILL_DIR}/references/phase-b.md` (Contract rule 1) and follow it — it carries Step 0.SC (the surface-contract load) and the **Anti-patterns**, which are standing for every phase, not only B (a mid-flight scope addition is classified, never silently folded, in any phase).

## Phase C — Verify and close

> **Stance: read the task body cold. Run the parity check `per profile.parity`. Invoke `/said:review-ux` for a lane with an agent-form Checker. Run the code-review `per profile.code-review`. After the last review run the quality gate `per profile.gate`, once. Run the close-of-task 5-step, then flip Status. Commit, or hand off, as the lane's `R-COMMIT-01` rule says.** A task listed in an open fast-track run defers review-ux and the code review to the run's close (`references/phase-c.md`, **Fast-track run**).

Procedure: `Read ${CLAUDE_SKILL_DIR}/references/phase-c.md` (Contract rule 1) and follow it.

## Fan-out forms — `arm` and `close`

Two SKILL-level forms let `said:said` build independent tasks of a feature side by side (arms build, main decides). Procedure: `Read ${CLAUDE_SKILL_DIR}/references/fan-out.md` when Step 0 #1 selects either form.

## Step Final — Exit

Report:

- Task ID closed; `Status: Done (YYYY-MM-DD)`.
- Phase A inventory: <N> bullets satisfied at start / <M> at close.
- Phase B rules implemented: <list>.
- Phase C: parity `per profile.parity` <PASS / N/A>; quality gate `per profile.gate` <PASS / unbound>; `/said:review-ux` <PASS / N/A>; code-review `per profile.code-review` <PASS / SKIPPED — reason>; soft findings <fixed n, left n>.
- `### Fix`, and `### Notes` if any (one line each).
- Commit: <sha per repo / not committed — why>.
- ADR / UX-spec edits made? (yes — paths / no).
- Next task in batch (or batch complete); tasks held by a question, each with its id.

Hard exit. Implementation is done; the commit is step 7's, as the lane's `R-COMMIT-01` rule says. Do NOT push, merge, amend or rebase. Do NOT mark batch complete until all tasks closed.
