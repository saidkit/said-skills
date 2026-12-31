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

9. **Blocked-on question at start.** If the task carries a `**Blocked-on question:** <id>` marker with no lift record in `## Lifted holds`, do NOT proceed to Phase B: it is a task-blocking operator question (`phase-b.md`, **Operator questions**). Pass over it and every task that depends on it, and go on with the next one; name them in the report. A marker lifted by a `## Lifted holds` record proceeds normally. The hold is lifted by one line in the log's `## Lifted holds` section, `- <id> lifted-by: session <session id> -- "<the principal's words>" -- <date> [supersedes: <prior>]`, his words from outside the agent.
   - **An answer lifts only a question it names:** by its id or an option's id, by its number in the list shown (`1 ok, 2 B`), by a quote from it, or with a word for all of them (`both`, `all`); one message may name several, each with a lift line of its own that quotes what the message says of that one. An answer that names none (`ok`) lifts only when the text shown just before it names one open question. So ask with the `<id>` in the text, several in one numbered list, an id in the first line of each item, and name no other id beside a question. In a dialog (`AskUserQuestion`), begin each question with `<id>:`: his pick answers that question alone, and the lift line quotes the label. A pick is never words he typed for a record, and gives nothing that his typed words would not.
   - **A HOLD that says `ask again`:** ask with the `answer as:` form it prints, and why the answer did not count. When it says the same answer was refused before, tell him that this form never lifts and which one does.
   - **A record of his words from before the question** lifts a hold already written: the same line with `[record: <path>:<line>]` after the date, the path from the lane root. The quote is words he typed himself in that session, and the record's line, not one of this log, quotes them; they decide this very question. No such words, or two records that disagree: ask. Never on what is his whatever a record says (`/said:precedent`, **Before an operator question**).
