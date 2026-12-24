# impl — Fan-out forms — `arm` and `close`

Read from the spine (`SKILL.md` Contract rule 1) at the moment it names; every rule here is standing for the whole phase.

## Fan-out forms — `arm` and `close`

Two SKILL-level forms let `said:said` fan out a feature's **write-disjoint** tasks (arms build, main decides). `said:said` spawns them via the Workflow tool, one arm per disjoint task — **never from inside this skill** (a subagent has no Workflow tool). Decisions, gate verdicts, closes and the append-only log stay in main.

### `/said:impl <task-id> arm` — build under **forced autonomy**, decide nothing
Runs Step 0 + Phase A + Phase B under **forced autonomy** — no operator pause (a subagent has no operator, so no STOP is honoured), no task-log write, no commit; a Step 0 #9 HALT (no `## Earned rules`) is returned immediately as the close block, building nothing:
1. **Declaration before write.** The arm's first output, **before any edit**, is the file set it intends to touch, compared to the partition it received from main. A file outside the partition is returned as an **owed item before any edit** — the arm **never widens** its partition.
2. **Decide nothing — return owed items.** Every point the interactive form would STOP (an unsatisfiable Approach at Phase A step 8; a mid-flight scope classification; an S/M/L escalation to `add-task`; a SOFT-FLAG / soft-finding deferral) is **returned as an owed item, never resolved**. Per-rule `<typecheck>` evidence is one line per rule in the block (not a chat confirmation).
3. **No Phase C.** The arm never runs Phase C (the quality gate `per profile.gate`, the parity check `per profile.parity`, `/said:review-ux`, code-review, the close). Those run in main at `close`.
4. **Channel = the return value.** The arm's only output is its schema-validated **close block** (below); it writes **no working-dir artifact** — `said:said` reconstructs the phase from the feature's canonical artifacts (the task log written at `close`), not from an arm file.

**The arm's re-anchor unit.** With no operator there is no confirmation unit, so the arm re-anchors **per Acceptance item** it works: before each `- [ ]` bullet it re-reads the `## Earned rules` section from disk (the rule lines + the counter) and the lane's profile, echoes `N rules` and `profile: <name>`, and writes the briefing line into its `evidence`. Same rules, same source, one unit = one Acceptance item.

The **close block** the arm returns: `status` (proposed `Done (YYYY-MM-DD)` — main decides + stamps the date), `fix` (one line with the test result), `deviations` / `gotchas` (optional), `acceptance` (per-bullet `[x]` / `[N/A — reason]`), `owed` (operator questions and other owed items, returned, not resolved), `files` (declared + actual changed files — scopes the close diff and the partition check), `evidence` (per-rule `<typecheck>` results, test counts). No new `###` headers.

### `/said:impl <task-id> close` — apply in **main**, run Phase C
Runs in **main**. Applies the arm's returned close block (main decides `Status:` and stamps the date), then runs **Phase C** exactly as the interactive form does (the `close` form reads the tasks log for an open fast-track run listing the task first, and for such a task applies **Fast-track run** in `phase-c.md`: the deferral line is written into `### Fix` beside the block's `fix`) — quality gates, `/said:review-ux` for every Checker the lane declares, generic code-review with the diff **scoped to the arm's declared `files`** (`git diff -- <files>`; run `per profile.code-review`, skipped with the logged reason when that resolves to off), the close-of-task 5-step, the exhaustive close-mutation flip, then step 7's commit of the arm's declared `files` and the files main wrote at the close, where the lane's commit rule orders one. It checks the arm's **actual diff against its declaration**: a file outside the declaration is an **owed item** (the task does not close clean). A staged FAIL is impl's own "RETURN TO PHASE B", repaired **inline in main once**, then owed — never a second pipeline pass, never a silent revert. Closes are **serial** across tasks — only main writes the append-only log.
