---
name: precedent
description: |
  Precedent/decision-record search. When to use: At the start of any `§D` walk, multi-question decision pass, or `scope.md` review; Before walking an agent-produced scope / decision-map / framing with the operator; When the operator asks in plain words, in any language, whether something was decided, planned or answered before ("did we decide this before?", "is this consistent with prior decisions?", "do we already have the answer?"); When you notice yourself about to propose a default without consulting precedent — STOP, run it, then propose; When the same type of question recurs across sessions (the meta-failure signal — precedent exists but isn't reachable from your usual research path). Also invocable directly via `/said:precedent` or `precedent!!`. Read-only; each run ends with a retrieval-status stop signal (coverage + goal), so it is loop-ready. NOT for writing or changing a decision record (it never edits); NOT for finding where code lives (`/said:triage`); NOT for spec authoring (`/said:architect`).
---

# said:precedent — precedent/decision-record search

Before proposing a default, accepting a spawned-agent's framing, or answering "what's the default for X" — STOP and exhaust the project's decision record first.

## Contract — holds every run

- **Read-only, terminal.** Report and hand back; never edit, never invoke a downstream skill, never act on what you found.
- **Fresh sweep, no carry.** Each run re-searches for the current question; it never makes later answers "automatically precedent-checked".
- **Single-pass; never self-loop.** Run once, emit the status signal, stop. The status is for a driver to read (a future `--exhaustive` sweep) — this skill does not loop itself.
- **Emit the retrieval-status stop signal** (below) at the end of every run.
- **Agnostic.** Adapt to whatever decision-record layout the project uses (`docs/adr/` vs `decision-log/` vs RFCs; `docs/working/` vs `notes/` vs `planning/`). No decision record at all -> that is the first finding ("no decision record found — proposing without precedent").

## Invocation

- `/said:precedent` or `precedent!!` (the operator macro). The proactive triggers live in the frontmatter `description` — direct invocation is one route in, not the only trigger.

## Procedure — exhaust five sources, in order

1. **`CLAUDE.md`** (project + user-global) — grep for the question's core concepts. Project invariants live here; user-global macros and standing preferences live here. If the project uses R-rule labels (`R-ENGINE`, `R-DEV-TOKEN`, etc.) — grep those too; they're the project's shorthand for cross-cutting invariants and surface in ADR headings + scope.md citations + code comments.
2. **Memory files** — grep `MEMORY.md` index + every `<name>.md` in this project's memory directory. Prior-session feedback, project decisions, references.
3. **ADRs** (or whatever the project's decision-log directory is — `docs/adr/`, `decision-log/`, `architecture/decisions/`, etc.) — grep every file for the question's core concepts. Don't trust an agent's citation chain alone; the agent may have surfaced one ADR but missed a contradicting one.
4. **Prior-feature working dirs** (`docs/working/PROJ-*/scope*.md`, `docs/working/<FEAT>-*/scope*.md`, `*/accept-*.md`, or project equivalents) and the `## Lessons` sections of the tasks logs (`docs/features/*.tasks.md`; features closed earlier also hold a `debrief.md` in their working dir) — grep for the same concepts. Reuses across features signal precedent; reversals in lessons signal "scope-time default was wrong."
5. **Prior probe / wire-capture records** (scope.md §A blocks, `wip*.md` files) — for probe-mode / live-system outcomes that the current question depends on. Workarounds (dev tokens, fixture endpoints, env overrides) live here, not in ADRs.

## Output

List what was found per source, with citations. Then:
- If precedent EXISTS (a recorded word of the operator or of the customer) -> the question is answered: default to it; cite the source; surface conflicts between precedent and the current proposal (especially agent-produced ones) as the FIRST thing in your output.
- If precedent DOES NOT exist -> name the gap explicitly; propose one concrete answer (the number, the name, the date), marked as a proposal and grounded in adjacent precedents (similar features, related ADRs), also when only asked what is known, AND surface the gap as something the project may want to codify (e.g., as a new ADR or memory entry).

## Before an operator question

A skill or a gate that is about to hold on a question, or to ask one, runs this search first, once for each question, never once a phase:

- **A record decides this very question** (a decision with the operator's words, a decision record, an earned rule; never an agent's own proposal or default): the caller applies it, writes no hold, goes on, reports `<question> -> <answer> (<path>:<line>)` and files that line in the `### Decisions` of the task it is about; a read-only gate, or a caller with no task, files it in the report, scope or spec it writes.
- **No record does,** two disagree, or the one found is superseded or contradicted by a later text or by the spec: the question is asked or held as usual, the records that come near named in it, its text ending `No record answers it (<date>).` A question that carries this sentence is not searched for again.
- **His whatever a record says, so never searched for:** a manual mark, a sign-off or an `[N/A]`; his yes to a guarded text; a push, a merge, a release, a deploy, a send, a deletion, a spend; the skip of a mandatory stage; a cause that failed a gate three times. Nor does a record lift a hold on one of these; on any other, only a record that quotes his own typed words does (`/said:impl`, `phase-a.md` step 9).

## Retrieval status — the loop-ready stop signal

Close every run with an explicit status block, so a driver (or a future `--exhaustive` sweep) can decide whether another pass is worth it:

- **coverage:** `complete` — all five sources swept and the last pass surfaced no new precedent (dry), `partial` — sources left unswept, or fresh leads still point outward.
- **goal:** `achieved` — the decision/precedent question is answered, `open` — not yet answered, `none` — search exhausted, no precedent exists (recorded as a gap to codify).
- **retrieval complete: yes | no** — the stop signal. `yes` when `goal: achieved` OR `coverage: complete`; `no` only when coverage is partial AND the goal is still open (another sweep can still surface precedent).
