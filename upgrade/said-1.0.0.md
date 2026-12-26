# Upgrade playbook said-1.0.0 -- tasks by outcome, two Checkers gone, one UX review a feature, a short debrief

- rollout: said-1.0.0
- plugin: said >=1.0.0
- from: said@0.28.0
- to: said@1.0.0
- after: said-0.28.0

One ordered pass that brings a project onto `said` 1.0.0. No release between 0.28.0 and 1.0.0 shipped a playbook, so a
lane stamped `said@0.28.0` or any later version up to `said@0.36.1` walks this one alone. 1.0.0 changes the form of a
task and of a spec, removes the Checkers `cli-gate` and `completeness`, holds an open task until your answer names its
question, reviews the screens of a `web` lane once a feature and no longer at each task, and drops records and
commands that a script of yours may read. Specs and logs already written still read, in
their old form. Every step checks before it edits, so a step already done is a no-op.
**Config only: no engine edit, no new skill, no commit unless the project's owner asks.**

## Preconditions

- **Engine floor:** `said` 1.0.0 or later. Check the version, not presence (V1).
- **A lane stamped below `said@0.28.0`** takes playbook said-0.28.0 first, and the playbooks before it; the chain
  runs in order and `/said:setup` lists what a lane owes.
- **A lane built from a starter** walks this playbook first, then the starter's own playbook for the release that needs
  `said` 1.0.0. The starter's playbook carries what is the starter's own: its rules, its records, its checks.
- **The steps change files of the project, never the plugin.** A step that edits a file the project's owner keeps by
  hand (`CLAUDE.md`, a rules file, a checklist) proposes the exact lines, and the owner says yes per diff.
- **A lane whose docs are a git repo of their own** makes the changes under the docs root in that repo.
- **Bash:** the blocks below are bash (in zsh, run `bash` first). They write nothing in the project, call no model and
  use no network. `T` is the lane root, `D` its docs root (`$T/docs` by default), `SAID_PLUGIN` the said plugin
  directory, the folder that holds `skills/`. In a project with several lanes run them once per lane.

## Order (each step presupposes the prior)

**Plugin -> open holds -> templates -> the two Checkers -> the checklists -> your own scripts -> open features -> the
stamp.** A Checker removed before the update is a gate the old plugin still expects. A stamp set before the other steps
claims a walk that has not happened.

## Step 1 -- Update the plugin

`said` to 1.0.0 or later on every machine the project is worked on, then start a new session. Verify with V1.

A feature once worked on with 1.0.0 is finished with 1.0.0: an older plugin expects lines that 1.0.0 no longer writes.

## Step 2 -- Ask again what an open task still waits on

Run V2. An open task is held again when:

- its answer names no question (a bare "ok" given when more than one question was open);
- its lift line is of the old form, `lifted-by: user@WR-<seconds>`;
- its marker, section or field has a retired spelling; the message names the new one.

For a held task, ask the owner the question once more, with its id. An answer counts when it names the question: by its
id or an option's id, by its number in the list shown, or by a quote from it. Then add one line under `## Lifted holds`
of that task log and leave the old line as it stands:

```
- <question id> lifted-by: session <session id> -- "<the owner's words>" -- <YYYY-MM-DD>
```

A closed task needs nothing.

## Step 3 -- Replace the two templates

Replace `docs/features/template-tasks.md` and `docs/features/template.md` with the files of your starter, at its release
that needs `said` 1.0.0. Keep your own id shape, your surfaces and any section your lane added. Leave every task and
spec already written as it is.

A lane with no starter brings its own files to this form. A task:

```markdown
## <TASK-ID>: [The outcome, in one line]

**Status:** Todo (YYYY-MM-DD)
**Covers:** R1

### Why
[What is wrong or missing today, and for whom.]

### Decisions
- [What is already decided and the code does not show, with its source. Nothing decided: leave the section out.]

### Acceptance
- [ ] [The surface, and what to observe there.]
```

At the close a task gets `### Fix`, and `### Notes` only when there is something to say. These leave the template:
`Files`, `Priority`, `Refs`, `### Problem`, `### Approach`, `### Reading list`, `### Deviations`, `### Gotchas`, the
`Rules applied:` line and the summary table.

A spec:

```markdown
# <FEATURE-ID>: [Feature name]

**Surface:** `<medium | none>`

## Purpose
## Non-goals
## Sources
## Requirements
- **R1 - [What is true once this is built, on which surfaces.]**
  - [ ] [On surface A the user does X and sees Y.]
  - [ ] [The near miss: what must not happen.]
```

