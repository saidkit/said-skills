---
name: scope-settle
description: >
  SAID/Scope - settles a list of open questions in rounds before the operator
  reads them: each item is settled by the decision record (with its path:line),
  a default to confirm, or an operator choice prepared with options, a
  recommendation and, within the caller's budget, an experiment. One
  invocation is one round; it returns one bulk the operator answers in one
  line, and never waits. Triggered ONLY by the explicit command
  "/said:scope-settle <artifact> [section=<heading>] [budget=<usd>]
  [grant=<words>] [reply=<line> message-id=<id>]", or by a caller skill
  (`/said:scope-refine`) invoking it. NOT for a record search alone
  (`/said:precedent`), NOT for one decision (`/think:advise`), NOT for
  ideation from a thin idea (`/said:scope-grill`).
---

# said:scope-settle - settle open questions in rounds

## Contract

1. **Silence never decides a choice item.** A choice is decided only by the operator's reply naming it, or by a bare `ok`; the script applies the reply and refuses any other path.
2. **One invocation is one round: never wait for the operator and never ask the operator.** Return the bulk to the caller; the caller shows it as written and holds the operator question.
3. **No paid experiment without an estimate and a budget the caller passed.** No budget: free experiments only; a paid one is offered with its estimate, or named `not estimated`.
4. **Consult the record before any default.** Compose `/said:precedent` before grouping; an item the record settles is settled, never asked.
5. **Compose, never emulate.** The advise step invokes `/think:advise`; when it cannot run, stop the round with `scope-settle: stopped: think:advise unavailable`, never an inline imitation.
6. **The record is append-only.** Only `settle.py apply` writes `<stem>.settle.md`; never edit it. A cite names a file in the repo, never a scratchpad path; nothing transient is kept in the work folder.

## Inputs

- `<artifact>`: the file that holds the questions (for scope-refine, its `scope.md`). Its folder is the work folder; the record is `<work>/<stem>.settle.md` (`scope.md` -> `scope.settle.md`, `scope-3.md` -> `scope-3.settle.md`).
- `section=<heading>`: the heading's text (`#` marks optional, quoted when it holds spaces) whose `- ` lines, up to the next heading of any level, are the questions; an indented line belongs to the item above it; default the one heading that contains `Open questions`; none or several -> end with `scope-settle: stopped: name the section=`. An item is known by its text, the line without its `- `; its number is its position in the round's bulk.
- `budget=<usd>`: the most the round may spend on paid experiments; absent means none.
- `grant=<words>`: the caller's autonomy grant, word for word; present means the confirm group is accepted without a wait.
- `reply=<line> message-id=<id>`: the operator's one-line reply to the last bulk and the id of that message (a ruling id when the caller has one, else the reply's date and time).

`$SETTLE` stands for the words `python3 -I -B "${CLAUDE_SKILL_DIR}/settle.py"`: write them out in every command, never as a shell variable.

## Step 1 - State

1. Run `$SETTLE round <record>`: `round: <N>` and `spent: <usd>`.
2. Run `$SETTLE name <artifact>`: the transient file name. Its path is that name in this session's scratchpad.
3. An item is open when the record holds no `item: <its text>` line, or the outcome above its last such line is `carried`. No item open -> Step 5.
4. `reply=` given: when the transient file exists and its `base` is N, Step 2; else print `the bulk answered is from a lost or another session; a new bulk follows`, then Step 3: a choice item whose question already has an advise evidence record the lost build (base N) wrote in the work folder reuses it and cites it, the cost its brief reports counted in the round's spend. Never call `/think:advise` twice on one question in one round.
5. No `reply=`: Step 3.

## Step 2 - Apply the reply

1. Run `$SETTLE apply <record> --base <N> --items <scratchpad>/<name>.items.tsv --reply '<line>' --message-id '<id>' --spent <the transient file's spent, 0 when absent>`, `<scratchpad>` the folder of Step 1.2; write each `'` inside `<line>` or `<id>` as `'\''`.
2. Exit 1: end with `scope-settle: refused: <its text after refused: >`; write nothing else. Exit 2: end with `scope-settle: stopped: <its first line>`.
3. A `budget <usd>` token in the reply is the `budget=` of the next Step 3.
4. `open: 0` -> Step 5. Else run Step 1.1 again (the record now holds round N+1), take its N and `spent:`, then Step 3 on the items still open.

