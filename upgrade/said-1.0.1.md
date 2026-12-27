# Upgrade playbook said-1.0.1 -- every project runs a process, and setup names it

- rollout: said-1.0.1
- plugin: said >=1.0.1
- from: said@1.0.0
- to: said@1.0.1
- after: said-1.0.0

One short pass that brings a project stamped `said@1.0.0` onto `said` 1.0.1. The process a project runs (how work is
planned, built, checked and closed) is one file, imported by one live line in the `## Process` section of its
`CLAUDE.md`. From 1.0.1 on `/said:setup` names that process, and a project that runs none gets a BLOCKER. A project whose
import is live already has only the stamp to set. A step already done is a no-op.
**Config only: no engine edit, no new skill, no commit unless the project's owner asks.**

## Preconditions

- **Engine floor:** `said` 1.0.1 or later. Check the version, not presence (V1).
- **A lane stamped below `said@1.0.0`** takes playbook said-1.0.0 first, and the playbooks before it; the chain runs in
  order and `/said:setup` lists what a lane owes.
- **The owner decides.** Which process runs is the owner's choice, and each change of `CLAUDE.md` is shown as exact lines
  and waits for a yes.
- **A lane whose docs are a git repo of their own** makes the changes under the docs root in that repo.
- **Bash:** the blocks below are bash (in zsh, run `bash` first). They write nothing in the project, call no model and
  use no network. `T` is the lane root, `SAID_PLUGIN` the said plugin directory, the folder that holds `skills/`. In a
  project with several lanes run them once per lane.

## Step 1 -- Update the plugin

`said` to 1.0.1 or later on every machine the project is worked on, then start a new session. Verify with V1.

## Step 2 -- Switch a process on

Run V2. Nothing to do where it names a process, and none is asked of two kinds of lane: a doc lane
(`SAID.profile: doc`) and a coordination lane (`none` for mounts, surface and commands, and other lanes in
`SAID.lanes:`).

Else run `/said:setup --fix`. It offers a process file and the exact lines for `CLAUDE.md`, and writes them on your yes.
The three cases:

- **The import is a TODO, or stands in a comment.** A starter leaves it so, and a comment was the way to switch the
  process off. The live line takes its place: `@docs/process-said.md`, or the file of your own process.
- **There is no `## Process` section.** The section goes in right after `## Earned rules`. A process written out in
  `CLAUDE.md` itself moves to a file, `docs/process-<id>.md`, and the line imports that file.
- **There is no process file.** Take `docs/process-said.md` from a starter that ships it, or write your own. A line that
  names a missing file switches nothing on.

Where a line of the copied file names a command or a rule this project does not have, change that line. Where `CLAUDE.md`
is a link, the path of the import starts at the folder of the link's target, and, when that folder is outside the
project, Claude Code asks at the next session whether it may load the file: choose yes, the first choice is no. Verify
with V2.

## Step 3 -- Stamp the lane

Set the lane's stamp by hand, last, after the walk: `SAID.version: said@1.0.1` in the `## Lane` block. The stamp gates
nothing. Check with V3.

It changes the `## Lane` block, so the test rows of every gate record read `gate owed` once. An open feature gets them at
its next `/said:review-qa <feature-id>`; run that after the stamp, not before.

## Informational

- An open task can be held again when the yes to all that lifted it, in the same message, excepted a question, put one
  off or held another number ("yes to all, but 2"; "yes to all, 2 later"; "yes to all, push 2 commits"), or when it was
  built ahead and closed on a "no to all". It is asked once more.

## Verify

**V1 -- plugin version.** Expect `version: 1.0.1` (or later) and `floor: ok`.

```bash
SAID_PLUGIN="${SAID_PLUGIN:?set to the said plugin directory}"
V="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$SAID_PLUGIN/.claude-plugin/plugin.json")"
echo "version: $V"
python3 -c 'import sys; v=tuple(int(x) for x in sys.argv[1].split(".")[:3]); print("floor: ok" if v>=(1,0,1) else "floor: below 1.0.1")' "$V"
```

**V2 -- the process.** Expect `process: <id> (@<file>)`, or `process: not asked of this lane` in a doc lane or a
coordination lane. `process: none on` means Step 2 is owed; the line above it says why. V2 counts only after V1 says
`floor: ok`: an older plugin has no such check.

```bash
SAID_PLUGIN="${SAID_PLUGIN:?set to the said plugin directory}"; T="${T:-.}"
OUT="$(python3 "$SAID_PLUGIN/skills/setup/setup_check.py" --root "$T" 2>&1 || true)"
if [ ! -f "$T/CLAUDE.md" ] || ! printf '%s\n' "$OUT" | grep -q '^ledger:'; then printf '%s\n' "$OUT"; echo "process: not checked"
elif printf '%s\n' "$OUT" | grep -F '[BLOCKER] ## Process'; then echo "process: none on"
else printf '%s\n' "$OUT" | sed -n 's/^ *\(process: .*\)$/\1/p' | grep . || echo "process: not asked of this lane"; fi
```

**V3 -- the stamp.** Expect `stamp: said@1.0.1`.

```bash
T="${T:-.}"
S="$(grep -E '^[[:space:]]*[-*]?[[:space:]]*SAID\.version:' "$T/CLAUDE.md" 2>/dev/null | head -n 1 | sed 's/^.*SAID\.version:[[:space:]]*//')"
echo "stamp: ${S:-absent}"
```

Then run `/said:setup`. Its ledger shows no BLOCKER for `## Process`, and its versions section lists no kit playbook owed.

## What you do NOT do

- **No process chosen for the owner.** The step proposes; a no leaves the BLOCKER standing.
- **No engine edit, no new skill.** Config against the project.
- **No stamp before the walk.** The stamp records a pass over the steps, it does not replace one.
- **No commit** unless the project's owner asks.