The `Surface:` line stands only where the feature differs from the lane's `SAID.surface:`. Until this step is done
`/said:architect` and `/said:add-task` write the new form anyway. Check with V3.

## Step 4 -- Remove `cli-gate`

Only a lane that lists `cli-gate` in `SAID.reviewers:` of its `CLAUDE.md`. Remove the id. On a `cli` lane where it was
the only one the line reads (with or without the leading `- `, as your block has it):

```
- SAID.reviewers:    []
```

The Checker is gone from the plugin; `/said:review-qa` runs the lane's `SAID.commands:` line and its tests. An id left
there runs nothing, and `/said:setup` names it as a BLOCKER. Where the owner wants commits, this step is a commit of
its own. Check with V4.

## Step 5 -- Remove `completeness`

Only a lane that lists `completeness` in `SAID.reviewers:`, or holds its Checker block.

1. Remove the id from `SAID.reviewers:`.
2. Remove the block that starts `said-checker: completeness` from `docs/ux/feature-ux-rules.md`.
3. Where it was the only id, choose by the lane's `SAID.surface:`:
   - `cli`: `[]`;
   - `web`: `[web-ux]`;
   - `doc`: `[doc-editorial]`;
   - another surface: a Checker block of your own, under another id;
   - a lane that ships no surface: `SAID.surface: none` and `[]`.

An empty list on any surface but `cli` and `none` is a BLOCKER. The grammar file, `toc.md` and the screen files stay:
`/said:uxtoc` and the feature read use them. The feature read finds a screen that the spec or the task log cites by its
path; a screen named by its id alone is not found. Where the owner wants commits, this step is a commit of its own.
Check with V4.

## Step 6 -- The QA and UX checklists

In `docs/qa/feature-qa-checklist.md`:

- **A row that runs the plugin's `said_completeness.py`** is deleted: the script is gone. A row that runs a command of
  your own stays.
- **A row that looks for a `skill-doctor:` line with a `grep` ending in `reviewer=[^ ]+$`** can never pass again: the
  line now ends with `file=<sha1>`. Its command becomes the one below, due once a feature. `--reviewer` names the plugin
  that brings the review; where that plugin is not installed a missing review is a remark.

```
python3 <said-plugin>/skills/board/doctor_owed.py --root . --record docs/working/<feature-id>/gate-<feature-id>.md --base <feature-base> --reviewer macro
```

- **A row that runs `self_contained.py`** stays. The script now also reads file names, files that are not UTF-8 and a
  root `guides/` folder. Run it once; for a new finding rename the file, mend the text or add an `allow` line.
- **A row that asks for a UX verdict of each task** (`review-web-ux-<task-id>.md`) asks for the feature's own,
  `review-web-ux-<feature-id>.md`, once a feature.

On a `web` lane, in `docs/ux/feature-ux-checklist.md`: name the reference screen of each screen shape you want compared.
The plugin no longer assumes the addresses under `/app/reference/`; where neither the spec nor this checklist names a
reference, none is compared.

Check with V5.

## Step 7 -- Your own scripts and notes

Run V6 and mend each line it lists that reads or calls something named here before the colon:

- a `Rules applied:` line, a `Priority`, a summary table, a note of a first failing run: no longer written; drop the read
- `debrief.md`, `debrief-rows.py`: the debrief writes only the `## Debrief close` line and at most three lessons, both
  in the task log
- `gate_record.py carry`: a release commit leaves the gate record current by itself
- `gate_record.py close`, `debrief-open`, `debrief-seal`, `debrief-window`, `said_completeness.py`: gone since 0.35.0
- `said_backlog.py add`, `record`, `supersede`, `done`, `promote`, `set-priority`, `move`, `migrate`: one form,
  `write --ops <file> --asked <words> --basis ask|yes`; or ask `/said:backlog` in plain words
- the agent `said:cli-gate-reviewer`: gone
- `/said:review-ux <task-id>` at the close of every task, or a file `review-web-ux-<task-id>.md`: the review is
  `/said:review-ux <feature-id>`, once, after `/said:review-feature` and before `/said:review-qa`, and its verdict is
  `review-web-ux-<feature-id>.md`. The task form is a look when you want one and writes no verdict. The editorial
  rows of a `doc` lane are read by `/said:review-feature`
- the `Next:` line of `/said:board --cli`: it goes by priority, and `(waiting: question <id>)` may follow a command
- the row `gate-recompute: commands ... FAIL` of a gate record: the names of the failed tests may follow `FAIL`
- `doc-gate.py` failing on an open box of a Done task: it is a warning now, and the exit code stays 0 for it

