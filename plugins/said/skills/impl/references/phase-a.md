# impl — Phase A procedure (Classify + Inventory)

Read from the spine (`SKILL.md` Contract rule 1) at the moment it names; every rule here is standing for the whole phase.

## Common compositions (upstream -> this skill)

Two canonical operator flows feed tasks into `/said:impl`:

**A — Planned feature** (Scope -> the Architect step -> the impl step):

```
/said:scope-refine docs/working/<feature>/handoff.md
/said:architect docs/working/<feature>/scope.md
/said:impl <task-id>
```

(Use `/said:scope-grill` instead of `/said:scope-refine` for thin-idea ideation without a handoff doc.)

**B — Ad-hoc bug fix** (Triage -> Append -> Drive):

```
/said:triage <bug>
/said:add-task <feature-id> bug
/said:impl <task-id>
```

(Skip `/said:triage` when root cause is already known.)

## Phase A — Classify + Inventory

> **Stance: read the task. Classify it. Say how it is tested. Inventory current state against the Acceptance checklist with file:line evidence. Verification work, not coding. Report and go on to Phase B.**

Procedure:

0. **Record the start.** A task resumed after a hold keeps its first record: never write a second one. Before any edit write `<scratchpad>/task-start-<task-id>.txt` (`<scratchpad>`: this session's scratchpad dir, else `<SAID.working:>` resolved for the feature; a task put on hold with files already built has its record copied there): one `<tree> <sha>` line per work tree, `git -C <tree> rev-parse HEAD` of the lane repo (`.`) and of a linked docs repo, then each file `git -C <tree> ls-files --others --exclude-standard` lists, by lane-relative path, then each tracked file already changed (`git -C <tree> status --porcelain --untracked-files=no`) as `dirty <path>`. Phase C's code review diffs from these heads; Phase C step 7 commits none of the `dirty` files.
1. **Classify task size as S / M / L** per the defaults below:
   - **S** (≤~50 LOC, bug fix or polish, single screen, ≤2 rule-anchors cited in Approach): skip the inventory table; declare classification + how it is tested; produce a one-paragraph plan; go on to Phase B.
   - **M** (~50–300 LOC, single screen-shape, 3–6 rule-anchors): full inventory.
   - **L** (~300+ LOC, multi-screen or multiple rule clusters): full inventory; split a piece that should be its own task through `/said:add-task`, and say so.

2. **Say how the work is tested**, in one sentence. New behaviour gets a test in the same task, written before or after the code; where the profile binds no test command, its evidence is the checked Acceptance item with `file:line`. Work the profile's `carve-out` slot admits needs no new test, `per profile.carve-out`: say which it is, and never widen the slot. How tests are placed and what may be mocked comes from the lane's `## Earned rules` (Step 0 #9), never from a remembered convention.

3. **If S — output classification + how it is tested + plan paragraph, then Phase B. Skip steps 4–7.**

4. **Read in parallel** — every `read:` path of the task's `**Files:**` line (an older task: its Reading list), AND every file it edits. UX specs ground the rule anchors; current-impl files ground the "Evidence" column in step 6. Cite each in the inventory output with one-line anchor (e.g., "Read the routed rule spec — its rules in scope per task Approach"; "Read `<screen file>:1-120` — current shape baseline").

5. **Run the lane's wire-capture rule, if it declares one.** A lane whose tasks cite endpoints states its capture procedure as an `R-*` line in its `## Earned rules` (Step 0 #9) — the command, the auth, where the captured payload lands (`docs/working/<feature-id>/<task-id>-wire-<endpoint-slug>.json` is the conventional path). Run that rule for every endpoint cited in the task's Acceptance; note drift between captured bytes and the client schema in the task body's Approach. **Drift = blocker; surface in inventory.** No such rule -> no probe; the wire bullet is judged at Phase C by the lane's declared Checker.

6. **Inventory table.** One row per `[ ]` Acceptance bullet, **plus one row per path of the task's `**Files:**` line** (an older task: the files its Approach and Reading list name). If an `edit:` or `new:` file doesn't exist on disk, the row's `Work` column reads `CREATE`. Phase A cannot complete with a named file unaccounted-for — silently skipping a mandated component is the slip vector this rule closes. Columns: Bullet / Currently satisfied? (yes / no / partial) / file:line evidence / Work to satisfy.

   Example shape:

   | Acceptance bullet | Satisfied? | Evidence | Work |
   |---|---|---|---|
   | `<ux-spec>` #NN, #MM satisfied (from loaded registry) | no | `<screen file>:42` mounts an inline control; needs the rule's component per #MM | Replace inline state with the lane's list-state hook; mount the lane's toolbar component |
   | GET `/<entity>/terms` — response schema matches captured bytes | no | Captured `{data, pageCount, totalCount}`; client schema expects `{items, total, page, limit}` | Rewrite the list-response schema to the wire shape |
   | Surface-parity: matches the reference | no | Not checked | Phase C parity check `per profile.parity` |
   | new: `features/<entity>/components/<entity>-users-table` | no | Not on disk | CREATE |

7. **Report and go on.** One line: "Phase A complete: <N> bullets unsatisfied, <M> with wire drift." Then Phase B, with no wait.

8. **Escalation path — Approach unsatisfiable.** If the inventory reveals the task's Approach is structurally unable to satisfy Acceptance (wire shape differs from client schema in ways the task didn't anticipate; an Acceptance bullet has no work that can satisfy it without violating a Boundary; a cited rule conflicts with another cited rule), do NOT build against it. Another way to the same Acceptance: amend the Approach, note it in `### Deviations` and go on. Only a changed Acceptance or requirement satisfies it: an **operator question**, with a one-line diagnosis and the recommended path (`/said:add-task <feature-id>`, or a new scope); it holds this task and no other (`phase-b.md`, **Operator questions**).

9. **Blocked-on question at start.** If the task carries a `**Blocked-on question:** <id>` marker with no lift record in `## Lifted holds`, do NOT proceed to Phase B: it is a task-blocking operator question (`phase-b.md`, **Operator questions**). Pass over it and every task that depends on it, and go on with the next one; name them in the report. A marker lifted by a `## Lifted holds` record proceeds normally. The hold is lifted by one line in the log's `## Lifted holds` section, `- <id> lifted-by: session <session id> -- "<the principal's words>" -- <date> [supersedes: <prior>]`: one line from outside the agent in that session (example: `- Q-1 lifted-by: session 0f3c2a9e -- "use the Postgres advisory lock" -- 2026-09-23`).
