# impl — Phase A procedure (Classify + Inventory)

Read from the spine (`SKILL.md` Contract rule 1) at the moment it names; every rule here is standing for the whole phase.

## Phase A — Classify + Inventory

> **Stance: read the task. Classify it. Say how it is tested. Inventory current state against the Acceptance checklist with file:line evidence. Verification work, not coding. Report and go on to Phase B.**

Procedure:

0. **Record the start.** An `arm` uses the record main wrote before the arms started, and writes none. A task resumed after a hold keeps its first record: never write a second one. Before any edit write `<scratchpad>/task-start-<task-id>.txt` (`<scratchpad>`: this session's scratchpad dir, else `<SAID.working:>` resolved for the feature; a task put on hold with files already built has its record copied there): one `<tree> <sha>` line per work tree, `git -C <tree> rev-parse HEAD` of the lane repo (`.`) and of a linked docs repo, then each file `git -C <tree> ls-files --others --exclude-standard` lists, by lane-relative path, then each tracked file already changed (`git -C <tree> status --porcelain --untracked-files=no`) as `dirty <path>`. Phase C's code review diffs from these heads; Phase C step 7 commits none of the `dirty` files.
1. **Classify task size as S / M / L** per the defaults below:
   - **S** (≤~50 LOC, bug fix or polish, single screen, ≤2 rule-anchors cited in the task): skip the inventory table (step 4 still runs); declare classification + how it is tested; produce a one-paragraph plan that names the surfaces and the files found; go on to Phase B.
   - **M** (~50–300 LOC, single screen-shape, 3–6 rule-anchors): full inventory.
   - **L** (~300+ LOC, multi-screen or multiple rule clusters): full inventory; split a piece that should be its own task through `/said:add-task`, and say so.

2. **Say how the work is tested**, in one sentence. New behaviour gets a test in the same task, written before or after the code; where the profile binds no test command, its evidence is the checked Acceptance item with `file:line`. Work the profile's `carve-out` slot admits needs no new test, `per profile.carve-out`: say which it is, and never widen the slot. How tests are placed and what may be mocked comes from the lane's `## Earned rules` (Step 0 #9), never from a remembered convention.

3. **If S — output classification + how it is tested + plan paragraph, then Phase B. Step 4 runs before the plan; skip steps 5–7.** The acceptance lines of the requirements the task covers are part of the plan and of Phase B, as the task's own are.

4. **Find the files, then read them.** Find in the code what carries each surface the Acceptance and the covered requirements name, what else shows or reads the same value, and the tests of both; read those, and every source the task cites (its `### Decisions`, a rule anchor, an earned rule's ADR). An older task: also the paths its `**Files:**` line or its Reading list names, as a start, never as the whole set. Cite each in the inventory output with a one-line anchor (e.g., "Read the routed rule spec — the rules the Acceptance cites"; "Read `<screen file>:1-120` — current shape baseline").

5. **Run the lane's wire-capture rule, if it declares one.** A lane whose tasks cite endpoints states its capture procedure as an `R-*` line in its `## Earned rules` (Step 0 #9) — the command, the auth, where the captured payload lands (`docs/working/<feature-id>/<task-id>-wire-<endpoint-slug>.json` is the conventional path). Run that rule for every endpoint cited in the task's Acceptance and note drift between captured bytes and the client schema in the inventory. **Drift = blocker; surface in inventory.** No such rule -> no probe; the wire bullet is judged at Phase C by the lane's declared Checker.

6. **Inventory table.** One row per `[ ]` Acceptance bullet and per acceptance line of each requirement the task covers (an older spec: the criteria its Covers points to), **plus one row per file step 4 found that has to change** (an older task: also the files it names). A file that has to exist and does not reads `CREATE` in the `Work` column. Phase A cannot complete with a surface or a named component unaccounted-for — silently skipping one is the slip vector this rule closes. Columns: Bullet / Currently satisfied? (yes / no / partial) / file:line evidence / Work to satisfy.

   Example shape:

   | Acceptance bullet | Satisfied? | Evidence | Work |
   |---|---|---|---|
   | `<ux-spec>` #NN, #MM satisfied (from loaded registry) | no | `<screen file>:42` mounts an inline control; needs the rule's component per #MM | Replace inline state with the lane's list-state hook; mount the lane's toolbar component |
   | GET `/<entity>/terms` — response schema matches captured bytes | no | Captured `{data, pageCount, totalCount}`; client schema expects `{items, total, page, limit}` | Rewrite the list-response schema to the wire shape |
   | Surface-parity: matches the reference | no | Not checked | Phase C parity check `per profile.parity` |
   | `features/<entity>/components/<entity>-users-table` (found: the users screen mounts none) | no | Not on disk | CREATE |

7. **Report and go on.** One line: "Phase A complete: <N> bullets unsatisfied, <M> with wire drift." Then Phase B, with no wait.

8. **Escalation path — Acceptance out of reach.** If the inventory shows that the Acceptance cannot be met inside the task's `### Decisions` (an older task: its Approach) - the wire shape differs from the client schema in ways the task didn't anticipate; a bullet has no work that satisfies it without crossing a boundary; a cited rule conflicts with another cited rule - do NOT build against it. A decision with no operator and no record behind it (a session wrote it): amend it in place and go on. Only a changed Acceptance, a changed requirement or a changed decision of the operator satisfies it: an **operator question**, with a one-line diagnosis and the recommended path (`/said:add-task <feature-id>`, or a new scope); it holds this task and no other (`phase-b.md`, **Operator questions**).

9. **Blocked-on question at start.** If the task carries a `**Blocked-on question:** <id>` marker with no lift record in `## Lifted holds`, do NOT proceed to Phase B, the `ahead` form below aside: it is a task-blocking operator question (`phase-b.md`, **Operator questions**). Pass over it and every task that depends on it, and go on with the next one; name them in the report. A marker lifted by a `## Lifted holds` record proceeds normally, a task built ahead by **After the lift** below. The hold is lifted by one line in the log's `## Lifted holds` section, `- <id> lifted-by: session <session id> -- "<the principal's words>" -- <date> [supersedes: <prior>]`, his words from outside the agent.
   - **The `ahead` form** (`/said:impl <task-id> ahead`) builds a held task and leaves it held. Only the word in the invocation starts it, never a grant and never whole-feature mode. It runs only where the lane's commit rule names it, on a branch that is not the default one, and with the question's options in `### Why`, one line each, `- <id>-A: <option>`, one marked `(recommended)`; else pass over the task and say why. A task that depends on a held one first gets the same `**Blocked-on question:** <id>` field and takes the option from that task.
   - **Build that option:** Phase A, Phase B, Phase C steps 1 to 4. The form never does what is the operator's; leave it out and name it in the report:
     - an outward or irreversible step: a push, a merge, a release, a deploy, a run on shared data, a send, a deletion, a spend;
     - a mark in his name: a sign-off, a tick on a manual item, an `[N/A]`, a recorded decision, a lift line;
     - a guarded text: a requirement, an Acceptance line, a decision of his, an ADR, a `CLAUDE.md`, a rule registry, a template. Draft the edit in the working dir; an Acceptance line only that edit could satisfy is reported as open, never a return to Phase B;
     - a product or scope choice other than the one held: it is a question of its own;
     - the close: `Status:` stays `Todo`, no Acceptance box is ticked, the parity one included, `### Fix` stays empty.
   - **Two commits,** by `phase-c.md` step 7. First the build alone, no tasks log and no spec in it, its message carrying the task id and `built ahead, held on <id>`. Then the line `Built ahead (YYYY-MM-DD) on <id>: <option id>` in `### Why`, committed without those words.
   - **Until the answer** the branch is not merged and the task is not canceled or put in the backlog with its build in place. `python3 ${CLAUDE_SKILL_DIR}/../review-qa/built_ahead.py list --root <lane-root>` names every such task on the branch, of any feature.
   - **After the lift,** in every mode, a task with a `Built ahead` line that does not say `undone` starts with the `hold-gate.py check` of `phase-c.md` step 6, before Phase A. The lift quotes his answer from its start, which begins with an option's id (`"Q-1-A, the advisory lock"`). PASS: that is the option built; Phase C from step 4, then the close. A HOLD that says another option was chosen: take the build back, below. Any other HOLD: stop, report its line to who gave the answer, change nothing.
   - **Take a build back:** `built_ahead.py undo --root <lane-root> --question <id>`, with no uncommitted change in the files built. Run its `revert:` lines as printed, in order. A `stop:` line or a conflict (`git revert --abort`) stops here and is reported with the files; never restore a file by hand, never reset. Then end each `Built ahead` line on that question with `, undone (YYYY-MM-DD)` and commit the log. Run the tests and `/said:accept <task-id>` of each task a `recheck:` line names, a red one getting a fix task (`/said:add-task`). Then build the chosen option from Phase A.
