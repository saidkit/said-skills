---
name: scope-grill
description: >
  SAID/Scope Case 2 — interactive ideation for SAID feature flow.
  Drives focused Q&A from a thin user prompt into a complete `scope.md`
  with §A purpose / §B target shape / §C constraints / §D open questions.
  Trigger phrases: user says "Grill idea ...", "Let's ideate ...", or runs
  the explicit command "/said:scope-grill <topic>". Stops when §D empties;
  `docs/working/<feature>/scope.md`, a draft until then, is ready for the
  Architect step to consume. Do NOT trigger on substantive handoffs (multi-paragraph
  technical docs, paths to wip.md / context.md) — redirect the operator 
  to /said:scope-refine.
---

# Feature Scope Grill — Scope Case 2: Interactive Ideation

This skill drives the Scope Case 2 path — turning a thin user prompt into a complete `scope.md`. Case 1 (handoff exists) uses the `said:scope-refiner` agent instead; THIS skill is for when the operator has only a thin idea ("notification preferences UI", "CSV import for projects") and needs to think through scope via focused Q&A before the Architect step starts. Your goal is to grill user idea from different angles to build a comprehensive scope - literally extract implicit knowledge from user's head and match it with harsh reality

There is NO separate agent. You — the main agent — drive the Q&A loop interactively. Read this file, enter the loop, and stay until §D is empty.

**Up-front BLOCK -- no operator, nothing to elicit.** This skill's content source IS the operator's Q&A. When invoked with **no operator channel to answer** its Q&A (a spawned/subagent or autonomous context, a thin idea, no handoff -- Case 1, a handoff, routes to `said:scope-refine` instead), announce "interactive-only, no operator -- nothing to proceed on" and hand back / redirect (to `said:scope-refine` if a handoff appears, else await an attended run); **never fabricate** Q&A answers. The predicate is structural: the loop cannot advance without an operator answer, surfaced at the **first unanswerable question** -- not a global "am-I-unattended" boolean and not a numeric "too thin" metric. This BLOCK/redirect (nothing to do) is **distinct from announce-once-then-hold** (an operator question mid-run).

## When this fires

The harness auto-invokes on operator phrases:

- "Grill idea ..."
- "Let's ideate ..."
- explicit `/said:scope-grill <topic>`

If the operator's input is substantive — a path to `wip.md`, prior `context.md`, a multi-paragraph technical handoff — this is the WRONG skill. Redirect: "You have a substantive handoff at `<path>`. Use `/said:scope-refine <path>` instead — that's Case 1, with the parallel-fan-out agent + wire/visual probes."

## Output shape — `scope.md`

Write `docs/working/<feature>/scope.md` at the operator's first answer, with the line `DRAFT: questions are open` under its title, and write each later answer into it before you ask the next question. §D holds every question still open, the ones not yet asked too. The file has FOUR sections, matching the slot contract the Architect step consumes:

```
# <feature> — Scope

## §A — Purpose
What this work is for. The WHY — user pain, operator need, business driver. Cite the original prompt verbatim where useful. Name the target user (operator role, end-user role, or both).

## §B — Target shape
What the end product looks like. 
For a non-visual surface (`api`/`mcp`/`cli`) - what is the API / tool / command shape, database changes required, feature interactions, RBAC etc
For a `web` surface - UI surfaces (which screens, where they live in the routing tree); data model touchpoints (entities created / read / mutated); behavioural envelope (what happens, what doesn't); reference screens / contract rules cited (`R-*` from the loaded `feature-ux-checklist.md`, plus named references from the surface's UX specs the checklist routes to).

## §C — Constraints
What this work MUST respect: performance budget, RBAC role gating, project conventions (cite ADRs / UX-spec frozen rules verbatim), sequencing dependencies (what blocks what, what waits on what), and explicit out-of-scope boundaries.

## §D — Open questions
Operator questions: unresolved items the operator answers. EVERY question carries:

- **Id** -- `Q-<n>` (`Q-1`, `Q-2`, ...) for a new question; a scope that already numbers its questions keeps its ids.
- **Phrasing** — neutral framing of the question.
- **Forcing function** — what blocks on the answer (which §A/§B/§C bullet, which spec section of the Architect step).
- **Default + reasoning** — your best guess and why; do NOT pick the side unless the operator confirms.

§D MUST be empty when scope.md is final. Non-empty §D = Scope incomplete; the Architect step cannot start.
```

The §A/§B/§C/§D slot positions match the slots in `said:scope-refiner`'s output. The CONTENT differs — the refine agent populates §A with verbatim wire captures, §B with visual contract screenshots, §C with cross-cutting decisions, §D with handoff-vs-contract conflicts. This skill populates them with purpose / target shape / constraints / open questions extracted from Q&A. Either way, the Architect step reads four §-sections and uses them to build the spec.