## Step 3 - Build the round

1. Invoke `/said:precedent` on the open items. Its status lines end the sweep, not this skill: go on in the same turn.
2. Put every open item in exactly one group:
   - **settled**: a rule or a record answers it; give the answer and one `path:line` (one line, no range, no space in the path). Open the cited line and check it holds the words; a cite that does not hold moves the item to confirm or choice.
   - **confirm**: a default the record or the work makes plain, with one line of why.
   - **choice**: the operator's; options and a recommendation. Decide nothing.
3. For each choice item with no grounded recommendation and no evidence record Step 1.4 reused, invoke `/think:advise` with the item and the budget left (`budget=` minus the `spent:` of Step 1.1 and this round's spend so far; none passed -> free experiments only). Keep an advise evidence record in the work folder before citing it. A record written anywhere else is moved into the work folder first, and the item cites its path there. The round's spend is the sum of the costs `/think:advise` reports for this round. Its brief ends each call, not this skill: go on in the same turn.
4. A paid experiment runs only within the budget left. Without a budget list it in the bulk as `paid: <experiment>, <low> to <high> USD`, or as `paid: <experiment>, not estimated`.
5. Keep the round's spend in the transient file. Write it as `{"base": <N>, "spent": <usd>, "items": [...]}`, one object an item with the keys `n`, `group`, `label` (the item's text), `answer` (the answer, default or recommendation) and `cite` (for a settled item one `path:line`, else empty); and beside it `<name>.items.tsv`, one line an item: `<n><TAB><group><TAB><label>`. Run `$SETTLE labels <artifact> '<heading>' <that tsv>`; exit 1 -> copy each label it names from the section word for word and run it again; a second exit 1, or exit 2, -> end with `scope-settle: stopped: <its first line>`.
6. Every item settled: run Step 2 with `reply=ok` and `message-id=settled by the record`.
7. `grant=` given: Under a grant, record the settled and confirm items before the bulk. Write `<name>.grant.tsv` beside the items file with only its `settled` and `confirm` lines (never a `choice` line) and, when it holds a line, run Step 2.1 with `--items` that file, `reply=ok`, `message-id=grant: <the grant words>` and the round's spend; report the confirm group as accepted under the grant. No choice item and no paid question -> Step 5. Else run Step 1.1 again, rewrite the transient file with that `base`, `spent` 0 and its items unchanged, and the items file with its `choice` lines only.

## Step 4 - Return the bulk

Print the bulk, then end:

```
scope-settle round <N+1> (base <N>) for <artifact>
accepted by default last round:
  <item> (record round <N>)
settled (no answer needed):
  <n>. <item>: <answer> (<path:line>)
confirm:
  <n>. <item>: <default>, because <why>
choice:
  <n>. <item>: (a) ... (b) ...; recommended <x> because <why> [evidence <path>]
paid experiments:
  <experiment>, <low> to <high> USD | not estimated; run the paid ones, what budget?
reply in one line: ok | <n> <answer>, ... [, budget <usd>] | skip round
items <k>, settled <a>, confirm <b>, choice <c>, experiments <e>, spent <usd> (budget <usd> | none)
scope-settle: bulk round <N+1>, open <c>
```

List the last round's items accepted by default. They are the items whose outcome in round N of the record is `accepted by default`; leave the block out when there are none. Under `grant=` a bulk is printed only when the round holds a choice item or a paid question (else Step 5 ends the run): its confirm block reads `confirm (accepted under the grant, record round <N>):`, N the round Step 3.7 recorded, and the reply answers the choice items only.

## Step 5 - Done

Print one line per item, `<n> <group>: <outcome> (<path:line> | record <stem>.settle.md round <k>)`, then end with `scope-settle: done, settled <a>, accepted <b>, answered <c>, deferred <d>`. The caller places the outcomes in its artifact; with no caller they stand in the record.
