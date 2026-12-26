---
name: scope-refine
description: >
  SAID/Scope Case 1 - refines a substantive technical handoff (handoff doc OR
  current branch state) into a `scope.md` for Act's Architect step. Resolves
  input from operator argument, runs the attack on the handoff and the rule
  check and takes the judge's draft (`/said:scope-rules`, which starts
  `said:scope-attacker`), has `said:scope-refiner` add the code audit, the
  probe and the precedent findings beside that draft, joins the two by script,
  and relays section D to the operator: settled by `/said:scope-settle` under
  an autonomy grant, else as written with that skill offered.
  Triggered ONLY by the explicit command "/said:scope-refine
  [<handoff-path>] [probe-procedure=<path>] [scope-hint=<dirs>]
  [grant=<words>] [budget=<usd>]".
  NOT for thin-input ideation - that's `/said:scope-grill` Case 2.
---

# Feature Scope Refine - Scope Case 1: Handoff or Branch-State Refinement

## Contract

1. **Scope only.** This skill writes the scope draft (and, through `/said:scope-settle`, its settle record): no spec, task list or code (Step 6).
2. **The steps run in order, each in its own fresh context.** The attack (Step 2) sees no rule document; the rule check (Step 2) sees the attack and the rules; the agent (Step 3) sees the attack and the judge's draft and no rule document. Never do a step's reading or writing in this context, never reorder them.
3. **The judge's draft is not touched.** `said:scope-refiner` adds beside it; the join script (Step 4) proves every line of the draft stands in `scope.md`; after the join only `refine_steps.py settle` (Steps 4a, 4b) changes the file. Never write, edit or repair a file an agent or a script writes.
4. **Wait for every agent.** No agent runs in the background; its reply or its file comes before the next command.
5. **Section D reaches the operator settled under a grant, else as written.** Under an autonomy grant, invoke `/said:scope-settle` on section D without a confirmation and report the run. Without a grant, offer `/said:scope-settle` in one line and do not invoke it. Only `refine_steps.py settle` moves settled items, and confirm items accepted under the grant, to section C; never resolve, default or empty an item yourself (Steps 4a, 4b, 5).

This skill drives the Scope Case 1 path - turning a substantive handoff into a refined `scope.md`. Case 2 (thin idea, no handoff) uses `/said:scope-grill` instead; THIS skill is for branch continuation, refactoring, or any work where a real handoff doc OR current git state already carries the substance.

The skill is a driver: it resolves inputs, makes the work folder, invokes `/said:scope-rules` (the manifest, the attack and the rule check), starts `said:scope-refiner` on the result, joins the two files and carries section D visibly back to the operator. Every rule the draft cites was read by the judge of `/said:scope-rules`; this context reads no rule document, the cited line opened to check a settled item excepted (Steps 4a, 4b).

**Surface note.** Works for every `SAID.surface:` medium. A live probe runs only from the probe procedure the lane passes for its surface (`probe-procedure=<path>`).

## When this fires

The user invokes one of:

- `/said:scope-refine <handoff-path>` — refine the named handoff doc.
- `/said:scope-refine` — no path given; skill synthesizes a minimal handoff from current branch state.
- `/said:scope-refine <handoff-path> probe-procedure=<path>` — run the lane's probe procedure for its surface.
- `/said:scope-refine <handoff-path> scope-hint=<dir>,<dir>` — audit these dirs in place of the dirs the handoff names.
- `/said:scope-refine <handoff-path> grant=<words> [budget=<usd>]` — a caller's autonomy grant and budget for the settle round (Step 4b).

Args parse as: any token containing `=` is a flag (`probe-procedure=...`, `scope-hint=...`, `grant='<words>'` quoted when it holds spaces, `budget=...`); the remaining token (at most one) is the handoff path. Any other flag (an old `probe-mode=` included) -> STOP naming it and the four flags this skill takes.

If the operator's input is a thin idea ("Let's ideate a notification preferences UI") rather than a handoff path or a real branch state, this is the WRONG skill. Redirect: "That's Case 2 — use `/said:scope-grill` for interactive ideation. This skill (`/said:scope-refine`) is Case 1, requires either a handoff doc path or substantive current-branch state."

## Step 1: Resolve inputs

Resolve five inputs — by reading sources, not by asking — except where explicitly noted. The `grant=` and `budget=` flags are taken as passed (Step 4b).