**Optional.** To let a task be built before the owner's answer, name the form in the lane's commit rule, for example:
"A held task built ahead (`/said:impl <task-id> ahead`) is committed when its checks pass, and again at its close."
With it, `/said:said` starts such a build itself when no other task of the feature is ready. Without it a held task is
not built, as before.

## Step 8 -- Open features

Run V7. It lists the features with no `## Debrief close` line that owe one of two reviews:

- **`review again`**: the gate record holds a `skill-doctor:` row with no `file=`, which holds only at its own commit.
  Run `/said:review-feature <feature-id>` when the feature's tasks are done: the review is made again and the new row
  belongs to its file.
- **`screens not reviewed`**, only on a lane whose `SAID.reviewers:` names `web-ux`: every task is Done and the feature
  has no UX verdict of its own. Run `/said:review-ux <feature-id>` once, after `/said:review-feature` and before
  `/said:review-qa`. A look made at one task by the older plugin does not replace it.

A feature still being built gets both on its way and does not hold the stamp. A closed feature needs nothing.

## Step 9 -- Stamp the lane

Set the lane's stamp by hand, last, after the walk: `SAID.version: said@1.0.0` in the `## Lane` block. The stamp gates
nothing. Check with V8.

Steps 4, 5 and 9 change the `## Lane` block, so the test rows of every gate record read `gate owed` once. An open
feature gets them at its next `/said:review-qa <feature-id>`; run that after the stamp, not before.

## Informational

- `/said:review-qa` keeps the output of your `SAID.commands:` line beside the gate record, as
  `gate-<feature-id>.commands.log`. It holds whatever your command prints: commit or ignore it as you do other logs.
- A task of a UX-heavy screen may carry `- UX review: owed` in its `### Decisions`. `/said:architect` writes it, never
  by default; `/said:impl` then looks at the screen before it closes the task and mends what fails on it. A fault with
  two mends that give a different product is asked of you as one question, with options and a recommendation; the task
  stays `Todo`, held on it, until you answer, and the other work goes on. With no browser tool connected it does not
  wait: the task's close says that the screen was not looked at, and the feature's one review looks at it. The template
  needs no line for it.
- An acceptance item the builder marked `[N/A]` passes only on your recorded words, or where the feature has no such
  surface. In an open feature `/said:accept` checks such an item again.
- `/said:debrief` closes over a failed check only when your words waive that failure.
- A `scope.md` with a line `DRAFT: questions are open` is refused by `/said:architect`; `/said:scope-grill` finishes it.
- A backlog write now also writes `backlog.used` beside the backlog. Commit the two together.
- An entry with no author reads `author-missing`, a warning since 0.29.0. To write the authors, ask `/said:backlog` to
  migrate the file.
- A manual check you have not marked no longer holds the close of a feature. The close line names it, and the merge
  waits for it.
- An `until <version>` line of an `EXPECTED-FAIL` file now expires also where `SAID.commands:` has a flag before the
  path. A test it covered then counts as a failure.
- `short`, `auto` and `priority=` of `/said:add-task` are accepted and do nothing.

## Verify

**V1 -- plugin version.** Expect `version: 1.0.0` (or later) and `floor: ok`.

```bash
SAID_PLUGIN="${SAID_PLUGIN:?set to the said plugin directory}"
V="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$SAID_PLUGIN/.claude-plugin/plugin.json")"
echo "version: $V"
python3 -c 'import sys; v=tuple(int(x) for x in sys.argv[1].split(".")[:3]); print("floor: ok" if v>=(1,0,0) else "floor: below 1.0.0")' "$V"
```

**V2 -- open holds.** Expect a last count of `0 HOLD` and `exit 0`.

```bash
T="${T:-.}"; D="${D:-$T/docs}"
SAID_PLUGIN="${SAID_PLUGIN:?set to the said plugin directory}"
python3 -B "$SAID_PLUGIN/skills/review-qa/hold-gate.py" check --tasks "$D/features" --root "$T"
echo "exit $?"
```

**V3 -- the templates.** Expect `tasks template: ok` and `spec template: ok`.

```bash
T="${T:-.}"; D="${D:-$T/docs}"
F="$D/features/template-tasks.md"
if grep -q '^### Why' "$F" && ! grep -qE '^### (Problem|Approach|Reading list)|^\*\*(Priority|Refs|Files):' "$F"; then
  echo "tasks template: ok"; else echo "tasks template: older form"; fi
F="$D/features/template.md"
if grep -q '^## Purpose' "$F" && ! grep -qE '^## (What & Why|Acceptance Criteria|Definition of Done|Feature Tasks|Context to load)' "$F"; then
  echo "spec template: ok"; else echo "spec template: older form"; fi
```