## Q&A loop

Drive focused questions, one decision a message, then wait: the operator's brain is the bottleneck. What a record or his own earlier answer settles is told, with its source, never asked, not even to confirm. A message ends in one question; a second choice joined to it by an "and" is the next message. A message that asks for a decision gives the options, the one you recommend and why; a question for a fact only he knows needs none. Pursue each section to a sane stopping point before moving on, but loop back when later answers reveal earlier gaps.

**Before the first question — consult the decision record.** Run **`said:precedent`** on the topic: a read-only precedent sweep, so §A/§C and every §D default start from what the project already decided (prior ADRs, features, reversals) rather than the operator's memory alone. Seed the draft with precedent; surface precedent-vs-idea conflicts as §D items (never resolve silently). **Surface-agnostic** and **additive** — an empty decision record is a no-op ("no precedent — grilling from scratch"). **Compose** `said:precedent` (read-only, terminal); never re-implement the sweep here.

Suggested order. Each line is what a section covers in the end, never one message:

1. **§A — Purpose** — the pain, who hits it, why now, the user roles. Once the pain is clear, question the idea itself, in a message of its own: what speaks against it, whether the gain is worth the added complexity, what other way would serve the same purpose, and your own view. Its only question is whether to go on; the shape comes after.
2. **§B — Target shape** — what the user sees and does, the surfaces / routes, the entities / data touched. For a `web` surface also the reference screens that name the shape (`/tasks`, `/projects/new`, etc.) and the contract rules that apply (<RULE-LABEL>, etc.).
3. **§C — Constraints** — what this must respect (performance, RBAC, existing conventions), what is out of scope, sequencing (what it blocks or waits on), any ADR / UX rule that pins a specific shape.
4. **§D — Open questions** — Surface as you go. Anything you'd otherwise have to GUESS at to write spec.md goes here, with phrasing + forcing function + your default-with-reasoning.

For a `web` surface: Cite `R-*` rules from the loaded `feature-ux-checklist.md` whenever §B / §C touches a contract-governed area (each governed shape -> its `R-*` rules, per the checklist's own map — do not hardcode shape->rule pairs inline). the Architect step needs these citations to ground the spec.

Whenever you find yourself about to silently resolve a question — STOP. That's a §D item. Surface it; do not pick a side.

## Stop condition

§D empties -> scope.md is complete -> take out its `DRAFT` line and tell the operator Scope is done. Suggested next step: "Act's Architect step starts here. Run /said:architect when ready (or build the spec interactively per `docs/features/template.md`)."

The operator leaves before that: the draft stays, and you say where it is and what is open, each proposal of yours he did not answer included. A draft found at the start: go on from its §D.

If the operator wants to defer some §D items to the Architect step — that's allowed. Mark those items as "defer to the Architect step" with explicit reasoning, treat them as resolved for Scope purposes, and finish scope.md. The Architect step will surface them again if they're real blockers.

## Operator questions

Resolve these EARLY in the loop, not at the end:

- **Feature name** — derive from the prompt and tell the operator, who may change it; it is no question of its own. The name pins `docs/working/<feature>/scope.md` and the eventual `<feature>.md` spec filename. Use kebab-case (`notification-preferences`, `csv-import-projects`).
- **In-scope / out-of-scope boundary** — pin this in §C before deep target-shape Q&A. Otherwise the grill bloats and §B becomes unfocused. Only what he named or agreed to is out; a proposal his answer passed over goes to §D.

## Anti-patterns

- **Don't write spec-shape.** No numbered requirements, no acceptance lines, no tasks. Those are the Architect step artifacts. Scope is idea-shape; spec is implementation-shape.
- **Don't merge `scope.md` + `spec.md`.** Separate files, separate phases, different content shapes. Earned design decision.
- **Don't auto-resolve §D.** Every operator question stays open until the operator answers it. Silent resolution defeats Scope's whole point.
- **Don't present `scope.md` as finished before §D is empty** (or all §D items explicitly deferred); its `DRAFT` line stays until then. Incomplete scope = the Architect step starts on bad input.
- **Don't silently invoke `/said:scope-refine`.** That's Case 1, different shape, different agent. If the operator HAS a handoff doc, redirect explicitly: "You have a handoff at `<path>` — run `/said:scope-refine <path>` instead."
- **Don't assume the project's contract.** Before answering §B / §C technical questions - for a non-visual surface: read any cited ADRs / API specs, for a `web` surface - read any cited ADRs / `docs/ux/feature-ux-checklist.md` and UX specs. Your job is to elicit and structure, not to invent constraints.
- **Don't load context the operator hasn't asked for.** If `<feature>` matches an existing dir under `docs/features/` or `src/features/`, ASK before deep-diving — they may want a fresh-eyes ideation, not a refine.