1. **handoff-path** — depends on the operator's argument:
   - **Path given** — verify it exists via `ls <path>`. If missing, BLOCK with `handoff path not found: <path>` and ask the operator for the correct path.
   - **No path given (branch-state synth)** — synthesize a minimal handoff from git state:
     - Branch name: `git branch --show-current`.
     - Recent commits: `git log -10 --oneline`.
     - Uncommitted changes: `git status --short`.
     - Any `docs/working/**/wip*.md` files (via Glob).
     - Concatenate into a markdown handoff doc with sections `## Branch state`, `## Recent commits`, `## Uncommitted changes`, `## Wip notes`.
     - Write to `<SAID.working: root>/<feature>/_branch-state.md` (you'll need feature name first — see input 3). This file lives alongside `scope.md` as audit-trail; the agent's boundary rule treats only the named handoff path as authoritative, so co-located peer files don't pollute the audit.

2. **output-path** — `SAID.working:` root (`## Lane` block; no key -> HALT) + `scope.md`. The join writes here (Step 4). If `scope.md` already exists at that path, append `-N` (`scope-1.md`, `scope-2.md`, ...) so prior versions stay as history.

3. **feature name** — needed to construct paths in inputs 1 and 2. Derive from:
   - The operator's path argument: if it's under `docs/working/<feature>/...`, take the leaf segment.
   - The current branch name: convention varies (`feature/foo` -> `foo`; canonical task IDs matching `^([A-Z]+)(\d+)-.+$` derive to feature `${1}-${2}`; bare slugs like `proj-01` pass through).
   - If still ambiguous (e.g., on `main`), ASK the operator: "What feature name should I use for the scope.md output? Suggest: `<best-guess>`."

4. **scope-hint** (optional) — comma-separated list of feature dirs to audit, overriding the dir list extracted from the handoff, from the flag `scope-hint=<dir>,<dir>`. Pass it through when given; otherwise omit it and let the agent derive the list at its Stage 1.

5. **probe-procedure** (optional) — the path of the lane's probe procedure for its surface, from the flag `probe-procedure=<path>`. Verify it exists via `ls <path>`; missing -> BLOCK with `probe procedure not found: <path>`. Pass it through when given. Without it the agent's Stage 3 is a no-op: say so in Step 5, never write a procedure yourself.

If any required resolution would force a guess, ASK the operator one focused question per gap — never the full questionnaire at once.

## Step 1b: Consult the decision record first (retrieval-at-scope)

Run **`said:precedent`** on the feature question - a read-only precedent sweep so the scope starts from what the project already decided, not a blank slate. Its findings go to `said:scope-refiner` in Step 3 (a `Precedent (said:precedent): ...` block) and nowhere else: the attack and the rule check never see them. **Compose** `said:precedent` (read-only, terminal); never re-implement the sweep here.

The sweep ends with its own status lines (`retrieval complete: yes | no`). They end the sweep, not this skill: whatever they say, go on to Step 1c in the same turn. The findings are not your reply.

## Step 1c: The work folder

`$REFINE` stands for the words `python3 -I -B "${CLAUDE_SKILL_DIR}/refine_steps.py"`: write them out in every command, never as a shell variable. Run every command from the lane root. `$H` is the handoff path from the lane root.

**Work folder.** A new empty folder outside the lane, one a run, never reused: under the session's scratchpad folder when the host names one (`<scratchpad>/scope-refine/<feature>-<utc timestamp>`), else `mktemp -d`. Make it and the folder of output-path in one Bash call (`mkdir -p <work> <folder of output-path>`); when a former run left `attack.md` and `attack.stamp` in the folder of output-path, the same call copies them in (`cp <folder of output-path>/attack.md <folder of output-path>/attack.stamp $WORK/`), so `/said:scope-rules` attacks an unchanged handoff no second time. Its absolute path is `$WORK`; hand it to every agent and script as that absolute path. Nothing reads it after the run.

## Step 2: The attack and the rule check

Invoke the skill `/said:scope-rules $H work=$WORK mounts=<folder of output-path>/mounts.md` (Skill tool) and follow it to its result. It writes the manifest, starts the attack, checks the rules, and leaves `$WORK/attack.md`, `$WORK/verdicts.tsv` (checked), `$WORK/obliges.tsv` and `$WORK/scope.md`, the judge's draft with `## A Purpose`, `## B Target shape`, `## C Constraints`, `## D Open questions` (its last block `### Handoff findings`). A STOP of that skill is a STOP of this one: relay its lines.

## Step 3: The additions, by `said:scope-refiner`

Start `said:scope-refiner` with the resolved inputs and wait for its reply. The agent is generic - pass everything in the prompt; it has no memory of this conversation.

```
Run Scope additions.

- handoff-path: <$H>
- attack: <$WORK>/attack.md
- judge-draft: <$WORK>/scope.md
- obliges-rows: <$WORK>/obliges.tsv
- output-path: <$WORK>/additions.md
- lane-surface: <the surface of the surface: line /said:scope-rules printed>
- docs-root: <the docs-root of that line>
- scope-hint: (none | the dirs)
- Precedent (said:precedent): <the findings of Step 1b, or: no precedent found>

Read the handoff, the attack and the judge's draft in full and run every stage of your procedure. Write your additions to output-path. Reply with your Open questions items verbatim.
```

With a probe procedure add the line `- probe-procedure: <path>` after `scope-hint`. The agent runs its own Stage 2 audits, by `said:scope-auditor` agents or inline, as its text says; you do not manage them. Run the agent and wait for its reply before you answer: do not start it in the background, and do not end your turn or report that it is still running.

## Step 4: The join

`$REFINE join $WORK/scope.md $WORK/additions.md <output-path>`, then on exit 0 `cp $WORK/attack.md $WORK/attack.stamp <folder of output-path>/` (the next run's attack check). Exit 0 -> `scope.md` is at the output path: the judge's draft whole under the headings `## §A — Purpose` to `## §D — Open questions`, the agent's items in §D under their own line before `### Handoff findings`, its audit and probe sections after. Exit 1 -> STOP with its lines (a heading missing from the judge's draft, `additions.md` missing or without its three sections, or a line of the draft lost); never repair either file.

## Step 4a: Place what is already answered

An item of section D that has its answer is never shown as open. Look in two places:

- **The operator's earlier answers,** on every run: the `*.settle.md` files in the folder of output-path. The newest outcome he gave to the same question counts (not `carried`, `deferred`, a default, or one that names no answer), unless a decision it rests on reads otherwise in the new scope.
- **The findings of Step 1b,** with no grant only (under one, `/said:scope-settle` searches itself): a record that decides the item. Open the cited line and check that it does.

Write them to `$WORK/answered.json` as `{"items": [{"group": "settled", "label": "<the item's line without its `- `>", "answer": "<the answer>", "cite": "<path from the lane root>:<line>"}]}` and run `$REFINE settle <output-path> $WORK/answered.json`. None found -> skip. Exit 1 -> STOP with its line. In doubt the item stays open.

## Step 4b: Settle section D

A grant is in force when `grant=<words>` was passed, or the operator's directive for this run grants autonomy (proceed without confirmations, by a macro or in words) or names a grant; its words are those words, or every sentence of the directive that gives it, whole and as written, never a phrase out of it. No grant -> skip this step (Step 5 offers it). Write the words whole to `$WORK/grant.txt` with the Write tool; no character in them is escaped, or a reason to shorten them.

1. Invoke the skill `/said:scope-settle <output-path> section='§D — Open questions' grant='<words>'` (Skill tool; the words as the file holds them, apostrophes and quotes too, since this is no shell line), adding `budget=<usd>` when this run was given one; follow it to its last line.
2. A last line `scope-settle: stopped: <why>` or `scope-settle: refused: <why>`: print that line, then Step 5 without a settle run; `scope.md` stays as the join wrote it.
3. Run `python3 -I -B "${CLAUDE_SKILL_DIR}/../scope-settle/settle.py" name <output-path>`; the transient file is that name in the session scratchpad. Run `$REFINE settle <output-path> <that file> --grant-file $WORK/grant.txt`. Pass `--grant-file` whenever a grant is in force. The defaults `/said:scope-settle` recorded move to section C with the settled ones, after a `done` or a bulk. Exit 1 -> STOP with its line; never repair either file.

## Step 5: Present the output

- **scope.md path** - confirm where the file landed; the work folder's path beside it.
- **Rule check** - the result lines `/said:scope-rules` printed, verbatim (the `scope-mounts:` and `added for this handoff` lines, the key, the pick count or the parts, the bundle's line count, the check's lines, card files to commit).
- **Probes** - when no probe procedure was passed: one line saying that no live probe ran.
- **§D - Open questions** - first each item Step 4a placed, one line with its answer and place. Then, after a settle run (Step 4b): `scope-settle ran under the grant: <words>`, the `settled: <count>` line of Step 4b when it ran, then what `/said:scope-settle` printed, verbatim, ending with its `scope-settle:` line. Otherwise (no grant, or a settle that stopped): the section verbatim, then, when it holds an item besides the findings, `Settle it in rounds: /said:scope-settle <output-path> section='§D — Open questions'`. Each entry names a conflict, a question, an applied default or a decision no rule bears on.
- **Recommended next step** - depends on §D state:
  - **A finding that stands disputes the work** (the problem statement or a decision is wrong, a decision rests on a false claim, or two decisions contradict each other; a decision with no source or a consequence not named does not) -> "Scope is BLOCKED on <A-n>: <what it disputes>. Before `/said:architect`, correct the handoff and re-run `/said:scope-refine`, or write your answer under the finding in `scope.md`." Items open in §D as well -> the §D line below too.
  - **§D empty** (no item but the `### Handoff findings` block, and no such finding in it) -> "Scope is done. Act's Architect step starts. Run `/said:architect` when ready, or build the spec interactively per `docs/features/template.md`."
  - **§D non-empty** -> "Scope is BLOCKED on §D. Run or answer the command above (after a settle run: `/said:scope-settle <output-path> section='§D — Open questions'`; a reply as `reply=<line> message-id=<id>`) until it prints `scope-settle: done`, then move each settled item, default and answered choice of its record from §D to §C with its answer and its place in the record (rounds after the first are placed by hand), re-run `/said:scope-refine` to regenerate, or hand-edit `scope.md`, until §D is empty, before `/said:architect`."

DO NOT silently resolve §D items. The judge and the agent surface conflicts in §D deliberately; only `/said:scope-settle` sorts them, and this skill carries its bulk to the operator unchanged. When unattended (a subagent, or a run with no operator turn), an operator question (a §D choice item; a default is taken and recorded by `/said:scope-settle`, never asked) is never resolved, defaulted, or emptied: it routes into the announce-once-then-hold class -- the `goal: stop` line carries `OPERATOR-QUESTION-HELD` -- then holds, as `said` and `flow` do.

## Step 6: Do NOT auto-fix or auto-architect

The skill stops after presenting §D. If the operator wants conflicts resolved or wants the spec written, that's a separate explicit invocation. Scope only writes `scope.md`; it does NOT write `spec.md`, task lists, or code.

## Anti-patterns

- **Don't merge with `/said:scope-grill`.** Different cases (Case 1 = handoff exists, Case 2 = thin idea), different drivers, different content shapes inside §A/§B/§C/§D. Conflating them produces shape-incoherent `scope.md`.
- **Don't auto-resolve §D.** Conflicts and open questions are operator questions by design; `/said:scope-settle` moves only the items a rule or a record settles and the defaults it takes. Carry the rest visibly to the operator; never pick the side yourself.
- **Don't write `spec.md`.** This is Scope. `spec.md` is the Architect step's.
- **Don't ask the operator the full input questionnaire** when most inputs resolve from path / branch / git state. Reach for an `ASK` only on the gap that genuinely can't be derived.
- **Don't read a rule document in this context, and don't give one to the attacker or to `said:scope-refiner`.** The judge of `/said:scope-rules` is the one reader of the rules; the one exception is the cited line opened to check a settled item (Steps 4a, 4b).
- **Don't pick the rule documents.** They are `CLAUDE.md` and the rule folders as the manifest lists them: the lane's `SAID.scope-mounts:` paths, or with the key absent the default folders; never add the rest of the docs root.
- **Don't reuse a work folder** or go on from an earlier run: a rerun is a whole new run in a new folder; only the former attack and its stamp are copied in (Step 1c).
- **Don't skip the existence check** on operator-given handoff paths.
- **Don't reuse a prior `_branch-state.md`** across runs. Branch state evolves; each branch-synth invocation overwrites the file with fresh git output.