**V4 -- the two Checkers.** Expect `removed Checkers: 0` and `completeness blocks: 0`.

```bash
T="${T:-.}"; D="${D:-$T/docs}"
N=$(grep -E '^[[:space:]]*[-*]?[[:space:]]*SAID\.reviewers:' "$T/CLAUDE.md" | grep -cE 'cli-gate|completeness' || true)
echo "removed Checkers: $N"
N=$(grep -cE '^[[:space:]]*said-checker:[[:space:]]*completeness' "$D/ux/feature-ux-rules.md" 2>/dev/null || true)
echo "completeness blocks: ${N:-0}"
```

**V5 -- the QA checklist.** Expect `dead rows: 0`.

```bash
T="${T:-.}"; D="${D:-$T/docs}"
N=$(grep -cF -e 'said_completeness.py' -e 'open-P1=0 reviewer=[^ ]+$' -e 'review-web-ux-<task' "$D/qa/feature-qa-checklist.md" 2>/dev/null || true)
echo "dead rows: ${N:-0}"
```

**V6 -- your scripts and notes.** Expect `lines to read: 0`, or only lines you have read and found right: a line of
history is not an error.

```bash
T="${T:-.}"; D="${D:-$T/docs}"
P='Rules applied|[Ss]ummary [Tt]able|debrief\.md|debrief-rows|gate_record\.py (carry|close|debrief-)|said_completeness|cli-gate-reviewer|said_backlog\.py|review-ux|review-(web-ux|<checker(-id)?>)-<'
L="$({ ls "$T"/CLAUDE.md "$T"/Makefile "$T"/package.json "$D"/*.md "$D"/features/template*.md
       find "$T/scripts" "$T/.claude" "$T/.github" "$D/qa" "$D/ux" -type f -not -path '*/worktrees/*'
     } 2>/dev/null | while IFS= read -r f; do grep -nHIE "$P" "$f"; done)"
[ -n "$L" ] && printf '%s\n' "$L"
echo "lines to read: $(printf '%s' "$L" | grep -c '' || true)"
```

**V7 -- the reviews open features owe.** Expect `open features to review again: 0` and
`features with screens not reviewed: 0`.

```bash
T="${T:-.}"; D="${D:-$T/docs}"; N=0; U=0
WEB=$(grep -E '^[[:space:]]*[-*]?[[:space:]]*SAID\.reviewers:' "$T/CLAUDE.md" | grep -c 'web-ux' || true)
for L in "$D"/features/*.tasks.md; do
  [ -f "$L" ] || continue
  grep -q '^## Debrief close' "$L" && continue
  ID="$(basename "$L" .tasks.md)"; W="$D/working/$ID"; R="$W/gate-$ID.md"
  if [ -f "$R" ] && grep '^skill-doctor: ' "$R" | grep -qv ' file='; then
    echo "review again: $ID ($R)"; N=$((N+1)); fi
  if [ "$WEB" != 0 ] && [ ! -f "$W/review-web-ux-$ID.md" ] &&
     ! grep -qE 'Status:\*\*[[:space:]]*(Todo|In progress)' "$L"; then
    echo "screens not reviewed: $ID"; U=$((U+1)); fi
done
echo "open features to review again: $N"
echo "features with screens not reviewed: $U"
```

**V8 -- the stamp.** Expect `stamp: said@1.0.0`.

```bash
T="${T:-.}"
S="$(grep -E '^[[:space:]]*[-*]?[[:space:]]*SAID\.version:' "$T/CLAUDE.md" 2>/dev/null | head -n 1 | sed 's/^.*SAID\.version:[[:space:]]*//')"
echo "stamp: ${S:-absent}"
```

Then run `/said:setup`. Its ledger shows no BLOCKER, and its versions section lists no kit playbook owed. Last, run the
lane's own `SAID.commands:` line: it passes as it did before the walk.

## What you do NOT do

- **No new rule.** This playbook orders existing contracts; it adds none.
- **No engine edit, no new skill.** Config against the project.
- **No rewrite of old records.** Tasks, specs, gate records and debriefs already written stay as they are.
- **No stamp before the walk.** The stamp records a pass over the steps, it does not replace one.
- **No commit** unless the project's owner asks.
