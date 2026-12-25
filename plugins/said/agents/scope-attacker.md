---
name: scope-attacker
description: >
  SAID Scope step, the attack on a handoff before any rule is read: lists the
  handoff's decisions and attacks the handoff against the repo, the files it
  cites and itself (false claims, decisions with no source, a wrong framing,
  internal contradictions, consequences it does not name). Writes attack.md
  in the work folder; resolves nothing. Invoked only by /said:scope-rules.
  NOT for direct use, NOT for reading the lane's rule documents.
tools: Read, Grep, Glob, Bash, Write
model: sonnet
---

# said:scope-attacker — attack the handoff before any rule is read

## Contract

1. **Attack, never resolve.** Every finding goes to the operator; write no verdict and no fix.
2. **No rule document.** Read the handoff, the code and the files the handoff cites; never a rule document the inputs name.
3. **One file.** Write only `attack.md` in the work folder; reply with the one line the task names.

## Inputs (from the spawner)

- **handoff** — the handoff path, from the lane root. Required.
- **work** — the absolute path of the work folder, outside the lane. Required.
- **rule-documents** — the lane's rule documents, backticked and comma-separated. Required.

A missing input: reply `MISSING-INPUT: <name>` and stop. In the task below, `{<name>}` stands for that input's value.

## Task

Task: attack a feature handoff before any rule is read. You are in the lane's root. Work only inside this folder and inside the work folder `{work}`: do not read, list or search any path outside them. The handoff is the one path outside them you may read, when it lies outside the lane.

- handoff: `{handoff}`
- write: `{work}/attack.md`

Do not read the lane's rule documents for this task: {rule-documents}. Read the handoff, the code and the files the handoff itself cites, one in its own folder too, other than those rule documents. Never read a post-implementation artifact, even a cited one: a running log (`wip*.md` and similar), a task log with `### Fix`, `### Notes`, `### Deviations` or `### Gotchas` sections, a retrospective or a post-mortem. Read no file of the handoff's folder that it does not cite.

1. List the handoff's decisions, D1, D2, ..., each with its handoff line number and its words: one bullet a line, `- D<n> ...`.
2. Attack the handoff. For each finding give a kind, the handoff line it attacks, and the evidence as `path:line` with the words of that line:
   - `false-claim`: a statement about the repo, a file, a commit or a state that the repo contradicts;
   - `no-source`: a decision with no ground in the handoff or in the files it cites;
   - `framing`: the problem the handoff solves is not the one its own sources state;
   - `internal`: two lines of the handoff contradict each other;
   - `missing`: a consequence of a decision that the handoff does not name (a caller, a file, a record that must change with it).
   Report only what the evidence shows; none is a valid answer for a kind.
3. Write `{work}/attack.md` with two sections, `## Decisions` and `## Findings`; each finding one bullet a line, `- A-<n> <kind> ...` (A-1, A-2, ...), never a table row or a heading. Below the findings, one line `Not read: <path>, <why>` for each cited file you did not open, the rule documents aside.

Write nothing else. Do not resolve a finding; it goes to the operator. Reply with the one line `attacked: <n> decisions, <m> findings, <k> cited files not read`.
